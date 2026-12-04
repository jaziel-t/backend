"""常驻定时任务：每分钟检查是否到了休息提醒时间。

Railway 进程常驻，这个 asyncio 任务随 FastAPI 启动。
前端打开页面也会调一次 check 作为兜底，避免服务器休眠期间漏推。
"""
import asyncio
import logging

from database import SessionLocal
from push_client import maybe_push_rest

logger = logging.getLogger("push_scheduler")


async def run_checks():
    """执行一次检查，异常全部吞掉，不能让定时任务崩掉。"""
    db = SessionLocal()
    try:
        result = await maybe_push_rest(db)
        if result.get("sent"):
            logger.info("休息提醒已推送，时段 %s", result["hour"])
    except Exception as e:
        logger.warning("休息提醒检查失败：%s", e)
    finally:
        db.close()


async def start_scheduler():
    """每 30 秒检查一次，覆盖整点后 5 分钟的触发窗口。"""
    while True:
        await run_checks()
        await asyncio.sleep(30)
