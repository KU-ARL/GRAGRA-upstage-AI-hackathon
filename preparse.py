"""
preparse.py — corpus 전체 PDF를 Upstage Document Parse API로 미리 파싱

결과를 results/parse_cache/{filename}.json 에 저장합니다.
팀원들은 git pull 후 API 없이 build_index()를 실행할 수 있습니다.

실행:
    python preparse.py                          # 기본 corpus 디렉토리
    python preparse.py --corpus path/to/pdfs   # 직접 경로 지정
    python preparse.py --force                  # 캐시 무시하고 재파싱
"""

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import CORPUS_DIR, PARSE_CACHE_DIR
from modules.parser_upstage import _call_api, _cache_path


def preparse(corpus_dir: str, force: bool = False) -> None:
    api_key = os.environ.get("UPSTAGE_API_KEY", "")
    if not api_key:
        print("❌ UPSTAGE_API_KEY 환경변수가 필요합니다.")
        sys.exit(1)

    pdf_files = sorted(Path(corpus_dir).glob("*.pdf"))
    if not pdf_files:
        print(f"❌ PDF를 찾을 수 없습니다: {corpus_dir}")
        sys.exit(1)

    Path(PARSE_CACHE_DIR).mkdir(parents=True, exist_ok=True)

    total   = len(pdf_files)
    done    = 0
    skipped = 0
    failed  = 0

    print(f"{'='*60}")
    print(f"Upstage Document Parse 사전 파싱")
    print(f"  corpus : {corpus_dir}")
    print(f"  cache  : {PARSE_CACHE_DIR}")
    print(f"  PDF    : {total}개")
    print(f"{'='*60}\n")

    for i, pdf in enumerate(pdf_files, 1):
        cache = _cache_path(str(pdf))
        prefix = f"[{i:>3}/{total}]"

        if cache.exists() and not force:
            print(f"{prefix} [SKIP] {pdf.name}  (캐시 있음)")
            skipped += 1
            continue

        mb = pdf.stat().st_size / (1024 ** 2)
        print(f"{prefix} [파싱] {pdf.name}  ({mb:.3f} MB)  ", end="", flush=True)
        try:
            import json
            pages   = _call_api(str(pdf), api_key)
            payload = {
                "source": pdf.name,
                "model":  "document-parse",
                "pages":  pages,
            }
            cache.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            n_chars = sum(len(p["text"]) for p in pages)
            print(f"→ {len(pages)}페이지, {n_chars}자  ✓")
            done += 1
            time.sleep(1)   # Rate Limit 방지

        except Exception as e:
            print(f"→ 실패: {e}")
            failed += 1

    print(f"\n{'='*60}")
    print(f"완료: {done}개 파싱  |  {skipped}개 스킵  |  {failed}개 실패")
    print(f"저장 위치: {Path(PARSE_CACHE_DIR).resolve()}")
    if done > 0:
        print(f"\n팀원 공유 방법:")
        print(f"  git add results/parse_cache/")
        print(f"  git commit -m 'feat: add DP parse cache for corpus'")
        print(f"  git push")
    print(f"{'='*60}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Corpus 사전 파싱")
    parser.add_argument("--corpus", default=CORPUS_DIR, help="PDF 디렉토리 경로")
    parser.add_argument("--force",  action="store_true", help="캐시 무시하고 재파싱")
    args = parser.parse_args()
    preparse(args.corpus, args.force)
