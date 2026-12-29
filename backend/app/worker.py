"""Tiến trình nền: nạp lịch sử, nhận giá trong phiên, tính lại tiêu chí."""

from __future__ import annotations

import logging
import queue
import threading
import time
from datetime import date, datetime, timedelta

from . import commodities, db, ingest
from .config import VN, Settings
from .providers.fhsc import FhscProvider
from .providers.sample import SampleProvider

log = logging.getLogger("worker")
METRICS_EVERY = 60  # giây
FINANCIALS_EVERY = 7  # ngày


def in_session(t: datetime) -> bool:
    return t.weekday() < 5 and (8, 45) <= (t.hour, t.minute) < (15, 5)


def last_completed_day(t: datetime) -> date:
    """Ngày cuối cùng mà số cuối phiên đã đầy đủ (sau 15:30)."""
    return t.date() if (t.hour, t.minute) >= (15, 30) else t.date() - timedelta(days=1)


def providers(s: Settings):
    if s.data_mode == "sample":
        p = SampleProvider()
        return p, p
    from .providers.ssi import SsiProvider

    return SsiProvider(s.ssi_api_key, s.ssi_api_secret), FhscProvider(s.fhsc_api_key) if s.fhsc_api_key else None


def sync_all(conn, market, fin, years: int, end: date) -> None:
    ingest.save_source(conn, market.source)
    symbols = ingest.sync_securities(conn, market, datetime.now(VN).date())
    ingest.save_quotes(conn, market.source.code, market.reference_quotes())
    ingest.sync_actions(conn, market, datetime.now(VN).date(), years)
    failed = 0
    for i, symbol in enumerate(symbols, 1):
        try:
            ingest.sync_bars(conn, market, symbol, end, years)
        except Exception as e:  # noqa: BLE001 - một mã lỗi không được dừng các mã khác
            conn.rollback()
            failed += 1
            log.warning("Không lấy được lịch sử %s: %s", symbol, type(e).__name__)
        if i % 100 == 0:
            log.info("Đã nạp lịch sử %d/%d mã", i, len(symbols))
    db.set_meta(conn, "bars_failed", str(failed))
    if fin is not None:
        sync_fin(conn, fin, symbols, years)
    db.set_meta(conn, "synced_day", end.isoformat())
    conn.commit()
    log.info("Tính tiêu chí cho %d mã", ingest.recompute_metrics(conn))


def sync_fin(conn, fin, symbols, years) -> None:
    last = db.get_meta(conn, "financials_day")
    today = datetime.now(VN).date()
    if last and (today - date.fromisoformat(last)).days < FINANCIALS_EVERY:
        return
    ingest.save_source(conn, fin.source)
    if not getattr(fin, "ready", True):
        log.warning("Chưa ánh xạ mã chỉ tiêu FHSC. Chạy: python -m app.check_source fhsc")
        return
    for symbol in symbols:
        try:
            ingest.sync_financials(conn, fin, symbol, years)
        except Exception as e:  # noqa: BLE001
            conn.rollback()
            log.warning("Không lấy được báo cáo tài chính %s: %s", symbol, type(e).__name__)
    db.set_meta(conn, "financials_day", today.isoformat())
    conn.commit()


def run_live(pool, market, stop_at) -> None:
    """Nhận giá vào hàng đợi, ghi theo lô mỗi giây để luồng nhận không bị chậm."""
    inbox: queue.Queue = queue.Queue()
    stop = threading.Event()
    thread = threading.Thread(target=lambda: market.stream(inbox.put, stop.is_set), daemon=True)
    thread.start()
    next_metrics = time.monotonic() + 5
    try:
        while thread.is_alive() and not stop_at():
            time.sleep(1)
            batch = {}
            while not inbox.empty():
                q = inbox.get_nowait()
                batch[(q.symbol, q.price is None)] = q
            with pool.connection() as conn:
                if batch:
                    ingest.save_quotes(conn, market.source.code, batch.values())
                if hasattr(market, "watchlist"):
                    market.watchlist = [r["symbol"] for r in conn.execute("SELECT symbol FROM watchlist")]
                if time.monotonic() >= next_metrics:
                    ingest.recompute_metrics(conn)
                    next_metrics = time.monotonic() + METRICS_EVERY
    finally:
        stop.set()
        thread.join(timeout=10)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    s = Settings()
    pool = db.make_pool(s.database_url)
    with pool.connection() as conn:
        db.init(conn, s.data_mode)
    threading.Thread(
        target=commodities.run_forever, args=(s.posts_database_url or s.database_url, threading.Event()), daemon=True
    ).start()
    while True:
        try:
            market, fin = providers(s)
            sample = s.data_mode == "sample"
            while True:
                t = datetime.now(VN)
                end = last_completed_day(t)
                with pool.connection() as conn:
                    synced = db.get_meta(conn, "synced_day")
                    opened = db.get_meta(conn, "opened_day")
                    if synced != end.isoformat():
                        log.info("Nạp dữ liệu đến hết ngày %s", end)
                        sync_all(conn, market, fin, s.history_years, end)
                    elif in_session(t) and opened != t.date().isoformat():
                        ingest.save_quotes(conn, market.source.code, market.reference_quotes())
                        db.set_meta(conn, "opened_day", t.date().isoformat())
                        conn.commit()
                day = t.date()
                if sample:
                    run_live(pool, market, lambda: datetime.now(VN).date() != day)
                    market, fin = providers(s)
                elif in_session(t):
                    run_live(pool, market, lambda: not in_session(datetime.now(VN)))
                else:
                    time.sleep(60)
        except db.WrongDataMode:
            raise
        except Exception as e:  # noqa: BLE001
            # Không in nội dung lỗi của nguồn: có thể chứa thông tin đăng nhập
            log.error("Lỗi %s, thử lại sau 60 giây", type(e).__name__, exc_info=s.data_mode == "sample")
            time.sleep(60)


if __name__ == "__main__":
    main()
