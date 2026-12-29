"""Kiểm thử tin doanh nghiệp và nhận định trên PostgreSQL thật. Cần biến TEST_DATABASE_URL."""

import os
from datetime import datetime, timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app import auth, db
from app.api import create_app
from app.config import VN, Settings
from app.posts import is_web_link

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Chưa đặt TEST_DATABASE_URL")
NOW = datetime.now(VN)
NEWS = {"kind": "company", "status": "published", "title": "DỮ LIỆU MẪU: tin thử", "body": "Nội dung", "symbols": ["mau01", "MAU01", "ZZZ"],
        "source_name": "Nguồn thử", "source_url": "https://example.com/a", "data_at": NOW.isoformat()}
DAILY = {"kind": "market", "status": "published", "title": "DỮ LIỆU MẪU: nhận định thử", "body": "Thị trường 100%",
         "market_day": NOW.date().isoformat(), "source_name": "Nguồn thử", "data_at": NOW.isoformat()}


def settings(**kw):
    return Settings(**{"database_url": URL, "data_mode": "sample", "session_secret": "s" * 40,
                       "password_hash": auth.hash_password("dung"), "posts_database_url": "", **kw})


@pytest.fixture()
def client():
    with psycopg.connect(URL, row_factory=dict_row) as conn:
        assert "test" in conn.info.dbname, "Chỉ chạy trên cơ sở dữ liệu kiểm thử"
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
        conn.commit()
        db.init(conn, "sample")
        conn.execute("INSERT INTO sources (code, name) VALUES ('sample', 'DỮ LIỆU MẪU')")
        conn.execute("INSERT INTO securities (symbol, name, source, updated_at) VALUES ('MAU01', 'Mẫu', 'sample', now())")
    with TestClient(create_app(settings())) as c:
        c.post("/api/login", json={"password": "dung"})
        yield c


def test_needs_login(client):
    client.cookies.clear()
    for method, path in [("get", "/api/posts"), ("get", "/api/posts/1"), ("delete", "/api/posts/1")]:
        assert getattr(client, method)(path).status_code == 401, path
    assert client.post("/api/posts", json=NEWS).status_code == 401
    assert client.put("/api/posts/1", json=NEWS).status_code == 401


def test_publish_and_read(client):
    post_id = client.post("/api/posts", json=NEWS).json()["id"]
    p = client.get(f"/api/posts/{post_id}").json()
    assert p["symbols"] == ["MAU01", "ZZZ"] and p["known_symbols"] == ["MAU01"]
    assert p["published_at"] == p["updated_at"] and p["body"] == "Nội dung"
    assert client.get("/api/posts/999").status_code == 404
    assert client.get("/api/posts/99999999999").status_code == 422


@pytest.mark.parametrize("base, change, message", [
    (NEWS, {"source_name": " "}, "nguồn"), (NEWS, {"data_at": None}, "thời điểm"), (NEWS, {"body": ""}, "nội dung"),
    (NEWS, {"symbols": []}, "mã cổ phiếu"), (DAILY, {"market_day": None}, "ngày giao dịch"),
    (NEWS, {"data_at": (NOW + timedelta(days=1)).isoformat()}, "tương lai"),
])
def test_publishing_needs_source_and_time(client, base, change, message):
    r = client.post("/api/posts", json={**base, **change})
    assert r.status_code == 422 and message in r.json()["detail"]
    draft = client.post("/api/posts", json={**base, **change, "status": "draft"})
    assert draft.status_code == 200, "bản nháp được phép thiếu"
    assert client.get("/api/posts").json()["rows"] == []


def test_bad_input_is_rejected_even_in_drafts(client):
    for change in ({"title": ""}, {"source_url": "javascript:alert(1)"}, {"symbols": ["<b>"]}, {"kind": "khac"}, {"data_at": "2026-12-29T10:00:00"}):
        assert client.post("/api/posts", json={**NEWS, "status": "draft", **change}).status_code == 422, change


def test_edit_keeps_publish_time_and_unpublish_clears_it(client):
    path = f"/api/posts/{client.post('/api/posts', json=NEWS).json()['id']}"
    first = client.get(path).json()
    client.put(path, json={**NEWS, "title": "Đã sửa"})
    edited = client.get(path).json()
    assert edited["title"] == "Đã sửa" and edited["published_at"] == first["published_at"] and edited["updated_at"] > first["updated_at"]
    client.put(path, json={**NEWS, "status": "draft"})
    assert client.get(path).json()["published_at"] is None
    assert client.delete(path).status_code == 200 and client.get(path).status_code == 404
    assert client.put(path, json=NEWS).status_code == 404 and client.delete(path).status_code == 404


def test_listing_filters(client):
    news, daily = (client.post("/api/posts", json=p).json()["id"] for p in (NEWS, DAILY))
    draft = client.post("/api/posts", json={**DAILY, "status": "draft"}).json()["id"]

    def ids(query=""):
        return [r["id"] for r in client.get(f"/api/posts?{query}").json()["rows"]]

    assert ids() == [daily, news] and ids("status=draft") == [draft]
    assert ids("kind=market") == [daily] and ids("symbol=mau01") == [news]
    assert ids("q=TIN+THỬ") == [news] and ids("q=100%25") == [daily] and ids("q=zzz") == [news] and ids("q=_") == []
    page = client.get("/api/posts?limit=1").json()
    assert len(page["rows"]) == 1 and page["more"] and not client.get("/api/posts?limit=2").json()["more"]


def test_posts_survive_switch_from_sample_to_live(client):
    """Bài viết lúc chạy dữ liệu mẫu phải còn nguyên khi chuyển sang cơ sở dữ liệu thật."""
    name = "wc_test_live"
    live = psycopg.conninfo.make_conninfo(URL, dbname=name)
    with psycopg.connect(URL, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name}")
        conn.execute(f"CREATE DATABASE {name}")
        try:
            for s in (settings(posts_database_url=live), settings(database_url=live, data_mode="live", posts_database_url=live)):
                with TestClient(create_app(s)) as c:
                    c.post("/api/login", json={"password": "dung"})
                    if s.data_mode == "sample":
                        c.post("/api/posts", json=NEWS)
                    assert len(c.get("/api/posts").json()["rows"]) == 1
            assert conn.execute("SELECT count(*) FROM posts").fetchone()[0] == 0, "không ghi vào cơ sở dữ liệu mẫu"
        finally:
            conn.execute(f"DROP DATABASE {name}")


def test_web_link():
    assert is_web_link("https://hsx.vn/x") and not is_web_link("https://") and not is_web_link("//a.vn") and not is_web_link("http://[")
