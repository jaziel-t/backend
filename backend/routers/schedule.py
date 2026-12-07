"""今日排期接口。

按日期取当天的三档任务，支持增删改、勾选完成、批量拖拽重排。
勾选完成会联动改关联的项目或学习任务状态，两个 UPDATE 在同一事务里。
"""
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import Schedule, Project, StudyTask, Checkin
from schemas import (
    ScheduleCreate, ScheduleUpdate, ScheduleOut, ScheduleCreatedOut,
    ScheduleToggleResponse, ScheduleReorderRequest,
)

router = APIRouter(prefix="/api/schedule", tags=["今日排期"])

VALID_SLOTS = ("morning", "afternoon", "evening")
VALID_SOURCE_TYPES = ("project", "study_task", "manual", "ai")


def _check_slot(slot: str):
    if slot not in VALID_SLOTS:
        raise HTTPException(status_code=422, detail="时段只能是 morning / afternoon / evening")


def _normalize_uuid(value):
    if not value:
        return None
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(status_code=422, detail="来源 ID 格式不正确")


def _validate_source(db: Session, source_type: str, source_id):
    if not source_id:
        return
    if source_type == "project":
        model = Project
    elif source_type == "study_task":
        model = StudyTask
    else:
        return
    if not db.query(model).filter(model.id == source_id).first():
        raise HTTPException(status_code=422, detail="关联的项目或学习任务不存在")


def _find_duplicate(db: Session, schedule_date: date, source_type: str, source_id, exclude_id=None):
    """同一天同一业务实体只能排一次；临时任务和 AI 草稿不算。"""
    if not source_id or source_type not in ("project", "study_task"):
        return None
    query = db.query(Schedule).filter(
        Schedule.schedule_date == schedule_date,
        Schedule.source_type == source_type,
        Schedule.source_id == source_id,
    )
    if exclude_id:
        query = query.filter(Schedule.id != exclude_id)
    return query.first()


def _checked_in_on(db: Session, checkin_date: date, task_id):
    """某学习任务在指定日期是否已有打卡。"""
    if not task_id:
        return False
    return (
        db.query(Checkin)
        .filter(Checkin.checkin_date == checkin_date, Checkin.task_id == task_id)
        .first()
        is not None
    )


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


@router.post("", response_model=ScheduleCreatedOut)
def create_schedule(data: ScheduleCreate, db: Session = Depends(get_db)):
    _check_slot(data.slot)
    payload = data.model_dump()
    if payload.get("source_type") not in VALID_SOURCE_TYPES:
        raise HTTPException(status_code=422, detail="来源类型不合法")
    payload["source_id"] = _normalize_uuid(payload.get("source_id"))
    _validate_source(db, payload["source_type"], payload["source_id"])

    duplicate = _find_duplicate(db, payload["schedule_date"], payload["source_type"], payload["source_id"])
    if duplicate:
        out = ScheduleCreatedOut.model_validate(duplicate)
        out.duplicate = True
        return out

    # 学习任务当天已打卡就算今天完成了，不该再排进当天计划
    if payload["source_type"] == "study_task" and _checked_in_on(db, payload["schedule_date"], payload["source_id"]):
        raise HTTPException(status_code=409, detail="这个学习任务今天已经打卡了，不用再排进今日计划")

    item = Schedule(**payload)
    db.add(item)
    db.commit()
    db.refresh(item)
    out = ScheduleCreatedOut.model_validate(item)
    out.duplicate = False
    return out


@router.post("/{item_id}/toggle", response_model=ScheduleToggleResponse)
def toggle_schedule(item_id: str, db: Session = Depends(get_db)):
    """勾选/取消勾选排期。

    项目：联动改项目状态（原有逻辑）。
    学习任务：只代表当天完成，打钩即生成一条关联该任务的当日打卡，
    不改学习任务本身的状态；取消打钩则删掉这条打卡。
    """
    item = db.query(Schedule).filter(Schedule.id == item_id).with_for_update().first()
    if not item:
        raise HTTPException(status_code=404, detail="排期不存在")

    linked_status = None

    if item.source_type == "study_task" and item.source_id:
        checkin = (
            db.query(Checkin)
            .filter(
                Checkin.checkin_date == item.schedule_date,
                Checkin.task_id == item.source_id,
            )
            .with_for_update()
            .first()
        )
        if item.status == "完成":
            # 取消打钩：删掉这条打卡，学习任务状态始终不动
            item.status = "待办"
            if checkin:
                db.delete(checkin)
        else:
            item.status = "完成"
            if not checkin:
                db.add(Checkin(checkin_date=item.schedule_date, task_id=item.source_id, duration=0))
        item.linked_prev_status = None
    else:
        entity = None
        if item.source_type == "project" and item.source_id:
            entity = db.query(Project).filter(Project.id == item.source_id).with_for_update().first()
        if item.status == "完成":
            # 取消勾选：精确恢复勾选前的状态；老数据没有记录时按类型兜底
            item.status = "待办"
            if entity:
                entity.status = item.linked_prev_status or "进行中"
                linked_status = entity.status
            item.linked_prev_status = None
        else:
            item.status = "完成"
            if entity:
                item.linked_prev_status = entity.status
                entity.status = "完成"
                linked_status = entity.status

    db.commit()
    db.refresh(item)
    return ScheduleToggleResponse(
        item=ScheduleOut.model_validate(item),
        linked_status=linked_status,
    )


@router.put("/{item_id}", response_model=ScheduleOut)
def update_schedule(item_id: str, data: ScheduleUpdate, db: Session = Depends(get_db)):
    item = db.query(Schedule).filter(Schedule.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="排期不存在")
    payload = data.model_dump(exclude_unset=True)
    if "slot" in payload:
        _check_slot(payload["slot"])
    if "source_id" in payload:
        payload["source_id"] = _normalize_uuid(payload["source_id"])
        _validate_source(db, payload.get("source_type", item.source_type), payload["source_id"])

    next_date = payload.get("schedule_date", item.schedule_date)
    next_type = payload.get("source_type", item.source_type)
    next_id = payload.get("source_id", item.source_id)
    if _find_duplicate(db, next_date, next_type, next_id, exclude_id=item_id):
        raise HTTPException(status_code=409, detail="当天已经有这条任务的排期了")
    if next_type == "study_task" and _checked_in_on(db, next_date, next_id):
        raise HTTPException(status_code=409, detail="这个学习任务当天已经打卡了，不用再排进计划")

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
    # 学习任务排期打钩会生成当日打卡，删除排期要一并撤销，避免排期没了打卡还在
    if item.source_type == "study_task" and item.source_id:
        checkin = (
            db.query(Checkin)
            .filter(
                Checkin.checkin_date == item.schedule_date,
                Checkin.task_id == item.source_id,
            )
            .first()
        )
        if checkin:
            db.delete(checkin)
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
