from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Milestone, Project
from schemas import MilestoneCreate, MilestoneUpdate, MilestoneOut

router = APIRouter(prefix="/api", tags=["进度节点"])


@router.post("/projects/{project_id}/milestones", response_model=MilestoneOut, status_code=201)
def create_milestone(project_id: str, data: MilestoneCreate, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    milestone = Milestone(**data.model_dump(), project_id=project_id)
    if milestone.status == "完成":
        milestone.completed_at = datetime.now()
    db.add(milestone)
    db.commit()
    db.refresh(milestone)
    return milestone


@router.put("/milestones/{milestone_id}", response_model=MilestoneOut)
def update_milestone(milestone_id: str, data: MilestoneUpdate, db: Session = Depends(get_db)):
    milestone = db.query(Milestone).filter(Milestone.id == milestone_id).first()
    if not milestone:
        raise HTTPException(status_code=404, detail="节点不存在")
    changes = data.model_dump(exclude_unset=True)
    new_status = changes.get("status")
    if new_status is not None and new_status != milestone.status:
        milestone.completed_at = datetime.now() if new_status == "完成" else None
    for key, value in changes.items():
        setattr(milestone, key, value)
    db.commit()
    db.refresh(milestone)
    return milestone


@router.delete("/milestones/{milestone_id}", status_code=204)
def delete_milestone(milestone_id: str, db: Session = Depends(get_db)):
    milestone = db.query(Milestone).filter(Milestone.id == milestone_id).first()
    if not milestone:
        raise HTTPException(status_code=404, detail="节点不存在")
    db.delete(milestone)
    db.commit()
