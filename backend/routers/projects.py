from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from database import get_db
from models import Project, Schedule, WeeklyGoal, Review
from schemas import ProjectCreate, ProjectUpdate, ProjectOut, ProjectDetail

router = APIRouter(prefix="/api/projects", tags=["项目"])


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    return (
        db.query(Project)
        .options(joinedload(Project.milestones))
        .order_by(Project.created_at.desc())
        .all()
    )


@router.get("/{project_id}", response_model=ProjectDetail)
def get_project(project_id: str, db: Session = Depends(get_db)):
    project = (
        db.query(Project)
        .options(joinedload(Project.milestones))
        .filter(Project.id == project_id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    return project


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(data: ProjectCreate, db: Session = Depends(get_db)):
    project = Project(**data.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(project_id: str, data: ProjectUpdate, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    # 这几处靠字符串 ID 关联，没有外键兜底，删除时一并清掉避免悬空引用
    db.query(Schedule).filter(
        Schedule.source_type == "project", Schedule.source_id == project_id
    ).delete(synchronize_session=False)
    db.query(WeeklyGoal).filter(
        WeeklyGoal.source_type == "project", WeeklyGoal.source_id == project_id
    ).delete(synchronize_session=False)
    db.query(Review).filter(Review.project_id == project_id).update(
        {Review.project_id: None}, synchronize_session=False
    )
    db.delete(project)
    db.commit()
