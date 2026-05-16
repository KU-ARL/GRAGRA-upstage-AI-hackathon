"""
embedder_e5.py — E5 로컬 임베딩 구현체

intfloat/e5-base-v2 모델을 로컬에서 실행합니다.
E5 모델은 query/passage prefix 방식으로 비대칭 임베딩을 사용합니다.
"""

import numpy as np


class E5Embedder:
    def __init__(self):
        self._model = None

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            print("  → [E5] 임베딩 모델 로드 중 (최초 1회)...")
            self._model = SentenceTransformer("intfloat/e5-base-v2", device="cuda")
        return self._model

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        """청크 임베딩 — 'passage: ' prefix 사용."""
        model = self._get_model()
        return model.encode(
            [f"passage: {t}" for t in texts],
            batch_size=64,
            show_progress_bar=True,
            normalize_embeddings=True,
        ).astype("float32")

    def embed_query(self, text: str) -> np.ndarray:
        """질문 임베딩 — 'query: ' prefix 사용. shape: (1, dim)"""
        model = self._get_model()
        return model.encode(
            [f"query: {text}"],
            normalize_embeddings=True,
        ).astype("float32")
