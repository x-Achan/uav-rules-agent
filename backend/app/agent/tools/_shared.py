"""工具层共用的小工具。"""

from __future__ import annotations

from typing import Any

from tau_agent import AgentToolResult
from tau_agent.messages import TextContent


def as_str(args: dict, key: str, default: str = "") -> str:
    v = args.get(key)
    return str(v) if v is not None else default


def as_list(args: dict, key: str) -> list:
    v = args.get(key)
    if isinstance(v, list):
        return v
    if v is None:
        return []
    return [v]


def ok(text: str, ui: dict | None = None, *, terminate: bool | None = None) -> AgentToolResult:
    details: dict[str, Any] = {}
    if ui:
        details["ui"] = ui
    return AgentToolResult(
        content=[TextContent(text=text)] if text else [],
        details=details or None,
        terminate=terminate,
    )


def fail(text: str, ui: dict | None = None) -> AgentToolResult:
    details: dict[str, Any] = {"error": True}
    if ui:
        details["ui"] = ui
    return AgentToolResult(content=[TextContent(text=text)], details=details, terminate=True)
