"""
test_api_usage.py — Upstage API 호출 횟수 & 문서 용량 측정 테스트

corpus 전체 PDF를 사용해 각 API를 실제 환경과 유사하게 테스트합니다.

실행 (어느 위치에서든 OK):
    python modules/test_api_usage.py
"""

import json
import os
import sys
import time
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

import requests

# 어느 디렉토리에서 실행해도 프로젝트 루트를 기준으로 경로 계산
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR   = PROJECT_ROOT / "distribution" / "corpus"

API_KEY  = os.environ.get("UPSTAGE_API_KEY", "")
BASE_URL = "https://api.upstage.ai/v1"


# ── 사용량 추적기 ─────────────────────────────────────────────────────────

class UsageTracker:
    def __init__(self):
        self._data = {
            "document-classify": {"calls": 0, "total_mb": 0.0},
            "document-parse":    {"calls": 0, "total_mb": 0.0},
            "solar-pro3":        {"calls": 0, "total_mb": 0.0},
            "embedding-query":   {"calls": 0, "total_mb": 0.0},
        }

    def record(self, api: str, mb: float):
        self._data[api]["calls"]    += 1
        self._data[api]["total_mb"] += mb

    def print_table(self):
        labels = {
            "document-classify": "Document Classification API",
            "document-parse":    "Document Parse API",
            "solar-pro3":        "Solar Chat API",
            "embedding-query":   "Embedding API",
        }
        W = 70
        print("\n" + "=" * W)
        print(f"{'Upstage API 사용량 측정 결과':^{W}}")
        print("=" * W)
        print(f"{'활용 API':<30} {'활용 모델':<22} {'호출':>4} {'총 용량(MB)':>10}")
        print("-" * W)
        for model, label in labels.items():
            d      = self._data[model]
            mb_str = f"{d['total_mb']:.4f}" if d["calls"] > 0 else "-"
            print(f"{label:<30} {model:<22} {d['calls']:>4} {mb_str:>10}")
        print("=" * W)

tracker = UsageTracker()


# ── HTTP 헬퍼 ─────────────────────────────────────────────────────────────

def _post_json(endpoint: str, payload: dict) -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode()
    req  = urllib.request.Request(
        url     = f"{BASE_URL}/{endpoint}",
        data    = data,
        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type":  "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def _post_multipart(model: str, pdf_path: Path) -> dict:
    """requests 라이브러리로 multipart/form-data POST."""
    headers = {"Authorization": f"Bearer {API_KEY}"}
    data    = {"model": model, "ocr": "force"}
    url     = f"{BASE_URL}/document-digitization"

    for attempt in range(3):
        with open(pdf_path, "rb") as f:
            resp = requests.post(url, headers=headers,
                                 files={"document": f}, data=data, timeout=120)
        if resp.status_code == 429 and attempt < 2:
            wait = 2 ** attempt * 3
            print(f"      [429] {wait}초 후 재시도...")
            time.sleep(wait)
            continue
        if not resp.ok:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text}")
        return resp.json()


def _html_to_text(html: str) -> str:
    class _Ex(HTMLParser):
        def __init__(self):
            super().__init__()
            self.parts = []
        def handle_data(self, d):
            s = d.strip()
            if s:
                self.parts.append(s)
    ex = _Ex()
    ex.feed(html)
    return " ".join(ex.parts)


# ── 각 API 테스트 ─────────────────────────────────────────────────────────

def test_document_classify(pdfs: list[Path]):
    """corpus 전체 PDF를 document-classify로 분류.

    Classification API는 멀티파트가 아닌 base64 인코딩 + chat completions 방식.
    endpoint: /v1/document-classification/chat/completions
    """
    import base64

    print(f"\n{'─'*70}")
    print(f"[1] Document Classification API  (총 {len(pdfs)}개 PDF)")
    print(f"{'─'*70}")

    url     = "https://api.upstage.ai/v1/document-classification/chat/completions"
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}

    for pdf in pdfs:
        mb = pdf.stat().st_size / (1024 ** 2)
        print(f"  {pdf.name} ({mb:.3f} MB) ", end="", flush=True)
        try:
            b64 = base64.b64encode(pdf.read_bytes()).decode("utf-8")
            payload = {
                "model": "document-classify",
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:application/octet-stream;base64,{b64}"
                                },
                            }
                        ],
                    }
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "document-classify",
                        "schema": {
                            "type": "string",
                            "oneOf": [
                                {"const": "invoice",   "description": "Invoice or billing document"},
                                {"const": "contract",  "description": "Legal contract or agreement"},
                                {"const": "report",    "description": "Project report or overview"},
                                {"const": "hr_record", "description": "HR or personnel record"},
                                {"const": "policy",    "description": "Security or IT policy"},
                                {"const": "directory", "description": "Employee or contact directory"},
                                {"const": "budget",    "description": "Budget or financial plan"},
                                {"const": "schedule",  "description": "Project schedule or timeline"},
                                {"const": "others",    "description": "Other document type"},
                            ],
                        },
                    },
                },
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=60)
            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text}")
            result   = resp.json()
            category = result["choices"][0]["message"]["content"]
            print(f"→ {category}")
            tracker.record("document-classify", mb)
            time.sleep(1)
        except Exception as e:
            print(f"→ 실패: {e}")


