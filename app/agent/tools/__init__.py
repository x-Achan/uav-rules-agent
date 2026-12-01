"""七个领域工具的统一装配。"""

from __future__ import annotations

from tau_agent import AgentTool

from app.agent.tools.clauses import build_get_clause, build_search_clauses
from app.agent.tools.rules import (
    build_check_conflicts,
    build_draft_rule,
    build_finalize_ruleset,
)
from app.agent.tools.scenario import build_ask_human, build_upsert_scenario
from app.retrieval.base import EvidenceRetriever
from app.store import Session


def build_all_tools(session: Session, retriever: EvidenceRetriever) -> list[AgentTool]:
    return [
        build_upsert_scenario(session),
        build_search_clauses(session, retriever),
        build_get_clause(session, retriever),
        build_draft_rule(session),
        build_check_conflicts(session),
        build_ask_human(session),
        build_finalize_ruleset(session),
    ]
