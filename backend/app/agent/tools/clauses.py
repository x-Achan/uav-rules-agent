"""检索类工具：search_clauses / get_clause。

证据等级由确定性规则判定，不由模型自评（SRS 4.3.1 第 4 条：
条款提到相关主题不代表已覆盖对应要素）。
"""

from __future__ import annotations

from tau_agent import AgentTool, AgentToolResult

from app.agent.tools._shared import as_list, as_str, fail, ok
from app.domain import LEVEL_LABEL, Evidence
from app.retrieval.base import EvidenceRetriever
from app.store import Session, new_id


def grade_hit(score: float, tags: list[str]) -> str:
    """证据分级（确定性）。

    A：高相关且非原则性表述，条款可直接支撑结论；
    B：中等相关，需要与其他条款组合；
    C：仅原则性表述或弱相关——不能当作阈值依据，只能支撑义务存在；
    D：无命中（不产生证据）。
    """
    if "原则性" in tags:
        return "C"
    if score >= 1.6:
        return "A"
    if score >= 0.9:
        return "B"
    return "C"


def build_search_clauses(session: Session, retriever: EvidenceRetriever) -> AgentTool:
    async def run(tool_call_id, arguments, signal=None, on_update=None) -> AgentToolResult:
        query = as_str(arguments, "query").strip()
        top_k = int(arguments.get("top_k") or 8)
        tags = [str(t) for t in as_list(arguments, "tags")]
        if not query:
            return fail("检索语句为空，请给出要检索的条件或要求主题。")

        hits = await retriever.search(query, top_k=top_k, tags=tags or None)
        if not hits:
            # 关键语义：检索为空 ≠ 规范不存在该项要求（SRS 4.3.1 第 7 条）
            return ok(
                "未检索到可用条款。注意：这只能说明本次检索范围内没有依据，"
                "不得据此判定「规范不存在该要求」，应转为待确认问题。",
                ui={"type": "search", "query": query, "hits": [], "note": "检索为空"},
            )

        rows = []
        for h in hits:
            eid = new_id("EV")
            level = grade_hit(h.score, h.clause.tags)
            session.evidences[eid] = Evidence(
                eid=eid, clause_id=h.clause.cid,
                quote=h.clause.text[:120], level=level, score=h.score,
                reason=f"命中 {len(h.matched)} 个词元；{LEVEL_LABEL[level]}",
            )
            rows.append({
                "evidence_id": eid, "clause_id": h.clause.cid,
                "article_no": h.clause.article_no, "title": h.clause.title,
                "level": level, "score": h.score,
            })

        text = "检索结果（evidence_id | 条款 | 等级）：\n" + "\n".join(
            f"{r['evidence_id']} | {r['clause_id']} {r['article_no']} {r['title']} | {r['level']}"
            for r in rows
        )
        text += "\n\n等级说明：A 可直接支撑；B 需组合；C 仅为原则性依据，不能当阈值使用。"
        return ok(text, ui={"type": "search", "query": query, "hits": rows})

    return AgentTool(
        name="search_clauses",
        label="检索条款",
        description=(
            "在规章条款库中检索与运行条件相关的条款，返回带 evidence_id 的证据。"
            "当需要为某条规则寻找依据时调用。检索为空不代表规范无此要求。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "检索语句，写清条件与要回答的问题"},
                "top_k": {"type": "integer", "description": "返回条数，默认 8"},
                "tags": {"type": "array", "items": {"type": "string"},
                         "description": "可选标签过滤，如 间隔/夜间/人口密集"},
            },
            "required": ["query"],
        },
        execute_fn=run,
    )


def build_get_clause(session: Session, retriever: EvidenceRetriever) -> AgentTool:
    async def run(tool_call_id, arguments, signal=None, on_update=None) -> AgentToolResult:
        cid = as_str(arguments, "clause_id").strip()
        if not cid:
            return fail("缺少 clause_id。")
        clause = await retriever.get(cid)
        if clause is None:
            return fail(f"条款 {cid} 不存在。只能引用检索结果中出现的条号。")
        return ok(
            f"{clause.cid} {clause.article_no}《{clause.title}》\n{clause.text}\n"
            f"（来源：{clause.source}；生效：{clause.effective_from or '未标注'}）",
            ui={"type": "clause", "clause": clause.model_dump()},
        )

    return AgentTool(
        name="get_clause",
        label="回读条款",
        description="按条号回读条款全文，用于核对原文、确认适用范围与例外。只能引用已检索到的条号。",
        parameters={
            "type": "object",
            "properties": {"clause_id": {"type": "string", "description": "条号，如 CAAC-16"}},
            "required": ["clause_id"],
        },
        execute_fn=run,
    )
