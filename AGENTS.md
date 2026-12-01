# AGENTS.md · 仓库约定

> 给人和 AI 协作者共用的唯一入口。改代码前先读这里，比读 README 更重要。
> 目录、边界、命令、以及「新东西该放哪」都在这一页。

## 一句话

低空数字飞行规则挖掘助手：用户用口语描述运行场景，Agent 抽取 19 项场景要素、检索条款证据、
起草带证据的规则条目、做一致性校核，人在关键节点裁决。**产出是带证据的规则条目，不是聊天。**

## 目录地图

```
uav-rule-mining/             仓库根
├── frontend/                前端（纯静态，无构建链）
│   ├── index.html           页面骨架（30 行，只挂资源）
│   └── assets/
│       ├── app.css          全部样式
│       └── app.js           全部界面逻辑（状态/渲染/SSE 桥接）
├── backend/                 后端（FastAPI + Agent）
│   ├── run.py               启动入口
│   ├── app/                 自有应用代码
│   │   ├── main.py          HTTP/SSE 接口，托管前端
│   │   ├── config.py        路径与配置（唯一读 .env 的地方）
│   │   ├── domain.py        领域模型：19 项要素、条目、证据、问题
│   │   ├── store.py         SQLite 持久化
│   │   ├── agent/
│   │   │   ├── factory.py   组装 Agent（模型 + 工具 + 护栏）
│   │   │   ├── guards.py    门禁：无证据不许起草、C 级不许支撑阈值
│   │   │   ├── prompt.py    系统提示词
│   │   │   └── tools/       工具实现（场景 / 条款 / 条目）
│   │   └── retrieval/       检索层（当前 stub，未来换 Milvus 双路召回）
│   └── vendor/tau/          tau harness 源码（**fork，会改**；上游 v0.4.12 @ 775ed05）
├── 低空规则/                 文件库：需求、详设、技术路线、验证材料（**只读**）
├── docs/                    架构、接口契约、决策记录
├── scripts/                 开发与验证脚本（联调用，不参与打包）
├── data/                    运行时数据：库、会话、日志（可删可重建）
└── shots/                   验证截图（不入库）
```

### vendored fork 政策：tau

**`backend/vendor/tau/` 是本项目代码的一部分，会被修改，纳入版本控制。**
它源自 HuggingFace 的 [tau](https://github.com/huggingface/tau)（MIT），上游基线 `v0.4.12` @ `775ed05`。

- 分层：`backend/app/` 是应用层，只调用 `AgentHarness` / `AgentTool` 的公开接口；
  `backend/vendor/tau/` 是框架层，可以改内部实现。**应用逻辑不要写进 vendor。**
- **改 tau 的规矩**：每次改动在 commit message 里加 `tau:` 前缀（如 `tau: 工具超时后不抛错而是返回可重试结果`），
  这样将来和上游对照时，`git log --grep '^tau:'` 一条命令就能列出所有本地修改。
- **升级上游时**：本仓库里它是普通目录而非 submodule，拿不到上游历史，基线 commit `775ed05` 是唯一锚点。
  升级流程是——拉上游新版本到临时目录，与该 commit 做 diff，逐处把本地修改迁移过去。
- **安装方式**：editable（`pip install --no-deps -e ./backend/vendor/tau`），改完源码不用重装，重启进程即生效。
- `--no-deps` 必须保留：tau 的 `textual` / `typer` / `rich` / `pillow` 是它自带 CLI 用的，
  我们只用 harness，装了白增约 40 MB。
- 上游 `.git` 已移出仓库（备份于 `桌面/uav-tau-upstream-git.bak`）。**不要把它挪回来**：
  嵌套 git 仓库会让外层仓库只记录一个 commit 指针，本地改动全部无法入库。

## 三条硬边界

1. **前端只碰 `frontend/`。** 不准直连模型、不准读密钥、不准算业务规则。
   它只做三件事：画界面、发 HTTP、按 SSE 事件更新状态。
2. **后端只碰 `backend/`。** 不准拼 HTML 片段下发（除了澄清卡片的语义数据），
   不准把模型原文当结论——结论必须经工具与门禁。
3. **`低空规则/` 只读。** 那是需求与验证材料，是规则来源而不是运行时输入。
   Agent 运行时读的是 `data/clauses/`（条款库）。要改材料请人工确认后单独提交。

## 一次对话的数据流

```
用户输入 → POST /api/chat
        → Agent 跑工具（upsert_scenario / search_clauses / draft_rule / check_conflicts）
        → 每个工具产生 SSE 事件（tool_start / tool_end，后者带 ui 结构化数据）
        → 前端桥接层：文本进气泡，ui 按类型进右栏「过程产物」表格
        → 需要人裁决时 ask_human → clarify 卡片（带推荐项，可一键提交）
        → POST /api/answer → 写回要素 → 继续下一轮
```

## 常用命令

```bash
# 起服务（在仓库根执行；服务会把 frontend/ 一起托管）
.venv/Scripts/python.exe backend/run.py       # → http://127.0.0.1:8770

# 门禁与校核断言（不依赖模型，改后端必跑）
cd backend && ../.venv/Scripts/python.exe -m tests.verify_gates

# 浏览器端到端（需服务在跑；stub SSE，不烧 token）
node scripts/ui_check.js

# 真调模型的整链路冒烟（花钱，慎跑）
.venv/Scripts/python.exe scripts/smoke.py "某型四旋翼，城区河道巡检，100 米，超视距"
```

## 新增东西该放哪

| 要做的事 | 放哪里 | 注意 |
|---|---|---|
| 加一个 Agent 工具 | `backend/app/agent/tools/` | 注册到 `tools/__init__.py`；返回 `ok(text, ui=...)` 让前端能出表 |
| 改系统提示词 | `backend/app/agent/prompt.py` | 提示词改动等于行为改动，改完跑门禁 |
| 加一条门禁 | `backend/app/agent/guards.py` | 同时补 `tests/verify_gates.py` 的断言 |
| 加一张过程产物表 | `frontend/assets/app.js` 的 `applyArtifacts` | 新 `ui.type` → 新表格 + 引导句 + 脚注 |
| 加一个接口 | `backend/app/main.py` + `docs/api-contract.md` | 契约先写文档，再写实现 |
| 换检索后端 | `backend/app/retrieval/` | 实现 `base.py` 的接口，stub 保留做离线测试 |
| 新验证材料 | `低空规则/验证/` | 只读，别让代码写进去 |

## 提交约定

- 一次提交只做一件事：`feat|fix|refactor|docs|test|chore(scope): 说明`
- 改了后端行为 → 必须带门禁通过；改了界面 → 带 `node scripts/ui_check.js` 结果
- 不把 `.env`、`data/*.db`、`shots/` 带进版本库
- 密钥永不进前端、永不进日志
