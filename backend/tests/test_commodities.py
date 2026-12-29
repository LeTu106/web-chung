"""Kiểm thử trang Hàng hóa. Mọi con số trong tệp này là DỮ LIỆU MẪU để kiểm thử."""

import io
import os
from datetime import date, datetime, timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from psycopg.rows import dict_row

from app import auth, commodities, db
from app.api import create_app
from app.commodities import CATALOG
from app.config import VN, Settings
from app.formulas import months_before
from app.providers import eia, worldbank

URL = os.environ.get("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not URL, reason="Chưa đặt TEST_DATABASE_URL")
WANTED = {"brent": ("Crude oil, Brent", "($/bbl)"), "tsr20": ("Rubber, TSR20", "($/kg)"), "gold": ("Gold", "($/troy oz)")}


def workbook(rows):
    book = Workbook()
    book.active.title = "AFOSHEET"
    sheet = book.create_sheet("Monthly Prices")
    for r in rows:
        sheet.append(r)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


ROWS = [
    ["World Bank Commodity Price Data (The Pink Sheet)"], ["monthly prices"], ["(monthly series)"], ["Updated on December 02, 2026"],
    [None, "Crude oil, Brent", "Rubber, TSR20 **", "Gold"], [None, "($/bbl)", "($/kg)", "($/kg)"],
    ["2026M10", 70.5, "…", 1], ["2026M11", 71, 1.75, 2], [None, None, None, None],
]


def test_worldbank_parse():
    data, published = worldbank.parse(workbook(ROWS), WANTED)
    assert published == date(2026, 12, 2)
    assert data["brent"] == {date(2026, 10, 1): 70.5, date(2026, 11, 1): 71.0}
    assert data["tsr20"] == {date(2026, 11, 1): 1.75}  # ô "…" là thiếu số, không phải 0
    assert "gold" not in data  # đúng tên nhưng khác đơn vị thì không dùng


def test_worldbank_link():
    url = "https://thedocs.worldbank.org/en/doc/abc-0050012027/related/CMO-Historical-Data-Monthly.xlsx"
    assert worldbank.find_link(f'<a href="{url}">Monthly prices</a>') == url
    assert worldbank.find_link('<a href="https://example.com/CMO-Historical-Data-Monthly.xlsx">') == worldbank.FALLBACK


def test_eia_rejects_other_files():
    with pytest.raises(Exception):
        eia.parse(b"<html>khong phai Excel</html>", "RBRTE")


def test_catalog_is_complete():
    assert len({c.code for c in CATALOG}) == len(CATALOG)
    for c in CATALOG:
        assert c.links and len({x.symbol for x in c.links}) == len(c.links), c.code
        for x in c.links:
            assert x.effect in ("up", "down", "mixed") and x.reason and x.article.url.startswith("https://"), x


THIS_MONTH = datetime.now(VN).date().replace(day=1)
MONTHS = [months_before(THIS_MONTH, i) for i in range(62, 0, -1)]


def wave(start, scale):
    out = [start]
    for i in range(1, len(MONTHS)):
        out.append(out[-1] * (1 + scale * (0.05 if i % 3 else -0.08)))
    return dict(zip(MONTHS, out))


@pytest.fixture()
def client():
    with psycopg.connect(URL, row_factory=dict_row) as conn:
        assert "test" in conn.info.dbname, "Chỉ chạy trên cơ sở dữ liệu kiểm thử"
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
        conn.commit()
        db.init(conn, "sample")
        conn.execute("INSERT INTO sources (code, name) VALUES ('sample', 'DỮ LIỆU MẪU')")
        conn.execute("INSERT INTO securities (symbol, name, source, updated_at) VALUES ('BSR', 'Mẫu', 'sample', now())")
        conn.execute("INSERT INTO quotes (symbol, day, ref, price, source, updated_at) VALUES ('BSR', current_date, 20000, 21000, 'sample', now())")
        for m, v in wave(20000, 1).items():
            conn.execute("INSERT INTO daily_bars (symbol, day, open, high, low, close, volume, value, source, updated_at) VALUES ('BSR',%s,%s,%s,%s,%s,1,1,'sample',now())", (m, v, v, v, v))
        conn.commit()
    s = Settings(database_url=URL, data_mode="sample", session_secret="s" * 40, password_hash=auth.hash_password("dung"), posts_database_url="")
    with TestClient(create_app(s)) as c:
        c.post("/api/login", json={"password": "dung"})
        yield c


@pytest.fixture()
def conn(client):
    with psycopg.connect(URL, row_factory=dict_row) as c:
        yield c


@needs_db
def test_needs_login(client):
    client.cookies.clear()
    assert client.get("/api/commodities").status_code == 401 and client.get("/api/commodities/brent").status_code == 401


@needs_db
def test_empty_before_first_fetch(client):
    d = client.get("/api/commodities").json()
    assert len(d["rows"]) == len(CATALOG) and all(r["value"] is None and r["change_1m"] is None for r in d["rows"])
    assert [s["fetched_at"] for s in d["sources"]] == [None, None]
    assert client.get("/api/commodities/brent").json()["series"] == []
    assert client.get("/api/commodities/khongco").status_code == 404


@needs_db
def test_listing_and_detail(client, conn):
    commodities.save(conn, "worldbank", {"brent": wave(70, 1), "rice": {MONTHS[-1]: 400}}, date(2026, 12, 2), None)
    rows = {r["code"]: r for r in client.get("/api/commodities").json()["rows"]}
    brent = rows["brent"]
    assert brent["source"] == "worldbank" and brent["day"] == MONTHS[-1].isoformat()
    assert brent["change_1m"] == pytest.approx(0.05) or brent["change_1m"] == pytest.approx(-0.08)
    assert 0 <= brent["position_5y"] <= 1
    assert rows["rice"]["value"] == 400 and rows["rice"]["change_1m"] is None and rows["rice"]["position_5y"] is None
    stocks = {s["symbol"]: s for s in client.get("/api/commodities/brent").json()["stocks"]}
    assert stocks["BSR"]["change"] == pytest.approx(0.05) and stocks["BSR"]["correlation"] == pytest.approx(1)
    assert stocks["BSR"]["correlation_months"] == 36
    assert not stocks["PVD"]["known"] and stocks["PVD"]["price"] is None and stocks["PVD"]["correlation"] is None


@needs_db
def test_daily_series_wins_when_newer(client, conn):
    commodities.save(conn, "worldbank", {"brent": wave(70, 1)}, None, None)
    day = MONTHS[-1] + timedelta(days=20)
    commodities.save(conn, "eia", {"brent": {day: 99.5}}, None, None)
    d = client.get("/api/commodities/brent").json()
    assert (d["info"]["source"], d["info"]["value"], d["info"]["daily"]) == ("eia", 99.5, True)
    assert d["stocks"][0]["correlation"] == pytest.approx(1)  # tương quan vẫn dùng bình quân tháng


@needs_db
def test_failed_fetch_keeps_old_numbers(client, conn, monkeypatch):
    commodities.save(conn, "worldbank", {"gold": {MONTHS[-1]: 4000}}, date(2026, 12, 2), None)

    def broken(_):
        raise TimeoutError("bí mật")

    monkeypatch.setattr(commodities, "JOBS", {"worldbank": (broken, {"gold": None}), "eia": (lambda w: ({"brent": {MONTHS[-1]: 80}}, None), {"brent": ""})})
    assert commodities.refresh(conn) is False
    d = client.get("/api/commodities").json()
    wb, us = d["sources"]
    assert "TimeoutError" in wb["error"] and "bí mật" not in wb["error"] and wb["fetched_at"] and wb["published"] == "2026-12-02"
    assert us["error"] is None and next(r for r in d["rows"] if r["code"] == "gold")["value"] == 4000


@needs_db
def test_missing_column_is_reported(client, conn, monkeypatch):
    monkeypatch.setattr(commodities, "JOBS", {"worldbank": (lambda w: ({"gold": {MONTHS[-1]: 1}}, None), {"gold": None, "rice": None})})
    assert commodities.refresh(conn) is False
    assert "Gạo" in client.get("/api/commodities").json()["sources"][0]["error"]
