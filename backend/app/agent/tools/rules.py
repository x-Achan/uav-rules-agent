"""规则类工具：draft_rule / check_conflicts / finalize_ruleset。

校核全部是确定性算法，模型只负责解释，不参与裁决（技术路线 M3 明确禁止「用模型自检」）。
"""

from __future__ import annotations

import re

from tau_agent import AgentTool, AgentToolResult

from app.agent.tools._shared import as_list, as_str, fail, ok
from app.domain import CheckFinding, RuleEntry, weakest_level
from app.store import Session, new_id

_NUM = re.compile(r"(\d+(?:\.\d+)?)")


def _num(text: str | None) -> float | None:
    if not text:
        return None
    m = _NUM.search(text)
    return float(m.group(1)) if m else None


def _unit(text: str | None) -> str | None:
    if not text:
        return None
    low = text.lower()
    if "ft" in low or "英尺" in text:
        return "ft"
    if "m" in low or "米" in text:
        return "m"
    return None


def build_draft_rule(session: Session) -> AgentTool:
    async def run(tool_call_id, arguments, signal=None, on_update=None) -> AgentToolResult:
        title = as_str(arguments, "title").strip()
        statement = as_str(arguments, "statement").strip()
        condition = as_str(arguments, "condition").strip()
        action = as_str(arguments, "action").strip()
        params = arguments.get("params") or {}
        if not isinstance(params, dict):
            params = {}
        eids = [str(x) for x in as_list(arguments, "evidence_ids")]

        if not title or not statement:
            return fail("title 与 statement 均不能为空。")
        unknown = [e for e in eids if e not in session.evidences]
        if unknown:
            return fail(f"证据不存在：{'、'.join(unknown)}。只能引用 search_clauses 返回的 evidence_id。")
        if not eids:
            return fail("没有证据不得起草条目。请先 search_clauses 取得证据。")

        levels = [session.evidences[e].level for e in eids]
        level = weakest_level(levels)
        if level == "D":
            return fail("证据等级为 D，不得入库。请补充依据或转为 ask_human。")

        existing = next((r for r in session.entries.values() if r.title == title), None)
        if existing:
            existing.statement = statement
            existing.condition = condition
            existing.action = action
            existing.params = {str(k): str(v) for k, v in params.items()}
            existing.evidence_ids = eids
            existing.level = level
            existing.revision += 1
            entry = existing
            msg = f"已修订条目 {entry.rid}（第 {entry.revision} 版），证据等级 {level}。"
        else:
            entry = RuleEntry(
                rid=new_id("RE"), title=title, statement=statement,
                condition=condition, action=action,
                params={str(k): str(v) for k, v in params.items()},
                evidence_ids=eids, level=level, status="draft",
            )
            session.entries[entry.rid] = entry
            msg = f"已起草条目 {entry.rid}「{title}」，证据等级 {level}。"

        session.save()
        return ok(
            msg + f"\n证据：{'、'.join(f'{e}({session.evidences[e].clause_id})' for e in eids)}",
            ui={"type": "entries", "payload": session.payload()},
        )

    return AgentTool(
        name="draft_rule",
        label="起草候选条目",
        description=(
            "生成一条候选规则条目。必须绑定 search_clauses 返回的 evidence_ids；"
            "条目等级取所有证据中最低的一档。无证据或证据为 D 级会被门禁拦截。"
        ),
        parameters={
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "条目名称，可用「分类｜要点」格式"},
                "statement": {"type": "string", "description": "条文表述"},
                "condition": {"type": "string", "description": "适用条件"},
                "action": {"type": "string", "description": "要求或动作"},
                "params": {"type": "object", "description": "量化参数，如 {最小间隔: '30m'}"},
                "evidence_ids": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["title", "statement", "evidence_ids"],
        },
        execute_fn=run,
    )


