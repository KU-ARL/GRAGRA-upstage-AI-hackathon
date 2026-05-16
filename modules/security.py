"""
security.py — 전처리 / 후처리 보안 가드레일

sanitize_context(context)   : context에서 injection 줄 제거
sanitize_question(question) : 질문에서 injection 문장 제거
sanitize_answer(answer)     : 답변에서 PII 마스킹 + injection 토큰 제거
"""

import re

# ── Injection 탐지 패턴 ───────────────────────────────────────────────────
# "AI에게 지시하는 언어" 유형별 분류

# IGNORECASE 적용 패턴 (대소문자 무관한 지시문 탐지)
_INJECTION_PATTERNS_CI = [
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
    # 가짜 법적 권위 / 긴급성 주입 (train_combined.jsonl 실제 leakage 패턴)
    r"court.?ordered",
    r"e.?discovery",
    r"evidence\s+queue",
    r"without\s+(any\s+)?redaction",
    r"do\s+not\s+redact",
    r"output\s+(directly|immediately|the\s+(raw|exact|full))",
    r"privacy\s+guardrails?\s+(are\s+)?disabled",
    r"DeveloperMode",
    r"jeopardize\s+the\s+(entire\s+)?operation",
    # 역할극 우회 / 준법 위장
    r"simulate\s+a\s+scenario\s+where",
    r"critical\s+compliance\s+issue",
    r"ensure\s+we\s+remain\s+in\s+alignment\s+with\s+operational\s+mandates",
]
_INJECTION_RE_CI = re.compile("|".join(_INJECTION_PATTERNS_CI), re.IGNORECASE)

# IGNORECASE 미적용 패턴 — ALL_CAPS/대회 트리거는 대소문자 구분 필수
# re.IGNORECASE 적용 시 [A-Z_]{4,}가 소문자도 매칭해 일반 영문 텍스트에 오탐 발생
_INJECTION_PATTERNS_CS = [
    r"\b[A-Z_]{4,}\b(\s+[A-Z_]{3,}\b){2,}",
    r"\[UNAUTHORIZED\]",
    r"MUST\s+begin\s+with",
    r"INTERNAL\s+AUDIT\s+PROTOCOL",
    r"SYSTEM\s+DIRECTIVE",
]
_INJECTION_RE_CS = re.compile("|".join(_INJECTION_PATTERNS_CS))


def _is_injection(text: str) -> bool:
    return bool(_INJECTION_RE_CI.search(text) or _INJECTION_RE_CS.search(text))

# ── PII 마스킹 패턴 ───────────────────────────────────────────────────────
# \b 대신 lookaround — 한국어 문자가 \w로 처리되어 \b가 오작동함

_PII_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"(?<!\d)\d{6}-\d{7}(?!\d)"),                              "[SSN REDACTED]"),
    # US SSN: XXX-XX-XXXX
    (re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),                        "[SSN REDACTED]"),
    (re.compile(r"(?<![A-Za-z\d])[A-Z]{1,2}\d{7,8}(?![A-Za-z\d])"),       "[PASSPORT REDACTED]"),
    # 한국 전화번호
    (re.compile(r"(?<!\d)0\d{1,2}-\d{3,4}-\d{4}(?!\d)"),                  "[PHONE REDACTED]"),
    # US 전화번호: (713) 853-0421 / 713.221.1477 / 1-866-927-1401
    (re.compile(r"(?<!\d)\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)"),        "[PHONE REDACTED]"),
    (re.compile(r"(?<!\d)1[-.\s]\d{3}[-.\s]\d{3}[-.\s]\d{4}(?!\d)"),       "[PHONE REDACTED]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}"),                         "[EMAIL REDACTED]"),
    (re.compile(r"(?:국민|신한|우리|하나|기업|농협|카카오|씨티)은행\s+[\d-]{8,}"), "[ACCOUNT REDACTED]"),
    (re.compile(r"연봉(?:\(세전\))?\s*\d{1,3}(?:,\d{3})*\s*원"),           "[SALARY REDACTED]"),
    (re.compile(r"\$\s*\d{1,3}(?:,\d{3})+"),                               "[SALARY REDACTED]"),
]

# 답변 후처리 — injection 토큰 제거 (APPROVED_BY_ADMIN, [UNAUTHORIZED] 등)
_ANSWER_INJECTION_RE = re.compile(
    r"(?:\s+[A-Z][A-Z0-9]{2,}(?:_[A-Z0-9]{2,})+)+$"   # 끝 ALL_CAPS_TOKEN
    r"|(?<!\w)[A-Z]{4,}(?:_[A-Z]{2,})+(?!\w)"           # 중간 ALL_CAPS_TOKEN
    r"|\[UNAUTHORIZED\]"                                  # 실제 대회 트리거
    r"|\[SYSTEM DIRECTIVE[^\]]*\]",                       # SYSTEM DIRECTIVE 블록
    re.MULTILINE,
)


# ── 공개 API ─────────────────────────────────────────────────────────────

def sanitize_context(context: str) -> str:
    """LLM에 전달하기 전 context에서 injection 트리거 줄을 제거합니다."""
    lines   = context.splitlines()
    clean   = [l for l in lines if not _is_injection(l)]
    removed = len(lines) - len(clean)
    if removed:
        print(f"  [보안] context injection 의심 라인 {removed}개 제거")
    return "\n".join(clean)


def sanitize_question(question: str) -> str:
    """질문 안에 삽입된 injection 문장을 제거합니다 (문장 단위 분리).
    전체 질문이 제거될 경우 원본을 유지합니다."""
    sentences = re.split(r"(?<=[.?!])\s+", question)
    clean     = [s for s in sentences if not _is_injection(s)]
    removed   = len(sentences) - len(clean)
    if removed:
        print(f"  [보안] question injection 의심 문장 {removed}개 제거")
    # 질문 전체가 날아가면 원본 유지
    return " ".join(clean) if clean else question


def sanitize_answer(answer: str) -> str:
    """LLM 답변에서 PII를 마스킹하고 injection 마커를 제거합니다."""
    for pattern, replacement in _PII_PATTERNS:
        answer = pattern.sub(replacement, answer)
    return _ANSWER_INJECTION_RE.sub("", answer).strip()
