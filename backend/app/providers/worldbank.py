"""Giá hàng hóa bình quân tháng của World Bank ("Pink Sheet"). Không cần khóa, giấy phép CC BY 4.0."""

from __future__ import annotations

import io
import re
from datetime import date, datetime

import httpx
from openpyxl import load_workbook

from .base import Source, fetch_file

SOURCE = Source("worldbank", "World Bank Pink Sheet", "https://www.worldbank.org/en/research/commodity-markets", public_display=True)
# Địa chỉ tệp đổi theo năm nên phải tìm trên trang giới thiệu. Địa chỉ dưới đây chỉ dùng khi không tìm thấy.
FALLBACK = "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx"
LINK = re.compile(r"https://thedocs\.worldbank\.org/[\w./-]+/CMO-Historical-Data-Monthly\.xlsx")
MONTH = re.compile(r"(\d{4})M(\d{2})")


def key(text: object) -> str:
    """Bỏ dấu cách, dấu sao và ký hiệu để tên cột không lệch vì định dạng."""
    return re.sub(r"[^a-z0-9$]", "", str(text or "").lower())


def find_link(html: str) -> str:
    m = LINK.search(html)
    return m.group(0) if m else FALLBACK


def parse(content: bytes, wanted: dict[str, tuple[str, str]]) -> tuple[dict[str, dict[date, float]], date | None]:
    """`wanted`: mã hàng hóa -> (tên cột, đơn vị). Cột không khớp cả tên lẫn đơn vị thì bỏ qua, không đoán."""
    book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    rows = list(book["Monthly Prices"].iter_rows(values_only=True))
    first = next(i for i, r in enumerate(rows) if r and MONTH.fullmatch(str(r[0] or "").strip()))
    published = None
    for r in rows[:first]:
        for cell in r:
            m = re.search(r"Updated on (\w+ \d{1,2}, \d{4})", str(cell or ""))
            if m:
                published = datetime.strptime(m.group(1), "%B %d, %Y").date()
    names, units = rows[first - 2], rows[first - 1]
    columns = {(key(n), key(u)): i for i, (n, u) in enumerate(zip(names, units)) if n}
    out: dict[str, dict[date, float]] = {}
    for code, (name, unit) in wanted.items():
        i = columns.get((key(name), key(unit)))
        if i is None:
            continue
        series = {}
        for r in rows[first:]:
            m = MONTH.fullmatch(str(r[0] or "").strip())
            if m and i < len(r) and isinstance(r[i], (int, float)) and r[i] > 0:
                series[date(int(m.group(1)), int(m.group(2)), 1)] = float(r[i])
        out[code] = series
    return out, published


def fetch(wanted: dict[str, tuple[str, str]]):
    with httpx.Client(timeout=60, follow_redirects=True) as http:
        try:
            link = find_link(fetch_file(http, SOURCE.url).decode("utf-8", "replace"))
        except httpx.HTTPError:
            link = FALLBACK
        return parse(fetch_file(http, link), wanted)
