"""PushPlus 微信推送。

密钥只走后端环境变量 PUSHPLUS_TOKEN，不进数据库、不进前端。
开关和时间点存 ai_settings（key=push_config），推送记录存 push_logs 去重。
"""
import json
import os
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import AiSetting, PushLog

PUSHPLUS_API = "https://www.pushplus.plus/send"
CN_TZ = timezone(timedelta(hours=8))  # 固定 UTC+8，不依赖系统时区库
DEFAULT_HOURS = [10, 11, 14, 15, 16, 17]  # 跳过午休 12/13，18 点下班不提醒
CONFIG_KEY = "push_config"
FIRE_WINDOW_MIN = 5  # 整点后 5 分钟内可触发


def get_token() -> str:
    return os.getenv("PUSHPLUS_TOKEN", "").strip()


def load_config(db: Session) -> dict:
    row = db.query(AiSetting).filter(AiSetting.key == CONFIG_KEY).first()
    default = {"enabled": False, "hours": list(DEFAULT_HOURS)}
    if not row or not row.content:
        return default
    try:
        data = json.loads(row.content)
        hours = data.get("hours")
        return {
            "enabled": bool(data.get("enabled", False)),
            "hours": hours if isinstance(hours, list) and hours else list(DEFAULT_HOURS),
        }
    except (ValueError, TypeError):
        return default


def save_config(db: Session, enabled: bool, hours: list[int]) -> dict:
    content = json.dumps({"enabled": enabled, "hours": hours}, ensure_ascii=False)
    row = db.query(AiSetting).filter(AiSetting.key == CONFIG_KEY).first()
    if row:
        row.content = content
    else:
        db.add(AiSetting(key=CONFIG_KEY, content=content))
    db.commit()
    return {"enabled": enabled, "hours": hours}


def sent_hours_today(db: Session, now: datetime | None = None) -> list[int]:
    now = now or datetime.now(CN_TZ)
    day = now.astimezone(CN_TZ).strftime("%Y-%m-%d")
    rows = db.query(PushLog).filter(
        PushLog.kind == "rest",
        PushLog.push_key.like(f"rest:{day}:%"),
        PushLog.status == "ok",
    ).all()
    hours = []
    for r in rows:
        try:
            hours.append(int(r.push_key.rsplit(":", 1)[1]))
        except (ValueError, IndexError):
            pass
    return sorted(hours)


async def send_pushplus(token: str, title: str, content: str) -> tuple[bool, str]:
    """调 PushPlus 官方接口。返回 (是否成功, 说明)。"""
    if not token:
        return False, "后端未配置 PUSHPLUS_TOKEN"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                PUSHPLUS_API,
                json={"token": token, "title": title, "content": content, "template": "txt"},
            )
            data = resp.json()
    except Exception as e:
        return False, f"推送请求失败：{e}"
    if data.get("code") == 200:
        return True, "推送成功"
    return False, f"PushPlus 返回：{data.get('msg') or data}"


async def maybe_push_rest(db: Session, now: datetime | None = None) -> dict:
    """到点且该时段今天未成功推送时，发一条休息提醒。

    用 push_logs 的唯一键先占位，避免定时任务和前端兜底检查重复推送。
    status=pending 表示推送中，失败改为 fail（窗口内还能重试），成功改为 ok。
    """
    now = now or datetime.now(CN_TZ)
    if now.tzinfo is None:
        now = now.replace(tzinfo=CN_TZ)
    now = now.astimezone(CN_TZ)
    hour = now.hour
    result = {"hour": hour, "sent": 0, "ok": True, "message": "未到提醒时间"}

    cfg = load_config(db)
    if not cfg["enabled"]:
        result["message"] = "休息提醒未开启"
        return result
    if not get_token():
        result["message"] = "后端未配置 PUSHPLUS_TOKEN"
        return result
    if hour not in cfg["hours"] or now.minute >= FIRE_WINDOW_MIN:
        return result

    key = f"rest:{now.strftime('%Y-%m-%d')}:{hour}"
    row = db.query(PushLog).filter(PushLog.push_key == key).first()
    if row and row.status == "ok":
        result["message"] = "该时段今天已推送"
        return result

    if row:
        row.status = "pending"
    else:
        try:
            db.add(PushLog(push_key=key, kind="rest", status="pending"))
        except IntegrityError:
            db.rollback()
            result["message"] = "该时段正在推送"
            return result
    db.commit()

    ok, msg = await send_pushplus(
        get_token(), "该休息一下了", "喝水 · 站立 · 远眺，起来活动一下吧。"
    )
    row = db.query(PushLog).filter(PushLog.push_key == key).first()
    if ok:
        if row:
            row.status = "ok"
            row.error = None
        else:
            db.add(PushLog(push_key=key, kind="rest", status="ok"))
        db.commit()
        result.update(sent=1, message="推送成功")
    else:
        if row:
            row.status = "fail"
            row.error = msg
            db.commit()
        result.update(ok=False, message=msg)
    return result
