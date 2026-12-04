# 个人工作进度管理平台

一个网页版的个人管理平台，自己一个人用，iOS 风格界面，手机浏览器打开就能用。包含三块内容：

- **项目**：项目进度追踪、里程碑节点、复盘记录（支持 Markdown）
- **学习**：和项目独立的一套，含学习任务、读书笔记、技能追踪、每日打卡四个标签
- **概览**：与其他页面一致的 iOS 风格驾驶舱，桌面端三栏布局（中间今日排期大卡，两侧竖排小卡），一屏看全；手机端自动回退成单列，卡片撑满屏宽，排期优先
- **今日排期**：上午/下午/晚上三档，每个框内点「添加」从项目/学习任务里选，或直接输入临时任务；同一项目或学习任务排过后从候选里消失；勾选完成会联动把项目/学习任务也标成完成，取消勾选恢复原状态；支持拖拽换档排序，也能让 AI 一键排期
- **本周目标**：卡片右上角点加号，从项目或学习任务里挑出本周重点，勾选完成，每周一自动换一组
- **今日休息**：按 10/11/14/15/16/17 六个时间点提醒喝水、站立、远眺，每记一次亮一个绿灯，每个提醒时段只能记一次
- **微信休息提醒**：到点通过 PushPlus 推一条到微信，不用盯着页面。在 AI 设定页底部开关，可发测试消息验证；后端常驻定时任务 + 前端打开页面时补偿，按小时去重不会重复推。需在 Railway 配 `PUSHPLUS_TOKEN`
- **即时记录**：随手记当天做的事（标题、描述、时间默认当前），写复盘时自动并入当天复盘的「完成事项」，不会重复添加；搜索框可检索所有记录的标题（不搜描述），结果按日期最新在前，可直接编辑删除
- **Notion 同步**：在记录页点「同步 Notion」，把当天日期笔记的小标题拉成即时记录，正文并存到描述里；按 Notion 块 ID 去重，重复点不会重复写入。走 Notion 官方 API，需在 Railway 配 `NOTION_TOKEN` 并把页面共享给集成
- **AI 小宠物**：右下角常驻悬浮按钮，所有页面都能点开。对话窗第一条是今日简报（可刷新），基于 Kimi 大模型自动识别意图，能给建议、做学习路径推荐、卡点分析、写复盘草稿、生成排期。AI 只生成草稿，你勾选确认后才会写入数据库
- **AI 设定**：在悬浮窗右上角点齿轮图标，写一段关于你的背景，所有 AI 功能都会参考。数据只存你自己的数据库
- **PWA 与深色模式**：手机浏览器菜单里选「添加到主屏幕」，就能像 App 一样全屏打开，断网也能看到页面外壳（数据仍需联网）；顶栏右上角月亮/太阳按钮切换深色，偏好存在本地，刷新后保持

技术栈是 Vue 3 + FastAPI + PostgreSQL（Supabase），本地开发自动用 SQLite，不用连云端也能跑。

## 本地启动

### 后端

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
uvicorn main:app --reload
```

打开 http://localhost:8000/docs 能看到接口文档。

不配 DATABASE_URL 时，后端会自动在项目目录建一个 `progress.db` 的 SQLite 文件，所有数据存里面。这样本地开发不用连云端数据库，省事。

### 前端

```bash
cd frontend
npm install
npm run dev
```

打开 http://localhost:5173 就能用。前端的请求会自动转发到本地后端。

## 部署到云端

### 第一步：Supabase 数据库

已经在 Supabase 建好项目，一共十二张表（projects / milestones / reviews 三张项目相关，study_tasks / study_notes / skills / checkins 四张学习相关，schedules / ai_settings / instant_logs / weekly_goals / notion_sync_states 五张后加的）。后加的表要在 Supabase SQL Editor 执行建表 SQL：依次执行 `backend/migration_v2.sql`、`backend/migration_v3.sql`（即时记录）、`backend/migration_v4.sql`（本周目标）、`backend/migration_v5.sql`（Notion 同步状态）、`backend/migration_v6.sql`（排期来源字段，已有 schedules 表补列）。已有表不受影响。建完表后找到连接串：

打开你的项目，看页面**右上角**（项目名旁边），有个 **Connect** 按钮，点它。

弹窗出来后是一堆分类（Framework / Server / Direct / ORM 那些），点 **Direct**（下面写着 Connection string 的那个）。进去后找连接方式的下拉或标签，切到 **Session pooler**，复制那一大串地址。格式大概是：

```
postgresql://postgres.xxxxxx:密码@aws-1-区域.pooler.supabase.com:5432/postgres
```

几个注意点：

- 串里的密码要换成你建项目时设的数据库密码。忘了就在同一个弹窗里点 Reset database password 重置一个
- 密码里如果有 `@ # & ?` 这类特殊符号，直接粘进去可能出错，需要转义。最省事的办法是重置成纯字母数字
- 别选 Direct connection，那个是 IPv6 的，Railway 连不上
- Transaction pooler 也别选（端口 6543 那个），它不支持 prepared statements，SQLAlchemy 会报错
- 注意用户名是 `postgres.你的项目ID`，不是单纯的 `postgres`，这是池化连接特有的

