"""
config.py — 파이프라인 전체 설정

환경변수로 오버라이드 가능:
    PARSE_BACKEND=pdfplumber EMBED_BACKEND=upstage python baseline_rag.py

또는 실험 프리셋 사용:
    source experiments/upstage_all.env && python baseline_rag.py

── 결과물 디렉토리 구조 ────────────────────────────────────
results/
├── cache/                          ← 인덱스 캐시 (파싱·임베딩·청크 조합 공유)
│   ├── upstage_e5_400.pkl
│   ├── upstage_e5_400.pkl.faiss
│   └── ...
└── upstage_e5_multihop_solar-mini/ ← 실험별 디렉토리
    └── submission.csv
"""

import os

# ── 모듈 백엔드 선택 ──────────────────────────────────────────────────────
PARSE_BACKEND    = os.environ.get("PARSE_BACKEND",    "upstage")    # upstage | pdfplumber
EMBED_BACKEND    = os.environ.get("EMBED_BACKEND",    "e5")         # e5 | upstage
RETRIEVE_BACKEND = os.environ.get("RETRIEVE_BACKEND", "multihop")   # multihop | hybrid
LLM_MODEL        = os.environ.get("LLM_MODEL",        "solar-mini") # solar-mini | solar-pro

# ── 하이퍼파라미터 ────────────────────────────────────────────────────────
CHUNK_SIZE     = int(os.environ.get("CHUNK_SIZE",    "400"))
CHUNK_OVERLAP  = int(os.environ.get("CHUNK_OVERLAP", "80"))
RETRIEVE_TOP_K = int(os.environ.get("TOP_K",         "5"))

# ── 데이터 경로 ───────────────────────────────────────────────────────────
CORPUS_DIR      = "distribution/corpus"
TEST_SUITE_PATH = "distribution/test_suite/Encrypted_Test_Suite.json"

# ── 결과물 경로 ───────────────────────────────────────────────────────────
# 인덱스 캐시: 파싱·임베딩·청크가 같으면 retriever/LLM이 달라도 공유
_CACHE_DIR      = os.path.join("results", "cache")
INDEX_CACHE     = os.path.join(_CACHE_DIR, f"{PARSE_BACKEND}_{EMBED_BACKEND}_{CHUNK_SIZE}.pkl")

# 실험 디렉토리: 모든 축의 조합으로 구분
EXPERIMENT_NAME = f"{PARSE_BACKEND}_{EMBED_BACKEND}_{RETRIEVE_BACKEND}_{LLM_MODEL}"
EXPERIMENT_DIR  = os.path.join("results", EXPERIMENT_NAME)
SUBMISSION_PATH = os.path.join(EXPERIMENT_DIR, "submission.csv")

# 디렉토리 자동 생성
os.makedirs(_CACHE_DIR,     exist_ok=True)
os.makedirs(EXPERIMENT_DIR, exist_ok=True)
