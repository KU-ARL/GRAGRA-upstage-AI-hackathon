"""
embedder_upstage.py — Upstage Embedding API 구현체

solar-embedding-1-large 모델을 사용합니다.
query/passage 역할이 별도 모델로 분리되어 있습니다.
"""

import json
import os
import urllib.request
import numpy as np

PASSAGE_MODEL = "solar-embedding-1-large-passage"
QUERY_MODEL   = "solar-embedding-1-large-query"
API_URL       = "https://api.upstage.ai/v1/embeddings"
BATCH_SIZE    = 100  # Upstage API 입력 제한 대비


class UpstageEmbedder:
    def __init__(self):
        self._api_key = os.environ.get("UPSTAGE_API_KEY", "")
        if not self._api_key:
            raise EnvironmentError("UPSTAGE_API_KEY 환경변수가 필요합니다.")

    def _call_api(self, texts: list[str], model: str) -> np.ndarray:
        payload = json.dumps({"model": model, "input": texts}).encode()
        req = urllib.request.Request(
            url     = API_URL,
            data    = payload,
            headers = {
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type":  "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode())

        # index 순서 보장 후 벡터 추출
        ordered = sorted(data["data"], key=lambda x: x["index"])
        vectors = np.array([item["embedding"] for item in ordered], dtype="float32")

        # FAISS IndexFlatIP는 정규화된 벡터 필요 (코사인 유사도 = 내적)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.where(norms == 0, 1, norms)

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        """청크 임베딩 — passage 모델 사용. 배치 처리."""
        print(f"  → [Upstage] 패시지 임베딩 중 ({len(texts)}개)...")
        batches = [
            self._call_api(texts[i : i + BATCH_SIZE], PASSAGE_MODEL)
            for i in range(0, len(texts), BATCH_SIZE)
        ]
        return np.vstack(batches) if len(batches) > 1 else batches[0]

    def embed_query(self, text: str) -> np.ndarray:
        """질문 임베딩 — query 모델 사용. shape: (1, dim)"""
        return self._call_api([text], QUERY_MODEL)
