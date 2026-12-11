"""把 Notion 里当天的笔记同步成即时记录。

走 Notion 官方 API，需要在环境变量里配 NOTION_TOKEN。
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
from routers.logs import _match_category, _ordered_categories
from schemas import NotionSyncRequest, NotionSyncResult

router = APIRouter(prefix="/api/notion", tags=["Notion 同步"])

DEFAULT_PAGE_URL = "https://app.notion.com/p/42b6faf1716d8012b408fa888c35c5ff?source=copy_link"
OFFICIAL_API = "https://api.notion.com/v1"
NOTION_VERSION = "2026-12-01"

# 只有一级标题才切出一条独立记录；二三级标题当作正文行并入当前记录
HEADER_TYPES = {"heading_1"}
TEXT_TYPES = {
    "paragraph", "bulleted_list_item", "numbered_list_item", "quote",
    "to_do", "callout", "code", "toggle", "heading_2", "heading_3",
}
PAGE_TYPES = {"child_page"}


def extract_page_id(url: str | None) -> str:
    raw = (url or os.getenv("NOTION_PAGE_URL") or DEFAULT_PAGE_URL).replace("-", "")
    m = re.search(r"([0-9a-fA-F]{32})", raw)
    if not m:
        raise ValueError("链接里找不到页面 ID")
    value = m.group(1).lower()
    return f"{value[:8]}-{value[8:12]}-{value[12:16]}-{value[16:20]}-{value[20:]}"


def rich_text_with_links(parts: list[dict]) -> str:
    """把富文本拼成纯文本：有链接的片段只保留地址，不保留显示文字。

    Notion 富文本每个 part 的 plain_text 是显示文字，href 是跳转地址。
    按用户约定，链接只放地址本身（如 https://...），去掉「需求文档」这类标题文字，
    由前端识别地址后渲染成可点标签。裸链接本来就只有地址，保持一致只输出一次。
    """
    chunks: list[str] = []
    for part in parts:
        href = (part.get("href") or "").strip()
        text = part.get("plain_text") or ""
        if href:
            # 只放地址本身（含裸链接），两侧补空格避免中文紧贴地址，
            # 前端也更容易按空白截断链接。显示文字一律丢弃。
            chunks.append(f" {href} ")
        elif text:
            chunks.append(text)
    return "".join(chunks)


def official_block(block: dict) -> dict:
    """官方 API block -> 统一格式。"""
    block_type = block.get("type")
    payload = block.get(block_type) or {}
    if block_type == "child_page":
        title = payload.get("title", "")
        linked = title
    else:
        parts = payload.get("rich_text", [])
        # title 保持纯文字：分类匹配和日期页识别都用它，不掺入链接地址
        title = "".join(part.get("plain_text", "") for part in parts)
        # linked 供正文使用：保留链接地址，前端可识别成可点标签
        linked = rich_text_with_links(parts)
    return {
        "id": block.get("id"),
        "type": block_type,
        "title": title,
        "linked": linked,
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
            # 正文用带链接的文本，标题仍用纯文字
            current["lines"].append(block.get("linked") or text)
    return [item for item in items if item["title"] or item["lines"]]


@router.post("/sync", response_model=NotionSyncResult)
def sync_notion(payload: NotionSyncRequest, db: Session = Depends(get_db)):
    target = payload.log_date or date.today()
    if not os.getenv("NOTION_TOKEN", "").strip():
        raise HTTPException(status_code=503, detail="还没配置 NOTION_TOKEN，请先在 Railway 环境变量里加上")

    try:
        root_id = extract_page_id(payload.page_url)
        root_blocks = load_official_blocks(root_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"读取 Notion 页面失败：{exc}")

    day_id, day_title = find_day_page(root_blocks, target)
    if not day_id:
        raise HTTPException(status_code=404, detail=f"Notion 里没找到 {target.isoformat()} 的日期页")

    try:
        day_blocks = load_official_blocks(day_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"读取日期页失败：{exc}")

    items = parse_day_items(day_blocks)
    categories = _ordered_categories(db)
    created = 0
    skipped = 0
    relinked = 0
    for item in items:
        source_key = f"{day_id}:{item['block_id']}"
        exists = db.query(NotionSyncState).filter(
            NotionSyncState.source_key == source_key
        ).first()
        if exists:
            # 老版本同步丢了链接：重新同步时，若新正文带链接且旧记录描述没有，就补上
            new_desc = "\n".join(item["lines"]) or None
            if new_desc and "http" in new_desc and exists.log_id:
                old = db.query(InstantLog).filter(InstantLog.id == exists.log_id).first()
                if old and "http" not in (old.description or ""):
                    old.description = new_desc
                    relinked += 1
                    continue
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
            category=_match_category(item["title"], categories),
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
    if relinked:
        message += f"，补全 {relinked} 条旧记录的链接"
    if not items:
        message = f"「{day_title}」里没有可同步的事项"
    return NotionSyncResult(created=created, skipped=skipped, title=day_title, message=message)
