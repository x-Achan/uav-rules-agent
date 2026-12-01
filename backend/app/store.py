"""业务状态持久化（SQLite）。

分工：对话轨迹由 tau 的 JsonlSessionStorage 负责（可续跑、可分支）；
场景要素、问题、证据、候选条目、校核结论属于业务实体，落在 SQLite。
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from app.config import DB_PATH
from app.domain import (
    LEVEL_ORDER,
    CheckFinding,
    ElementValue,
    Evidence,
    Question,
    RuleEntry,
    weakest_level,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions(
  id TEXT PRIMARY KEY, name TEXT, stage TEXT DEFAULT 'idle',
  org_id TEXT, user_id TEXT,
  created_at TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS elements(
  session_id TEXT, key TEXT, value TEXT, unit TEXT, source TEXT,
  confirmed INTEGER, evidence_ids TEXT, question_id TEXT,
  PRIMARY KEY(session_id, key)
);
CREATE TABLE IF NOT EXISTS questions(
  qid TEXT PRIMARY KEY, session_id TEXT, key TEXT, text TEXT, options TEXT,
  recommended TEXT, reason TEXT, status TEXT, answer TEXT, asked_at TEXT
);
CREATE TABLE IF NOT EXISTS evidences(
  eid TEXT PRIMARY KEY, session_id TEXT, clause_id TEXT, quote TEXT,
  level TEXT, score REAL, reason TEXT
);
CREATE TABLE IF NOT EXISTS entries(
  rid TEXT PRIMARY KEY, session_id TEXT, title TEXT, statement TEXT,
  condition TEXT, action TEXT, params TEXT, evidence_ids TEXT,
  level TEXT, status TEXT, revision INTEGER
);
CREATE TABLE IF NOT EXISTS findings(
  fid TEXT PRIMARY KEY, session_id TEXT, kind TEXT, severity TEXT,
  entry_ids TEXT, clause_ids TEXT, message TEXT, suggests TEXT
);
CREATE INDEX IF NOT EXISTS idx_elements_s ON elements(session_id);
CREATE INDEX IF NOT EXISTS idx_questions_s ON questions(session_id);
CREATE INDEX IF NOT EXISTS idx_evidences_s ON evidences(session_id);
CREATE INDEX IF NOT EXISTS idx_entries_s ON entries(session_id);
"""


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


