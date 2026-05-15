"""
parser.py — PDF 파서 factory

config.PARSE_BACKEND 값에 따라 구현체를 선택합니다.
  upstage    → parser_upstage.parse_pdf   (Upstage Document Parse API)
  pdfplumber → parser_pdfplumber.parse_pdf (로컬, 0pt/흰색 필터링)
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import PARSE_BACKEND


def parse_pdf(pdf_path: str) -> list[dict]:
    """PDF를 파싱하여 [{page: int, text: str}, ...] 반환.

    PARSE_BACKEND에 따라 Upstage API 또는 pdfplumber를 사용합니다.
    Upstage API 실패 시 pdfplumber로 자동 fallback합니다.
    """
    if PARSE_BACKEND == "upstage":
        try:
            from .parser_upstage import parse_pdf as _parse
            return _parse(pdf_path)
        except Exception as e:
            print(f"    [경고] Upstage 파서 실패, pdfplumber fallback: {e}")
            from .parser_pdfplumber import parse_pdf as _parse
            return _parse(pdf_path)
    else:
        from .parser_pdfplumber import parse_pdf as _parse
        return _parse(pdf_path)
