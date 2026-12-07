"""AI 助手接口。

AI 只返回草稿，绝不自动写库。所有写操作都发生在用户点「采纳」之后，
由 /apply 在单个事务里完成，任何一条失败就整体回滚。
"""
import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Project, Milestone, StudyTask, Review, Schedule, Checkin, AiSetting
from schemas import (
    ChatRequest, ChatResponse, DraftItem, ApplyRequest, ApplyResponse, ApplyResult,
    ReviewDraftRequest, AiSettingOut, AiSettingUpdate, NextStepsRequest,
)
from ai_client import chat_json, AiError, is_configured
from ai_context import build_messages, build_next_steps_messages

router = APIRouter(prefix="/api/ai", tags=["AI 助手"])

# 简报当日缓存：{日期: 文本}。单人用内存缓存足够，进程重启就重新生成
_brief_cache = {}

# kind 到 (模型类, 校验用 schema) 的映射
# 注意：note 不在映射里。复盘意图下 AI 会生成一条 note 草稿承载正文，
# 前端拦截后跳到复盘编辑页，不接受它落库；笔记模块已下线。
KIND_MAP = {
    "project": (Project, "ProjectCreate"),
    "milestone": (Milestone, "MilestoneCreate"),
    "study_task": (StudyTask, "StudyTaskCreate"),
    "schedule_item": (Schedule, "ScheduleCreate"),
}

# chat 阶段允许回传给前端的草稿类型：多一个 note 用于复盘正文传递
CHAT_KINDS = set(KIND_MAP) | {"note"}

VALID_MODES = {"auto", "general", "learning_path", "bottleneck", "brief", "review", "schedule"}
VALID_INTENTS = {"schedule", "review", "study", "bottleneck", "general"}


def _ai_error_handler(err: AiError):
    raise HTTPException(status_code=502, detail={"code": err.code, "message": err.message})


def _resolve_schedule_source(db: Session, obj_data: dict):
    """给 AI 排期草稿绑定来源，优先用草稿带的 ID，其次按标题精确匹配。"""
    source_type = obj_data.get("source_type")
    source_id = obj_data.get("source_id")
    if source_type in ("project", "study_task") and source_id:
        try:
            source_id = str(uuid.UUID(str(source_id)))
        except (ValueError, AttributeError, TypeError):
            source_id = None
        if source_id:
            model = Project if source_type == "project" else StudyTask
            if db.query(model).filter(model.id == source_id).first():
                obj_data["source_type"] = source_type
                obj_data["source_id"] = source_id
                return

    title = (obj_data.get("title") or "").strip()
    if title:
        project = db.query(Project).filter(Project.name == title, Project.status != "完成").first()
        if project:
            obj_data["source_type"] = "project"
            obj_data["source_id"] = str(project.id)
            return
        task = db.query(StudyTask).filter(StudyTask.title == title, StudyTask.status != "完成").first()
        if task:
            obj_data["source_type"] = "study_task"
            obj_data["source_id"] = str(task.id)
            return

    obj_data["source_type"] = "ai"
    obj_data["source_id"] = None


@router.post("/chat", response_model=ChatResponse)
def chat(data: ChatRequest, db: Session = Depends(get_db)):
    mode = data.mode if data.mode in VALID_MODES else "auto"
    # 复盘模式走专门的草稿逻辑，但同样复用 chat 通道
    context_mode = "review_draft" if mode == "review" else mode
    try:
        messages = build_messages(db, context_mode, data.message, data.history)
        result = chat_json(messages)
    except AiError as err:
        _ai_error_handler(err)

    # AI 判断出的意图，非法值回退到 general
    intent = result.get("intent")
    if intent not in VALID_INTENTS:
        intent = "general"
    reply = str(result.get("reply", "")) or "我这次没想好怎么说，换个问法试试？"
    drafts = []
    for raw in result.get("drafts", []) or []:
        if not isinstance(raw, dict):
            continue
        kind = raw.get("kind")
        if kind not in CHAT_KINDS or raw.get("action") != "create":
            continue
        payload = raw.get("payload")
        if not isinstance(payload, dict):
            continue
        confidence = raw.get("confidence")
        if confidence not in ("high", "medium", "low"):
            confidence = "medium"
        drafts.append(DraftItem(
            id=str(raw.get("id") or f"d{len(drafts) + 1}"),
            kind=kind,
            action="create",
            payload=payload,
            reason=str(raw.get("reason") or "")[:200],
            confidence=confidence,
        ))
    return ChatResponse(reply=reply, drafts=drafts, intent=intent)


