# 低空数字飞行规则挖掘 · Web Agent

把「法规条款」变成「带证据的候选飞行规则」的网页 agent。

输入一个运行场景 → 抽取场景要素 → 缺什么问什么 → 检索条款 → 起草候选规则 →
确定性校核 → 定稿。每一步留痕：哪条规则、依据哪一条条款、证据什么等级、由谁确认。

> 改代码前先读 **[AGENTS.md](AGENTS.md)**：目录地图、三条边界、新东西该放哪，都在那一页。
> 接口以 **[docs/api-contract.md](docs/api-contract.md)** 为准。

---

## 一、目录结构

```
低空规则/
├── frontend/            前端：index.html + assets/{app.css,app.js}（纯静态，无构建链）
├── backend/             后端：run.py + app/{main,config,domain,store,agent,retrieval}
├── 低空规则/             文件库：需求、详设、技术路线、验证材料（只读）
├── docs/                架构 / 接口契约 / 决策记录
├── scripts/             开发与验证脚本
├── data/                运行时数据（库、会话、日志，可删可重建）
├── AGENTS.md            仓库约定（人机共读）
└── requirements.txt
```

前后端分离的落地方式：前端只通过 HTTP + SSE 与后端交互，不持有密钥、不做业务判断；
后端在本机同时托管前端静态资源，所以仍然**一条命令起服务**。

## 二、跑起来

```bash
# 1. 依赖（首次）
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pip install --no-deps -e ./backend/vendor/tau   # harness 源码，改了立即生效

# 2. 密钥：复制 .env.example 为 .env 并填 DEEPSEEK_API_KEY

# 3. 启动（在仓库根执行）
.venv/Scripts/python.exe backend/run.py
# 浏览器打开 http://127.0.0.1:8770
```

Windows / VS Code 里若报 `ModuleNotFoundError: No module named 'uvicorn'`，
说明终端里的 `python` 不是装依赖的那个解释器，直接用 `.venv\Scripts\python.exe`。
或 `Ctrl+Shift+P` → `Python: Select Interpreter` → 选 `.venv\Scripts\python.exe`。

首屏是空白会话。原型自带的演示数据仍在，用 `?demo=1` 打开可查看。

## 三、验证

```bash
# 门禁与校核断言（不依赖模型，改后端必跑）
cd backend && ../.venv/Scripts/python.exe -m tests.verify_gates

# 界面回归（需服务在跑；stub SSE，不烧 token）
node scripts/ui_check.js

# 整链路端到端（真调模型，花钱）
.venv/Scripts/python.exe scripts/smoke.py "某型四旋翼，城区河道巡检，100 米，超视距"
```

实测一轮完整挖掘：34 次工具调用、4 轮人审、7 条候选条目、全部 `final`。

## 四、分层

```
frontend/  静态页 ──HTTP+SSE──> backend/app/main.py  接口层（事件翻译、静态托管）
                                       │
                               app/agent/  编排层（提示词 · 7 个工具 · 门禁）
                                       │
                               app/retrieval/  检索层（当前 stub，可换 Milvus）
                                       │
                               app/store.py  持久层（SQLite：要素/问题/证据/条目）
```

- **对话轨迹**由 tau 的 JSONL 承担，进程重启可续跑；
- **业务实体**（要素/问题/证据/条目/校核）落 SQLite `data/lowrule.db`；
- **检索**是唯一被桩化的部分。

细节见 [docs/architecture.md](docs/architecture.md)。

## 五、七个工具

| 工具 | 作用 | 关键约束 |
|---|---|---|
| `upsert_scenario` | 写场景要素，标注来源与确认状态 | 字段名必须在 19 项内 |
| `search_clauses` | 检索条款，生成带等级的 evidence | 空结果不等于"规范无要求" |
| `get_clause` | 按条号回读全文 | 只能回读已检索到的条号 |
| `draft_rule` | 起草候选条目 | **必须绑定 evidence_id，D 级不得入库** |
| `check_conflicts` | 确定性校核 | 模型不参与裁决 |
| `ask_human` | 向人提问并暂停本轮 | 每题必带推荐项，用户可一键采纳 |
| `finalize_ruleset` | 定稿 | 有待答问题或阻断项时被拦 |

## 六、门禁（`backend/app/agent/guards.py`）

挂在 `before_tool_call`，返回 `(blocked, reason)`，**在工具执行之前**拦截：

1. `draft_rule` 无证据 / 引用不存在的证据 / 全部 D 级 → 拦
2. `get_clause` 引用未检索过的条号 → 拦
3. `finalize_ruleset` 有待答问题、有阻断项、无条目 → 拦
4. `ask_human` 之后的任何工具 → 拦（本轮必须停住，等用户答复）

模型没有绕过路径，不是靠提示词自觉。

## 七、换掉桩检索

`backend/app/retrieval/base.py` 定义了 `EvidenceRetriever`（`search` / `get`）。
实现它，改 `backend/app/agent/factory.py` 里的 `get_retriever()` 即可，工具层与 agent 均无需改动。

接 Milvus 时按技术路线：查询分解 → dense+sparse 双路召回 → RRF(k=60) → rerank →
父子回读；rerank 失败降级为 RRF 结果并打标，不得返回「检索失败」。

## 八、已知边界

1. **条款库是改写示例**（`data/clauses/seed_clauses.json`，20 条）。文本依公开法规要旨归并改写，
   非逐字原文，仅用于打通链路；正式引用须以官方公布文本为准。
2. **19 项场景要素是推导结果**。SRS 只给了维度（4.2.1.2：无人机属性／运行方式／空间与环境／
   信息与交通关系／人员与程序），未逐条列举，需业务方确认后才可作为完备性守卫的正式口径。
3. **会话列表只在前端内存里**，前端尚未调用 `/api/sessions`，刷新页面会话清空。
4. **无登录**。表结构已留 `org_id` / `user_id`，中间件未接入。
5. **单机单进程**。会话状态在 SQLite 与 JSONL，未做并发控制。
6. 「潜在风险场景覆盖率 ≥85%」的口径未定义，当前未实现覆盖度计算。
