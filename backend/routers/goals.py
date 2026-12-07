"""本周目标接口。

按周一日期取当周目标，条目从项目 / 学习任务里挑出来，支持勾选完成和删除。
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import WeeklyGoal, Project, StudyTask
from schemas import (
    WeeklyGoalCreate, WeeklyGoalUpdate, WeeklyGoalOut,
)

router = APIRouter(prefix="/api/goals", tags=["本周目标"])

VALID_SOURCES = ("project", "study_task")
VALID_STATUS = ("待办", "完成")


@router.get("", response_model=list[WeeklyGoalOut])
def list_goals(
    week_start: date = Query(default_factory=date.today),
    db: Session = Depends(get_db),
):
    return (
        db.query(WeeklyGoal)
        .filter(WeeklyGoal.week_start == week_start)
        .order_by(WeeklyGoal.sort_order, WeeklyGoal.created_at)
        .all()
    )


def _validate_source(db: Session, source_type: str, source_id):
    if not source_id:
        return
    model = Project if source_type == "project" else StudyTask
    if not db.query(model).filter(model.id == source_id).first():
        raise HTTPException(status_code=422, detail="关联的项目或学习任务不存在")


@router.post("", response_model=WeeklyGoalOut, status_code=201)
def create_goal(data: WeeklyGoalCreate, db: Session = Depends(get_db)):
    if data.source_type not in VALID_SOURCES:
        raise HTTPException(status_code=422, detail="目标来源只能是 project / study_task")
    _validate_source(db, data.source_type, data.source_id)
    item = WeeklyGoal(**data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.put("/{item_id}", response_model=WeeklyGoalOut)
def update_goal(item_id: str, data: WeeklyGoalUpdate, db: Session = Depends(get_db)):
    item = db.query(WeeklyGoal).filter(WeeklyGoal.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="本周目标不存在")
    payload = data.model_dump(exclude_unset=True)
    if "status" in payload and payload["status"] not in VALID_STATUS:
        raise HTTPException(status_code=422, detail="状态只能是 待办 / 完成")
    for key, value in payload.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=204)
def delete_goal(item_id: str, db: Session = Depends(get_db)):
    item = db.query(WeeklyGoal).filter(WeeklyGoal.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="本周目标不存在")
    db.delete(item)
    db.commit()
