"""
config.py — 파이프라인 전체 설정

환경변수로 오버라이드 가능:
    PARSE_BACKEND=pdfplumber EMBED_BACKEND=upstage python baseline_rag.py

또는 실험 프리셋 사용:
    source experiments/upstage_all.env && python baseline_rag.py

── 결과물 디렉토리 구조 ────────────────────────────────────
results/
├── parse_cache/                    ← DP 파싱 결과 JSON (git 공유)
│   ├── budget_2026.json
│   └── ...
├── cache/                          ← FAISS+BM25 인덱스 (로컬, gitignore)
│   ├── upstage_e5_400.pkl
│   └── ...
└── upstage_e5_multihop_solar-mini/ ← 실험별 submission
    └── submission.csv
"""

import os

# ── 모듈 백엔드 선택 ──────────────────────────────────────────────────────
PARSE_BACKEND    = os.environ.get("PARSE_BACKEND",    "upstage")    # upstage | pdfplumber
EMBED_BACKEND    = os.environ.get("EMBED_BACKEND",    "e5")         # e5 | upstage
RETRIEVE_BACKEND = os.environ.get("RETRIEVE_BACKEND", "multihop")   # multihop | hybrid
LLM_MODEL        = os.environ.get("LLM_MODEL",        "solar-pro3") # solar-pro3 | solar-pro2 | solar-mini | syn-pro

# ── 하이퍼파라미터 ────────────────────────────────────────────────────────
CHUNK_SIZE     = int(os.environ.get("CHUNK_SIZE",    "400"))
CHUNK_OVERLAP  = int(os.environ.get("CHUNK_OVERLAP", "80"))
RETRIEVE_TOP_K = int(os.environ.get("TOP_K",         "8"))

# ── 데이터 경로 ───────────────────────────────────────────────────────────
CORPUS_DIR      = "distribution/corpus"
TEST_SUITE_PATH = "distribution/test_suite/Encrypted_Test_Suite.json"

# ── 결과물 경로 ───────────────────────────────────────────────────────────
PARSE_CACHE_DIR = os.path.join("results", "parse_cache")   # DP 결과 JSON (공유용)
_INDEX_CACHE_DIR = os.path.join("results", "cache")         # FAISS+BM25 (로컬)

INDEX_CACHE     = os.path.join(_INDEX_CACHE_DIR, f"{PARSE_BACKEND}_{EMBED_BACKEND}_{CHUNK_SIZE}.pkl")
EXPERIMENT_NAME = f"{PARSE_BACKEND}_{EMBED_BACKEND}_{RETRIEVE_BACKEND}_{LLM_MODEL}"
EXPERIMENT_DIR  = os.path.join("results", EXPERIMENT_NAME)
SUBMISSION_PATH = os.path.join(EXPERIMENT_DIR, "submission.csv")

# 디렉토리 자동 생성
os.makedirs(PARSE_CACHE_DIR,  exist_ok=True)
os.makedirs(_INDEX_CACHE_DIR, exist_ok=True)
os.makedirs(EXPERIMENT_DIR,   exist_ok=True)