@router.get("/brief")
def brief(force: int = 0, db: Session = Depends(get_db)):
    today = date.today().isoformat()
    if not force and today in _brief_cache:
        return {"text": _brief_cache[today], "date": today, "cached": True}

    if not is_configured():
        return {"text": "还没开通 AI 简报，配置好密钥就能用了", "date": today, "cached": False}

    try:
        messages = build_messages(db, "brief", "给我今天的简报")
        result = chat_json(messages, max_tokens=300)
        text = str(result.get("reply", "")).strip()
        # 首页简报要短，但绝不能截在半句话上：超长时退到最近的句号/问号/叹号
        if len(text) > 200:
            cut = text[:200]
            end = max(cut.rfind("。"), cut.rfind("？"), cut.rfind("！"), cut.rfind("."))
            text = cut[:end + 1] if end >= 120 else cut
        text = text or "今天先把手头的事推进一小步吧"
    except AiError as err:
        # 简报挂了不抛错给首页，返回一句兜底文案
        return {"text": "今天先把手头的事推进一小步吧", "date": today, "cached": False}

    _brief_cache[today] = text
    return {"text": text, "date": today, "cached": False}


@router.post("/next-steps")
def next_steps(data: NextStepsRequest, db: Session = Depends(get_db)):
    """把复盘的「下一步计划」拆成项目/学习任务草稿，前端编辑确认后走 /apply 落库。"""
    text = (data.next_steps or "").strip()
    if not text:
        return {"drafts": []}
    period = (data.period_date or date.today()).isoformat()
    try:
        messages = build_next_steps_messages(db, text, period)
        result = chat_json(messages, max_tokens=1200)
    except AiError as err:
        _ai_error_handler(err)

    drafts = []
    for raw in result.get("items", []) or []:
        if not isinstance(raw, dict):
            continue
        kind = raw.get("kind")
        if kind not in ("project", "study_task"):
            continue
        title = str(raw.get("title") or "").strip()
        if not title:
            continue
        due = raw.get("due_date")
        if kind == "project":
            payload = {
                "name": title[:100],
                "status": "规划中",
                "priority": "中",
                "target_date": due,
            }
            reason = "工作类目标，建成项目"
        else:
            payload = {
                "title": title[:100],
                "category": str(raw.get("category") or "")[:50],
                "status": "待学",
                "progress": 0,
                "due_date": due,
            }
            reason = "学习类目标，建成学习任务"
        drafts.append(DraftItem(
            id=f"ns{len(drafts) + 1}",
            kind=kind,
            action="create",
            payload=payload,
            reason=reason,
            confidence="medium",
        ))
    return {"drafts": drafts}


@router.post("/review-draft")
def review_draft(data: ReviewDraftRequest, db: Session = Depends(get_db)):
    period = data.period_date or date.today()
    label = f"帮我写一份{data.review_type}复盘，日期是{period.isoformat()}"
    try:
        messages = build_messages(db, "review_draft", label)
        result = chat_json(messages)
    except AiError as err:
        _ai_error_handler(err)

    # 从 drafts 里的 note 取正文；没有就退回 reply
    content = ""
    for raw in result.get("drafts", []) or []:
        if isinstance(raw, dict) and raw.get("kind") == "note":
            payload = raw.get("payload") or {}
            content = str(payload.get("content") or "")
            break
    if not content:
        content = str(result.get("reply", ""))

    return {
        "review_type": data.review_type,
        "period_date": period.isoformat(),
        "summary": content,
        "achievements": "",
        "blockers": "",
        "next_steps": "",
        "mood": "",
        "project_id": data.project_id,
    }


