"""微信推送配置与手动触发接口。"""
import asyncio
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from push_client import (
    DEFAULT_HOURS, get_token, load_config, save_config,
    send_pushplus, sent_hours_today, maybe_push_rest,
)
from schemas import PushConfigOut, PushConfigUpdate, PushResult

router = APIRouter(prefix="/api/push", tags=["微信推送"])


@router.get("/config", response_model=PushConfigOut)
def get_push_config(db: Session = Depends(get_db)):
    cfg = load_config(db)
    return PushConfigOut(
        configured=bool(get_token()),
        enabled=cfg["enabled"],
        hours=cfg["hours"],
        sent_today=sent_hours_today(db),
    )


@router.put("/config", response_model=PushConfigOut)
def update_push_config(payload: PushConfigUpdate, db: Session = Depends(get_db)):
    cfg = load_config(db)
    enabled = cfg["enabled"] if payload.enabled is None else payload.enabled
    hours = cfg["hours"] if payload.hours is None else payload.hours
    hours = sorted(set(int(h) for h in hours if 0 <= int(h) <= 23))
    save_config(db, enabled, hours)
    return PushConfigOut(
        configured=bool(get_token()),
        enabled=enabled,
        hours=hours,
        sent_today=sent_hours_today(db),
    )


@router.post("/test", response_model=PushResult)
async def test_push(db: Session = Depends(get_db)):
    """发一条测试消息，确认 token 配置正确。"""
    token = get_token()
    if not token:
        return PushResult(ok=False, message="后端未配置 PUSHPLUS_TOKEN")
    ok, msg = await send_pushplus(token, "推送测试", "如果你在微信收到这条消息，说明微信推送配置成功了。")
    return PushResult(ok=ok, message=msg, sent=1 if ok else 0)


@router.post("/check", response_model=PushResult)
async def check_push(db: Session = Depends(get_db)):
    """前端打开页面时调用，作为定时任务的兜底补偿。"""
    result = await maybe_push_rest(db)
    return PushResult(
        ok=result["ok"],
        message=result["message"],
        sent=result["sent"],
    )
