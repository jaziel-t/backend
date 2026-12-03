"""把 Notion 公开页面里当天的笔记同步成即时记录。

只依赖 Notion 的公开读取接口，不需要 API token。
约定：根页面下每个日期子页面是一天的笔记，日期页里的小标题是一条事项。
"""
import json
import os
import re
import urllib.request
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import InstantLog, NotionSyncState
from schemas import NotionSyncRequest, NotionSyncResult

router = APIRouter(prefix="/api/notion", tags=["Notion 同步"])

DEFAULT_PAGE_URL = "https://app.notion.com/p/42b6faf1716d8012b408fa888c35c5ff?source=copy_link"
LOAD_URL = "https://www.notion.so/api/v3/loadPageChunk"

HEADER_TYPES = {"header", "sub_header", "sub_sub_header"}
TEXT_TYPES = {
    "text", "bulleted_list", "numbered_list", "quote", "todo",
    "callout", "code", "toggle",
}


def extract_page_id(url: str | None) -> str:
    raw = (url or os.getenv("NOTION_PAGE_URL") or DEFAULT_PAGE_URL).replace("-", "")
    m = re.search(r"([0-9a-fA-F]{32})", raw)
    if not m:
        raise ValueError("链接里找不到页面 ID")
    value = m.group(1).lower()
    return f"{value[:8]}-{value[8:12]}-{value[12:16]}-{value[16:20]}-{value[20:]}"


def plain_text(value) -> str:
    """Notion 富文本 -> 纯文本。"""
    if not value:
        return ""
    if isinstance(value, str):
        return value
    try:
        return "".join(seg[0] for seg in value if isinstance(seg, list) and seg)
    except Exception:
        return str(value)


def load_chunk(page_id: str) -> dict:
    """读取整页块数据，自动翻页，避免日期页攒多了以后找不到。"""
    cursor = {"stack": []}
    blocks: dict = {}
    for _ in range(10):
        body = json.dumps({
            "pageId": page_id,
            "limit": 100,
            "cursor": cursor,
            "chunkNumber": 0,
            "verticalColumns": False,
        }).encode("utf-8")
        req = urllib.request.Request(
            LOAD_URL,
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        for block_id, wrapper in payload.get("recordMap", {}).get("block", {}).items():
            value = wrapper.get("value", {})
            if isinstance(value, dict) and "value" in value:
                value = value["value"]
            blocks[block_id] = value

        cursor = payload.get("cursor") or {}
        if not (cursor.get("stack") or []):
            break
    return blocks


def date_titles(target: date) -> set[str]:
    """支持 26.12.3 / 2026.12.3 / 12月3日 等常见写法。"""
    yy, yyyy = target.year % 100, target.year
    m, d = target.month, target.day
    return {
        f"{yy:02d}.{m}.{d}",
        f"{yy}.{m:02d}.{d:02d}",
        f"{yyyy}.{m}.{d}",
        f"{yyyy}.{m:02d}.{d:02d}",
        f"{yyyy}-{m:02d}-{d:02d}",
        f"{m}.{d}",
        f"{m}月{d}日",
    }


def find_day_page(blocks: dict, target: date):
    titles = date_titles(target)
    for block_id, block in blocks.items():
        if block.get("type") != "page":
            continue
        title = plain_text(block.get("properties", {}).get("title")).strip()
        if title.replace(" ", "") in titles:
            return block_id, title
    return None, None


def parse_day_items(blocks: dict, page_id: str) -> list[dict]:
    page = blocks.get(page_id, {})
    children = page.get("content", []) or []
    items: list[dict] = []
    current = None
    for block_id in children:
        block = blocks.get(block_id)
        if not block:
            continue
        block_type = block.get("type")
        text = plain_text(block.get("properties", {}).get("title")).strip()

        if block_type in HEADER_TYPES:
            if text:
                current = {"title": text, "lines": [], "block_id": block_id,
                           "created_time": block.get("created_time")}
                items.append(current)
        elif block_type in TEXT_TYPES and text:
            if current is None:
                current = {"title": "当日记录", "lines": [], "block_id": block_id,
                           "created_time": block.get("created_time")}
                items.append(current)
            current["lines"].append(text)
    return [item for item in items if item["title"] or item["lines"]]


@router.post("/sync", response_model=NotionSyncResult)
def sync_notion(payload: NotionSyncRequest, db: Session = Depends(get_db)):
    target = payload.log_date or date.today()
    try:
        root_id = extract_page_id(payload.page_url)
        root_blocks = load_chunk(root_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"读取 Notion 页面失败：{exc}")

    day_id, day_title = find_day_page(root_blocks, target)
    if not day_id:
        raise HTTPException(status_code=404, detail=f"Notion 里没找到 {target.isoformat()} 的日期页")

    try:
        day_blocks = load_chunk(day_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"读取日期页失败：{exc}")

    items = parse_day_items(day_blocks, day_id)
    created = 0
    skipped = 0
    for item in items:
        source_key = f"{day_id}:{item['block_id']}"
        exists = db.query(NotionSyncState).filter(
            NotionSyncState.source_key == source_key
        ).first()
        if exists:
            skipped += 1
            continue

        logged_at = datetime.now()
        raw_time = item.get("created_time")
        if raw_time:
            try:
                logged_at = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
            except Exception:
                pass

        log = InstantLog(
            log_date=target,
            title=item["title"][:200],
            description="\n".join(item["lines"]) or None,
            logged_at=logged_at,
        )
        db.add(log)
        db.flush()
        db.add(NotionSyncState(source_key=source_key, log_id=log.id))
        created += 1

    db.commit()
    message = f"从「{day_title}」同步 {created} 条"
    if skipped:
        message += f"，跳过 {skipped} 条已有记录"
    if not items:
        message = f"「{day_title}」里没有可同步的事项"
    return NotionSyncResult(created=created, skipped=skipped, title=day_title, message=message)
