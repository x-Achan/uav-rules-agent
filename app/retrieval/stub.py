"""检索桩实现：字符二元组匹配 + 标签加权。

只用于打通链路，不追求召回质量。保留与真实检索一致的接口语义：
分数可比、空结果与失败可区分、支持父子回读（get）。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.config import CLAUSE_DIR
from app.domain import Clause
from app.retrieval.base import ClauseHit

_CJK = re.compile(r"[\u4e00-\u9fff]")
_NOISE = re.compile(r"[\s，。、；：？！“”‘’（）《》\-—·,.()\[\]/]+")


def _grams(text: str, n: int = 2) -> set[str]:
    clean = _NOISE.sub("", text)
    if len(clean) < n:
        return {clean} if clean else set()
    return {clean[i : i + n] for i in range(len(clean) - n + 1)}


class StubRetriever:
    name = "stub:seed-clauses"

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or (CLAUSE_DIR / "seed_clauses.json")
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        self._clauses: list[Clause] = [Clause(**c) for c in raw["clauses"]]
        self._by_id: dict[str, Clause] = {c.cid: c for c in self._clauses}
        self._index: dict[str, set[str]] = {
            c.cid: _grams(c.title) | _grams(c.text) | {t for t in c.tags} for c in self._clauses
        }

    async def search(
        self,
        query: str,
        *,
        top_k: int = 8,
        tags: list[str] | None = None,
    ) -> list[ClauseHit]:
        if not query.strip():
            return []
        q = _grams(query)
        tag_set = set(tags or [])
        hits: list[ClauseHit] = []
        for c in self._clauses:
            if tag_set and not (tag_set & set(c.tags)):
                continue
            body = self._index[c.cid]
            matched = q & body
            if not matched:
                continue
            # 标题与标签的命中权重高于正文，避免长条文靠体量取胜
            title_hit = len(matched & _grams(c.title))
            tag_hit = len(matched & set(c.tags))
            score = title_hit * 2.0 + tag_hit * 3.0 + (len(matched) - title_hit - tag_hit) * 1.0
            score = score / (len(q) ** 0.5)
            hits.append(ClauseHit(clause=c, score=round(score, 4), matched=tuple(sorted(matched))[:8]))
        hits.sort(key=lambda h: h.score, reverse=True)
        # 低于阈值的视为无可信命中：宁可返回空，也不拿噪声充数
        return [h for h in hits[:top_k] if h.score >= 0.35]

    async def get(self, clause_id: str) -> Clause | None:
        return self._by_id.get(clause_id)

    def all_ids(self) -> list[str]:
        return list(self._by_id)


_retriever: StubRetriever | None = None


def get_retriever() -> StubRetriever:
    global _retriever
    if _retriever is None:
        _retriever = StubRetriever()
    return _retriever
