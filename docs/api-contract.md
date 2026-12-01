# 接口契约

> 前端只依赖本文件。**先改这里，再改实现**——契约是前后端唯一的共同事实。

服务默认 `http://127.0.0.1:8770`，全部 JSON（除 SSE 四条流式接口）。

## 静态资源

| 路径 | 说明 |
|---|---|
| `GET /` | 返回 `frontend/index.html` |
| `GET /assets/*` | `frontend/assets/*`（css/js） |
| `GET /static/*` | `frontend/*` 兼容旧引用 |

## 接口一览

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/chat` | 发一条用户消息，返回 SSE 流 |
| POST | `/api/answer` | 提交人审答复，返回 SSE 流 |
| GET | `/api/sessions` | 会话列表 |
| POST | `/api/sessions` | 新建会话 |
| GET | `/api/session/{sid}` | 单个会话快照 |
| PATCH | `/api/session/{sid}` | 重命名会话 |
| GET | `/api/clauses` | 条款库（20 条） |
| GET | `/api/health` | `{ok, model, key_configured}` |

## SSE 事件

格式：`event: <name>\ndata: <json>\n\n`，一个流内按序到达，最后必有 `done` 或 `error`。

### `meta`
首帧，用于拿会话 id。
```json
{"session_id": "S-xxxx", "model": "deepseek-chat"}
```

### `text`
助手文本，**累积全文**（覆盖式更新，不是增量）。
```json
{"text": "已记录场景要素……"}
```

### `tool_start`
```json
{"name": "search_clauses", "label": "检索条款", "args": {"query": "同航路 间隔"}}
```
前端只把它显示成「正在执行」，不展示 args。

### `tool_end`
```json
{
  "name": "search_clauses",
  "label": "检索条款",
  "ok": true,
  "summary": "检索结果 2 条。",
  "ui": {"type": "search", "query": "同航路 间隔", "hits": [...]}
}
```
`ok=false` 表示被门禁拦下，`summary` 是拦截理由；前端标红。
`ui` 为结构化展示数据，可能是 `null`（该工具没有可展示的表）。

### `done`
```json
{"payload": {"stage": "idle"}, "doc": null}
```
`doc` 非空表示规则集已存在，前端切到「规则条目」视图。

### `error`
```json
{"message": "APIConnectionError: ..."}
```
流到此结束，前端必须显示出来，不能静默。

## `ui` 的五种载荷

| `ui.type` | 出现的工具 | 关键字段 | 前端渲染 |
|---|---|---|---|
| `scenario` | `upsert_scenario` | `elements[]`, `filled`, `total` | 场景要素表（要素/取值/来源/确认） |
| `search` | `search_clauses` | `hits[]`（`evidence_id`,`clause_id`,`article_no`,`title`,`level`） | 证据清单表 |
| `clause` | `get_clause` | `clause{cid,article_no,title,text}` | 条款原文表 |
| `entries` / `finalize` | `draft_rule` / `finalize_ruleset` | `entries[]`（`rid`,`title`,`level`,`status`） | 候选条目/定稿表 |
| `findings` | `check_conflicts` | `findings[]`（`kind`,`severity`,`entry_ids`,`message`） | 校核结果表 |
| `clarify` | `ask_human` | `card{id,title,intro,questions[]}` | 澄清卡片（见下） |

### `clarify.card.questions[]`
```json
{
  "qid": "Q-xxx", "key": "max_altitude_m", "text": "运行高度取多少？",
  "options": ["100 米", "120 米"],
  "recommended": "100 米",
  "recommended_auto": false,
  "reason": "条款未给具体值，取保守值"
}
```
约定：

- `options` 至少 2 项；
- `recommended` **一定存在且取自 options**，前端据此预勾选；
- `recommended_auto=true` 表示这是系统兜底（模型没给或给的值不在选项内），
  界面标「默认」而不是「推荐」；
- 前端提供 `✓ 采纳推荐并提交`，直接把这些值作为答复回传。

## 请求体

### `POST /api/chat`
```json
{"session_id": "S-xxxx | null", "message": "城区河道巡检，高度 100 米，超视距", "role": "operator"}
```

### `POST /api/answer`
```json
{"session_id": "S-xxxx", "answers": [{"qid": "Q-xxx", "value": "100 米"}]}
```
`value` 是**人已确认的结论**，写回场景要素并继续下一轮。空 `answers` → 400。

### `PATCH /api/session/{sid}`
```json
{"name": "低空巡检场景A"}
```
空名 → 400，会话不存在 → 404。名称会写进系统提示词，前后端必须一致。