class Session:
    """一次挖掘任务的完整业务状态。"""

    def __init__(self, sid: str, name: str = "未命名研究", org_id: str = "org-demo",
                 user_id: str = "user-demo") -> None:
        self.id = sid
        self.name = name
        self.org_id = org_id
        self.user_id = user_id
        self.stage = "idle"
        self.elements: dict[str, ElementValue] = {}
        self.questions: dict[str, Question] = {}
        self.evidences: dict[str, Evidence] = {}
        self.entries: dict[str, RuleEntry] = {}
        self.findings: list[CheckFinding] = []
        self.frozen_evidence: list[str] = []
        self.paused = False
        self.created_at = _now()
        self.updated_at = _now()

    # ---------- 派生视图 ----------
    @property
    def open_questions(self) -> list[Question]:
        return [q for q in self.questions.values() if q.status == "open"]

    @property
    def filled_count(self) -> int:
        return sum(1 for e in self.elements.values() if e.value)

    def element_map(self) -> dict[str, str]:
        return {k: (e.value or "") for k, e in self.elements.items()}

    def entry_level(self, entry: RuleEntry) -> str:
        levels = [self.evidences[e].level for e in entry.evidence_ids if e in self.evidences]
        return weakest_level(levels)

    # ---------- 持久化 ----------
    def save(self) -> None:
        self.updated_at = _now()
        with connect() as conn:
            conn.execute(
                "INSERT INTO sessions(id,name,stage,org_id,user_id,created_at,updated_at)"
                " VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET"
                " name=excluded.name, stage=excluded.stage, updated_at=excluded.updated_at",
                (self.id, self.name, self.stage, self.org_id, self.user_id,
                 self.created_at, self.updated_at),
            )
            for table in ("elements", "questions", "evidences", "entries", "findings"):
                conn.execute(f"DELETE FROM {table} WHERE session_id=?", (self.id,))
            conn.executemany(
                "INSERT INTO elements VALUES(?,?,?,?,?,?,?,?)",
                [(self.id, e.key, e.value, e.unit, e.source, int(e.confirmed),
                  json.dumps(e.evidence_ids, ensure_ascii=False), e.question_id)
                 for e in self.elements.values()],
            )
            conn.executemany(
                "INSERT INTO questions VALUES(?,?,?,?,?,?,?,?,?,?)",
                [(q.qid, self.id, q.key, q.text, json.dumps(q.options, ensure_ascii=False),
                  q.recommended, q.reason, q.status, q.answer, q.asked_at)
                 for q in self.questions.values()],
            )
            conn.executemany(
                "INSERT INTO evidences VALUES(?,?,?,?,?,?,?)",
                [(e.eid, self.id, e.clause_id, e.quote, e.level, e.score, e.reason)
                 for e in self.evidences.values()],
            )
            conn.executemany(
                "INSERT INTO entries VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                [(r.rid, self.id, r.title, r.statement, r.condition, r.action,
                  json.dumps(r.params, ensure_ascii=False),
                  json.dumps(r.evidence_ids, ensure_ascii=False),
                  r.level, r.status, r.revision)
                 for r in self.entries.values()],
            )
            conn.executemany(
                "INSERT INTO findings VALUES(?,?,?,?,?,?,?,?)",
                [(f.fid, self.id, f.kind, f.severity,
                  json.dumps(f.entry_ids, ensure_ascii=False),
                  json.dumps(f.clause_ids, ensure_ascii=False), f.message, f.suggests)
                 for f in self.findings],
            )
            conn.commit()

    @classmethod
    def load(cls, sid: str) -> "Session | None":
        with connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
            if not row:
                return None
            s = cls(sid, row["name"], row["org_id"], row["user_id"])
            s.stage = row["stage"]
            s.created_at = row["created_at"]
            s.updated_at = row["updated_at"]
            for r in conn.execute("SELECT * FROM elements WHERE session_id=?", (sid,)):
                s.elements[r["key"]] = ElementValue(
                    key=r["key"], value=r["value"], unit=r["unit"], source=r["source"],
                    confirmed=bool(r["confirmed"]),
                    evidence_ids=json.loads(r["evidence_ids"] or "[]"),
                    question_id=r["question_id"])
            for r in conn.execute("SELECT * FROM questions WHERE session_id=?", (sid,)):
                s.questions[r["qid"]] = Question(
                    qid=r["qid"], key=r["key"], text=r["text"],
                    options=json.loads(r["options"] or "[]"), recommended=r["recommended"],
                    reason=r["reason"] or "", status=r["status"], answer=r["answer"],
                    asked_at=r["asked_at"] or "")
            for r in conn.execute("SELECT * FROM evidences WHERE session_id=?", (sid,)):
                s.evidences[r["eid"]] = Evidence(
                    eid=r["eid"], clause_id=r["clause_id"], quote=r["quote"],
                    level=r["level"], score=r["score"] or 0.0, reason=r["reason"] or "")
            for r in conn.execute("SELECT * FROM entries WHERE session_id=?", (sid,)):
                s.entries[r["rid"]] = RuleEntry(
                    rid=r["rid"], title=r["title"], statement=r["statement"],
                    condition=r["condition"] or "", action=r["action"] or "",
                    params=json.loads(r["params"] or "{}"),
                    evidence_ids=json.loads(r["evidence_ids"] or "[]"),
                    level=r["level"], status=r["status"], revision=r["revision"] or 1)
            for r in conn.execute("SELECT * FROM findings WHERE session_id=?", (sid,)):
                s.findings.append(CheckFinding(
                    fid=r["fid"], kind=r["kind"], severity=r["severity"],
                    entry_ids=json.loads(r["entry_ids"] or "[]"),
                    clause_ids=json.loads(r["clause_ids"] or "[]"),
                    message=r["message"], suggests=r["suggests"] or ""))
        return s

    # ---------- 给前端的快照 ----------
    def payload(self) -> dict:
        from app.domain import FIELD_BY_KEY, SCENARIO_FIELDS

        elements = []
        for f in SCENARIO_FIELDS:
            e = self.elements.get(f.key)
            elements.append({
                "key": f.key, "label": f.label, "group": f.group,
                "value": e.value if e else None,
                "confirmed": bool(e.confirmed) if e else False,
                "source": e.source if e else None,
                "missing": not (e and e.value),
            })
        return {
            "session_id": self.id,
            "name": self.name,
            "stage": self.stage,
            "filled": self.filled_count,
            "total": len(SCENARIO_FIELDS),
            "elements": elements,
            "questions": [q.model_dump() for q in self.questions.values()],
            "evidences": [e.model_dump() for e in self.evidences.values()],
            "entries": [r.model_dump() for r in self.entries.values()],
            "findings": [f.model_dump() for f in self.findings],
            "clause_titles": {cid: FIELD_BY_KEY.get(cid, None) and "" for cid in []},
        }

    def doc(self) -> dict:
        """把候选条目组织成 demo 前端认识的「规则文档」结构。"""
        chapters: dict[str, list] = {}
        for r in self.entries.values():
            key = r.title.split("｜")[0] if "｜" in r.title else "候选规则条目"
            chapters.setdefault(key, []).append(r)
        ch_list = []
        for i, (title, items) in enumerate(chapters.items(), start=1):
            ch_list.append({
                "id": f"ch-{i}", "code": f"{i}", "title": title, "rev": "v0.1",
                "sections": [{
                    "id": f"sec-{i}", "code": f"{i}.1",
                    "title": "候选条目", "rev": "v0.1",
                    "items": [
                        {
                            "id": r.rid, "rev": r.status,
                            "text": f"适用条件：{r.condition}｜运行措施：{r.action}｜"
                                    f"依据：{'、'.join(r.evidence_ids) or '无'}（{LEVEL_LABEL_CN.get(r.level, r.level)}）",
                        }
                        for r in items
                    ],
                }],
            })
        return {
            "code": f"MR-{self.id[-6:]}",
            "name": self.name,
            "version": "v0.1",
            "chapters": ch_list,
        }


LEVEL_LABEL_CN = {"A": "A 直接依据", "B": "B 组合依据", "C": "C 原则性依据", "D": "D 无依据"}


def list_sessions(limit: int = 50) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id,name,stage,updated_at FROM sessions ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