拿到串之后可以先在本地验证。在 `backend` 目录建一个 `.env` 文件，写一行：

```
DATABASE_URL=你的连接串
```

然后启动后端，能正常读写数据就说明串没问题。这个文件已经在 `.gitignore` 里排除了，不会被传到 GitHub，但日常还是别随便发给别人。

本项目已经用这套配置实测通过：连接成功，PostgreSQL 17，增删改查正常。本地 SQLite 下新表会自动创建，不用手动执行 SQL。

### 第二步：Railway 部署后端

Railway 免费版不用绑信用卡，GitHub 登录就能用，这是选它的原因。

1. 把整个项目推到 GitHub（新建一个仓库，把 `backend` 目录里的东西推上去）
2. 打开 railway.com，点右上角 Login，用 GitHub 账号登录
3. 点 **New Project** → **Deploy from GitHub repo**，授权后选刚才那个仓库
4. 如果代码在 `backend` 子目录，进项目的 Settings 里找到 **Root Directory**，填 `backend`。这样 Railway 才知道去哪个目录找代码
5. 因为仓库里已经有 `backend/railway.toml`，启动命令会自动配置好，不用手动填
6. 进项目的 **Variables** 标签，加这几条环境变量：
   - Key: `DATABASE_URL`，Value: 第一步复制的 Supabase 连接串
   - Key: `MOONSHOT_API_KEY`，Value: 你的 Kimi 密钥（`sk-` 开头）。不填的话 AI 功能用不了，其他功能正常
   - Key: `NOTION_TOKEN`，Value: Notion 集成的 API 密钥（`ntn_` 开头）。不填的话 Notion 同步用不了，其他功能正常
   - Key: `PUSHPLUS_TOKEN`，Value: PushPlus 的 token（32 位字符）。不填的话微信提醒用不了，其他功能正常。获取方法见下方常见问题
7. 等它自动构建部署完。**域名不会自动给你，要手动生成**：点进这个服务 → Settings → Networking → Generate Domain，点完会出现一条 `https://xxx.up.railway.app` 的地址，这就是后端地址，记下来
8. 生成域名后，浏览器打开 `你的域名/docs` 验证一下，能看到接口文档页面就说明后端跑起来了

几个注意点：

- 新账号有 30 天试用期送 5 美元额度，期间服务不休眠。试用结束后转免费版，每月 1 美元额度，闲置 5 到 10 分钟会休眠，第一次访问要等一会儿
- 免费版额度用完服务会暂停，下个月自动恢复。个人用的流量基本花不完 1 美元
- Railway 全英文界面，但核心就那几个按钮，照着上面点就行

### 第三步：Vercel 部署前端

1. 把 `frontend` 目录也推到 GitHub（可以同一个仓库）
2. 在 Vercel 点 Add New → Project，连上这个仓库
3. Framework 选 Vite，Root Directory 填 `frontend`
4. 在 Environment Variables 里加一条：
   - Key: `VITE_API_URL`
   - Value: 第二步记下的 Railway 地址，末尾加 `/api`，例如 `https://xxx.up.railway.app/api`
5. 点 Deploy，等它跑完，就能拿到一个网址，手机电脑都能打开

以后改了代码推到 GitHub，Vercel 和 Railway 都会自动重新部署。

## 常见问题

**改了代码没生效？**
确认已经 push 到 GitHub，然后去 Vercel/Railway 看部署日志有没有报错。

