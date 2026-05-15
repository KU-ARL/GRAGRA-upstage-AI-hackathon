"""
retriever.py — 검색 백엔드 factory

config.RETRIEVE_BACKEND 값에 따라 구현체를 선택합니다.
  multihop → retriever_multihop.retrieve  (1차 검색 → 엔티티 추출 → 2차 검색)
  hybrid   → retriever_hybrid.retrieve    (BM25 + FAISS RRF, 단일 패스)
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import RETRIEVE_BACKEND, RETRIEVE_TOP_K


def retrieve(question: str, index: dict, top_k: int = None) -> str:
    top_k = top_k or RETRIEVE_TOP_K

    if RETRIEVE_BACKEND == "hybrid":
        from .retriever_hybrid import retrieve as _retrieve
    else:
        from .retriever_multihop import retrieve as _retrieve

    return _retrieve(question, index, top_k)
