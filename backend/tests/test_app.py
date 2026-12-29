"""Kiểm thử trọn luồng trên PostgreSQL thật. Cần biến TEST_DATABASE_URL."""

import os
from datetime import date, datetime, timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app import auth, db, ingest
from app.api import SCREEN_FIELDS, create_app
from app.config import VN, Settings
from app.providers.base import DailyBar, QuoteUpdate, Security
from app.providers.sample import SampleProvider
from app.worker import in_session, last_completed_day, sync_all

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Chưa đặt TEST_DATABASE_URL")
TODAY = datetime.now(VN).date()


@pytest.fixture(scope="module")
def client():
    with psycopg.connect(URL, row_factory=dict_row) as conn:
        assert "test" in conn.info.dbname, "Chỉ chạy trên cơ sở dữ liệu kiểm thử"
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
        conn.commit()
        db.init(conn, "sample")
        p = SampleProvider(TODAY)
        sync_all(conn, p, p, 5, TODAY - timedelta(days=1))
        ingest.save_quotes(conn, "sample", [QuoteUpdate("MAU01", TODAY, datetime.now(VN), price=20000, volume=100, value=2e6)])
    s = Settings(database_url=URL, data_mode="sample", session_secret="s" * 40, password_hash=auth.hash_password("dung"))
    with TestClient(create_app(s)) as c:
        yield c


@pytest.fixture()
def conn(client):
    with psycopg.connect(URL, row_factory=dict_row) as c:
        yield c


def test_everything_needs_login(client):
    client.cookies.clear()
    for method, path in [("get", "/api/board"), ("get", "/api/status"), ("get", "/api/stocks/MAU01"), ("get", "/api/filters"),
                         ("put", "/api/watchlist/MAU01"), ("delete", "/api/watchlist/MAU01"), ("delete", "/api/filters/1")]:
        assert getattr(client, method)(path).status_code == 401, path
    assert client.post("/api/screener", json={}).status_code == 401
    assert client.post("/api/filters", json={"name": "x", "criteria": {}}).status_code == 401
    assert client.post("/api/login", json={"password": "sai"}).status_code == 401
    assert client.post("/api/login", json={"password": "dung"}).status_code == 200


def test_board(client):
    rows = client.get("/api/board").json()["rows"]
    assert len(rows) == 45
    first = rows[0]
    assert first["symbol"] == "MAU01" and first["price"] == 20000
    assert first["ref"] and first["ceiling"] > first["ref"] > first["floor"]  # giá mới không xóa tham chiếu
    assert first["source"] == "sample" and first["updated_at"]


def test_stock_detail(client):
    d = client.get("/api/stocks/mau05").json()
    assert d["info"]["board"] == "UPCOM" and len(d["bars"]) > 1200
    assert d["metrics"]["sources"] == ["sample"] and len(d["foreign"]) == 60
    assert {x["quarter"] for x in d["financials"]} == {0, 1, 2, 3, 4}
    assert client.get("/api/stocks/XXX").status_code == 404


def test_split_is_adjusted(client):
    """MAU05 chia thưởng 100%: chuỗi điều chỉnh không được có cú sụt gần 50%."""
    closes = [b["close"] for b in client.get("/api/stocks/MAU05").json()["bars"]]
    assert min(b / a for a, b in zip(closes, closes[1:])) > 0.75


def test_screener_matches_independent_filter(client):
    everything = client.post("/api/screener", json={}).json()
    assert everything["total"] == 45 == len(everything["rows"])
    body = {"criteria": [{"field": "pe", "max": 15}, {"field": "roe", "min": 0.1}], "boards": ["PRIME"]}
    got = {r["symbol"] for r in client.post("/api/screener", json=body).json()["rows"]}
    want = {r["symbol"] for r in everything["rows"] if r["segment"] == "PRIME" and r["pe"] is not None and r["pe"] <= 15
            and r["roe"] is not None and r["roe"] >= 0.1}
    assert got == want and got


def test_screener_rejects_unknown_field(client):
    assert client.post("/api/screener", json={"criteria": [{"field": "1;DROP TABLE metrics", "min": 1}]}).status_code == 422
    assert len(SCREEN_FIELDS) == 14


def test_losses_and_banks_are_blank(client):
    rows = {r["symbol"]: r for r in client.post("/api/screener", json={}).json()["rows"]}
    assert rows["MAU07"]["pe"] is None and rows["MAU07"]["roe"] < 0
    assert rows["MAU03"]["debt_to_equity"] is None
    assert rows["MAU30"]["vs_ma200"] is None and rows["MAU30"]["vs_ma20"] is not None


