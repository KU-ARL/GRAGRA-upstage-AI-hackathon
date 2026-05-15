"""
parser_upstage.py — Upstage Document Parse API 파서

PDF를 시각적으로 렌더링하므로 0pt/흰색 hidden text가 자연스럽게 제외됩니다.
응답의 markdown/text 필드는 항상 비어있으므로 elements[].content.html만 사용합니다.
"""

import json
import os
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str):
        s = data.strip()
        if s:
            self._parts.append(s)

    def text(self) -> str:
        return " ".join(self._parts)


def _html_to_text(html: str) -> str:
    ex = _TextExtractor()
    ex.feed(html)
    return ex.text()


def parse_pdf(pdf_path: str, api_key: str = "") -> list[dict]:
    """Upstage Document Parse API로 PDF를 파싱합니다.

    반환: [{page: int, text: str}, ...]
    """
    api_key = api_key or os.environ.get("UPSTAGE_API_KEY", "")

    boundary = "----UpstageDocParseBoundary"
    with open(pdf_path, "rb") as f:
        file_data = f.read()
    fname = os.path.basename(pdf_path)

    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="model"\r\n\r\n'
        f"document-parse\r\n"
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="document"; filename="{fname}"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode() + file_data + f"\r\n--{boundary}--\r\n".encode()

    req = urllib.request.Request(
        url     = "https://api.upstage.ai/v1/document-digitization",
        data    = body,
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type":  f"multipart/form-data; boundary={boundary}",
        },
    )

    data = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                wait = 2 ** attempt * 3
                print(f"    [429] Rate limit, {wait}초 후 재시도 ({attempt+1}/3)...")
                time.sleep(wait)
            else:
                raise

    page_html: dict[int, list[str]] = {}
    for elem in data.get("elements", []):
        pg   = elem.get("page", 1)
        html = elem.get("content", {}).get("html", "")
        if html:
            page_html.setdefault(pg, []).append(html)

    if not page_html:
        full_html = data.get("content", {}).get("html", "")
        if full_html:
            page_html[1] = [full_html]

    pages = []
    for pg in sorted(page_html):
        text = _html_to_text(" ".join(page_html[pg]))
        if text:
            pages.append({"page": pg, "text": text})

    return pages
