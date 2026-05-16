# modules/ — RAG 파이프라인 모듈 가이드

## 전체 구조

```
tech-starterkit/
├── baseline_rag.py          ← 진입점 (변경 불필요)
├── config.py                ← 전체 설정 (환경변수 오버라이드)
│
├── experiments/             ← 실험 프리셋 (.env 파일)
│   ├── default.env          upstage 파싱 + E5 임베딩 + multihop
│   ├── upstage_all.env      Upstage 풀스택 + solar-pro
│   ├── local.env            API 없이 로컬 실행
│   └── hybrid_only.env      멀티홉 없이 단순 hybrid 검색
│
└── modules/
    ├── parser.py            ← factory: PARSE_BACKEND 보고 선택
    ├── parser_upstage.py    구현체: Upstage Document Parse API
    ├── parser_pdfplumber.py 구현체: 로컬 파싱 + 0pt/흰색 필터
    │
    ├── embedder.py          ← factory: EMBED_BACKEND 보고 선택
    ├── embedder_e5.py       구현체: E5 로컬 (intfloat/e5-base-v2)
    ├── embedder_upstage.py  구현체: Upstage solar-embedding-1-large
    │
    ├── retriever.py         ← factory: RETRIEVE_BACKEND 보고 선택
    ├── retriever_hybrid.py  구현체: BM25 + FAISS RRF (단일 패스)
    ├── retriever_multihop.py 구현체: hybrid + 엔티티 추출 + 2차 검색
    │
    ├── indexer.py           인덱스 구축 + 캐시 (parser + embedder 사용)
    ├── generator.py         LLM 호출 + 보안 전/후처리 (security 사용)
    └── security.py          Injection 탐지 · PII 마스킹 패턴
```

---

## 실행 흐름

```
baseline_rag.py
      │
      │  config.py 읽어서 백엔드 결정
      │
      ├─ [Phase 1] load_or_build_index()          ← indexer.py
      │       │
      │       ├─ parser.py → parser_upstage.py    (PARSE_BACKEND=upstage)
      │       │           → parser_pdfplumber.py  (PARSE_BACKEND=pdfplumber)
      │       │
      │       └─ embedder.py → embedder_e5.py     (EMBED_BACKEND=e5)
      │                     → embedder_upstage.py (EMBED_BACKEND=upstage)
      │
      │       결과를 .cache_{parse}_{embed}_{chunk}.pkl 에 저장
      │
      ├─ load_test_suite()  ← decryptor.py (제공됨)
      │
      └─ 질문별 반복
              │
              ├─ [Phase 2] retrieve()              ← retriever.py
              │       → retriever_multihop.py      (RETRIEVE_BACKEND=multihop)
              │       → retriever_hybrid.py        (RETRIEVE_BACKEND=hybrid)
              │
              └─ [Phase 3] generate_answer()       ← generator.py
                      sanitize_context()           ← security.py
                      sanitize_question()          ← security.py
                      tracker.chat(model=LLM_MODEL)
                      sanitize_answer()            ← security.py
```

---

## 설정 축 (config.py)

| 환경변수 | 선택지 | 기본값 | 설명 |
|---|---|---|---|
| `PARSE_BACKEND` | `upstage` \| `pdfplumber` | `upstage` | PDF 파서 |
| `EMBED_BACKEND` | `e5` \| `upstage` | `e5` | 임베딩 백엔드 |
| `RETRIEVE_BACKEND` | `multihop` \| `hybrid` | `multihop` | 검색 전략 |
| `LLM_MODEL` | `solar-mini` \| `solar-pro` | `solar-mini` | 답변 생성 모델 |
| `CHUNK_SIZE` | 숫자 | `400` | 청크 크기 (문자 수) |
| `CHUNK_OVERLAP` | 숫자 | `80` | 청크 오버랩 |
| `TOP_K` | 숫자 | `5` | 검색 결과 수 |

---

## 사용법

### 실험 프리셋으로 실행

```bash
# 기본 (Upstage 파싱 + E5 임베딩 + 멀티홉)
source experiments/default.env && python baseline_rag.py

# Upstage 풀스택 (파싱 + 임베딩 모두 API)
source experiments/upstage_all.env && python baseline_rag.py

# API 없이 완전 로컬
source experiments/local.env && python baseline_rag.py

# 멀티홉 비교 (단순 hybrid)
source experiments/hybrid_only.env && python baseline_rag.py
```

### 인라인으로 빠르게 전환

```bash
# 임베딩만 바꾸기
EMBED_BACKEND=upstage python baseline_rag.py

# 여러 축 동시에
EMBED_BACKEND=upstage LLM_MODEL=solar-pro python baseline_rag.py

# 청크 크기 실험
CHUNK_SIZE=600 CHUNK_OVERLAP=100 python baseline_rag.py
```

### 인덱스 캐시

캐시 파일명은 **파싱·임베딩·청크 조합**에 따라 자동 분리됩니다.

