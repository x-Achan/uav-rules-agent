"""FastAPI 入口：SSE 桥 + 会话管理 + 静态页面。

事件翻译约定（tau 的 10 种事件 → 前端协议）：
  message_update        -> text       {text}          （累积全文，前端覆盖式更新）
  tool_execution_start  -> tool_start {name,label,args}
  tool_execution_end    -> tool_end   {name,ok,summary,ui}
  agent_end             -> done       {payload,doc}
  ask_human 的 details.ui -> clarify 卡片随 tool_end 一起下发
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import TypeAdapter
from tau_agent.messages import AgentMessage

from app.agent.factory import build_harness
from app.config import SESSION_DIR, WEB_DIR
from app.domain import FIELD_BY_KEY
from app.retrieval.stub import get_retriever
from app.store import Session, init_db, list_sessions, new_id

_MSG_ADAPTER = TypeAdapter(AgentMessage)
_TOOL_LABELS = {
    "upsert_scenario": "写入场景要素",
    "search_clauses": "检索条款",
    "get_clause": "回读条款",
    "draft_rule": "起草条目",
    "check_conflicts": "一致性校核",
    "ask_human": "向您确认",
    "finalize_ruleset": "定稿规则集",
}


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="低空数字飞行规则挖掘 · Web Agent", lifespan=lifespan)


@app.middleware("http")
async def no_cache_frontend(request, call_next):
    """前端是纯静态、无构建链：改了文件必须刷新即生效，故一律要求重新校验。

    不做强缓存（max-age），浏览器每次带 ETag 回源，命中则 304，代价可忽略；
    避免出现「代码已改、页面还是旧脚本」的假象。
    """
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.startswith(("/assets/", "/static/")):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response



def _msg_path(sid: str):
    return SESSION_DIR / f"{sid}.messages.json"


def save_messages(sid: str, messages) -> None:
    try:
        data = [m.model_dump(mode="json") for m in messages]
        _msg_path(sid).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def load_messages(sid: str):
    p = _msg_path(sid)
    if not p.exists():
        return []
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        return [_MSG_ADAPTER.validate_python(x) for x in raw]
    except Exception:
        return []


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _tool_summary(result) -> str:
    text = getattr(result, "text", "") or ""
    return text[:600]


async def _run_stream(session: Session, user_text: str) -> AsyncIterator[str]:
    session.paused = False
    harness, provider = build_harness(session)
    history = load_messages(session.id)
    if history:
        harness.replace_messages(history)

    yield sse("meta", {"session_id": session.id, "model": "deepseek-chat"})

    try:
        async for ev in harness.prompt(user_text):
            etype = getattr(ev, "type", "")
            if etype == "message_update":
                msg = getattr(ev, "message", None)
                if getattr(msg, "role", "") == "assistant":
                    yield sse("text", {"text": getattr(msg, "text", "")})
            elif etype == "tool_execution_start":
                name = getattr(ev, "tool_name", "")
                yield sse("tool_start", {
                    "name": name,
                    "label": _TOOL_LABELS.get(name, name),
                    "args": getattr(ev, "args", {}) or {},
                })
            elif etype == "tool_execution_end":
                name = getattr(ev, "tool_name", "")
                result = getattr(ev, "result", None)
                details = getattr(result, "details", None) or {}
                ui = details.get("ui") if isinstance(details, dict) else None
                yield sse("tool_end", {
                    "name": name,
                    "label": _TOOL_LABELS.get(name, name),
                    "ok": not getattr(ev, "is_error", False),
                    "summary": _tool_summary(result),
                    "ui": ui,
                })
            elif etype == "agent_end":
                continue
    except Exception as exc:  # 模型/网络故障要让前端看见，不能静默
        session.save()
        save_messages(session.id, harness.messages)
        yield sse("error", {"message": f"{type(exc).__name__}: {exc}"})
        try:
            await provider.aclose()
        except Exception:
            pass
        return

    session.save()
    save_messages(session.id, harness.messages)
    try:
        await provider.aclose()
    except Exception:
        pass

    yield sse("done", {
        "payload": session.payload(),
        "doc": session.doc() if session.entries else None,
    })


@app.post("/api/chat")
async def chat(body: dict):
    text = (body.get("message") or "").strip()
    if not text:
        raise HTTPException(400, "message 不能为空")
    sid = body.get("session_id")
    session = Session.load(sid) if sid else None
    if session is None:
        session = Session(new_id("S"), name=text[:16] or "未命名研究")
    if session.name == "未命名研究":
        session.name = text[:16]
    session.save()
    return StreamingResponse(
        _run_stream(session, text),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/answer")
async def answer(body: dict):
    """用户答复人审问题：写回场景要素，问题置 answered，再续跑一轮。"""
    sid = body.get("session_id") or ""
    session = Session.load(sid)
    if session is None:
        raise HTTPException(404, "会话不存在")
    answers = body.get("answers") or []
    if not answers:
        raise HTTPException(400, "answers 不能为空")

    lines = []
    for a in answers:
        qid = a.get("qid")
        value = (a.get("value") or "").strip()
        q = session.questions.get(qid)
        if not q or not value:
            continue
        q.status = "answered"
        q.answer = value
        el = session.elements.get(q.key)
        if el:
            el.value = value
            el.source = "user"
            el.confirmed = True
            el.question_id = None
        else:
            from app.domain import ElementValue
            session.elements[q.key] = ElementValue(
                key=q.key, value=value, source="user", confirmed=True)
        label = FIELD_BY_KEY.get(q.key).label if q.key in FIELD_BY_KEY else q.key
        lines.append(f"{label}：{value}")
    session.save()

    prompt_text = "以下是用户对上述问题的答复，请据此继续：\n" + "\n".join(lines)
    return StreamingResponse(
        _run_stream(session, prompt_text),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/sessions")
async def sessions():
    return {"sessions": list_sessions()}


@app.post("/api/sessions")
async def create_session(body: dict | None = None):
    name = ((body or {}).get("name") or "未命名研究").strip()
    s = Session(new_id("S"), name=name)
    s.save()
    save_messages(s.id, [])
    return {"session_id": s.id, "name": s.name}


@app.get("/api/session/{sid}")
async def get_session(sid: str):
    s = Session.load(sid)
    if s is None:
        raise HTTPException(404, "会话不存在")
    return {"payload": s.payload(), "doc": s.doc()}


@app.patch("/api/session/{sid}")
async def rename_session(sid: str, body: dict):
    """会话重命名：后端名会进入系统提示，需与前端显示保持一致。"""
    s = Session.load(sid)
    if s is None:
        raise HTTPException(404, "会话不存在")
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "name 不能为空")
    s.name = name[:60]
    s.save()
    return {"session_id": s.id, "name": s.name}


@app.get("/api/clauses")
async def clauses():
    r = get_retriever()
    out = []
    for cid in r.all_ids():
        c = await r.get(cid)
        if c:
            out.append(c.model_dump())
    return {"clauses": out}


@app.get("/api/health")
async def health():
    from app.config import API_KEY
    return {"ok": True, "model": "deepseek-chat", "key_configured": bool(API_KEY)}


@app.get("/")
async def index():
    f = WEB_DIR / "index.html"
    if not f.exists():
        return JSONResponse({"error": "frontend/index.html 不存在"}, status_code=500)
    return FileResponse(f)


def mount_static() -> None:
    """托管前端静态资源。

    /  -> frontend/index.html
    /assets/*  -> frontend/assets/*（index.html 里用相对路径 assets/xxx 引用）
    /static/*  -> frontend/*（兼容旧引用）
    """
    from fastapi.staticfiles import StaticFiles
    if (WEB_DIR / "assets").exists():
        app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")
    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
