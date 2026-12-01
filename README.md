# 低空数字飞行规则挖掘 · Web Agent

把「法规条款」变成「带证据的候选飞行规则」的网页 agent。

输入一个运行场景 → 抽取场景要素 → 缺什么问什么 → 检索条款 → 起草候选规则 →
确定性校核 → 定稿。每一步留痕：哪条规则、依据哪一条款、证据什么等级、由谁确认。

---

## 一、跑起来

```bash
# 1. 依赖
python -m pip install fastapi uvicorn sse-starlette httpx pydantic anyio
python -m pip install --no-deps -e ./tau-src     # 本地 tau 源码，只用 harness

# 2. 密钥（已写在 .env，勿提交）
# DEEPSEEK_API_KEY=...
# DEEPSEEK_BASE_URL=https://api.deepseek.com
# DEEPSEEK_MODEL=deepseek-chat

# 3. 启动
python run.py
# 浏览器打开 http://127.0.0.1:8770
```

Windows / VS Code 里如果报 `ModuleNotFoundError: No module named 'uvicorn'`，
说明终端里的 `python` 不是装依赖的那个解释器。项目已备 `.venv`，直接用它的解释器：

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install --no-deps -e .\tau-src
.venv\Scripts\python.exe run.py
```

VS Code 里 `Ctrl+Shift+P` → `Python: Select Interpreter` → 选 `.venv\Scripts\python.exe`，
之后 `python run.py` 即可。

首屏是空白会话。原型自带的演示数据仍在，用 `http://127.0.0.1:8770/?demo=1` 打开可查看。

## 二、验证

```bash
python -m tests.verify_gates     # 15 项门禁与校核断言，不依赖模型
node scripts/ui_check.js         # 界面回归：右栏折叠 / 会话重命名（需服务在跑）
node scripts/shot.js             # 浏览器端到端：真点发送、多轮人审、跑到定稿
```

（`python tests/verify_gates.py` 在 Windows 上会因 sys.path 只含 `tests/` 而 import 失败，用 `-m` 方式。）

实测一轮完整挖掘：34 次工具调用、4 轮人审、7 条候选条目、全部 `final`。

## 三、架构

```
Vue-less 单页（web/index.html，源自原型）
        │  SSE：meta / text / tool_start / tool_end / done / error
FastAPI（app/main.py）—— 会话编排、事件翻译、静态托管
        │  AsyncIterator[AgentEvent]
AgentHarness（tau_agent，本地源码）
        │  7 个 AgentTool + before_tool_call 门禁
DeepSeek(OpenAI 兼容) │ JSONL 会话 │ SQLite 业务 │ StubRetriever(桩)
```

- **对话轨迹**由 tau 的 JSONL 承担，进程重启可续跑；
- **业务实体**（要素/问题/证据/条目/校核）落 SQLite `data/lowrule.db`；
- **检索**是唯一被桩化的部分，接口见下。

## 四、七个工具

| 工具 | 作用 | 关键约束 |
|---|---|---|
| `upsert_scenario` | 写场景要素，标注来源与确认状态 | 字段名必须在 19 项内 |
| `search_clauses` | 检索条款，生成带等级的 evidence | 空结果不等于"规范无要求" |
| `get_clause` | 按条号回读全文 | 只能回读已检索到的条号 |
| `draft_rule` | 起草候选条目 | **必须绑定 evidence_id，D 级不得入库** |
| `check_conflicts` | 确定性校核 | 模型不参与裁决 |
| `ask_human` | 向人提问并暂停本轮 | 每次最多 5 问 |
| `finalize_ruleset` | 定稿 | 有待答问题或阻断项时被拦 |

## 五、门禁（`app/agent/guards.py`）

挂在 `before_tool_call`，返回 `(blocked, reason)`，**在工具执行之前**拦截：

1. `draft_rule` 无证据 / 引用不存在的证据 / 全部 D 级 → 拦
2. `get_clause` 引用未检索过的条号 → 拦
3. `finalize_ruleset` 有待答问题、有阻断项、无条目 → 拦
4. `ask_human` 之后的任何工具 → 拦（本轮必须停住，等用户答复）

模型没有绕过路径，不是靠提示词自觉。

## 六、换掉桩检索

`app/retrieval/base.py` 定义了 `EvidenceRetriever`（`search` / `get`）。
实现它，改 `app/agent/factory.py` 里的 `get_retriever()` 即可，工具层与 agent 均无需改动。

接 Milvus 时按技术路线：查询分解 → dense+sparse 双路召回 → RRF(k=60) → rerank →
父子回读；rerank 失败降级为 RRF 结果并打标，不得返回「检索失败」。

## 七、已知边界

1. **条款库是改写示例**（`data/clauses/seed_clauses.json`，20 条）。文本依公开法规要旨归并改写，
   非逐字原文，仅用于打通链路；正式引用须以官方公布文本为准。
2. **19 项场景要素是推导结果**。SRS 只给了维度（4.2.1.2：无人机属性／运行方式／空间与环境／
   信息与交通关系／人员与程序），未逐条列举，需业务方确认后才可作为完备性守卫的正式口径。
3. **无登录**。表结构已留 `org_id` / `user_id`，中间件未接入。
4. **单机单进程**。会话状态在 SQLite 与 JSONL，未做并发控制。
5. 「潜在风险场景覆盖率 ≥85%」的口径未定义，当前未实现覆盖度计算。