def test_watchlist_and_filters(client):
    client.put("/api/watchlist/MAU02")
    assert next(r for r in client.get("/api/board").json()["rows"] if r["symbol"] == "MAU02")["watched"]
    client.delete("/api/watchlist/MAU02")
    saved = client.post("/api/filters", json={"name": "Rẻ", "criteria": {"criteria": [{"field": "pb", "max": 1}]}}).json()
    assert client.get("/api/filters").json()[0]["criteria"]["criteria"][0]["max"] == 1
    client.delete(f"/api/filters/{saved['id']}")
    assert client.get("/api/filters").json() == []


def test_metrics_with_unknown_source_are_hidden(client, conn):
    conn.execute("UPDATE metrics SET sources='{sample,la}' WHERE symbol='MAU44'")
    conn.commit()
    assert "MAU44" not in {r["symbol"] for r in client.post("/api/screener", json={}).json()["rows"]}


def test_sample_and_live_never_mix(conn):
    with pytest.raises(db.WrongDataMode):
        db.init(conn, "live")


def test_new_day_clears_yesterday(conn):
    ingest.save_quotes(conn, "sample", [QuoteUpdate("MAU09", TODAY, datetime.now(VN), price=1000, volume=5, ref=900)])
    ingest.save_quotes(conn, "sample", [QuoteUpdate("MAU09", TODAY + timedelta(days=1), datetime.now(VN), ref=1000)])
    r = conn.execute("SELECT price, volume, ref FROM quotes WHERE symbol='MAU09'").fetchone()
    assert (r["price"], r["volume"], r["ref"]) == (None, None, 1000)


def test_transfer_keeps_board_history(conn):
    class P(SampleProvider):
        def securities(self):
            return [Security("MAU10", "Công ty Mẫu 10", "HOSE", "STANDARD")]

    ingest.sync_securities(conn, P(TODAY), TODAY)
    rows = conn.execute("SELECT board, valid_to FROM listings WHERE symbol='MAU10' ORDER BY valid_from").fetchall()
    assert [r["board"] for r in rows] == ["UPCOM", "HOSE"]
    assert rows[0]["valid_to"] == TODAY - timedelta(days=1) and rows[1]["valid_to"] is None


def test_ex_date_today_adjusts_history_once():
    from app.formulas import Bar

    # Lịch sử đã điều chỉnh một lần chia tách trước đó; hôm nay tham chiếu còn một nửa
    bars = [Bar(TODAY - timedelta(days=2), 10, 10, 10, 10000, 1, 1, 20000), Bar(TODAY - timedelta(days=1), 10, 10, 10, 10000, 1, 1, 10000)]
    quote = {"day": TODAY, "price": 5100, "ref": 5000}
    assert [b.close for b in ingest.with_today(bars, quote, True, "HOSE")] == [5000, 5000]
    assert [b.close for b in ingest.with_today(bars, {**quote, "ref": 10000}, False, "HOSE")] == [10000, 10000]


def test_sessions_and_days():
    tue = datetime(2026, 12, 29, 10, 0, tzinfo=VN)
    assert in_session(tue) and not in_session(tue.replace(hour=16)) and not in_session(datetime(2026, 12, 27, 10, tzinfo=VN))
    assert last_completed_day(tue) == date(2026, 12, 28)
    assert last_completed_day(tue.replace(hour=15, minute=30)) == date(2026, 12, 29)


def test_auth():
    h = auth.hash_password("mật khẩu")
    assert auth.check_password("mật khẩu", h) and not auth.check_password("khác", h) and not auth.check_password("", "")
    t = auth.new_session("k" * 32)
    assert auth.valid_session("k" * 32, t) and not auth.valid_session("z" * 32, t) and not auth.valid_session("k" * 32, None)
    assert not auth.valid_session("k" * 32, t, now=9e9)
    lock = auth.Throttle(limit=2)
    lock.fail(); lock.fail()
    assert lock.blocked()


def test_bars_resync_is_idempotent(conn):
    p = SampleProvider(TODAY)
    before = conn.execute("SELECT count(*) AS n FROM daily_bars").fetchone()["n"]
    ingest.sync_bars(conn, p, "MAU01", TODAY - timedelta(days=1), 5)
    assert conn.execute("SELECT count(*) AS n FROM daily_bars").fetchone()["n"] == before
    assert isinstance(p.daily_bars("MAU01", TODAY - timedelta(days=9), TODAY)[0], DailyBar)
