"""即时记录接口。

随手记今天做的事，按日期取，写复盘时前端会并到完成事项里。
分类规则：一条关键词就是一个分类，按配置顺序匹配标题，首个命中生效。
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import InstantLog, LogCategory, NotionSyncState
from schemas import (
    InstantLogCreate, InstantLogUpdate, InstantLogOut,
    LogCategoryOut, LogCategorySyncRequest,
)

router = APIRouter(prefix="/api/logs", tags=["即时记录"])


def _ordered_categories(db: Session) -> list[LogCategory]:
    return db.query(LogCategory).order_by(LogCategory.sort_order, LogCategory.created_at).all()


def _match_category(title: str | None, categories: list[LogCategory]) -> str | None:
    """按配置顺序匹配标题，首个命中的关键词就是分类。"""
    value = (title or "").lower()
    for category in categories:
        keyword = (category.name or "").strip().lower()
        if keyword and keyword in value:
            return category.name.strip()
    return None


def _clean_category(value) -> str | None:
    """前端的「未分类」统一落成 None，避免库里出现两种空分类。"""
    if value is None:
        return None
    value = str(value).strip()
    if not value or value == "未分类":
        return None
    return value[:50]


def _reclassify_all(db: Session) -> None:
    """关键词配置变动后，用新规则重算所有记录，包括之前手动改过分类的。"""
    categories = _ordered_categories(db)
    for item in db.query(InstantLog).all():
        item.category = _match_category(item.title, categories)


@router.get("/categories", response_model=list[LogCategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return _ordered_categories(db)


@router.put("/categories", response_model=list[LogCategoryOut])
def sync_categories(payload: LogCategorySyncRequest, db: Session = Depends(get_db)):
    """整表保存关键词配置：列表顺序就是匹配优先级，保存后立刻重算全部记录。"""
    names: list[str] = []
    for item in payload.categories:
        name = item.name.strip()
        if not name or len(name) > 50:
            raise HTTPException(status_code=400, detail="关键词不能为空，且不能超过 50 个字")
        if name in names:
            raise HTTPException(status_code=400, detail=f"关键词「{name}」重复了")
        names.append(name)

    existing = {c.name: c for c in _ordered_categories(db)}
    for name, category in existing.items():
        if name not in names:
            db.delete(category)

    for order, name in enumerate(names):
        category = existing.get(name)
        if category:
            category.sort_order = order
        else:
            db.add(LogCategory(name=name, sort_order=order))

    db.flush()
    _reclassify_all(db)
    db.commit()
    return _ordered_categories(db)


@router.get("", response_model=list[InstantLogOut])
def list_logs(
    log_date: date = Query(default_factory=date.today),
    start_date: date | None = Query(None, description="起始日期，含当天"),
    end_date: date | None = Query(None, description="结束日期，含当天"),
    search: str | None = Query(None, description="按标题模糊搜索，传了就忽略日期参数"),
    db: Session = Depends(get_db),
):
    query = db.query(InstantLog)
    keyword = (search or "").strip()
    if keyword:
        # 只查标题，不碰描述；搜索走全库，日期最新的排前面
        return (
            query.filter(InstantLog.title.ilike(f"%{keyword}%"))
            .order_by(InstantLog.log_date.desc(), InstantLog.logged_at.desc(), InstantLog.created_at.desc())
            .all()
        )
    if start_date and end_date:
        query = query.filter(InstantLog.log_date >= start_date, InstantLog.log_date <= end_date)
    else:
        query = query.filter(InstantLog.log_date == log_date)
    return query.order_by(InstantLog.logged_at, InstantLog.created_at).all()


@router.get("/{item_id}", response_model=InstantLogOut)
def get_log(item_id: str, db: Session = Depends(get_db)):
    item = db.query(InstantLog).filter(InstantLog.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="即时记录不存在")
    return item


@router.post("", response_model=InstantLogOut, status_code=201)
def create_log(data: InstantLogCreate, db: Session = Depends(get_db)):
    values = data.model_dump()
    if "category" in data.model_fields_set:
        # 前端带了分类就用前端的（自动算出来的默认值或手动改过的值）
        values["category"] = _clean_category(values.get("category"))
    else:
        # 直接调接口的场景，按当前关键词自动归类
        values["category"] = _match_category(values.get("title"), _ordered_categories(db))
    item = InstantLog(**values)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.put("/{item_id}", response_model=InstantLogOut)
def update_log(item_id: str, data: InstantLogUpdate, db: Session = Depends(get_db)):
    item = db.query(InstantLog).filter(InstantLog.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="即时记录不存在")
    values = data.model_dump(exclude_unset=True)
    if "category" in values:
        values["category"] = _clean_category(values["category"])
    for key, value in values.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=204)
def delete_log(item_id: str, db: Session = Depends(get_db)):
    item = db.query(InstantLog).filter(InstantLog.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="即时记录不存在")
    # 清掉 Notion 同步标记，否则这条以后会被当成「已同步」永远跳过后不再写入
    db.query(NotionSyncState).filter(NotionSyncState.log_id == item_id).delete(synchronize_session=False)
    db.delete(item)
    db.commit()
