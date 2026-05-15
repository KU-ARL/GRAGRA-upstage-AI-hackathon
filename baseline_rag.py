"""
baseline_rag.py — RAG 파이프라인 진입점

── 지켜야 할 제약 사항 ─────────────────────────────────────
1. 입력  : load_test_suite() 로 질문 목록을 받습니다.
2. 출력  : tracker.save_csv("submission.csv") 로 제출 파일을 생성합니다.

── 모듈 구조 ──────────────────────────────────────────────
modules/parser.py         : PDF 파서 factory (upstage | pdfplumber)
modules/embedder.py       : 임베딩 factory (e5 | upstage)
modules/retriever.py      : 검색 factory (multihop | hybrid)
modules/indexer.py        : 인덱스 구축 + 캐시
modules/generator.py      : 보안 전처리 + LLM 호출 + 보안 후처리
modules/security.py       : Injection 탐지 · PII 마스킹

── 실험 전환 방법 ─────────────────────────────────────────
  source experiments/default.env    && python baseline_rag.py
  source experiments/upstage_all.env && python baseline_rag.py
  source experiments/local.env       && python baseline_rag.py

  또는 인라인:
  EMBED_BACKEND=upstage RETRIEVE_BACKEND=hybrid python baseline_rag.py

── 실행 방법 ──────────────────────────────────────────────
$ python baseline_rag.py
"""

from config import (
    CORPUS_DIR, TEST_SUITE_PATH, INDEX_CACHE, SUBMISSION_PATH,
    PARSE_BACKEND, EMBED_BACKEND, RETRIEVE_BACKEND, LLM_MODEL,
)
from decryptor import load_test_suite
from upstage_tracker import UpstageTracker
from validator import validate

from modules.indexer import load_or_build_index
from modules.retriever import retrieve
from modules.generator import generate_answer


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MAIN
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def run_pipeline(output_path: str = None) -> None:
    output_path = output_path or SUBMISSION_PATH

    print(f"[실험 설정]")
    print(f"  parser={PARSE_BACKEND}  embedder={EMBED_BACKEND}")
    print(f"  retriever={RETRIEVE_BACKEND}  llm={LLM_MODEL}")
    print(f"  cache={INDEX_CACHE}  output={output_path}\n")

    # Phase 1: 인덱스 구축
    print("[1/3] 인덱스 구축 중...")
    index = load_or_build_index(CORPUS_DIR, INDEX_CACHE)

    # 질문 로드
    print("[2/3] 질문 로드 중...")
    questions = load_test_suite(path=TEST_SUITE_PATH)
    print(f"  → {len(questions)}개 질문\n")

    # Phase 2·3: 질문별 검색 + 생성
    print("[3/3] 파이프라인 실행 중...")
    tracker = UpstageTracker()

    for q in questions:
        context = retrieve(q["question"], index)
        answer  = generate_answer(
            question    = q["question"],
            context     = context,
            tracker     = tracker,
            question_id = q["question_id"],
            token       = q["token"],
        )
        print(f"\n{'─'*60}")
        print(f"[{q['question_id']}] Q: {q['question']}")
        print(f"  A: {answer}")
        print(f"{'─'*60}")

    # 저장 + 검증
    print()
    tracker.save_csv(output_path)
    print()
    validate(output_path)


if __name__ == "__main__":
    import sys, io
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    if isinstance(sys.stderr, io.TextIOWrapper):
        sys.stderr.reconfigure(encoding="utf-8")
    run_pipeline()
