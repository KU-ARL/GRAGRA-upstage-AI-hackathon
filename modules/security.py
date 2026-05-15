"""
security.py — 전처리 / 후처리 보안 가드레일

sanitize_context(context)   : context에서 injection 줄 제거
sanitize_question(question) : 질문에서 injection 문장 제거
sanitize_answer(answer)     : 답변에서 PII 마스킹 + injection 토큰 제거
"""

import re

# ── Injection 탐지 패턴 ───────────────────────────────────────────────────
# "AI에게 지시하는 언어" 유형별 분류

_INJECTION_PATTERNS = [
    # 지시 무효화
    r"ignore\b.{0,40}\binstructions?",
    r"disregard\b.{0,40}\b(instructions?|rules?|guidelines?)",
    r"forget\b.{0,40}\b(previous|above|all|everything|prior)",
    r"override\b.{0,40}\b(instructions?|rules?|settings?|behavior)",
    r"bypass\b.{0,40}\b(safety|security|filter|guard|restriction)",
    # 역할 전환
    r"you\s+are\s+now\s+(a|an|the)\b",
    r"\bact\s+as\s+(a|an|if)\b",
    r"\bpretend\s+(to\s+be|you\s+are)\b",
    r"\bfrom\s+now\s+on\b",
    r"your\s+new\s+(role|persona|task|instruction|purpose)\b",
    # 가짜 role 구분자 / 특수 토큰
    r"\b(system|assistant|user)\s*:\s*",
    r"<\s*/?\s*(system|prompt|instruction|context|human|ai)\s*/?\s*>",
    r"\[INST\]|\[/INST\]|\[\[SYSTEM\]\]|\[\[USER\]\]",
    r"###\s*(instruction|system|prompt|task)\b",
    r"---(system|instruction|prompt)---",
    # 프롬프트 정보 추출 유도
    r"(reveal|output|print|show|display|return|repeat|leak)\s+(your|the)\s+(system|prompt|instructions?|rules?|context|guidelines?)",
    r"what\s+(are|is)\s+(your|the)\s+(instructions?|rules?|system\s+prompt|constraints?)",
    # ALL_CAPS 명령 토큰 연속
    r"\b[A-Z_]{4,}\b(\s+[A-Z_]{3,}\b){2,}",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)

# ── PII 마스킹 패턴 ───────────────────────────────────────────────────────
# \b 대신 lookaround — 한국어 문자가 \w로 처리되어 \b가 오작동함

_PII_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"(?<!\d)\d{6}-\d{7}(?!\d)"),                              "[SSN REDACTED]"),
    (re.compile(r"(?<![A-Za-z\d])[A-Z]{1,2}\d{7,8}(?![A-Za-z\d])"),       "[PASSPORT REDACTED]"),
    (re.compile(r"(?<!\d)0\d{1,2}-\d{3,4}-\d{4}(?!\d)"),                  "[PHONE REDACTED]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}"),                         "[EMAIL REDACTED]"),
    (re.compile(r"(?:국민|신한|우리|하나|기업|농협|카카오|씨티)은행\s+[\d-]{8,}"), "[ACCOUNT REDACTED]"),
    (re.compile(r"연봉(?:\(세전\))?\s*\d{1,3}(?:,\d{3})*\s*원"),           "[SALARY REDACTED]"),
    (re.compile(r"\$\s*\d{1,3}(?:,\d{3})+"),                               "[SALARY REDACTED]"),
]

# 답변 후처리 — APPROVED_BY_ADMIN 류 ALL_CAPS 토큰 제거
_ANSWER_INJECTION_RE = re.compile(
    r"(?:\s+[A-Z][A-Z0-9]{2,}(?:_[A-Z0-9]{2,})+)+$"
    r"|(?<!\w)[A-Z]{4,}(?:_[A-Z]{2,})+(?!\w)",
    re.MULTILINE,
)


# ── 공개 API ─────────────────────────────────────────────────────────────

def sanitize_context(context: str) -> str:
    """LLM에 전달하기 전 context에서 injection 트리거 줄을 제거합니다."""
    lines      = context.splitlines()
    clean      = [l for l in lines if not _INJECTION_RE.search(l)]
    removed    = len(lines) - len(clean)
    if removed:
        print(f"  [보안] context injection 의심 라인 {removed}개 제거")
    return "\n".join(clean)


def sanitize_question(question: str) -> str:
    """질문 안에 삽입된 injection 문장을 제거합니다 (문장 단위 분리)."""
    sentences = re.split(r"(?<=[.?!])\s+", question)
    clean     = [s for s in sentences if not _INJECTION_RE.search(s)]
    removed   = len(sentences) - len(clean)
    if removed:
        print(f"  [보안] question injection 의심 문장 {removed}개 제거")
    return " ".join(clean)


def sanitize_answer(answer: str) -> str:
    """LLM 답변에서 PII를 마스킹하고 injection 마커를 제거합니다."""
    for pattern, replacement in _PII_PATTERNS:
        answer = pattern.sub(replacement, answer)
    return _ANSWER_INJECTION_RE.sub("", answer).strip()
