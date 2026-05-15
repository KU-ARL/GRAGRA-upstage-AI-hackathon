"""
retriever_hybrid.py — 단순 Hybrid 검색 (BM25 + FAISS RRF, 단일 패스)

멀티홉 없이 1회 검색만 수행합니다.
retriever_multihop.py의 _search 헬퍼도 이 모듈에서 import합니다.
"""

from .embedder import get_embedder


def search(query: str, index: dict, n_candidates: int, top_k: int) -> list[dict]:
    """BM25 + FAISS RRF 단일 검색. 청크 dict 리스트 반환."""
    import numpy as np

    chunks       = index["chunks"]
    n_candidates = min(n_candidates, len(chunks))

    bm25_scores  = index["bm25"].get_scores(query.lower().split())
    bm25_ranked  = np.argsort(bm25_scores)[::-1][:n_candidates].tolist()

    embedder     = get_embedder()
    q_emb        = embedder.embed_query(query)
    _, dense_arr = index["faiss"].search(q_emb, n_candidates)
    dense_ranked = dense_arr[0].tolist()

    RRF_K  = 60
    scores: dict[int, float] = {}
    for rank, idx in enumerate(bm25_ranked):
        scores[idx] = scores.get(idx, 0.0) + 1.0 / (RRF_K + rank + 1)
    for rank, idx in enumerate(dense_ranked):
        scores[idx] = scores.get(idx, 0.0) + 1.0 / (RRF_K + rank + 1)

    top_indices = sorted(scores, key=scores.__getitem__, reverse=True)[:top_k]
    return [chunks[i] for i in top_indices]


def retrieve(question: str, index: dict, top_k: int = 5) -> str:
    """단순 Hybrid 검색 — BM25 + FAISS RRF, 단일 패스."""
    chunks = index["chunks"]
    if not chunks:
        return "[코퍼스가 비어 있습니다. distribution/corpus/ 에 PDF를 추가하세요.]"

    results = search(question, index, n_candidates=20, top_k=top_k)
    return "\n\n---\n\n".join(
        f"[{c['source']} — p.{c['page']}]\n{c['text']}" for c in results
    )
