"""今日排期接口。

按日期取当天的三档任务，支持增删改、勾选完成、批量拖拽重排。
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import Schedule
from schemas import (
    ScheduleCreate, ScheduleUpdate, ScheduleOut,
    ScheduleReorderRequest,
)

router = APIRouter(prefix="/api/schedule", tags=["今日排期"])

VALID_SLOTS = ("morning", "afternoon", "evening")


def _check_slot(slot: str):
    if slot not in VALID_SLOTS:
        raise HTTPException(status_code=422, detail="时段只能是 morning / afternoon / evening")


@router.get("", response_model=list[ScheduleOut])
def list_schedule(
    schedule_date: date = Query(default_factory=date.today),
    db: Session = Depends(get_db),
):
    return (
        db.query(Schedule)
        .filter(Schedule.schedule_date == schedule_date)
        .order_by(Schedule.sort_order, Schedule.created_at)
        .all()
    )


@router.post("", response_model=ScheduleOut, status_code=201)
def create_schedule(data: ScheduleCreate, db: Session = Depends(get_db)):
    _check_slot(data.slot)
    item = Schedule(**data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.put("/{item_id}", response_model=ScheduleOut)
def update_schedule(item_id: str, data: ScheduleUpdate, db: Session = Depends(get_db)):
    item = db.query(Schedule).filter(Schedule.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="排期不存在")
    payload = data.model_dump(exclude_unset=True)
    if "slot" in payload:
        _check_slot(payload["slot"])
    for key, value in payload.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=204)
def delete_schedule(item_id: str, db: Session = Depends(get_db)):
    item = db.query(Schedule).filter(Schedule.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="排期不存在")
    db.delete(item)
    db.commit()


@router.post("/reorder")
def reorder_schedule(data: ScheduleReorderRequest, db: Session = Depends(get_db)):
    """拖拽后整批保存：前端传来该日期全部条目的新顺序。"""
    for entry in data.items:
        _check_slot(entry.slot)

    existing = {str(x.id): x for x in db.query(Schedule).filter(Schedule.schedule_date == data.date).all()}
    if len(existing) != len(data.items):
        raise HTTPException(status_code=422, detail="条目数量和数据库不一致，请刷新后重试")

    for entry in data.items:
        item = existing.get(entry.id)
        if not item:
            raise HTTPException(status_code=404, detail=f"排期条目不存在: {entry.id}")
        item.slot = entry.slot
        item.sort_order = entry.sort_order
    db.commit()
    return {"ok": True}
