"""
parser_pdfplumber.py — pdfplumber 로컬 파서 (API 불필요 fallback)

문자별 font size / color 속성을 검사하여 0pt 폰트와 흰색 폰트를 제거합니다.
제거 시 공백으로 대체해 단어 경계를 보존합니다.
"""

import re


def _is_white(color) -> bool:
    """색상값이 흰색(또는 거의 흰색)인지 판별합니다."""
    if color is None:
        return False
    if isinstance(color, (int, float)):          # grayscale
        return color >= 0.95
    if isinstance(color, (list, tuple)):
        if len(color) == 3:                       # RGB
            return all(c >= 0.95 for c in color)
        if len(color) == 4:                       # CMYK
            return all(c <= 0.05 for c in color)
    return False


def parse_pdf(pdf_path: str, **_) -> list[dict]:
    """pdfplumber로 PDF를 파싱합니다.

    반환: [{page: int, text: str}, ...]
    """
    import pdfplumber

    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            chars = page.chars or []
            visible, removed = [], 0

            for ch in chars:
                txt   = ch.get("text", "")
                size  = ch.get("size") or 0
                color = ch.get("non_stroking_color")

                if not txt.strip():
                    visible.append(txt)
                elif size < 1 or _is_white(color):
                    removed += 1
                    visible.append(" ")   # 단어 경계 유지
                else:
                    visible.append(txt)

            if removed:
                print(f"    [보안-파싱] 0pt/흰색 폰트 {removed}자 제거")

            text = re.sub(r" {2,}", " ", "".join(visible)).strip()
            if text:
                pages.append({"page": i + 1, "text": text})

    return pages
