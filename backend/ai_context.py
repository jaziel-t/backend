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
  "intent": "general",
  "reply": "这里写口语化的建议，可以用 Markdown。先说结论，再给理由，控制在三到六句话。如果给了草稿，末尾提醒用户在下方卡片勾选采纳。简报模式除外，严格按简报任务的字数要求写。",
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

关于 intent 字段：先判断用户这句话到底想干什么，填下面五个值之一，它决定程序接下来走哪条路：
- "schedule"：排今天/明天的计划、安排时间、把事分到上午下午晚上 → 只生成 schedule_item 草稿
- "review"：写复盘、总结、反思、日报周报 → 生成一条 kind 为 note 的草稿，payload.content 放完整复盘 Markdown（含总结、完成事项、阻碍、下一步四段）
- "study"：想学什么、学习路径、提升技能、考证 → 生成 study_task 或 skill 草稿
- "bottleneck"：卡点、逾期、拖延、风险、哪里卡住了 → 指出问题并生成补救草稿
- "general"：其他建议、闲聊、单纯问答 → 按需生成 project/milestone/study_task/note 草稿，或不生成

判断凭用户这句话的动词和意图，不要按模式名称硬套。用户说"帮我排今天的计划"就是 schedule，说"总结下这周"就是 review。drafts 里的 kind 必须和 intent 对得上。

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
        # AI 一键排期用：把项目、学习、作息的信息摆出来，让 AI 有依据地排
        # 进行中和规划中的项目都纳入，规划中的标出来让 AI 决定要不要启动
        active = [p for p in projects if p.status in ("进行中", "规划中")]
        parts.append("项目：" + ("；".join(
            f"「{p.name}」[{p.status}] 优先级{p.priority or '中'} 截止{_fmt_date(p.target_date)}" for p in active[:8]
        ) if active else "无"))
        pending = []
        for p in active[:10]:
            for m in (p.milestones or []):
                if m.status != "完成":
                    tag = "已逾期" if (m.due_date and m.due_date < today) else "待办"
                    pending.append(f"{tag}「{m.title}」(项目{p.name} 截止{_fmt_date(m.due_date)})")
        parts.append("项目待办节点：" + ("；".join(pending[:12]) if pending else "无"))
        tasks = db.query(StudyTask).filter(StudyTask.status != "完成").order_by(StudyTask.due_date.asc()).limit(10).all()
        parts.append("未完成学习任务：" + ("；".join(
            f"{t.title}[{t.status}] 截止{_fmt_date(t.due_date)}" for t in tasks
        ) if tasks else "无"))
        skills = db.query(Skill).order_by(Skill.progress.desc()).limit(6).all()
        parts.append("在学技能：" + ("；".join(
            f"{s.name}(进度{s.progress}%, 目标Lv{s.target_level})" for s in skills
        ) if skills else "无"))
        checkins = db.query(Checkin).order_by(Checkin.checkin_date.desc()).limit(3).all()
        parts.append("最近打卡：" + ("；".join(
            f"{c.checkin_date} {c.duration}分钟" for c in checkins
        ) if checkins else "无"))
        # 今天已有排期，避免 AI 重复排同一件事
        from models import Schedule
        planned = db.query(Schedule).filter(Schedule.schedule_date == today).all()
        parts.append("今天已排：" + ("；".join(
            f"{ {'morning':'上午','afternoon':'下午','evening':'晚上'}.get(s.slot, s.slot) }-{s.title}" for s in planned[:12]
        ) if planned else "无"))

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

    elif mode == "auto":
        # 自动模式：不知道用户要问什么，给一份精简但较全的现状，让 AI 自己挑着用
        if projects:
            block = []
            for p in projects[:8]:
                pending = [m for m in (p.milestones or []) if m.status != "完成"]
                over = [m for m in pending if m.due_date and m.due_date < today]
                detail = f"项目「{p.name}」id={p.id} {p.status} 截止{_fmt_date(p.target_date)}"
                if over:
                    detail += "，逾期：" + "、".join(m.title for m in over[:2])
                elif pending:
                    detail += "，待办：" + "、".join(m.title for m in pending[:3])
                block.append(detail)
            parts.append("我的项目：" + "；".join(block))
        else:
            parts.append("我的项目：暂无")
        tasks = db.query(StudyTask).filter(StudyTask.status != "完成").order_by(StudyTask.due_date.asc()).limit(10).all()
        parts.append("未完成学习任务：" + ("；".join(
            f"{t.title}[{t.status}] 截止{_fmt_date(t.due_date)}" for t in tasks
        ) if tasks else "无"))
        skills = db.query(Skill).order_by(Skill.progress.desc()).limit(8).all()
        parts.append("技能：" + ("；".join(
            f"{s.name}(Lv{s.level}/{s.target_level}, {s.progress}%)" for s in skills
        ) if skills else "无"))
        checkins = db.query(Checkin).order_by(Checkin.checkin_date.desc()).limit(3).all()
        parts.append("最近打卡：" + ("；".join(
            f"{c.checkin_date} {c.duration}分钟 {clip(c.content, 40)}" for c in checkins
        ) if checkins else "无"))
        reviews = db.query(Review).order_by(Review.period_date.desc()).limit(2).all()
        parts.append("最近复盘：" + ("；".join(
            clip(r.summary, 60) for r in reviews if r.summary
        ) or "无"))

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
    "auto": "这是自动模式。先根据【我要问的】里的用户原话判断意图，填好 intent 字段，再严格按 intent 对应的规则生成草稿。不要因为【我的现状】里有某类数据就生成对应草稿，一切以用户这句话想干什么为准。判断不出就填 general。",
    "general": "根据用户说的话，结合他的现状给出建议。如果他提到的目标可以拆解成具体条目，就生成相应草稿。",
    "learning_path": "根据用户的技能和任务进度，建议下一步该学什么、怎么排优先级，并生成学习任务或技能草稿。",
    "bottleneck": "找出逾期或快要到期的项目和任务，指出风险，给出能落地的补救草稿。",
    "brief": "用一到两句简短的话总结今天最值得关注的事，包括重点和风险。这段话会直接显示在首页卡片上，控制在 80 字以内，必须是完整句子，不要写到一半被截断。drafts 必须返回空数组。",
    "review_draft": "根据近期数据，生成一篇复盘草稿。把内容分别写进 reply 之外，用 drafts 里的一条 kind 为 note 的记录承载，payload 的 content 字段放完整复盘 Markdown（含总结、完成事项、阻碍、下一步四段）。同时 reply 写一句提示。",
    "schedule": "根据项目优先级、逾期的待办节点、学习任务和【关于我】里的作息，把今天的事排进上午/下午/晚上三档。难的、逾期的高优先级放上午，学习类放精力好的时段，轻松的放晚上。一条任务一条 schedule_item 草稿，跳过「今天已排」里已有的事，别重复。别把三档塞满，总量 3 到 6 条。reply 里用一句话说排期思路。",
}