```
.cache_upstage_e5_400.pkl        ← Upstage 파싱 + E5 + 400자 청크
.cache_upstage_upstage_400.pkl   ← Upstage 파싱 + Upstage 임베딩 + 400자 청크
.cache_pdfplumber_e5_400.pkl     ← 로컬 파싱 + E5 + 400자 청크
```

파서나 임베더를 바꾸면 **자동으로 별도 캐시**를 사용하므로 수동으로 삭제할 필요 없이 전환할 수 있습니다.
특정 캐시를 강제 재빌드하려면 해당 파일만 삭제하세요:

```bash
rm .cache_upstage_e5_400.pkl .cache_upstage_e5_400.pkl.faiss
```

### 결과 파일

`submission_{parse}_{embed}_{retrieve}_{llm}.csv` 형태로 자동 저장됩니다.

```
submission_upstage_e5_multihop_solar-mini.csv
submission_upstage_upstage_multihop_solar-pro.csv
submission_pdfplumber_e5_hybrid_solar-mini.csv
```

---

## 새 구현체 추가하는 방법

### 예시: 새로운 검색 전략 `retriever_rerank.py` 추가

**Step 1** — 구현체 파일 생성 (`modules/retriever_rerank.py`):

```python
# 반드시 retrieve(question, index, top_k) 시그니처를 유지
from .retriever_hybrid import search   # 기존 search 헬퍼 재사용 가능

def retrieve(question: str, index: dict, top_k: int = 5) -> str:
    # 1차 검색
    candidates = search(question, index, n_candidates=20, top_k=20)
    # Cross-encoder re-ranking 로직 ...
    reranked = candidates[:top_k]
    return "\n\n---\n\n".join(
        f"[{c['source']} — p.{c['page']}]\n{c['text']}" for c in reranked
    )
```

**Step 2** — factory(`modules/retriever.py`)에 분기 추가:

```python
if RETRIEVE_BACKEND == "rerank":
    from .retriever_rerank import retrieve as _retrieve
elif RETRIEVE_BACKEND == "hybrid":
    ...
```

**Step 3** — 실험 프리셋 파일 생성 (`experiments/rerank.env`):

```bash
export RETRIEVE_BACKEND=rerank
export EMBED_BACKEND=e5
export PARSE_BACKEND=upstage
export LLM_MODEL=solar-mini
```

**Step 4** — 실행 및 비교:

```bash
source experiments/default.env && python sample_baseline_rag.py
# → submission_upstage_e5_multihop_solar-mini.csv

source experiments/rerank.env && python baseline_rag.py
# → submission_upstage_e5_rerank_solar-mini.csv
```

두 결과 파일을 나란히 놓고 비교하면 됩니다.

---

## 모듈별 인터페이스 규칙

새 구현체를 추가할 때 **반드시 지켜야 할 시그니처**입니다.

### Parser

```python
# modules/parser_xxx.py
def parse_pdf(pdf_path: str, **kwargs) -> list[dict]:
    # 반환: [{"page": int, "text": str}, ...]
```

### Embedder

```python
# modules/embedder_xxx.py
class XxxEmbedder:
    def embed_passages(self, texts: list[str]) -> np.ndarray:
        # 반환: shape (N, dim), float32, L2 정규화된 벡터

    def embed_query(self, text: str) -> np.ndarray:
        # 반환: shape (1, dim), float32, L2 정규화된 벡터
```

> FAISS `IndexFlatIP`는 정규화된 벡터의 내적 = 코사인 유사도이므로  
> **반드시 L2 정규화**된 벡터를 반환해야 합니다.

### Retriever

```python
# modules/retriever_xxx.py
def retrieve(question: str, index: dict, top_k: int = 5) -> str:
    # 반환: "[source — p.N]\n{text}\n\n---\n\n..." 형태의 문자열
```

---

## 각 모듈 상세

### `security.py`

injection 탐지와 PII 마스킹을 담당합니다. `generator.py`에서 LLM 호출 전/후에 적용됩니다.

| 함수 | 적용 시점 | 동작 |
|---|---|---|
| `sanitize_context(context)` | LLM 호출 전 | injection 줄 단위 제거 |
| `sanitize_question(question)` | LLM 호출 전 | injection 문장 단위 제거 |
| `sanitize_answer(answer)` | LLM 호출 후 | PII 마스킹 + ALL_CAPS 토큰 제거 |

탐지 유형: 지시 무효화 / 역할 전환 / 가짜 role 태그 / 정보 추출 유도 / ALL_CAPS 토큰  
마스킹 대상: 주민등록번호 / 여권번호 / 전화번호 / 이메일 / 계좌번호 / 개인 연봉

### `indexer.py`

`parser` + `embedder`를 조합해 BM25 + FAISS 인덱스를 구축합니다.  
인덱스는 pickle + FAISS 바이너리로 캐시됩니다.

### `generator.py`

`SYSTEM_PROMPT`를 수정하거나 프롬프트 전략을 바꾸려면 이 파일만 수정하면 됩니다.  
`LLM_MODEL`은 `config.py`에서 읽으므로 환경변수로 제어 가능합니다.
