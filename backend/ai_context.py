"""给 AI 组装上下文和提示词。

原则：按 mode 只取需要的数据、只取摘要、限量、截断文本。
这样一次请求控制在 800-2000 输入 token，个人用成本很低。
"""
from datetime import date, timedelta

SYSTEM_PROMPT = """你是一个个人效率与学习规划助手，服务于一位用本平台管理项目和学习的人。
你说话简洁、务实、具体，用中文，口语化，不说空话套话。
你只能依据下面【我的现状】和【关于我】里提供的信息做判断，数据里没有的信息不要编造，不确定的就用"可能"。
【关于我】是用户主动写的个人背景，回答和排期时都要参考。
今天是 {today}。

【关于我】
{profile}

你的输出必须是合法 JSON，且只输出 JSON 本身，不要包裹在 ``` 代码块里。格式如下：
{{
  "reply": "这里写口语化的建议，可以用 Markdown。先说结论，再给理由，控制在三到六句话。如果给了草稿，末尾提醒用户在下方卡片勾选采纳。",
  "drafts": [
    {{
      "id": "d1",
      "kind": "study_task",
      "action": "create",
      "payload": {{ ... }},
      "reason": "为什么建议这条，一句话",
      "confidence": "high"
    }}
  ]
}}

drafts 里的硬规则，违反会导致程序报错：
- kind 只能是这六个之一：project、milestone、study_task、skill、note、schedule_item
- action 固定为 "create"，不要出现 update 或 delete
- payload 的字段必须严格按下面给的 schema，不要发明字段，不要漏必填字段
- 日期格式 YYYY-MM-DD，不能早于今天
- confidence 只能是 high / medium / low
- 没有值得新增的条目时 drafts 返回空数组 []，不要硬凑

各 kind 的 payload schema：
- project: {{"name": 字符串必填, "description": 字符串可选, "status": "规划中", "priority": "高中低之一", "start_date": 日期或null, "target_date": 日期或null}}
- milestone: {{"title": 字符串必填, "project_id": 必须是下面项目列表里出现的真实id, "description": 字符串可选, "due_date": 日期或null, "status": "待办"}}
- study_task: {{"title": 字符串必填, "category": 字符串可选, "description": 字符串可选, "status": "待学", "progress": 0, "due_date": 日期或null}}
- skill: {{"name": 字符串必填, "category": 字符串可选, "level": 1, "target_level": 5, "progress": 0, "description": 字符串可选}}
- note: {{"title": 字符串必填, "source": 字符串可选, "category": 字符串可选, "content": 字符串可选, "tags": 字符串可选}}
- schedule_item: {{"title": 字符串必填, "slot": "morning/afternoon/evening 之一", "schedule_date": 今天日期, "note": 一句话说明可选, "status": "待办", "source": "ai"}}

你的任务：{task}
"""


def clip(text, n=120):
    """统一截断，防止长文本吃掉 token。"""
    if not text:
        return ""
    s = str(text).replace("\n", " ").strip()
    return s if len(s) <= n else s[:n] + "…"


def _fmt_date(d):
    return d.isoformat() if d else "无"


