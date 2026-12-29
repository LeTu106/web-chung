"""Giá dầu giao ngay theo ngày của Cơ quan Thông tin Năng lượng Mỹ (EIA). Không cần khóa, thuộc phạm vi công cộng."""

from __future__ import annotations

from datetime import date

import httpx
import xlrd

from .base import Source, fetch_file

SOURCE = Source("eia", "EIA", "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RBRTE&f=D", public_display=True)
URL = "https://www.eia.gov/dnav/pet/hist_xls/{}d.xls"


def parse(content: bytes, series: str) -> dict[date, float]:
    book = xlrd.open_workbook(file_contents=content)
    sheet = book.sheet_by_name("Data 1")
    if series not in sheet.row_values(1):
        raise ValueError("Tệp EIA không đúng chuỗi số liệu")
    out = {}
    for i in range(3, sheet.nrows):
        day, value = sheet.cell(i, 0), sheet.cell(i, 1)
        if day.ctype == xlrd.XL_CELL_DATE and value.ctype == xlrd.XL_CELL_NUMBER and value.value > 0:
            out[xlrd.xldate_as_datetime(day.value, book.datemode).date()] = float(value.value)
    return out


def fetch(wanted: dict[str, str]):
    with httpx.Client(timeout=60, follow_redirects=True) as http:
        return {code: parse(fetch_file(http, URL.format(s)), s) for code, s in wanted.items()}, None
