"""即时记录接口。

随手记今天做的事，按日期取，写复盘时前端会并到完成事项里。
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import InstantLog
from schemas import (
    InstantLogCreate, InstantLogUpdate, InstantLogOut,
)

router = APIRouter(prefix="/api/logs", tags=["即时记录"])


@router.get("", response_model=list[InstantLogOut])
def list_logs(
    log_date: date = Query(default_factory=date.today),
    start_date: date | None = Query(None, description="起始日期，含当天"),
    end_date: date | None = Query(None, description="结束日期，含当天"),
    db: Session = Depends(get_db),
):
    query = db.query(InstantLog)
    if start_date and end_date:
        query = query.filter(InstantLog.log_date >= start_date, InstantLog.log_date <= end_date)
    else:
        query = query.filter(InstantLog.log_date == log_date)
    return query.order_by(InstantLog.logged_at, InstantLog.created_at).all()


@router.post("", response_model=InstantLogOut, status_code=201)
def create_log(data: InstantLogCreate, db: Session = Depends(get_db)):
    item = InstantLog(**data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.put("/{item_id}", response_model=InstantLogOut)
def update_log(item_id: str, data: InstantLogUpdate, db: Session = Depends(get_db)):
    item = db.query(InstantLog).filter(InstantLog.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="即时记录不存在")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=204)
def delete_log(item_id: str, db: Session = Depends(get_db)):
    item = db.query(InstantLog).filter(InstantLog.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="即时记录不存在")
    db.delete(item)
    db.commit()
