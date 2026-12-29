"""Báo cáo tài chính từ FHSC (Finhay) Open API.

Tài liệu công khai của FHSC chưa liệt kê mã chỉ tiêu của bảng cân đối và kết quả kinh doanh. Vì vậy
bảng ánh xạ nằm trong `fhsc_fields.json` và để trống cho tới khi đối chiếu với báo cáo gốc bằng lệnh
`python -m app.check_source fhsc`. Chưa ánh xạ thì số liệu để trống, chương trình không tự đoán.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

from .base import Financial, Source

BASE_URL = "https://open-api.fhsc.com.vn"
FIELDS_FILE = Path(__file__).with_name("fhsc_fields.json")
KEYS = ("revenue", "net_profit", "total_assets", "equity", "interest_debt")


class FhscError(RuntimeError):
    pass


def load_fields() -> dict[str, list[str]]:
    data = json.loads(FIELDS_FILE.read_text(encoding="utf-8"))
    return {k: data.get(k, []) for k in KEYS}


def pick(row: dict, codes: list[str]) -> float | None:
    """Cộng các mã đã ánh xạ. Mọi mã đều trống thì trả None."""
    values = [row[c] for c in codes if isinstance(row.get(c), (int, float))]
    return float(sum(values)) if values else None


class FhscProvider:
    source = Source("fhsc", "FHSC Open API", "https://developers.fhsc.com.vn")

    def __init__(self, api_key: str, client: httpx.Client | None = None):
        self.fields = load_fields()
        self._client = client or httpx.Client(base_url=BASE_URL, timeout=30)
        self._headers = {"X-FH-APIKEY": api_key}

    @property
    def ready(self) -> bool:
        return all(self.fields[k] for k in ("revenue", "net_profit", "equity"))

    def statement(self, symbol: str, kind: str, period: str, page: int = 1) -> list[dict]:
        for attempt in range(4):
            r = self._client.get(
                "/market/v2/financial-statement/statement", headers=self._headers,
                params={"symbol": symbol, "type": kind, "period": period, "limit": 5, "page": page},
            )
            if r.status_code != 429:
                break
            time.sleep(15 * (attempt + 1))
        if r.status_code != 200:
            raise FhscError(f"FHSC trả lỗi HTTP {r.status_code}")
        body = r.json()
        if str(body.get("error_code")) != "0":
            raise FhscError(f"FHSC báo lỗi {body.get('error_code')}: {body.get('message')}")
        return body.get("data") or []

    def financials(self, symbol: str, years: int) -> list[Financial]:
        if not self.ready:
            return []
        out = []
        for period, need in (("quarterly", years * 4 + 4), ("annual", years)):
            rows: dict[tuple[int, int], dict] = {}
            for kind in ("income-statement", "balance-sheet"):
                for page in range(1, (need + 4) // 5 + 1):
                    batch = self.statement(symbol, kind, period, page)
                    for row in batch:
                        rows.setdefault((row["year"], row.get("quarter") or 0), {}).update(row)
                    if len(batch) < 5:
                        break
            for (year, quarter), row in rows.items():
                out.append(Financial(symbol, year, quarter, *(pick(row, self.fields[k]) for k in KEYS)))
        return out
