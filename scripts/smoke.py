"""端到端冒烟测试：真调 DeepSeek，走完整条挖掘链路。

用法：python scripts/smoke.py "场景描述"
"""

from __future__ import annotations

import json
import sys

import httpx

BASE = "http://127.0.0.1:8770"


def stream(path: str, body: dict, verbose: bool = True) -> dict:
    """读一次 SSE，返回汇总结果。"""
    text, tools, ui, err, sid = "", [], None, None, None
    done = None
    with httpx.stream("POST", BASE + path, json=body, timeout=300) as r:
        event = ""
        for line in r.iter_lines():
            if line.startswith("event: "):
                event = line[7:].strip()
            elif line.startswith("data: "):
                data = json.loads(line[6:])
                if event == "meta":
                    sid = data.get("session_id")
                elif event == "text":
                    text = data.get("text", "")
                elif event == "tool_start":
                    tools.append(data)
                    if verbose:
                        print(f"  → {data['label']}({data['name']}) {json.dumps(data.get('args', {}), ensure_ascii=False)[:120]}")
                elif event == "tool_end":
                    if verbose:
                        mark = "✓" if data.get("ok") else "✗"
                        print(f"  {mark} {data['label']}: {data.get('summary','')[:160]}")
                    if data.get("ui"):
                        ui = data["ui"]
                elif event == "error":
                    err = data.get("message")
                    print(f"  ! ERROR {err}")
                elif event == "done":
                    done = data
                    if verbose:
                        p = data["payload"]
                        print(f"  要素 {p['filled']}/{p['total']}  候选 {len(p['entries'])}  证据 {len(p['evidences'])}")
    return {"sid": sid, "text": text, "ui": ui, "error": err, "done": done}


def main() -> None:
    msg = sys.argv[1] if len(sys.argv) > 1 else (
        "某型四旋翼无人机，最大起飞重量 4.5 公斤，在城区河道执行巡检任务，"
        "飞行高度 100 米，白天运行，超视距飞行，航线穿越两处人口密集区。"
    )
    print(f"[用户] {msg}\n")
    res = stream("/api/chat", {"message": msg})
    print(f"\n[助手] {res['text'][:800]}")

    rounds = 0
    while res["ui"] and res["ui"].get("type") == "clarify" and rounds < 4:
        rounds += 1
        card = res["ui"]["card"]
        answers = []
        for q in card["questions"]:
            val = q.get("recommended") or (q["options"][0] if q.get("options") else "")
            if not val:
                val = "暂按不适用处理"
            print(f"  [答复] {q['text'][:50]} -> {val}")
            answers.append({"qid": q["qid"], "value": val})
        print()
        res = stream("/api/answer", {"session_id": res["sid"], "answers": answers})
        print(f"\n[助手] {res['text'][:800]}")

    print(f"\n会话 {res['sid']}，结束。")


if __name__ == "__main__":
    main()
