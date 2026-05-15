"""
indexer.py — 인덱스 구축 (Phase 1)

build_index(corpus_dir)                     → dict : BM25 + FAISS 하이브리드 인덱스
load_or_build_index(corpus_dir, cache_path) → dict : 캐시 로드 or 빌드 후 저장
"""

import os
import pickle
import time

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CHUNK_SIZE, CHUNK_OVERLAP, PARSE_BACKEND

from .embedder import get_embedder
from .parser import parse_pdf


def build_index(corpus_dir: str) -> dict:
    """PDF 코퍼스를 파싱·청킹하고 BM25 + FAISS 인덱스를 반환합니다."""
    import faiss
    from rank_bm25 import BM25Okapi

    print(f"  → [파서] {PARSE_BACKEND}")

    chunks: list[dict] = []
    pdf_files = sorted(f for f in os.listdir(corpus_dir) if f.lower().endswith(".pdf"))
    print(f"  → PDF {len(pdf_files)}개 발견")

    for fname in pdf_files:
        path = os.path.join(corpus_dir, fname)
        print(f"  파싱 중: {fname}")
        try:
            pages = parse_pdf(path)
            if PARSE_BACKEND == "upstage":
                time.sleep(1)   # PDF 간 Rate Limit 방지
        except Exception as e:
            print(f"  [경고] {fname} 파싱 실패: {e}")
            continue

        for p in pages:
            text = p["text"]
            for i in range(0, len(text), CHUNK_SIZE - CHUNK_OVERLAP):
                chunk = text[i : i + CHUNK_SIZE].strip()
                if len(chunk) >= 50:
                    chunks.append({"text": chunk, "source": fname, "page": p["page"]})

    print(f"  → 청크 {len(chunks)}개 생성")

    bm25 = BM25Okapi([c["text"].lower().split() for c in chunks])

    print("  → Dense 임베딩 생성 중...")
    embedder    = get_embedder()
    embeds      = embedder.embed_passages([c["text"] for c in chunks])
    faiss_index = faiss.IndexFlatIP(embeds.shape[1])
    faiss_index.add(embeds)

    return {"chunks": chunks, "bm25": bm25, "faiss": faiss_index}


def load_or_build_index(corpus_dir: str, cache_path: str) -> dict:
    """캐시가 있으면 로드, 없으면 빌드 후 저장합니다."""
    faiss_path = cache_path + ".faiss"

    if os.path.exists(cache_path) and os.path.exists(faiss_path):
        print(f"  → 캐시에서 인덱스 로드: {cache_path}")
        import faiss
        with open(cache_path, "rb") as f:
            index = pickle.load(f)
        index["faiss"] = faiss.read_index(faiss_path)
        return index

    index = build_index(corpus_dir)

    import faiss
    faiss_index = index.pop("faiss")
    with open(cache_path, "wb") as f:
        pickle.dump(index, f)
    faiss.write_index(faiss_index, faiss_path)
    index["faiss"] = faiss_index
    print(f"  → 인덱스 캐시 저장: {cache_path}")
    return index