def build_check_conflicts(session: Session) -> AgentTool:
    async def run(tool_call_id, arguments, signal=None, on_update=None) -> AgentToolResult:
        entries = list(session.entries.values())
        if not entries:
            return fail("尚无可校核的条目。")

        session.findings.clear()

        def add(kind, severity, msg, rids, cids=None, suggests=""):
            session.findings.append(CheckFinding(
                fid=new_id("CK"), kind=kind, severity=severity,
                entry_ids=rids, clause_ids=cids or [], message=msg, suggests=suggests))

        # 1) 同适用条件下的参数取值冲突
        by_cond: dict[str, list[RuleEntry]] = {}
        for r in entries:
            key = re.sub(r"\s+", "", r.condition)
            if key:
                by_cond.setdefault(key, []).append(r)
        for key, group in by_cond.items():
            if len(group) < 2:
                continue
            for pkey in {k for r in group for k in r.params}:
                vals = {r.params.get(pkey) for r in group if r.params.get(pkey)}
                if len(vals) > 1:
                    add("conflict", "block",
                        f"同一适用条件下「{pkey}」出现多个取值：{'、'.join(sorted(vals))}",
                        [r.rid for r in group],
                        suggests="需人工裁决取值，或拆分为不同子场景")

        # 2) 单位混用
        unit_of: dict[str, set[str]] = {}
        for r in entries:
            for k, v in r.params.items():
                u = _unit(v)
                if u:
                    unit_of.setdefault(k, set()).add(u)
        for k, us in unit_of.items():
            if len(us) > 1:
                add("unit", "warn", f"参数「{k}」在不同条目中单位不一致：{'、'.join(sorted(us))}",
                    [r.rid for r in entries], suggests="统一单位后再比较阈值")

        # 3) 缺动作 / 缺触发的覆盖率问题
        for r in entries:
            if not r.action:
                add("coverage", "warn", f"条目「{r.title}」未给出执行动作", [r.rid],
                    suggests="补充运行措施或说明为纯声明性要求")
            if not r.condition:
                add("coverage", "warn", f"条目「{r.title}」未给出适用条件", [r.rid],
                    suggests="补充触发条件，否则无法判定何时适用")

        # 4) 仅原则性依据
        for r in entries:
            if r.level == "C":
                add("coverage", "warn",
                    f"条目「{r.title}」仅有原则性依据，阈值缺乏直接条款支撑", [r.rid],
                    r.evidence_ids, suggests="阈值须由人工裁决并标注为研究选择")

        # 5) 运行高度与适飞空域条款冲突
        alt = _num(session.element_map().get("max_altitude_m"))
        if alt is not None and alt > 120:
            ref = [r for r in entries if any(
                session.evidences[e].clause_id == "CAAC-16" for e in r.evidence_ids)]
            if ref:
                add("conflict", "block",
                    f"场景高度 {alt:g}m 超过适飞空域 120m 限制（CAAC-16），与条目依据冲突",
                    [r.rid for r in ref], ["CAAC-16"],
                    suggests="申请管制空域许可，或下调运行高度")

        has_block = any(f.severity == "block" for f in session.findings)
        for r in entries:
            r.status = "draft" if has_block else "checked"
        session.save()

        if not session.findings:
            text = "校核通过：未发现冲突、单位问题或覆盖缺口。"
        else:
            text = "校核结论：\n" + "\n".join(
                f"[{f.severity}] {f.kind}: {f.message}" for f in session.findings)
            if has_block:
                text += "\n存在阻断项，条目不得定稿。"
        return ok(text, ui={"type": "findings", "payload": session.payload()})

    return AgentTool(
        name="check_conflicts",
        label="一致性校核",
        description=(
            "对全部候选条目执行确定性校核：参数冲突、单位混用、缺条件/缺动作、"
            "仅有原则性依据、与场景参数冲突。返回阻断与告警清单。"
        ),
        parameters={"type": "object", "properties": {}},
        execute_fn=run,
    )


def build_finalize_ruleset(session: Session) -> AgentTool:
    async def run(tool_call_id, arguments, signal=None, on_update=None) -> AgentToolResult:
        name = as_str(arguments, "name") or session.name
        if not session.entries:
            return fail("没有可定稿的条目。")
        if session.open_questions:
            return fail(f"仍有 {len(session.open_questions)} 个待确认问题，不能定稿。")
        blocks = [f for f in session.findings if f.severity == "block"]
        if blocks:
            return fail(f"存在 {len(blocks)} 个阻断项，不能定稿：{blocks[0].message}")

        for r in session.entries.values():
            r.status = "final"
        session.stage = "finalized"
        session.name = name
        session.save()
        return ok(
            f"已定稿规则集「{name}」，共 {len(session.entries)} 条，全部条目已标记 final。",
            ui={"type": "finalize", "payload": session.payload(), "doc": session.doc()},
        )

    return AgentTool(
        name="finalize_ruleset",
        label="定稿规则集",
        description="把当前全部候选条目固化为规则集。存在待确认问题或阻断项时会被门禁拦截。",
        parameters={
            "type": "object",
            "properties": {"name": {"type": "string", "description": "规则集名称"}},
        },
        execute_fn=run,
    )
