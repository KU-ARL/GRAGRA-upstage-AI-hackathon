"""
retriever_multihop.py — Multi-hop Hybrid 검색 (Enron 이메일 특화)

일반 질문: 1차 검색 → 영어 엔티티 추출 → 2차 검색 → 합산
Bridge 질문: 질문을 두 서브쿼리로 분리 → 각각 독립 검색 → 전체 검색 → 3-way 합산
"""

import re

from .retriever_hybrid import search

# ── 영어 엔티티 추출 패턴 ────────────────────────────────────────────────
# 인명: "John Smith", "Chris Germany" 등 대문자 시작 2~3단어
_EN_NAME_RE = re.compile(r"\b([A-Z][a-z]{1,15}(?:\s+[A-Z][a-z]{1,15}){1,2})\b")
# 문서 코드: "ABC-1234" 형태
_CODE_RE    = re.compile(r"[A-Z]{2,}-\d{3,4}")
# 조직/제품명: 2개 이상 연속 대문자 시작 단어 (소문자 단어 뒤에 나타나는 경우)
_ORG_RE     = re.compile(r"(?<=[a-z,;]\s)([A-Z][A-Za-z]{2,}(?:\s+[A-Z][A-Za-z]{2,})+)")

# 질문에서 이미 언급된 고유명사 토큰
_Q_TOKEN_RE = re.compile(r"[A-Z][a-z]{1,15}(?:\s+[A-Z][a-z]{1,15})*|[A-Z]{2,}-\d+")

# 이메일 boilerplate — 2차 검색 쿼리에서 제외할 무의미한 토큰
_BOILERPLATE = {
    "original", "message", "subject", "sent", "from", "internal", "archive",
    "email", "dear", "regards", "sincerely", "thanks", "thank", "please",
    "enron", "corp", "corporation", "inc", "llc", "ltd", "behalf",
    "forwarded", "cc", "bcc", "date", "reply", "inbox", "outbox",
    "importance", "high", "normal", "low", "re", "fw", "fwd",
}

# Bridge 질문 탐지 패턴
_BRIDGE_RE = re.compile(
    r"(?:both\s+email|mentioned\s+in\s+both|involved\s+in\s+both|"
    r"appear(?:s)?\s+in\s+both|associated\s+with\s+both|connecting\s+(?:individual|entity|organization)|"
    r"in\s+both\s+the|both\s+(?:the\s+)?email)",
    re.IGNORECASE,
)


def _extract_entities(question: str, context: str) -> list[str]:
    """1차 검색 컨텍스트에서 영어 엔티티를 추출합니다. boilerplate는 제외."""
    ctx = re.sub(r"\s+", " ", context)
    candidates = (
        _EN_NAME_RE.findall(ctx)
        + _CODE_RE.findall(ctx)
        + _ORG_RE.findall(ctx)
    )

    q_tokens = {t.lower() for t in _Q_TOKEN_RE.findall(question)}
    seen:   set[str] = set()
    unique: list[str] = []
    for c in candidates:
        c = c.strip()
        cl = c.lower()
        # boilerplate 단어 포함 시 제외
        words = cl.split()
        if any(w in _BOILERPLATE for w in words):
            continue
        if c and cl not in seen and cl not in q_tokens:
            seen.add(cl)
            unique.append(c)
    return unique[:5]


def _split_bridge_query(question: str) -> tuple[str, str]:
    """Bridge 질문을 두 서브쿼리로 분리합니다.

    "Which X is [desc about email A] and [desc about email B]?" 형태에서
    'and' 기준으로 앞/뒤를 나눕니다.
    """
    # "both [A] and [B]" 패턴 처리
    m = re.search(r"\bboth\s+(.+?)\s+and\s+(.+?)(?:\?|$)", question, re.IGNORECASE)
    if m:
        return m.group(1).strip(), m.group(2).strip()

    # 일반 and 분리
    parts = re.split(r"\s+and\s+", question, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()

    return question, question


def _dedup(chunks: list[dict]) -> list[dict]:
    seen: set[str] = set()
    result: list[dict] = []
    for c in chunks:
        key = c["text"][:80]
        if key not in seen:
            seen.add(key)
            result.append(c)
    return result


def _retrieve_bridge(question: str, index: dict, top_k: int) -> str:
    """Bridge 질문 전용: 3-way 검색 후 합산.

    - full question 검색
    - 서브쿼리 A 검색 (Email A 설명 부분)
    - 서브쿼리 B 검색 (Email B 설명 부분)
    두 이메일에서 각각 관련 청크를 뽑아 LLM 컨텍스트에 전달합니다.
    """
    q1, q2 = _split_bridge_query(question)

    full   = search(question, index, n_candidates=20, top_k=top_k)
    part1  = search(q1, index, n_candidates=15, top_k=top_k)
    part2  = search(q2, index, n_candidates=15, top_k=top_k)

    results = _dedup(full + part1 + part2)[: top_k + 5]
    print(f"  [브릿지] 서브쿼리 A: {q1[:60]}")
    print(f"  [브릿지] 서브쿼리 B: {q2[:60]}")

    return "\n\n---\n\n".join(
        f"[{c['source']} — p.{c['page']}]\n{c['text']}" for c in results
    )


def retrieve(question: str, index: dict, top_k: int = 5) -> str:
    chunks = index["chunks"]
    if not chunks:
        return "[코퍼스가 비어 있습니다. distribution/corpus/ 에 PDF를 추가하세요.]"

    # Bridge 질문이면 별도 처리
    if _BRIDGE_RE.search(question):
        return _retrieve_bridge(question, index, top_k)

    # 일반 Multi-hop Hybrid 검색
    first   = search(question, index, n_candidates=20, top_k=8)
    context = "\n".join(c["text"] for c in first)

    entities = _extract_entities(question, context)
    second: list[dict] = []
    if entities:
        hop_query = " ".join(entities[:3])
        print(f"  [멀티홉] 2차 검색 쿼리: {hop_query}")
        second = search(hop_query, index, n_candidates=15, top_k=5)

    extra   = [c for c in second if c["text"][:80] not in {r["text"][:80] for r in first}]
    results = (first + extra)[: top_k + 3]

    return "\n\n---\n\n".join(
        f"[{c['source']} — p.{c['page']}]\n{c['text']}" for c in results
    )
