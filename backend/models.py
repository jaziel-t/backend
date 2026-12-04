import uuid
from sqlalchemy import Column, String, Text, Integer, Date, DateTime, ForeignKey, func, text
from sqlalchemy.types import TypeDecorator, CHAR
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import relationship

from database import Base


class UUIDType(TypeDecorator):
    """本地 SQLite 用字符串存，云端 PostgreSQL 用原生 UUID 存，读写都是字符串"""
    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PGUUID(as_uuid=False))
        return dialect.type_descriptor(CHAR(36))


def uuid_column():
    return Column(UUIDType(), primary_key=True, default=lambda: str(uuid.uuid4()))


def ts_column():
    # default 是 Python 端填充，server_default 让数据库建表时自带默认值。
    # 少了后者，纯 SQL 插入（不走 ORM）会因为 NOT NULL 报错。
    return Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now())


class Project(Base):
    __tablename__ = "projects"

    id = uuid_column()
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="规划中")
    priority = Column(String(10), nullable=False, default="中")
    start_date = Column(Date, nullable=True)
    target_date = Column(Date, nullable=True)
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())

    milestones = relationship("Milestone", back_populates="project", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="project")


class Milestone(Base):
    __tablename__ = "milestones"

    id = uuid_column()
    project_id = Column(UUIDType(), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    due_date = Column(Date, nullable=True)
    status = Column(String(20), nullable=False, default="待办")
    completed_at = Column(DateTime(timezone=True), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())

    project = relationship("Project", back_populates="milestones")


class Review(Base):
    __tablename__ = "reviews"

    id = uuid_column()
    review_type = Column(String(10), nullable=False, default="每日")
    period_date = Column(Date, nullable=False)
    summary = Column(Text, nullable=True)
    achievements = Column(Text, nullable=True)
    blockers = Column(Text, nullable=True)
    next_steps = Column(Text, nullable=True)
    mood = Column(String(10), nullable=True)
    project_id = Column(UUIDType(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    created_at = ts_column()

    project = relationship("Project", back_populates="reviews")


class StudyTask(Base):
    """学习任务 / 课程章节进度"""
    __tablename__ = "study_tasks"

    id = uuid_column()
    title = Column(String(200), nullable=False)
    category = Column(String(50), nullable=True)
    description = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="待学")
    progress = Column(Integer, nullable=False, default=0)
    due_date = Column(Date, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())


class StudyNote(Base):
    """读书 / 文章笔记"""
    __tablename__ = "study_notes"

    id = uuid_column()
    title = Column(String(200), nullable=False)
    source = Column(String(200), nullable=True)
    category = Column(String(50), nullable=True)
    content = Column(Text, nullable=True)
    tags = Column(String(200), nullable=True)
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())


class Skill(Base):
    """技能能力追踪"""
    __tablename__ = "skills"

    id = uuid_column()
    name = Column(String(100), nullable=False)
    category = Column(String(50), nullable=True)
    level = Column(Integer, nullable=False, default=1)
    target_level = Column(Integer, nullable=False, default=5)
    progress = Column(Integer, nullable=False, default=0)
    description = Column(Text, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())


class Checkin(Base):
    """每日学习打卡"""
    __tablename__ = "checkins"

    id = uuid_column()
    # 一天可以有多条打卡：每个排期学习任务各记一条，所以不再对日期做唯一约束
    checkin_date = Column(Date, nullable=False, index=True)
    duration = Column(Integer, nullable=False, default=0)
    content = Column(Text, nullable=True)
    mood = Column(String(10), nullable=True)
    # 每类最多关联一条：学习任务 / 笔记 / 技能
    task_id = Column(UUIDType(), nullable=True)
    note_id = Column(UUIDType(), nullable=True)
    skill_id = Column(UUIDType(), nullable=True)
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())


class Schedule(Base):
    """今日排期：一天分上午/下午/晚上三档"""
    __tablename__ = "schedules"

    id = uuid_column()
    schedule_date = Column(Date, nullable=False, index=True)
    slot = Column(String(20), nullable=False, default="morning", server_default=text("'morning'"))  # morning / afternoon / evening
    title = Column(String(200), nullable=False)
    note = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="待办", server_default=text("'待办'"))
    source = Column(String(20), nullable=False, default="manual", server_default=text("'manual'"))  # manual / ai
    source_type = Column(String(20), nullable=False, default="manual", server_default=text("'manual'"))  # project / study_task / manual / ai
    source_id = Column(UUIDType(), nullable=True)
    linked_prev_status = Column(String(20), nullable=True)
    sort_order = Column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())


class InstantLog(Base):
    """即时记录：随手记下今天做了什么，写复盘时并入完成事项"""
    __tablename__ = "instant_logs"

    id = uuid_column()
    log_date = Column(Date, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    logged_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now())
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())


class NotionSyncState(Base):
    """Notion 同步状态：记录已同步的块，重复点同步不会写入重复记录"""
    __tablename__ = "notion_sync_states"

    id = uuid_column()
    source_key = Column(String(300), nullable=False, unique=True, index=True)
    log_id = Column(UUIDType(), nullable=True)
    synced_at = ts_column()


class WeeklyGoal(Base):
    """本周目标：从项目 / 学习任务里挑出来重点跟进的条目"""
    __tablename__ = "weekly_goals"

    id = uuid_column()
    week_start = Column(Date, nullable=False, index=True)
    source_type = Column(String(20), nullable=False, default="project", server_default=text("'project'"))  # project / study_task
    source_id = Column(UUIDType(), nullable=True)
    title = Column(String(200), nullable=False)
    status = Column(String(20), nullable=False, default="待办", server_default=text("'待办'"))
    sort_order = Column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())


class AiSetting(Base):
    """AI 配置：用户写的一段背景信息，单例，key 固定为 profile"""
    __tablename__ = "ai_settings"

    key = Column(String(50), primary_key=True)
    content = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now(), onupdate=func.now())


class PushLog(Base):
    """微信推送记录：按当天小时去重，避免定时任务重复推送"""
    __tablename__ = "push_logs"

    id = uuid_column()
    push_key = Column(String(80), nullable=False, unique=True, index=True)
    kind = Column(String(20), nullable=False, default="rest", server_default=text("'rest'"))
    status = Column(String(20), nullable=False, default="ok", server_default=text("'ok'"))
    error = Column(Text, nullable=True)
    pushed_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), server_default=func.now())