def build_context(db, mode: str) -> str:
    """按模式从数据库取数据并拼成精简摘要字符串。"""
    from models import Project, Milestone, Review, StudyTask, StudyNote, Skill, Checkin

    today = date.today()
    parts = []
    projects = db.query(Project).order_by(Project.created_at.desc()).all()

    if mode == "brief":
        tasks = db.query(StudyTask).all()
        skills = db.query(Skill).all()
        checkins = db.query(Checkin).order_by(Checkin.checkin_date.desc()).all()
        active = [p for p in projects if p.status == "进行中"]
        overdue = 0
        for p in active:
            for m in (p.milestones or []):
                if m.status != "完成" and m.due_date and m.due_date < today:
                    overdue += 1
        last_checkin = checkins[0].checkin_date if checkins else None
        parts.append(
            f"进行中项目 {len(active)} 个，全部项目 {len(projects)} 个，"
            f"逾期未完成节点 {overdue} 个，"
            f"在学任务 {sum(1 for t in tasks if t.status == '进行中')} 个，"
            f"技能 {len(skills)} 项，最近打卡 {_fmt_date(last_checkin)}。"
        )

    elif mode == "learning_path":
        skills = db.query(Skill).order_by(Skill.progress.desc()).all()
        tasks = db.query(StudyTask).filter(StudyTask.status != "完成").order_by(StudyTask.due_date.asc()).limit(10).all()
        checkins = db.query(Checkin).order_by(Checkin.checkin_date.desc()).limit(5).all()
        if skills:
            parts.append("我的技能：" + "；".join(
                f"{s.name}(Lv{s.level}/{s.target_level}, {s.progress}%)" for s in skills[:10]
            ))
        else:
            parts.append("我的技能：暂无记录")
        parts.append("未完成学习任务：" + ("；".join(
            f"{t.title}[{t.status}] 截止{_fmt_date(t.due_date)}" for t in tasks
        ) if tasks else "无"))
        parts.append("最近打卡：" + ("；".join(
            f"{c.checkin_date} {c.duration}分钟 {clip(c.content, 60)}" for c in checkins
        ) if checkins else "无"))

    elif mode == "bottleneck":
        active = [p for p in projects if p.status == "进行中"]
        if active:
            block = []
            for p in active[:10]:
                pending = [m for m in (p.milestones or []) if m.status != "完成"]
                over = [m for m in pending if m.due_date and m.due_date < today]
                detail = f"项目「{p.name}」id={p.id} 截止{_fmt_date(p.target_date)}"
                if over:
                    detail += "，逾期节点：" + "、".join(
                        f"{m.title}(逾期{(today - m.due_date).days}天)" for m in over[:3]
                    )
                elif pending:
                    detail += "，待办节点：" + "、".join(m.title for m in pending[:3])
                block.append(detail)
            parts.append("进行中项目：" + "；".join(block))
        else:
            parts.append("进行中项目：无")
        stale = db.query(StudyTask).filter(StudyTask.status == "进行中").order_by(StudyTask.due_date.asc()).limit(10).all()
        parts.append("进行中且可能过期的学习任务：" + ("；".join(
            f"{t.title} 截止{_fmt_date(t.due_date)}" for t in stale
        ) if stale else "无"))
        reviews = db.query(Review).order_by(Review.period_date.desc()).limit(2).all()
        parts.append("最近复盘的阻碍：" + ("；".join(
            clip(r.blockers, 100) for r in reviews if r.blockers
        ) or "无"))

    elif mode == "schedule":
        # AI 一键排期用：把今天能安排的事摆出来，不带长文本
        pending = []
        for p in projects[:10]:
            if p.status != "进行中":
                continue
            for m in (p.milestones or []):
                if m.status != "完成":
                    pending.append(f"{m.title}(项目「{p.name}」截止{_fmt_date(m.due_date)})")
        parts.append("项目待办节点：" + ("；".join(pending[:12]) if pending else "无"))
        tasks = db.query(StudyTask).filter(StudyTask.status != "完成").order_by(StudyTask.due_date.asc()).limit(10).all()
        parts.append("未完成学习任务：" + ("；".join(
            f"{t.title}[{t.status}] 截止{_fmt_date(t.due_date)}" for t in tasks
        ) if tasks else "无"))
        checkins = db.query(Checkin).order_by(Checkin.checkin_date.desc()).limit(3).all()
        parts.append("最近打卡：" + ("；".join(
            f"{c.checkin_date} {c.duration}分钟" for c in checkins
        ) if checkins else "无"))

    elif mode == "review_draft":
        week_ago = today - timedelta(days=7)
        checkins = db.query(Checkin).filter(Checkin.checkin_date >= week_ago).order_by(Checkin.checkin_date.asc()).all()
        parts.append("近 7 天打卡：" + ("；".join(
            f"{c.checkin_date} {c.duration}分钟 {clip(c.content, 80)}" for c in checkins[:10]
        ) if checkins else "无"))
        done_nodes = db.query(Milestone).filter(
            Milestone.status == "完成", Milestone.completed_at >= week_ago
        ).limit(10).all()
        parts.append("近 7 天完成的节点：" + ("；".join(m.title for m in done_nodes) if done_nodes else "无"))
        done_tasks = db.query(StudyTask).filter(StudyTask.status == "完成").limit(10).all()
        parts.append("已完成的学习任务：" + ("；".join(t.title for t in done_tasks) if done_tasks else "无"))
        last = db.query(Review).order_by(Review.period_date.desc()).first()
        parts.append("上一条复盘总结：" + (clip(last.summary, 100) if last and last.summary else "无"))

    else:  # general
        if projects:
            block = []
            for p in projects[:10]:
                pending = [m for m in (p.milestones or []) if m.status != "完成"][:5]
                detail = f"项目「{p.name}」id={p.id} {p.status} 截止{_fmt_date(p.target_date)}"
                if pending:
                    detail += "，待办：" + "、".join(
                        f"{m.title}({_fmt_date(m.due_date)})" for m in pending
                    )
                block.append(detail)
            parts.append("我的项目：" + "；".join(block))
        else:
            parts.append("我的项目：暂无")
        tasks = db.query(StudyTask).all()
        skills = db.query(Skill).all()
        checkins = db.query(Checkin).order_by(Checkin.checkin_date.desc()).limit(3).all()
        reviews = db.query(Review).order_by(Review.period_date.desc()).limit(2).all()
        parts.append(
            f"学习概况：任务 {len(tasks)} 个（完成 {sum(1 for t in tasks if t.status == '完成')}），"
            f"技能 {len(skills)} 项，笔记数据略。"
        )
        parts.append("最近打卡：" + ("；".join(
            f"{c.checkin_date} {clip(c.content, 60)}" for c in checkins
        ) if checkins else "无"))
        parts.append("最近复盘：" + ("；".join(
            clip(r.summary, 80) for r in reviews if r.summary
        ) or "无"))

    return "\n".join(parts)


