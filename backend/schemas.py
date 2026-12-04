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


# ---------- 学习模块 ----------

class StudyTaskBase(BaseModel):
    title: str
    category: Optional[str] = None
    description: Optional[str] = None
    status: str = "待学"
    progress: int = 0
    due_date: Optional[date] = None
    sort_order: int = 0


class StudyTaskCreate(StudyTaskBase):
    pass


class StudyTaskUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    progress: Optional[int] = None
    due_date: Optional[date] = None
    sort_order: Optional[int] = None


class StudyTaskOut(ORMBase, StudyTaskBase):
    id: str
    created_at: datetime
    updated_at: datetime


class StudyNoteBase(BaseModel):
    title: str
    source: Optional[str] = None
    category: Optional[str] = None
    content: Optional[str] = None
    tags: Optional[str] = None


class StudyNoteCreate(StudyNoteBase):
    pass


class StudyNoteUpdate(BaseModel):
    title: Optional[str] = None
    source: Optional[str] = None
    category: Optional[str] = None
    content: Optional[str] = None
    tags: Optional[str] = None


class StudyNoteOut(ORMBase, StudyNoteBase):
    id: str
    created_at: datetime
    updated_at: datetime


class SkillBase(BaseModel):
    name: str
    category: Optional[str] = None
    level: int = 1
    target_level: int = 5
    progress: int = 0
    description: Optional[str] = None
    sort_order: int = 0


class SkillCreate(SkillBase):
    pass


class SkillUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    level: Optional[int] = None
    target_level: Optional[int] = None
    progress: Optional[int] = None
    description: Optional[str] = None
    sort_order: Optional[int] = None


class SkillOut(ORMBase, SkillBase):
    id: str
    created_at: datetime
    updated_at: datetime


class CheckinBase(BaseModel):
    checkin_date: date
    duration: int = 0
    content: Optional[str] = None
    mood: Optional[str] = None
    task_id: Optional[str] = None
    note_id: Optional[str] = None
    skill_id: Optional[str] = None


class CheckinCreate(CheckinBase):
    pass


class CheckinUpdate(BaseModel):
    checkin_date: Optional[date] = None
    duration: Optional[int] = None
    content: Optional[str] = None
    mood: Optional[str] = None
    task_id: Optional[str] = None
    note_id: Optional[str] = None
    skill_id: Optional[str] = None


class CheckinOut(ORMBase, CheckinBase):
    id: str
    created_at: datetime
    updated_at: datetime


# ---------- AI 助手 ----------

class ChatRequest(BaseModel):
    message: str
    mode: str = "general"
    history: List[dict] = []


class DraftItem(BaseModel):
    id: str = ""
    kind: str
    action: str = "create"
    payload: dict
    reason: Optional[str] = None
    confidence: str = "medium"


class ChatResponse(BaseModel):
    reply: str
    drafts: List[DraftItem] = []
    intent: str = "general"


class ApplyRequest(BaseModel):
    items: List[DraftItem]


class ApplyResult(BaseModel):
    kind: str
    id: str


class ApplyResponse(BaseModel):
    created: List[ApplyResult]
    count: int
    skipped: int = 0


class NextStepsRequest(BaseModel):
    next_steps: str
    period_date: Optional[date] = None


class ReviewDraftRequest(BaseModel):
    review_type: str = "每日"
    period_date: Optional[date] = None
    project_id: Optional[str] = None


# ---------- 今日排期 ----------

class ScheduleBase(BaseModel):
    schedule_date: date
    slot: str = "morning"
    title: str
    note: Optional[str] = None
    status: str = "待办"
    source: str = "manual"
    source_type: str = "manual"
    source_id: Optional[str] = None
    sort_order: int = 0


class ScheduleCreate(ScheduleBase):
    pass


class ScheduleUpdate(BaseModel):
    schedule_date: Optional[date] = None
    slot: Optional[str] = None
    title: Optional[str] = None
    note: Optional[str] = None
    status: Optional[str] = None
    source_type: Optional[str] = None
    source_id: Optional[str] = None
    sort_order: Optional[int] = None


class ScheduleOut(ORMBase, ScheduleBase):
    id: str
    created_at: datetime
    updated_at: datetime


class ScheduleCreatedOut(ScheduleOut):
    duplicate: bool = False


class ScheduleToggleResponse(BaseModel):
    item: ScheduleOut
    linked_status: Optional[str] = None


class ScheduleReorderItem(BaseModel):
    id: str
    slot: str
    sort_order: int


class ScheduleReorderRequest(BaseModel):
    date: date
    items: List[ScheduleReorderItem]


# ---------- 本周目标 ----------

class WeeklyGoalBase(BaseModel):
    week_start: date
    source_type: str = "project"
    source_id: Optional[str] = None
    title: str
    status: str = "待办"
    sort_order: int = 0


class WeeklyGoalCreate(WeeklyGoalBase):
    pass


class WeeklyGoalUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    sort_order: Optional[int] = None


class WeeklyGoalOut(ORMBase, WeeklyGoalBase):
    id: str
    created_at: datetime
    updated_at: datetime


# ---------- 即时记录 ----------

class InstantLogBase(BaseModel):
    log_date: date
    title: str
    description: Optional[str] = None
    logged_at: datetime


class InstantLogCreate(InstantLogBase):
    pass


class InstantLogUpdate(BaseModel):
    log_date: Optional[date] = None
    title: Optional[str] = None
    description: Optional[str] = None
    logged_at: Optional[datetime] = None


class InstantLogOut(ORMBase, InstantLogBase):
    id: str
    created_at: datetime
    updated_at: datetime


# ---------- Notion 同步 ----------

class NotionSyncRequest(BaseModel):
    page_url: Optional[str] = None
    log_date: Optional[date] = None


class NotionSyncResult(BaseModel):
    created: int
    skipped: int
    title: Optional[str] = None
    message: str


# ---------- AI 配置 ----------

class AiSettingOut(ORMBase):
    key: str
    content: Optional[str] = None
    updated_at: Optional[datetime] = None


class AiSettingUpdate(BaseModel):
    content: str


# ---------- 微信推送（PushPlus） ----------

class PushConfigOut(BaseModel):
    configured: bool            # 后端是否配置了 PUSHPLUS_TOKEN
    enabled: bool               # 是否开启休息提醒
    hours: List[int]            # 提醒时间点（24 小时制）
    sent_today: List[int]       # 今天已推送的小时


class PushConfigUpdate(BaseModel):
    enabled: Optional[bool] = None
    hours: Optional[List[int]] = None


class PushResult(BaseModel):
    ok: bool
    message: str
    sent: int = 0               # 本次实际推送条数