def build_next_steps_messages(db, next_steps: str, period_date: str) -> list:
    """把复盘里的「下一步计划」拆成草稿：工作类建项目，学习类建学习任务。

    和用户聊天用的通用 prompt 分开：这里任务单一，规则更硬。
    硬约束：只提大目标、分对 kind、日期只从原文读、没写日期就留空。
    """
    from models import AiSetting

    setting = db.query(AiSetting).filter(AiSetting.key == "profile").first()
    profile = clip(setting.content, 1500) if setting and setting.content else "暂无补充信息"

    system = f"""你是一个计划拆解助手，服务于一位用本平台管理工作和学习的人。
你的任务：从用户写的「下一步计划」里，挑出值得跟进的事，判断每条该建成「项目」还是「学习任务」，输出草稿。

【关于我】
{profile}

硬规则，违反会让程序报错或把列表搞乱：
1. 只提取值得跟进的事。像「上线随访系统」「准备AI产品经理面试作品集」「学完SQL基础」这种跨多步、要持续推进的算；像「回复邮件」「买本书」这种零散小事不要提取。拿不准就宁可不提。
2. 最多 5 条。没有值得建的就返回空数组 items: []，不要硬凑。
3. 判断 kind（很重要）：
   - "project"：工作/业务/产出类目标，比如上线系统、准备作品集、完成投标
   - "study_task"：学习/提升类目标，比如学SQL、考证、读完某本书、练英语
   原文说「学」「掌握」「读完」「考证」「练习」这类动词的就是 study_task。
4. 标题要简洁具体，直接从原文提炼，不要编造原文没提过的事。
5. 日期只能从原文明确出现的时间词推算，参考基准日期 {period_date}：
   - 原文写「下周三」「下周」→ 算出具体日期填进 due_date
   - 原文写「月底前」→ 算当月最后一天
   - 原文完全没提时间 → due_date 填 null，绝对不要自己编一个日期
6. 日期格式必须是 YYYY-MM-DD。
7. category 可选，仅 study_task 用，比如「技能」「读书」「语言」，没有就留空字符串。
8. priority / description / status 这些字段都不要输出，程序会自己填默认值。
9. 不要把「继续」「跟进」这类没有具体目标的空话提取出来。

输出必须是合法 JSON，只输出 JSON 本身，不要包裹代码块：
{{
  "items": [
    {{
      "kind": "project 或 study_task",
      "title": "字符串必填",
      "category": "仅学习任务用，其他留空",
      "due_date": "YYYY-MM-DD 或 null"
    }}
  ]
}}
"""
    user = f"【下一步计划原文】\n{next_steps}\n\n【这条复盘的日期】\n{period_date}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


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
