from contextlib import asynccontextmanager
import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from database import engine, Base
import models  # 确保模型注册到 Base
from routers import projects, milestones, reviews, study, ai, schedule, logs, goals, notion_sync, push
from push_scheduler import start_scheduler

# 本地开发时自动建表。云端用 Supabase 时表已存在，这里不会重复创建
Base.metadata.create_all(bind=engine)


def ensure_schema():
    """给已存在的表补列、去掉废弃的唯一约束：create_all 不会 ALTER 老表。"""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    # PostgreSQL 下关联 ID 是原生 UUID，SQLite 下按 CHAR(36) 存
    id_type = "UUID" if engine.dialect.name == "postgresql" else "VARCHAR(36)"
    extras = {
        "checkins": {
            "task_id": id_type,
        },
        "instant_logs": {
            "category": "VARCHAR(50)",
        },
    }
    with engine.begin() as conn:
        for table, columns in extras.items():
            if table not in tables:
                continue
            existing = {c["name"] for c in inspector.get_columns(table)}
            for name, coltype in columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {coltype}"))

        # 打卡从「一天一条」改成「一天可多条」，去掉老表上的日期唯一约束
        if engine.dialect.name == "postgresql" and "checkins" in tables:
            conn.execute(text("ALTER TABLE checkins DROP CONSTRAINT IF EXISTS checkins_checkin_date_key"))

        # 已下线笔记/技能模块：清空老表里的数据（用户确认不保留），列本身留着不影响
        for table in ("study_notes", "skills"):
            if table in tables:
                conn.execute(text(f"DELETE FROM {table}"))


ensure_schema()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动常驻的休息提醒定时任务
    task = asyncio.create_task(start_scheduler())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="个人进度管理平台", description="项目进度追踪和复盘记录", lifespan=lifespan)

# 允许前端跨域访问。部署时把 Vercel 域名加进来即可
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router)
app.include_router(milestones.router)
app.include_router(reviews.router)
app.include_router(study.router)
app.include_router(schedule.router)
app.include_router(logs.router)
app.include_router(goals.router)
app.include_router(notion_sync.router)
app.include_router(ai.router)
app.include_router(push.router)


@app.get("/")
def root():
    return {"message": "个人进度管理平台接口已就绪，访问 /docs 查看接口文档"}