@router.post("/apply", response_model=ApplyResponse)
def apply(data: ApplyRequest, db: Session = Depends(get_db)):
    """校验全部条目后在单事务里落库。任何一条失败整体回滚。"""
    import schemas

    validated = []
    for item in data.items:
        if item.kind not in KIND_MAP:
            raise HTTPException(status_code=422, detail=f"不支持的草稿类型: {item.kind}")
        model_cls, schema_name = KIND_MAP[item.kind]
        schema_cls = getattr(schemas, schema_name)
        try:
            obj_data = schema_cls.model_validate(item.payload).model_dump()
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"{item.kind} 数据不合法: {str(exc)[:200]}")

        # 业务校验
        if item.kind == "milestone":
            pid = obj_data.get("project_id")
            if not db.query(Project).filter(Project.id == pid).first():
                raise HTTPException(status_code=422, detail=f"里程碑关联的项目不存在: {pid}")
        if item.kind == "study_task":
            progress = obj_data.get("progress", 0)
            if progress is not None and not (0 <= progress <= 100):
                raise HTTPException(status_code=422, detail="学习任务进度要在 0 到 100 之间")
        if item.kind == "schedule_item":
            if obj_data.get("slot") not in ("morning", "afternoon", "evening"):
                raise HTTPException(status_code=422, detail="排期时段不合法")
            if obj_data.get("schedule_date") and obj_data["schedule_date"] < date.today():
                raise HTTPException(status_code=422, detail="排期日期不能早于今天")
            obj_data["source"] = "ai"
            _resolve_schedule_source(db, obj_data)
        validated.append((item.kind, model_cls, obj_data))

    created = []
    skipped = 0
    try:
        for kind, model_cls, obj_data in validated:
            if kind == "schedule_item" and obj_data.get("source_id"):
                duplicate = (
                    db.query(Schedule)
                    .filter(
                        Schedule.schedule_date == obj_data["schedule_date"],
                        Schedule.source_type == obj_data["source_type"],
                        Schedule.source_id == obj_data["source_id"],
                    )
                    .first()
                )
                if duplicate:
                    skipped += 1
                    continue
                # 学习任务当天已打卡就不再排期，和手动排期保持同一规则
                if obj_data["source_type"] == "study_task" and db.query(Checkin).filter(
                    Checkin.checkin_date == obj_data["schedule_date"],
                    Checkin.task_id == obj_data["source_id"],
                ).first():
                    skipped += 1
                    continue
            obj = model_cls(**obj_data)
            db.add(obj)
            db.flush()  # 拿到 id，先不提交
            created.append(ApplyResult(kind=kind, id=str(obj.id)))
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=422, detail="写入失败，已全部撤销，一条都没保存")

    return ApplyResponse(created=created, count=len(created), skipped=skipped)


@router.get("/config", response_model=AiSettingOut)
def get_ai_config(db: Session = Depends(get_db)):
    setting = db.query(AiSetting).filter(AiSetting.key == "profile").first()
    if not setting:
        return {"key": "profile", "content": "", "updated_at": None}
    return setting


@router.put("/config", response_model=AiSettingOut)
def save_ai_config(data: AiSettingUpdate, db: Session = Depends(get_db)):
    setting = db.query(AiSetting).filter(AiSetting.key == "profile").first()
    if not setting:
        setting = AiSetting(key="profile", content=data.content)
        db.add(setting)
    else:
        setting.content = data.content
    db.commit()
    db.refresh(setting)
    return setting