**前端报网络错误？**
检查 `VITE_API_URL` 是不是填对了，末尾要有 `/api`，不要多写斜杠。

**Supabase 连不上？**
检查连接串里的密码对不对，以及 Supabase 项目是不是处于暂停状态（免费版闲置一周会暂停，点恢复即可）。

**本地想用 Supabase 数据库怎么办？**
在 `backend` 目录建一个 `.env` 文件，内容：

```
DATABASE_URL=你的Supabase连接串
MOONSHOT_API_KEY=你的Kimi密钥
```

第二行是 AI 功能要用的，不填也能跑其他功能。注意 `.env` 不要提交到 GitHub。

**AI 功能没反应？**
先看 `backend/.env` 里有没有填 `MOONSHOT_API_KEY`，填了要重启后端才生效。密钥去 Kimi 开放平台（platform.kimi.com）创建，国内平台支持支付宝充值，不用外卡。如果提示额度用完，去平台充一下。AI 回复偶尔会慢几秒，属正常现象。

目前用的是 `kimi-k2.6`，并关掉了思考过程。这是实测后的选择：更高级的 K3 高速版经常返回"引擎过载"，k2.6 稳定很多，关掉思考后一般 2 秒左右就回，花费也更省。想换模型的话改 `backend/ai_client.py` 里的 `MODEL` 一行就行。另外首页的每日简报当天会缓存，想立刻重新生成点简报右边的刷新按钮。

**微信休息提醒怎么配？**
去 pushplus.plus 用微信扫码登录，首页就能看到你的 token（32 位），复制下来填到 Railway 的 `PUSHPLUS_TOKEN` 环境变量，重启服务后在 AI 设定页底部打开开关，点「发条测试消息」确认微信收到就行。免费版每天 200 条额度，六个提醒点远远用不完。token 只存在后端环境变量里，不会下发到页面。

提醒时间点是 10/11/14/15/16/17 整点，跟页面上的绿灯一一对应。后端常驻定时任务每分钟检查一次，整点后 5 分钟内推；如果服务器正好休眠错过，你打开页面时会自动补推一次。每个时段每天只推一条，重复打开页面不会收到多条。想关掉就在 AI 设定页把开关拨回去。

## 目录说明

```
D:/LEX/project/
├── backend/
│   ├── main.py            # 应用入口
│   ├── database.py        # 数据库连接（本地 SQLite / 云端 PostgreSQL 自动切换）
│   ├── models.py          # 十三张表的数据结构（项目 3 + 学习 4 + 排期/AI设定/即时记录/本周目标/Notion同步/推送记录 6）
│   ├── schemas.py         # 接口输入输出的数据结构
│   ├── migration_v2.sql   # 排期 + AI 设定的 Supabase 建表 SQL
│   ├── migration_v3.sql   # 即时记录的 Supabase 建表 SQL
│   ├── migration_v4.sql   # 本周目标的 Supabase 建表 SQL
│   ├── migration_v5.sql   # Notion 同步状态的 Supabase 建表 SQL
│   ├── migration_v6.sql   # schedules 补来源字段的 Supabase SQL
│   ├── migration_v7.sql   # 微信推送记录的 Supabase 建表 SQL
│   ├── routers/           # 接口按模块分组（项目 / 节点 / 复盘 / 学习 / 排期 / 即时记录 / 本周目标 / Notion同步 / AI / 推送）
│   ├── ai_client.py       # Kimi 调用封装
│   ├── ai_context.py      # 上下文组装和提示词
│   ├── push_client.py     # PushPlus 推送封装和配置
│   ├── push_scheduler.py  # 常驻休息提醒定时任务
│   ├── requirements.txt
│   ├── railway.toml       # Railway 部署配置
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── views/         # 八个页面（概览 / 项目 / 项目详情 / 学习 / 复盘列表 / 复盘编辑 / 即时记录 / AI 设定）
│   │   ├── components/    # 节点卡片、复盘卡片、AI 小宠物、AI 简报、AI 助手面板、今日排期、今日休息、本周目标
│   │   ├── api/           # 请求封装
│   │   ├── utils/         # 休息提醒、主题切换
│   │   └── router/        # 路由
│   ├── public/            # favicon、PWA 图标、manifest、Service Worker
│   ├── vercel.json
│   └── .env.example
└── README.md
```
