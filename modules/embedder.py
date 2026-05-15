"""
embedder.py — 임베딩 백엔드 factory

config.EMBED_BACKEND 값에 따라 구현체를 선택합니다.
  e5      → E5Embedder       (로컬, 무료)
  upstage → UpstageEmbedder  (API, 유료)

싱글톤으로 관리하므로 모델/연결은 최초 1회만 초기화됩니다.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import EMBED_BACKEND

_instance = None


def get_embedder():
    global _instance
    if _instance is None:
        if EMBED_BACKEND == "upstage":
            from .embedder_upstage import UpstageEmbedder
            _instance = UpstageEmbedder()
            print("  → [임베더] Upstage solar-embedding-1-large")
        else:
            from .embedder_e5 import E5Embedder
            _instance = E5Embedder()
            print("  → [임베더] E5 (intfloat/e5-base-v2, 로컬)")
    return _instance
