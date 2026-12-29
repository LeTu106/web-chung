"""DỮ LIỆU MẪU: công ty và số liệu do máy sinh ra, chỉ để chạy thử giao diện.

Mã có dạng MAU01, MAU02… để không trùng và không gây nhầm với cổ phiếu thật.
"""

from __future__ import annotations

import math
import random
import time
from datetime import date, datetime, timedelta

from ..config import VN
from .base import Action, DailyBar, Financial, QuoteUpdate, Security, Source

COUNT = 45
BANKS = {3, 12}
LOSS_MAKERS = {7, 19}
NEW_LISTING = 30
SPLITS = {5: 1.0, 14: 0.5}  # thưởng cổ phiếu 100% và 50%
INDUSTRIES = ["Bán lẻ", "Thép", "Bất động sản", "Công nghệ", "Thực phẩm", "Hóa chất", "Vận tải"]
BANDS = {"HOSE": 0.07, "UPCOM": 0.15}


def tick(price: float, board: str) -> float:
    step = 100 if board != "HOSE" or price >= 50000 else 50 if price >= 10000 else 10
    return max(step, round(price / step) * step)


class SampleProvider:
    source = Source("sample", "DỮ LIỆU MẪU", is_sample=True)

    def __init__(self, today: date | None = None):
        self.today = today or datetime.now(VN).date()
        self._history: dict[str, list[DailyBar]] = {}

    def _index(self, symbol: str) -> int:
        return int(symbol[3:])

    def securities(self) -> list[Security]:
        out = []
        for i in range(1, COUNT + 1):
            upcom = i % 5 == 0
            out.append(
                Security(
                    symbol=f"MAU{i:02d}",
                    name=f"Công ty Mẫu {i:02d}",
                    board="UPCOM" if upcom else "HOSE",
                    segment=None if upcom else "PRIME" if i % 3 else "STANDARD",
                    industry="Ngân hàng" if i in BANKS else INDUSTRIES[i % len(INDUSTRIES)],
                    listed_shares=float(random.Random(i).randrange(30, 900)) * 1e6,
                    is_bank=i in BANKS,
                )
            )
        return out

    def _split_day(self) -> date:
        d = self.today - timedelta(days=400)
        while d.weekday() > 4:
            d += timedelta(days=1)
        return d

    def _bars(self, symbol: str) -> list[DailyBar]:
        if symbol in self._history:
            return self._history[symbol]
        i = self._index(symbol)
        rng = random.Random(1000 + i)
        board = "UPCOM" if i % 5 == 0 else "HOSE"
        band = BANDS[board]
        price = tick(rng.uniform(8000, 90000), board)
        average = price
        base_volume = rng.uniform(5e4, 5e6)
        drift = rng.uniform(-0.0002, 0.0007)
        days = 90 if i == NEW_LISTING else 5 * 365 + 40
        out: list[DailyBar] = []
        d = self.today - timedelta(days=days)
        while d < self.today:
            if d.weekday() < 5:
                ref = average if board == "UPCOM" else price
                if i in SPLITS and d == self._split_day():
                    ref = ref / (1 + SPLITS[i])
                ref = tick(ref, board)
                move = max(-band, min(band, rng.gauss(drift, 0.018)))
                close = tick(ref * (1 + move * 0.98), board)
                open_ = tick(ref * (1 + max(-band, min(band, rng.gauss(0, 0.006)))), board)
                high = tick(max(open_, close) * (1 + abs(rng.gauss(0, 0.004))), board)
                low = tick(min(open_, close) * (1 - abs(rng.gauss(0, 0.004))), board)
                volume = int(base_volume * math.exp(rng.gauss(0, 0.45)) // 100 * 100) + 100
                avg = (open_ + high + low + close) / 4
                value = volume * avg
                out.append(
                    DailyBar(
                        symbol, d, open_, high, low, close, volume, value, ref, avg,
                        value * rng.uniform(0.01, 0.2), value * rng.uniform(0.01, 0.2),
                    )
                )
                price, average = close, avg
            d += timedelta(days=1)
        self._history[symbol] = out
        return out

    def daily_bars(self, symbol: str, start: date, end: date) -> list[DailyBar]:
        return [b for b in self._bars(symbol) if start <= b.day <= end]

    def actions(self, start: date, end: date) -> list[Action]:
        day = self._split_day()
        if not start <= day <= end:
            return []
        return [
            Action(f"MAU{i:02d}", day, f"Thưởng cổ phiếu {r:.0%} (DỮ LIỆU MẪU)", f"{r}")
            for i, r in SPLITS.items()
        ]

    def reference_quotes(self) -> list[QuoteUpdate]:
        now = datetime.now(VN)
        out = []
        for s in self.securities():
            last = self._bars(s.symbol)[-1]
            ref = tick(last.average if s.board == "UPCOM" else last.close, s.board)
            band = BANDS[s.board]
            out.append(
                QuoteUpdate(
                    s.symbol, self.today, now, ref=ref,
                    ceiling=tick(ref * (1 + band * 0.99), s.board),
                    floor=tick(ref * (1 - band * 0.99), s.board),
                )
            )
        return out

    def stream(self, emit, stop, delay: float = 4.0) -> None:
        rng = random.Random()
        state = {}
        for q in self.reference_quotes():
            state[q.symbol] = [q, q.ref, 0, 0.0]
        first = True
        while not stop():
            for symbol, s in state.items():
                if not first and rng.random() > 0.35:
                    continue
                q, price, volume, value = s
                board = "UPCOM" if self._index(symbol) % 5 == 0 else "HOSE"
                spread = 0.025 if first else 0.004
                price = min(q.ceiling, max(q.floor, tick(price * (1 + rng.gauss(0, spread)), board)))
                lot = self._bars(symbol)[-1].volume * (rng.uniform(0.3, 1.8) if first else 0.003)
                lot = int(lot // 100 * 100) + 100
                volume, value = volume + lot, value + lot * price
                s[1:] = [price, volume, value]
                emit(
                    QuoteUpdate(
                        symbol, self.today, datetime.now(VN), price=price, volume=volume, value=value,
                        foreign_buy_value=value * 0.08, foreign_sell_value=value * 0.06,
                    )
                )
            first = False
            for _ in range(int(delay * 10)):
                if stop():
                    return
                time.sleep(0.1)

    def financials(self, symbol: str, years: int) -> list[Financial]:
        i = self._index(symbol)
        rng = random.Random(5000 + i)
        shares = random.Random(i).randrange(30, 900) * 1e6
        equity = shares * rng.uniform(11000, 24000)
        revenue = equity * rng.uniform(0.15, 0.6)
        margin = rng.uniform(0.03, 0.18)
        debt_ratio = rng.uniform(0, 1.6)
        # Quý gần nhất đã kết thúc ít nhất 30 ngày
        ref = self.today - timedelta(days=30)
        last = ref.year * 4 + (ref.month - 1) // 3 - 1
        out, by_year = [], {}
        for idx in range(last - years * 4 - 3, last + 1):
            revenue *= 1 + rng.gauss(0.02, 0.06)
            profit = revenue * margin * (1 + rng.gauss(0, 0.25))
            if i in LOSS_MAKERS:
                profit = -abs(profit) * 0.5
            equity += profit * 0.6
            f = Financial(
                symbol, idx // 4, idx % 4 + 1, round(revenue), round(profit),
                round(equity * (1 + debt_ratio) * (9 if i in BANKS else 1.2)), round(equity),
                None if i in BANKS else round(equity * debt_ratio),
            )
            out.append(f)
            by_year.setdefault(f.year, []).append(f)
        for year, qs in by_year.items():
            if len(qs) == 4:
                out.append(
                    Financial(
                        symbol, year, 0, sum(q.revenue for q in qs), sum(q.net_profit for q in qs),
                        qs[-1].total_assets, qs[-1].equity, qs[-1].interest_debt,
                    )
                )
        return out
