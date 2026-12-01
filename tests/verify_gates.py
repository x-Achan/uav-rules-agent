"""门禁与校核的确定性验证（不依赖模型）。

技术路线 M3 的要求：注入已知冲突样本，检出率必须 100%；
门禁必须拦得住，且拦截理由要说清。
"""

from __future__ import annotations

import asyncio

from tau_agent.messages import ToolCall

from app.agent.guards import make_guard
from app.agent.tools import build_all_tools
from app.retrieval.stub import get_retriever
from app.store import Session, init_db, new_id

PASS, FAIL = 0, 0


def check(name: str, cond: bool, extra: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        print(f"  FAIL  {name}  <<< {extra}")


async def call(tools: dict, name: str, args: dict):
    return await tools[name].execute("t-1", args)


async def main() -> None:
    init_db()
    s = Session(new_id("T"), name="门禁测试")
    tools = {t.name: t for t in build_all_tools(s, get_retriever())}
    guard = make_guard(s)

    print("\n[1] 证据约束门禁")
    b, why = await guard(ToolCall(id="a", name="draft_rule",
                                  arguments={"title": "x", "statement": "y", "evidence_ids": []}))
    check("无 evidence_ids 被拦", b and "证据" in (why or ""), why or "")

    b, why = await guard(ToolCall(id="b", name="draft_rule",
                                  arguments={"title": "x", "statement": "y",
                                             "evidence_ids": ["EV-fake"]}))
    check("引用不存在的证据被拦", b and "不存在" in (why or ""), why or "")

    print("\n[2] 检索与证据分级")
    r = await call(tools, "search_clauses", {"query": "人口密集区上空 最小间隔 高度限制", "top_k": 6})
    ui = (r.details or {}).get("ui") or {}
    hits = ui.get("hits") or []
    check("检索返回带证据的命中", len(hits) >= 2, f"hits={len(hits)}")
    check("证据带等级", all(h.get("level") in "ABCD" for h in hits))
    eid_a = next((h["evidence_id"] for h in hits if h["level"] == "A"), None)
    check("存在 A 级证据", bool(eid_a))

    r2 = await call(tools, "search_clauses", {"query": "量子纠缠 星际航行 曲率引擎"})
    ui2 = (r2.details or {}).get("ui") or {}
    check("无关查询返回空且不谎报", ui2.get("hits") == [], str(ui2)[:80])
    check("空检索提示不等于规范无要求", "不得据此判定" in r2.text or "不等于" in r2.text, r2.text[:60])

    print("\n[3] 回读门禁")
    b, why = await guard(ToolCall(id="c", name="get_clause", arguments={"clause_id": "FAA-107.13"}))
    check("未检索过的条号被拦", b, why or "")

    print("\n[4] 正常起草与等级继承")
    if eid_a:
        r3 = await call(tools, "draft_rule", {
            "title": "间隔｜人口密集区应保持最小间隔",
            "statement": "人口密集区上空运行应保持规定最小间隔",
            "condition": "人口密集区上空",
            "action": "保持不低于规定值的间隔",
            "params": {"最小间隔": "30m"},
            "evidence_ids": [eid_a],
        })
        check("有证据起草成功", not (r3.details or {}).get("error"), r3.text[:60])
        entry = list(s.entries.values())[0]
        check("条目等级由证据决定", entry.level in "ABC", entry.level)

    print("\n[5] 冲突检出（确定性）")
    # 同一适用条件下给出不同参数值，应被检出
    if eid_a:
        await call(tools, "draft_rule", {
            "title": "间隔｜人口密集区应保持最小间隔（二稿）",
            "statement": "人口密集区上空运行应保持规定最小间隔",
            "condition": "人口密集区上空",
            "action": "保持不低于规定值的间隔",
            "params": {"最小间隔": "50m"},
            "evidence_ids": [eid_a],
        })
        # 同一 params key 不同值 + 相同 condition
        for e in s.entries.values():
            e.condition = "人口密集区上空"
        r4 = await call(tools, "check_conflicts", {})
        blocks = [f for f in s.findings if f.severity == "block"]
        check("参数取值冲突被检出", len(blocks) >= 1,
              "; ".join(f.message for f in s.findings)[:100])
        check("冲突阻止条目置为已校核",
              all(e.status == "draft" for e in s.entries.values()),
              str([e.status for e in s.entries.values()]))

    print("\n[6] 定稿门禁")
    b, why = await guard(ToolCall(id="d", name="finalize_ruleset", arguments={}))
    check("有阻断项时定稿被拦", b, why or "")

    print("\n[7] 人审暂停闸")
    r5 = await call(tools, "ask_human", {
        "title": "确认间隔取值", "intro": "条款未给出具体阈值",
        "questions": [{"key": "max_altitude_m", "text": "运行高度取多少？",
                       "options": ["100m", "120m"], "recommended": "100m"},
                      # 没给 recommended：应回退到第一个选项并标记 auto，保证前端可一键提交
                      {"key": "operation_mode", "text": "运行方式？",
                       "options": ["超视距", "视距内"], }],
    })
    check("ask_human 触发暂停", s.paused is True)
    card_qs = ((r5.details or {}).get("ui") or {}).get("card", {}).get("questions", [])
    recs = [(q.get("recommended"), q.get("recommended_auto")) for q in card_qs]
    check("每题都带预选推荐值", bool(recs) and all(r[0] for r in recs), str(recs))
    check("缺推荐时回退首项并标记 auto", any(r[1] for r in recs), str(recs))
    b, why = await guard(ToolCall(id="e", name="search_clauses", arguments={"query": "继续检索其他条款"}))
    check("暂停后后续工具被拦", b, why or "")

    print(f"\n结果：{PASS} 通过，{FAIL} 失败")


if __name__ == "__main__":
    asyncio.run(main())