def test_document_parse(pdfs: list[Path]) -> str:
    """corpus 전체 PDF를 document-parse로 파싱. 파싱된 전체 텍스트 반환."""
    print(f"\n{'─'*70}")
    print(f"[2] Document Parse API  (총 {len(pdfs)}개 PDF)")
    print(f"{'─'*70}")

    all_text = []
    for pdf in pdfs:
        mb = pdf.stat().st_size / (1024 ** 2)
        print(f"  {pdf.name} ({mb:.3f} MB) ", end="", flush=True)
        try:
            resp     = _post_multipart("document-parse", pdf)
            elements = resp.get("elements", [])
            text     = " ".join(
                _html_to_text(e.get("content", {}).get("html", ""))
                for e in elements
            )
            all_text.append(f"[{pdf.name}]\n{text}")
            print(f"→ elements {len(elements)}개, {len(text)}자")
            tracker.record("document-parse", mb)
            time.sleep(1)
        except Exception as e:
            print(f"→ 실패: {e}")

    return "\n\n".join(all_text)


def test_solar_chat(context: str):
    """파싱된 전체 문서를 context로 Solar Chat API 호출."""
    print(f"\n{'─'*70}")
    print(f"[3] Solar Chat API")
    print(f"{'─'*70}")

    question = "Based on the documents, who is the project manager of the Alpha project and what team do they belong to?"
    prompt   = f"[Reference Documents]\n{context}\n\n[Question]\n{question}"
    mb       = len(prompt.encode()) / (1024 ** 2)

    print(f"  context 크기: {mb:.4f} MB ({len(prompt)}자)")
    print(f"  질문: {question}")
    try:
        resp   = _post_json("chat/completions", {
            "model":    "solar-pro3",
            "messages": [{"role": "user", "content": prompt}],
        })
        answer = resp["choices"][0]["message"]["content"]
        tokens = resp["usage"]["total_tokens"]
        print(f"  답변: {answer[:120]}...")
        print(f"  총 토큰: {tokens}")
        tracker.record("solar-pro3", mb)
        print(f"  ✓ 성공")
    except Exception as e:
        print(f"  ✗ 실패: {e}")


def test_embedding(context: str):
    """파싱된 전체 텍스트를 청킹해 embedding-query API 호출."""
    print(f"\n{'─'*70}")
    print(f"[4] Embedding API")
    print(f"{'─'*70}")

    # 500자 단위로 청킹
    CHUNK = 500
    chunks = [context[i:i+CHUNK] for i in range(0, len(context), CHUNK) if context[i:i+CHUNK].strip()]
    print(f"  청크 {len(chunks)}개 (각 {CHUNK}자)")

    total_mb = 0.0
    for i, chunk in enumerate(chunks):
        mb = len(chunk.encode()) / (1024 ** 2)
        total_mb += mb
        try:
            resp = _post_json("embeddings", {
                "model": "embedding-query",
                "input": chunk,
            })
            dim = len(resp["data"][0]["embedding"])
            tracker.record("embedding-query", mb)
            print(f"  청크 {i+1:>3}/{len(chunks)}  dim={dim}  {mb:.5f} MB  ✓")
        except Exception as e:
            print(f"  청크 {i+1:>3}/{len(chunks)}  ✗ 실패: {e}")

    print(f"  총 임베딩 용량: {total_mb:.4f} MB")


# ── 진입점 ────────────────────────────────────────────────────────────────

def main():
    if not API_KEY:
        print("❌ UPSTAGE_API_KEY 환경변수가 설정되지 않았습니다.")
        sys.exit(1)

    pdfs = sorted(CORPUS_DIR.glob("*.pdf")) if CORPUS_DIR.exists() else []
    if not pdfs:
        print(f"❌ PDF를 찾을 수 없습니다: {CORPUS_DIR}")
        sys.exit(1)

    print("=" * 70)
    print(f"Upstage API 호출 테스트  |  corpus: {CORPUS_DIR}")
    print(f"PDF {len(pdfs)}개: {[p.name for p in pdfs]}")
    print("=" * 70)

    # [1] Classify — 모든 PDF
    test_document_classify(pdfs)

    # [2] Parse — 모든 PDF, 파싱 텍스트 수집
    full_context = test_document_parse(pdfs)

    # [3] Chat — 파싱된 전체 텍스트를 context로
    test_solar_chat(full_context)

    # [4] Embedding — 파싱된 전체 텍스트를 청킹해 임베딩
    test_embedding(full_context)

    # 최종 결과 테이블
    tracker.print_table()


if __name__ == "__main__":
    main()
