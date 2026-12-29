"""SSI FastConnect V3, qua thư viện chính thức `ssi-sdk`.

Chỉ dùng phần dữ liệu thị trường. Tệp này không nhập lớp giao dịch, không nhận OTP và không nhận
khóa ký lệnh, nên không thể đặt lệnh. SSI chỉ cho một phiên đăng nhập trên mỗi khóa API: đừng dùng
chung khóa này với phần mềm khác.
"""

from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime, timedelta

from ssi_sdk import Auth, Config, Data, Stream
from ssi_sdk.enums import Board
from ssi_sdk.models import ForeignRoomMessage, TradeMessage

from ..config import VN
from .base import Action, DailyBar, QuoteUpdate, Security, Source

log = logging.getLogger(__name__)
STOCK = re.compile(r"[A-Z][A-Z0-9]{2}")  # cổ phiếu có mã 3 ký tự; loại chứng quyền, ETF, trái phiếu
BOARDS = (Board.HOSE, Board.HNX, Board.UPCOM)
FALLBACK_SECONDS = 60


def parse_day(text: str | None) -> date | None:
    """SSI trả ngày theo nhiều định dạng tùy API."""
    head = (text or "").strip().replace("T", " ").split(" ")[0]
    for fmt in ("%Y/%m/%d", "%Y-%m-%d", "%d/%m/%Y", "%Y%m%d"):
        try:
            return datetime.strptime(head, fmt).date()
        except ValueError:
            continue
    return None


def _positive(x) -> float | None:
    return float(x) if isinstance(x, (int, float)) and x > 0 else None


def to_bar(s) -> DailyBar | None:
    """Đổi SecuritiesSummary thành DailyBar. Phiên không có khớp lệnh thì bỏ qua."""
    day = parse_day(s.trading_date)
    if day is None or not s.close_price or s.close_price <= 0:
        return None
    close = float(s.close_price)
    return DailyBar(
        symbol=s.symbol, day=day,
        open=_positive(s.open_price) or close, high=_positive(s.high_price) or close,
        low=_positive(s.low_price) or close, close=close,
        volume=int(s.total_match), value=float(s.total_match_value),
        # Thay đổi giá được tính so với tham chiếu, nên tham chiếu = đóng cửa - thay đổi
        ref=_positive(close - float(s.price_change)) if s.price_change_raw != "" else None,
        average=_positive(s.average_price),
        foreign_buy_value=float(s.total_foreign_buy_value),
        foreign_sell_value=float(s.total_foreign_sell_value),
    )


def to_quote(msg, now: datetime) -> QuoteUpdate | None:
    """Đổi tin thời gian thực thành QuoteUpdate."""
    if isinstance(msg, TradeMessage):
        price = _positive(msg.price)  # có thể là chữ "ATO", "ATC"
        if price is None or not STOCK.fullmatch(msg.symbol):
            return None
        avg = _positive(msg.avg)
        return QuoteUpdate(
            msg.symbol, now.date(), now, price=price, volume=msg.total_volume,
            value=avg * msg.total_volume if avg else None,
        )
    if isinstance(msg, ForeignRoomMessage) and STOCK.fullmatch(msg.symbol):
        return QuoteUpdate(
            msg.symbol, now.date(), now,
            foreign_buy_value=float(msg.buy_value), foreign_sell_value=float(msg.sell_value),
        )
    return None


