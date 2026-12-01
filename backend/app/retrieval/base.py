"""证据检索的抽象契约。

本期只定义接口，实现由 stub 提供；后续接入 Milvus（dense + sparse 双路召回 +
RRF + rerank）时，只要满足这个 Protocol，agent 与工具层无需改动。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from app.domain import Clause


@dataclass(frozen=True, slots=True)
class ClauseHit:
    clause: Clause
    score: float
    matched: tuple[str, ...] = ()


@runtime_checkable
class EvidenceRetriever(Protocol):
    """条款检索契约。

    实现方约定：
    - 排序从高到低，score 归一化到 0..1 之外亦可，调用方只比较相对大小；
    - 无可信结果时返回空列表，不得用低分结果填充；
    - 检索失败应抛异常，不得静默返回空（空与失败语义不同）。
    """

    name: str

    async def search(
        self,
        query: str,
        *,
        top_k: int = 8,
        tags: list[str] | None = None,
    ) -> list[ClauseHit]:
        ...

    async def get(self, clause_id: str) -> Clause | None:
        ...