TASK_DESCRIPTIONS = {
    "general": "根据用户说的话，结合他的现状给出建议。如果他提到的目标可以拆解成具体条目，就生成相应草稿。",
    "learning_path": "根据用户的技能和任务进度，建议下一步该学什么、怎么排优先级，并生成学习任务或技能草稿。",
    "bottleneck": "找出逾期或快要到期的项目和任务，指出风险，给出能落地的补救草稿。",
    "brief": "用一句话总结今天最值得关注的事，包括重点和风险。这句话会直接显示在首页，不要超过 60 个字。drafts 必须返回空数组。",
    "review_draft": "根据近期数据，生成一篇复盘草稿。把内容分别写进 reply 之外，用 drafts 里的一条 kind 为 note 的记录承载，payload 的 content 字段放完整复盘 Markdown（含总结、完成事项、阻碍、下一步四段）。同时 reply 写一句提示。",
    "schedule": "根据用户的现状和【关于我】里的背景，把今天的事排进上午/下午/晚上三档。一条任务一条 schedule_item 草稿，slot 按作息合理分配，别把三档塞满，总量控制在 3 到 6 条。reply 里用一句话说排期思路。",
}


def build_messages(db, mode: str, user_message: str, history: list = None) -> list:
    """拼出完整的 messages 数组。"""
    from models import AiSetting

    today = date.today().isoformat()
    task = TASK_DESCRIPTIONS.get(mode, TASK_DESCRIPTIONS["general"])
    setting = db.query(AiSetting).filter(AiSetting.key == "profile").first()
    profile = clip(setting.content, 2000) if setting and setting.content else "暂无补充信息"
    system = SYSTEM_PROMPT.format(today=today, task=task, profile=profile)
    context = build_context(db, mode)

    messages = [{"role": "system", "content": system}]
    for item in (history or [])[-4:]:
        role = item.get("role")
        content = item.get("content")
        if role in ("user", "assistant") and isinstance(content, str):
            messages.append({"role": role, "content": clip(content, 500)})
    user_content = f"【我的现状】\n{context}\n\n【我要问的】\n{user_message}"
    messages.append({"role": "user", "content": user_content})
    return messages
