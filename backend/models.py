import uuid
from sqlalchemy import Column, String, Text, Integer, Date, DateTime, ForeignKey, func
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
    return Column(DateTime(timezone=True), nullable=False, default=func.now())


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
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())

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
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())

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
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())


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
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())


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
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())


class Checkin(Base):
    """每日学习打卡"""
    __tablename__ = "checkins"

    id = uuid_column()
    checkin_date = Column(Date, nullable=False, unique=True)
    duration = Column(Integer, nullable=False, default=0)
    content = Column(Text, nullable=True)
    mood = Column(String(10), nullable=True)
    created_at = ts_column()
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())
