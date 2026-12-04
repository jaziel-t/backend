from contextlib import asynccontextmanager
import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine, Base
import models  # 确保模型注册到 Base
from routers import projects, milestones, reviews, study, ai, schedule, logs, goals, notion_sync, push
from push_scheduler import start_scheduler

# 本地开发时自动建表。云端用 Supabase 时表已存在，这里不会重复创建
Base.metadata.create_all(bind=engine)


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
