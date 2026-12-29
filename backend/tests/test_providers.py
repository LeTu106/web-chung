from datetime import date, datetime

import httpx
import pytest
from ssi_sdk.models import ForeignRoomMessage, SecuritiesSummary, TradeMessage

from app.config import VN
from app.providers import fhsc
from app.providers.sample import SampleProvider
from app.providers.ssi import STOCK, parse_day, to_bar, to_quote

NOW = datetime(2026, 12, 29, 10, 0, tzinfo=VN)


def summary(**kw):
    raw = {
        "symbol": "FPT", "tradingDate": "2026/12/29", "priceChange": "500", "open": "95500", "high": "97000",
        "low": "95000", "close": "96500", "average": "96100", "totalMatch": "1200000",
        "totalMatchValue": "115320000000", "totalForeignBuyValue": "1000000", "totalForeignSellValue": "2000000",
    } | kw
    return SecuritiesSummary.from_list([raw])[0]


@pytest.mark.parametrize("text", ["2026/12/29", "29/12/2026", "2026-12-29T00:00:00", "20261229", "2026/12/29 09:15:00"])
def test_parse_day(text):
    assert parse_day(text) == date(2026, 12, 29)


def test_parse_day_bad():
    assert parse_day("") is None and parse_day(None) is None and parse_day("abc") is None


def test_ssi_bar_derives_reference_price():
    b = to_bar(summary())
    assert (b.close, b.ref, b.volume, b.average) == (96500, 96000, 1200000, 96100)
    assert (b.foreign_buy_value, b.foreign_sell_value) == (1e6, 2e6)


def test_ssi_bar_skips_untraded_session():
    assert to_bar(summary(close="0")) is None


def test_ssi_only_common_stocks():
    assert STOCK.fullmatch("FPT") and STOCK.fullmatch("A32")
    assert not STOCK.fullmatch("CFPT2601") and not STOCK.fullmatch("E1VFVN30")


def test_ssi_stream_messages():
    q = to_quote(TradeMessage.from_dict({"s": "FPT", "p": "96500", "q": 100, "v": "2000", "a": "96000"}), NOW)
    assert (q.price, q.volume, q.value) == (96500, 2000, 96000 * 2000)
    assert to_quote(TradeMessage.from_dict({"s": "FPT", "p": "ATO"}), NOW) is None
    r = to_quote(ForeignRoomMessage.from_dict({"s": "FPT", "bv": 5, "sv": 7}), NOW)
    assert (r.price, r.foreign_buy_value, r.foreign_sell_value) == (None, 5, 7)


def test_fhsc_unmapped_returns_nothing(monkeypatch):
    monkeypatch.setattr(fhsc, "load_fields", lambda: {k: [] for k in fhsc.KEYS})
    p = fhsc.FhscProvider("x", httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("không được gọi"))))
    assert not p.ready and p.financials("FPT", 5) == []


def test_fhsc_mapping(monkeypatch):
    monkeypatch.setattr(fhsc, "load_fields", lambda: {
        "revenue": ["a"], "net_profit": ["b"], "total_assets": [], "equity": ["c"], "interest_debt": ["d", "e"]})

    def reply(request):
        assert request.headers["X-FH-APIKEY"] == "khoa"
        kind, period = request.url.params["type"], request.url.params["period"]
        row = {"a": 10, "b": -2} if kind == "income-statement" else {"c": 50, "d": 3, "e": None}
        quarter = 3 if period == "quarterly" else None
        return httpx.Response(200, json={"error_code": "0", "data": [{"year": 2026, "quarter": quarter, **row}]})

    p = fhsc.FhscProvider("khoa", httpx.Client(transport=httpx.MockTransport(reply), base_url="https://x"))
    q, y = p.financials("FPT", 1)
    assert (q.year, q.quarter, q.revenue, q.net_profit, q.equity, q.interest_debt, q.total_assets) == (2026, 3, 10, -2, 50, 3, None)
    assert y.quarter == 0


def test_fhsc_error_does_not_leak_key(monkeypatch):
    monkeypatch.setattr(fhsc, "load_fields", lambda: {k: ["x"] for k in fhsc.KEYS})
    p = fhsc.FhscProvider("bi-mat", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401)), base_url="https://x"))
    with pytest.raises(fhsc.FhscError) as e:
        p.financials("FPT", 1)
    assert "bi-mat" not in str(e.value)


def test_sample_is_labelled_and_deterministic():
    a, b = SampleProvider(date(2026, 12, 29)), SampleProvider(date(2026, 12, 29))
    assert a.source.is_sample and a.source.name == "DỮ LIỆU MẪU"
    assert all(s.symbol.startswith("MAU") and not STOCK.fullmatch(s.symbol) for s in a.securities())
    assert a.daily_bars("MAU05", date(2025, 1, 1), date(2025, 3, 1)) == b.daily_bars("MAU05", date(2025, 1, 1), date(2025, 3, 1))
