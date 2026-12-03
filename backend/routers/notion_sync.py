"""把 Notion 里当天的笔记同步成即时记录。

两种取数方式：
1. 配了 NOTION_TOKEN 时走官方 API（稳定，可读私有页）
2. 没配 token 时走公开读取接口兜底（不用授权，但可能随改版失效）

两者统一成同一种内部块格式，后面的拆条和去重逻辑完全共用。
约定：根页面下每个日期子页面是一天的笔记，日期页里的小标题是一条事项。
"""
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import InstantLog, NotionSyncState
from schemas import NotionSyncRequest, NotionSyncResult

router = APIRouter(prefix="/api/notion", tags=["Notion 同步"])

DEFAULT_PAGE_URL = "https://app.notion.com/p/42b6faf1716d8012b408fa888c35c5ff?source=copy_link"
OFFICIAL_API = "https://api.notion.com/v1"
PUBLIC_API = "https://www.notion.so/api/v3/loadPageChunk"
NOTION_VERSION = "2026-12-01"

HEADER_TYPES = {
    "heading_1", "heading_2", "heading_3",
    "header", "sub_header", "sub_sub_header",
}
TEXT_TYPES = {
    "paragraph", "bulleted_list_item", "numbered_list_item", "quote",
    "to_do", "callout", "code", "toggle",
    "text", "bulleted_list", "numbered_list", "todo",
}
PAGE_TYPES = {"child_page", "page"}


def extract_page_id(url: str | None) -> str:
    raw = (url or os.getenv("NOTION_PAGE_URL") or DEFAULT_PAGE_URL).replace("-", "")
    m = re.search(r"([0-9a-fA-F]{32})", raw)
    if not m:
        raise ValueError("链接里找不到页面 ID")
    value = m.group(1).lower()
    return f"{value[:8]}-{value[8:12]}-{value[12:16]}-{value[16:20]}-{value[20:]}"


def public_plain_text(value) -> str:
    """公开接口富文本 [[text, ...], ...] -> 纯文本。"""
    if not value:
        return ""
    if isinstance(value, str):
        return value
    try:
        return "".join(seg[0] for seg in value if isinstance(seg, list) and seg)
    except Exception:
        return str(value)


def official_block(block: dict) -> dict:
    """官方 API block -> 统一格式。"""
    block_type = block.get("type")
    payload = block.get(block_type) or {}
    if block_type == "child_page":
        title = payload.get("title", "")
    else:
        title = "".join(
            part.get("plain_text", "")
            for part in payload.get("rich_text", [])
        )
    return {
        "id": block.get("id"),
        "type": block_type,
        "title": title,
        "created_time": block.get("created_time"),
    }


def load_official_blocks(page_id: str) -> list[dict]:
    """官方 API 读取子块，自动翻页。"""
    token = os.getenv("NOTION_TOKEN", "").strip()
    if not token:
        raise ValueError("缺少 NOTION_TOKEN")
    result: list[dict] = []
    cursor = None
    for _ in range(10):
        params = {"page_size": 100}
        if cursor:
            params["start_cursor"] = cursor
        url = f"{OFFICIAL_API}/blocks/{page_id}/children?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {token}",
            "Notion-Version": NOTION_VERSION,
            "User-Agent": "Mozilla/5.0",
        })
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        for block in payload.get("results", []):
            result.append(official_block(block))
        if not payload.get("has_more"):
            break
        cursor = payload.get("next_cursor")
    return result


def load_public_blocks(page_id: str) -> list[dict]:
    """公开接口读取子块，按页面顺序输出，自动翻页。"""
    blocks: dict = {}
    cursor = {"stack": []}
    for _ in range(10):
        body = json.dumps({
            "pageId": page_id,
            "limit": 100,
            "cursor": cursor,
            "chunkNumber": 0,
            "verticalColumns": False,
        }).encode("utf-8")
        req = urllib.request.Request(
            PUBLIC_API,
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

    page = blocks.get(page_id, {})
    children = page.get("content", []) or []
    result = []
    for block_id in children:
        block = blocks.get(block_id)
        if not block:
            continue
        result.append({
            "id": block_id,
            "type": block.get("type"),
            "title": public_plain_text(block.get("properties", {}).get("title")),
            "created_time": block.get("created_time"),
        })
    return result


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


def find_day_page(blocks: list[dict], target: date):
    titles = date_titles(target)
    for block in blocks:
        if block.get("type") not in PAGE_TYPES:
            continue
        title = (block.get("title") or "").strip()
        if title.replace(" ", "") in titles:
            return block["id"], title
    return None, None


def parse_day_items(blocks: list[dict]) -> list[dict]:
    items: list[dict] = []
    current = None
    for block in blocks:
        block_type = block.get("type")
        text = (block.get("title") or "").strip()
        if block_type in HEADER_TYPES:
            if text:
                current = {
                    "title": text, "lines": [], "block_id": block["id"],
                    "created_time": block.get("created_time"),
                }
                items.append(current)
        elif block_type in TEXT_TYPES and text:
            if current is None:
                current = {
                    "title": "当日记录", "lines": [], "block_id": block["id"],
                    "created_time": block.get("created_time"),
                }
                items.append(current)
            current["lines"].append(text)
    return [item for item in items if item["title"] or item["lines"]]


@router.post("/sync", response_model=NotionSyncResult)
def sync_notion(payload: NotionSyncRequest, db: Session = Depends(get_db)):
    target = payload.log_date or date.today()
    use_official = bool(os.getenv("NOTION_TOKEN", "").strip())
    loader = load_official_blocks if use_official else load_public_blocks

    try:
        root_id = extract_page_id(payload.page_url)
        root_blocks = loader(root_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"读取 Notion 页面失败：{exc}")

    day_id, day_title = find_day_page(root_blocks, target)
    if not day_id:
        raise HTTPException(status_code=404, detail=f"Notion 里没找到 {target.isoformat()} 的日期页")

    try:
        day_blocks = loader(day_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"读取日期页失败：{exc}")

    items = parse_day_items(day_blocks)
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
