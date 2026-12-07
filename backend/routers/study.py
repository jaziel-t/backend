from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import StudyTask, Checkin, Schedule, WeeklyGoal
from schemas import (
    StudyTaskCreate, StudyTaskUpdate, StudyTaskOut,
    CheckinCreate, CheckinUpdate, CheckinOut,
)

router = APIRouter(prefix="/api/study", tags=["学习"])


# ---------- 学习任务 ----------

@router.get("/tasks", response_model=list[StudyTaskOut])
def list_tasks(
    status: str | None = Query(None, description="按状态筛"),
    category: str | None = Query(None, description="按分类筛"),
    db: Session = Depends(get_db),
):
    query = db.query(StudyTask)
    if status:
        query = query.filter(StudyTask.status == status)
    if category:
        query = query.filter(StudyTask.category == category)
    return query.order_by(StudyTask.sort_order, StudyTask.created_at.desc()).all()


@router.post("/tasks", response_model=StudyTaskOut, status_code=201)
def create_task(data: StudyTaskCreate, db: Session = Depends(get_db)):
    task = StudyTask(**data.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.put("/tasks/{item_id}", response_model=StudyTaskOut)
def update_task(item_id: str, data: StudyTaskUpdate, db: Session = Depends(get_db)):
    task = db.query(StudyTask).filter(StudyTask.id == item_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="学习任务不存在")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(task, key, value)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/tasks/{item_id}", status_code=204)
def delete_task(item_id: str, db: Session = Depends(get_db)):
    task = db.query(StudyTask).filter(StudyTask.id == item_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="学习任务不存在")
    # 这几处靠字符串 ID 关联，没有外键兜底，删除时一并清掉避免悬空引用
    db.query(Checkin).filter(Checkin.task_id == item_id).update({Checkin.task_id: None}, synchronize_session=False)
    db.query(Schedule).filter(
        Schedule.source_type == "study_task", Schedule.source_id == item_id
    ).delete(synchronize_session=False)
    db.query(WeeklyGoal).filter(
        WeeklyGoal.source_type == "study_task", WeeklyGoal.source_id == item_id
    ).delete(synchronize_session=False)
    db.delete(task)
    db.commit()


# ---------- 打卡 ----------

def _find_same_day_checkin(db, checkin_date, task_id=None, exclude_id=None):
    """同一天里找「同一任务」的打卡：手动打卡互不重复，带任务的按任务去重。"""
    query = db.query(Checkin).filter(Checkin.checkin_date == checkin_date)
    if task_id:
        query = query.filter(Checkin.task_id == task_id)
    else:
        query = query.filter(Checkin.task_id.is_(None))
    if exclude_id:
        query = query.filter(Checkin.id != exclude_id)
    return query.first()


@router.get("/checkins", response_model=list[CheckinOut])
def list_checkins(
    limit: int = Query(60, description="最近多少天"),
    db: Session = Depends(get_db),
):
    return (
        db.query(Checkin)
        .order_by(Checkin.checkin_date.desc())
        .limit(limit)
        .all()
    )


@router.post("/checkins", response_model=CheckinOut, status_code=201)
def create_checkin(data: CheckinCreate, db: Session = Depends(get_db)):
    existing = _find_same_day_checkin(db, data.checkin_date, data.task_id)
    if existing:
        raise HTTPException(status_code=409, detail="这条关联今天已经打过卡了，请改用更新")
    checkin = Checkin(**data.model_dump())
    db.add(checkin)
    db.commit()
    db.refresh(checkin)
    return checkin


@router.put("/checkins/{item_id}", response_model=CheckinOut)
def update_checkin(item_id: str, data: CheckinUpdate, db: Session = Depends(get_db)):
    checkin = db.query(Checkin).filter(Checkin.id == item_id).first()
    if not checkin:
        raise HTTPException(status_code=404, detail="打卡记录不存在")
    payload = data.model_dump(exclude_unset=True)
    checkin_date = payload.get("checkin_date", checkin.checkin_date)
    task_id = payload.get("task_id", checkin.task_id)
    if _find_same_day_checkin(db, checkin_date, task_id, exclude_id=item_id):
        raise HTTPException(status_code=409, detail="这条关联当天已有打卡，不能改成重复记录")
    for key, value in payload.items():
        setattr(checkin, key, value)
    db.commit()
    db.refresh(checkin)
    return checkin


@router.delete("/checkins/{item_id}", status_code=204)
def delete_checkin(item_id: str, db: Session = Depends(get_db)):
    checkin = db.query(Checkin).filter(Checkin.id == item_id).first()
    if not checkin:
        raise HTTPException(status_code=404, detail="打卡记录不存在")
    db.delete(checkin)
    db.commit()


# ---------- 汇总统计 ----------

@router.get("/stats")
def study_stats(db: Session = Depends(get_db)):
    tasks = db.query(StudyTask).all()
    checkins = db.query(Checkin).order_by(Checkin.checkin_date.desc()).all()

    done_tasks = sum(1 for t in tasks if t.status == "完成")
    in_progress_tasks = sum(1 for t in tasks if t.status == "进行中")

    # 连续打卡天数：从今天（或最近一次打卡）往前数
    streak = 0
    if checkins:
        dates = {c.checkin_date for c in checkins}
        cursor = checkins[0].checkin_date
        # 如果最近打卡不是今天也不是昨天，连续天数从那次算起会断，这里按最近记录算
        today = date.today()
        if cursor == today:
            pass
        elif cursor == today - timedelta(days=1):
            pass
        else:
            cursor = None
        if cursor:
            while cursor in dates:
                streak += 1
                cursor -= timedelta(days=1)

    # 一天可能有多条打卡，近 7 天要按日期范围算，不能只取前 7 条记录
    week_start = date.today() - timedelta(days=6)
    week_minutes = sum(c.duration for c in checkins if c.checkin_date >= week_start)

    return {
        "task_total": len(tasks),
        "task_done": done_tasks,
        "task_in_progress": in_progress_tasks,
        "checkin_total": len(checkins),
        "checkin_streak": streak,
        "week_minutes": week_minutes,
        "last_checkin": checkins[0].checkin_date.isoformat() if checkins else None,
    }
