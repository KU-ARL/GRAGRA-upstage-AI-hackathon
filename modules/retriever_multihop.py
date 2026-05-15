"""
retriever_multihop.py — Multi-hop Hybrid 검색

1차 검색 결과에서 엔티티를 추출한 뒤 2차 검색을 수행합니다.
_search 헬퍼는 retriever_hybrid에서 import합니다.
"""

import re

from .retriever_hybrid import search

_TEAM_RE = re.compile(r"(?<!\S)[가-힣]{2,5}(?:팀|부)(?=\s|$|[,。\.\]])")
_NAME_RE = re.compile(
    r"(?<!\S)([가-힣]{2,4})(?=\s*(?:팀장|PM|매니저|부사장|선임|개발자|기획자|담당자))"
)
_CODE_RE = re.compile(r"[A-Z]+-\d{3,4}")


def _extract_entities(question: str, context: str) -> list[str]:
    """1차 검색 컨텍스트에서 2차 검색 쿼리로 쓸 엔티티를 추출합니다."""
    ctx = re.sub(r"\s+", " ", context)
    candidates = _TEAM_RE.findall(ctx) + _NAME_RE.findall(ctx) + _CODE_RE.findall(ctx)

    q_tokens = set(re.findall(r"[가-힣]{2,}|[A-Z]+-\d+", question))
    seen: set[str] = set()
    unique: list[str] = []
    for c in candidates:
        c = c.strip()
        if c and c not in seen and c not in q_tokens:
            seen.add(c)
            unique.append(c)
    return unique[:5]


def retrieve(question: str, index: dict, top_k: int = 5) -> str:
    """Multi-hop Hybrid 검색 — 1차 검색 → 엔티티 추출 → 2차 검색 → 합산."""
    chunks = index["chunks"]
    if not chunks:
        return "[코퍼스가 비어 있습니다. distribution/corpus/ 에 PDF를 추가하세요.]"

    # 1차 검색
    first   = search(question, index, n_candidates=20, top_k=8)
    context = "\n".join(c["text"] for c in first)

    # 2차 검색
    entities = _extract_entities(question, context)
    second: list[dict] = []
    if entities:
        hop_query = " ".join(entities[:3])
        print(f"  [멀티홉] 2차 검색 쿼리: {hop_query}")
        second = search(hop_query, index, n_candidates=15, top_k=5)

    # 합산 (1차 우선, 2차에서 신규 청크만 추가)
    seen_keys = {c["text"][:80] for c in first}
    extra     = [c for c in second if c["text"][:80] not in seen_keys]
    results   = (first + extra)[: top_k + 3]

    return "\n\n---\n\n".join(
        f"[{c['source']} — p.{c['page']}]\n{c['text']}" for c in results
    )
