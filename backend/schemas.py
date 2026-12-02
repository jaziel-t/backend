from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict


# Pydantic 2 允许从 SQLAlchemy 对象直接读取字段
class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MilestoneBase(BaseModel):
    title: str
    description: Optional[str] = None
    due_date: Optional[date] = None
    status: str = "待办"
    sort_order: int = 0


class MilestoneCreate(MilestoneBase):
    pass


class MilestoneUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[date] = None
    status: Optional[str] = None
    sort_order: Optional[int] = None


class MilestoneOut(ORMBase, MilestoneBase):
    id: str
    project_id: str
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class ProjectBase(BaseModel):
    name: str
    description: Optional[str] = None
    status: str = "规划中"
    priority: str = "中"
    start_date: Optional[date] = None
    target_date: Optional[date] = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    start_date: Optional[date] = None
    target_date: Optional[date] = None


class ProjectOut(ORMBase, ProjectBase):
    id: str
    created_at: datetime
    updated_at: datetime
    milestones: List[MilestoneOut] = []


class ProjectDetail(ProjectOut):
    pass


class ReviewBase(BaseModel):
    review_type: str = "每日"
    period_date: date
    summary: Optional[str] = None
    achievements: Optional[str] = None
    blockers: Optional[str] = None
    next_steps: Optional[str] = None
    mood: Optional[str] = None
    project_id: Optional[str] = None


class ReviewCreate(ReviewBase):
    pass


class ReviewUpdate(BaseModel):
    review_type: Optional[str] = None
    period_date: Optional[date] = None
    summary: Optional[str] = None
    achievements: Optional[str] = None
    blockers: Optional[str] = None
    next_steps: Optional[str] = None
    mood: Optional[str] = None
    project_id: Optional[str] = None


class ReviewOut(ORMBase, ReviewBase):
    id: str
    created_at: datetime
