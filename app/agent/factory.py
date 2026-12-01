"""Harness 装配：把 tau 的 AgentHarness 接到 DeepSeek 与领域工具上。"""

from __future__ import annotations

from tau_agent import AgentHarness, AgentHarnessConfig
from tau_ai.env import OpenAICompatibleConfig
from tau_ai.openai_compatible import OpenAICompatibleProvider

from app.agent.guards import make_guard
from app.agent.prompt import build_system_prompt
from app.agent.tools import build_all_tools
from app.config import API_KEY, BASE_URL, MAX_TURNS, MODEL
from app.retrieval.stub import get_retriever
from app.store import Session


def make_provider() -> OpenAICompatibleProvider:
    if not API_KEY:
        raise RuntimeError("缺少 DEEPSEEK_API_KEY，请在 .env 中配置。")
    cfg = OpenAICompatibleConfig(
        api_key=API_KEY,
        base_url=f"{BASE_URL.rstrip('/')}/v1",
        timeout_seconds=120.0,
        max_retries=1,
        max_tokens=4096,
        # DeepSeek 走 chat/completions 且使用 max_tokens 字段
        compat={"maxTokensField": "max_tokens"},
        provider_name="DeepSeek",
    )
    return OpenAICompatibleProvider(cfg)


def build_harness(session: Session, provider=None) -> tuple[AgentHarness, object]:
    provider = provider or make_provider()
    harness = AgentHarness(
        AgentHarnessConfig(
            provider=provider,
            model=MODEL,
            system=build_system_prompt(session.name if session.name != "未命名研究" else ""),
            tools=build_all_tools(session, get_retriever()),
            max_turns=MAX_TURNS,
            session_id=session.id,
            before_tool_call=make_guard(session),
        )
    )
    return harness, provider
