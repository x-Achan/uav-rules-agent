"""门禁：挂在 before_tool_call 上，在工具执行之前拦截。

注意 tau 的返回约定是 (blocked, reason)：
  (False, None)  放行
  (True,  reason) 拦截，reason 会作为工具错误回给模型

这是本项目最硬的一层——不依赖模型自觉，模型没有绕过路径。
对应技术路线的三道门禁：证据约束、D 级转 Q、准入三查。
"""

from __future__ import annotations

from tau_agent.messages import ToolCall

from app.store import Session


def make_guard(session: Session):
    async def guard(call: ToolCall) -> tuple[bool, str | None]:
        args = call.arguments or {}

        # 已向用户提问：本轮必须停住，不允许模型在同一批里继续动作
        if getattr(session, "paused", False):
            return True, (
                "本轮已向用户提出确认问题并暂停。请等待用户答复，不要再调用任何工具。"
            )

        if call.name == "draft_rule":
            eids = args.get("evidence_ids") or []
            if not isinstance(eids, list) or not eids:
                return True, (
                    "门禁拦截：起草条目必须绑定证据。请先调用 search_clauses 取得 evidence_id；"
                    "若检索为空，应调用 ask_human 转为人审问题，而不是先写条目。"
                )
            unknown = [str(e) for e in eids if str(e) not in session.evidences]
            if unknown:
                return True, (
                    f"门禁拦截：证据 {unknown} 不存在于本会话。"
                    "只能引用 search_clauses 返回的 evidence_id。"
                )
            levels = [session.evidences[str(e)].level for e in eids]
            if all(lv == "D" for lv in levels):
                return True, (
                    "门禁拦截：全部证据为 D 级（无依据）。"
                    "请改用 ask_human 把该结论转为待确认问题。"
                )

        elif call.name == "get_clause":
            cid = str(args.get("clause_id") or "")
            known = {e.clause_id for e in session.evidences.values()}
            if cid and cid not in known:
                return True, (
                    f"门禁拦截：条款 {cid} 不在本会话的检索结果中。"
                    "请先 search_clauses，再回读。"
                )

        elif call.name == "finalize_ruleset":
            if session.open_questions:
                return True, (
                    f"门禁拦截：仍有 {len(session.open_questions)} 个待确认问题未答复，"
                    "不得定稿。请等待用户答复。"
                )
            blocks = [f for f in session.findings if f.severity == "block"]
            if blocks:
                return True, (
                    f"门禁拦截：存在阻断级校核问题（{blocks[0].message}），"
                    "须先修订或经人审裁决。"
                )
            if not session.entries:
                return True, "门禁拦截：尚无候选条目，无法定稿。"

        elif call.name == "search_clauses":
            q = str(args.get("query") or "").strip()
            if len(q) < 4:
                return True, "门禁拦截：检索语句过短。请写清条件与要回答的问题。"

        return False, None

    return guard