class SsiProvider:
    source = Source("ssi", "SSI FastConnect", "https://developers.ssi.com.vn")

    def __init__(self, api_key: str, api_secret: str):
        if not api_key or not api_secret:
            raise ValueError("Thiếu SSI_API_KEY hoặc SSI_API_SECRET trong tệp .env")
        self._auth = Auth(Config(api_key=api_key, api_secret=api_secret, log_level="WARNING"))
        self._auth.authenticate()  # không OTP: chỉ đọc dữ liệu thị trường
        self._data = Data(self._auth).market_data
        self.watchlist: list[str] = []  # dùng khi phải hỏi giá định kỳ

    def securities(self) -> list[Security]:
        segments = self._segments()
        out: dict[str, Security] = {}
        for board in BOARDS:
            for s in self._data.get_securities_info_by_board(board):
                if not STOCK.fullmatch(s.symbol):
                    continue
                industry = s.icb_name or None
                out.setdefault(
                    s.symbol,
                    Security(
                        s.symbol, s.symbol_name_vi or s.symbol_name_en or s.symbol, board.value,
                        segments.get(s.symbol) if board is Board.HOSE else None, industry,
                        s.listed_shares, "ngân hàng" in (industry or "").lower() or "bank" in (industry or "").lower(),
                        parse_day(s.first_trading_date),
                    ),
                )
        return list(out.values())

    def _segments(self) -> dict[str, str]:
        """Bảng Chính và Bảng Tiêu chuẩn, suy từ chỉ số VNPrime, VNStandard nếu SSI đã cung cấp."""
        out: dict[str, str] = {}
        for idx in self._data.get_indexes():
            code = idx.index.upper()
            segment = "PRIME" if "PRIME" in code else "STANDARD" if "STANDARD" in code else None
            if segment:
                for s in self._data.get_securities_info_by_index(idx.index):
                    out[s.symbol] = segment
        return out

    def daily_bars(self, symbol: str, start: date, end: date) -> list[DailyBar]:
        rows = self._data.get_securities_summary_historical(
            symbol=symbol, from_date=f"{start:%Y/%m/%d}", to_date=f"{end:%Y/%m/%d}"
        )
        bars = {b.day: b for b in map(to_bar, rows) if b}
        return [bars[d] for d in sorted(bars)]

    def actions(self, start: date, end: date) -> list[Action]:
        out = []
        while start <= end:  # SSI giới hạn mỗi lần hỏi 5 ngày
            stop = min(start + timedelta(days=4), end)
            for a in self._data.get_corporate_actions_historical(f"{start:%Y/%m/%d}", f"{stop:%Y/%m/%d}"):
                day = parse_day(a.exright_date)
                if day and STOCK.fullmatch(a.symbol):
                    out.append(Action(a.symbol, day, a.event_title, a.ratio))
            start = stop + timedelta(days=1)
        return out

    def reference_quotes(self) -> list[QuoteUpdate]:
        now = datetime.now(VN)
        out = []
        for m in self._data.get_master_data():
            day = parse_day(m.trading_date)
            if day and STOCK.fullmatch(m.symbol) and m.ref_price > 0:
                out.append(QuoteUpdate(m.symbol, day, now, ref=m.ref_price, ceiling=m.ceiling, floor=m.floor))
        return out

    def stream(self, emit, stop) -> None:
        """Nhận giá trực tuyến. Nếu SSI từ chối luồng (ví dụ đòi OTP) thì hỏi giá định kỳ."""

        def on_data(msg):
            q = to_quote(msg, datetime.now(VN))
            if q:
                emit(q)

        client = Stream(self._auth)
        try:
            client.streaming.on_data = on_data
            client.streaming.connect()
            client.streaming.subscribe_board([Board.HOSE, Board.UPCOM])
            while not stop() and client.streaming.last_error is None:
                time.sleep(1)
        except Exception as e:  # noqa: BLE001 - mọi lỗi luồng đều chuyển sang hỏi định kỳ
            log.warning("Luồng trực tuyến SSI không dùng được (%s). Chuyển sang hỏi giá định kỳ.", type(e).__name__)
        finally:
            client.streaming.disconnect()
        if not stop():
            self._poll(emit, stop)

    def _poll(self, emit, stop) -> None:
        """Dự phòng: chỉ hỏi các mã đang theo dõi. SSI có thể trả số cũ tới 1 giờ."""
        until = time.monotonic() + 600  # 10 phút rồi thử lại luồng trực tuyến
        while not stop() and time.monotonic() < until:
            now = datetime.now(VN)
            for symbol in list(self.watchlist):
                for row in self._data.get_securities_summary(symbol):
                    b = to_bar(row)
                    if b and b.day == now.date():
                        emit(QuoteUpdate(symbol, b.day, now, price=b.close, volume=b.volume, value=b.value,
                                         foreign_buy_value=b.foreign_buy_value, foreign_sell_value=b.foreign_sell_value))
            for _ in range(FALLBACK_SECONDS):
                if stop():
                    return
                time.sleep(1)
