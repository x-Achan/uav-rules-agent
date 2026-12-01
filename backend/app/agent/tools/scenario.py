"""场景与协作类工具：upsert_scenario / ask_human。

ask_human 用 terminate 收尾，实现「挂起」：进程可以退出，
用户答复作为下一轮 prompt 续跑（messages 由 JSONL 持久化）。
"""

from __future__ import annotations

from datetime import datetime

from tau_agent import AgentTool, AgentToolResult

from app.agent.tools._shared import as_list, as_str, fail, ok
from app.domain import FIELD_BY_KEY, SCENARIO_FIELDS, ElementValue, Question
from app.store import Session, new_id

_VALID_SOURCES = {"user", "document", "clause", "inferred", "assumption"}


def build_upsert_scenario(session: Session) -> AgentTool:
    async def run(tool_call_id, arguments, signal=None, on_update=None) -> AgentToolResult:
        items = as_list(arguments, "elements")
        if not items:
            return fail("elements 为空，请给出至少一项场景要素。")

        written, rejected = [], []
        for it in items:
            if not isinstance(it, dict):
                continue
            key = str(it.get("key", "")).strip()
            value = it.get("value")
            if key not in FIELD_BY_KEY:
                rejected.append(key or "(空)")
                continue
            src = str(it.get("source") or "user")
            if src not in _VALID_SOURCES:
                src = "user"
            ev = ElementValue(
                key=key,
                value=None if value is None else str(value),
                unit=it.get("unit"),
                source=src,  # type: ignore[arg-type]
                confirmed=bool(it.get("confirmed", False)),
                evidence_ids=[str(x) for x in as_list(it, "evidence_ids")],
            )
            old = session.elements.get(key)
            if old and old.question_id:
                ev.question_id = old.question_id
            session.elements[key] = ev
            written.append(f"{FIELD_BY_KEY[key].label}={ev.value}")

        missing = [f"{(e.key, e.label)[1]}" for e in SCENARIO_FIELDS
                   if e.required and not (session.elements.get(e.key) and session.elements.get(e.key).value)]
        text = f"已写入 {len(written)} 项：{'、'.join(written)}。\n"
        if rejected:
            text += f"字段名无效被拒：{'、'.join(rejected)}。\n"
        text += f"当前缺失 {len(missing)} 项：{'、'.join(missing) or '无'}。"
        if missing:
            text += "\n缺失项必须通过 ask_human 向用户确认，不得自行推断。"

        return ok(text, ui={"type": "scenario", "payload": session.payload()})

    return AgentTool(
        name="upsert_scenario",
        label="写入场景要素",
        description=(
            "写入或更新场景要素。每个要素须标注来源（user=用户原话，clause=条款要求，"
            "inferred=推导，assumption=假设）与是否经用户确认。返回当前缺失清单。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "elements": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "key": {"type": "string", "description": "字段名，如 max_altitude_m"},
                            "value": {"type": "string"},
                            "unit": {"type": "string"},
                            "source": {"type": "string",
                                       "enum": ["user", "document", "clause", "inferred", "assumption"]},
                            "confirmed": {"type": "boolean"},
                            "evidence_ids": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": ["key"],
                    },
                }
            },
            "required": ["elements"],
        },
        execute_fn=run,
    )


def build_ask_human(session: Session) -> AgentTool:
    async def run(tool_call_id, arguments, signal=None, on_update=None) -> AgentToolResult:
        title = as_str(arguments, "title") or "需要您确认"
        intro = as_str(arguments, "intro")
        raw = as_list(arguments, "questions")
        if not raw:
            return fail("questions 为空。")

        qs, payload_qs = [], []
        for item in raw:
            if not isinstance(item, dict):
                continue
            qid = new_id("Q")
            opts = [str(o) for o in as_list(item, "options")]
            rec = str(item.get("recommended", "") or "").strip()
            auto = False
            # 每题都要有可预勾选的推荐项：模型给的值不在选项内、或干脆没给，都退回第一个选项，
            # 并在 payload 里标记 auto，前端据此显示「默认」而不是「推荐」。
            if opts:
                if rec and rec in opts:
                    auto = False
                else:
                    rec, auto = opts[0], True
            q = Question(
                qid=qid,
                key=str(item.get("key", "general")),
                text=str(item.get("text", "")).strip() or "请确认该要素取值",
                options=opts,
                recommended=(rec or None),
                reason=str(item.get("reason", "")),
                status="open",
                asked_at=datetime.now().strftime("%H:%M"),
            )
            session.questions[qid] = q
            el = session.elements.get(q.key)
            if el:
                el.question_id = qid
            qs.append(q)
            payload_qs.append({
                "qid": qid, "key": q.key, "text": q.text,
                "options": q.options, "recommended": q.recommended,
                "recommended_auto": auto, "reason": q.reason,
            })

        session.save()
        session.paused = True
        card = {
            "type": "clarify",
            "card": {
                "id": new_id("CARD"),
                "title": title,
                "intro": intro,
                "questions": payload_qs,
            },
        }
        text = (
            f"已向用户提出 {len(qs)} 个待确认问题，本轮到此为止。"
            "用户答复后将继续。不要自行假设答案。"
        )
        return ok(text, card, terminate=True)

    return AgentTool(
        name="ask_human",
        label="向用户确认",
        description=(
            "当场景要素缺失、条款未覆盖、或存在需要人工裁决的研究选择时，向用户提问并暂停。"
            "每题必须给 options 与 recommended（recommended 取自 options，会被预勾选，用户可一键提交）。"
            "调用后本轮结束，等待用户答复。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "intro": {"type": "string", "description": "说明为什么必须由人确认"},
                "questions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "key": {"type": "string", "description": "对应场景字段名"},
                            "text": {"type": "string"},
                            "options": {"type": "array", "items": {"type": "string"},
                                        "description": "可选项，至少 2 项"},
                            "recommended": {
                                "type": "string",
                                "description": "推荐项，必须是 options 中的一项；前端会预选，用户可一键提交",
                            },
                            "reason": {"type": "string", "description": "为什么推荐它；无依据时说明依据不足"},
                        },
                        "required": ["key", "text", "options", "recommended"],
                    },
                },
            },
            "required": ["questions"],
        },
        execute_fn=run,
    )
