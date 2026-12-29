from datetime import date, timedelta

import pytest

from app import formulas as f
from app.formulas import Bar, Quarter

D0 = date(2026, 1, 5)


def bar(i, close, ref=None, volume=100, value=1000.0, average=None, board="HOSE", gap=1):
    return Bar(D0 + timedelta(days=i * gap), close, close, close, close, volume, value, ref, average, board)


# ---------- Giá điều chỉnh ----------

def test_no_action_keeps_prices():
    bars = [bar(0, 20000), bar(1, 20500, ref=20000), bar(2, 20100, ref=20500)]
    assert [b.close for b in f.adjust_bars(bars)] == [20000, 20500, 20100]


def test_split_two_for_one():
    bars = [bar(0, 40000), bar(1, 21000, ref=20000), bar(2, 21500, ref=21000)]
    adj = f.adjust_bars(bars, frozenset({D0 + timedelta(days=1)}))
    assert [b.close for b in adj] == [20000, 21000, 21500]
    # Lợi suất ngày chia tách là +5%, không phải -47,5%
    assert adj[1].close / adj[0].close - 1 == pytest.approx(0.05)


def test_cash_dividend_and_split_multiply():
    # Cổ tức 1.000đ trên giá 20.000, sau đó chia đôi từ giá 19.000
    bars = [bar(0, 20000), bar(1, 19000, ref=19000), bar(2, 9500, ref=9500)]
    adj = f.adjust_bars(bars, frozenset({D0 + timedelta(days=1), D0 + timedelta(days=2)}))
    assert adj[0].close == pytest.approx(20000 * 0.95 * 0.5)
    assert adj[1].close == pytest.approx(9500)


def test_adjusts_ohlc_but_not_volume():
    a = Bar(D0, 38000, 42000, 37000, 40000, 500, 2e7)
    adj = f.adjust_bars([a, bar(1, 20000, ref=20000)])[0]
    assert (adj.open, adj.high, adj.low, adj.volume) == (19000, 21000, 18500, 500)


def test_upcom_uses_average_price_as_basis():
    # Tham chiếu UPCoM là giá bình quân phiên trước: chênh với giá đóng cửa không phải là quyền
    bars = [bar(0, 10500, average=10000, board="UPCOM"), bar(1, 10200, ref=10000, average=10200, board="UPCOM")]
    assert f.adjust_bars(bars)[0].close == 10500


def test_board_transfer_is_not_an_adjustment():
    bars = [bar(0, 30000, average=30000, board="UPCOM"), bar(1, 25000, ref=25000, board="HOSE")]
    assert f.adjust_bars(bars)[0].close == 30000


def test_long_gap_needs_confirmed_action():
    bars = [bar(0, 40000, gap=30), bar(1, 20000, ref=20000, gap=30)]
    assert f.adjust_bars(bars)[0].close == 40000
    assert f.adjust_bars(bars, frozenset({bars[1].day}))[0].close == 20000


def test_one_tick_difference_needs_confirmed_action():
    bars = [bar(0, 20000), bar(1, 19950, ref=19950)]
    assert f.adjust_bars(bars)[0].close == 20000
    assert f.adjust_bars(bars, frozenset({bars[1].day}))[0].close == 19950


def test_tick_sizes():
    assert [f.tick_size(p, "HOSE") for p in (9990, 10000, 49950, 50000)] == [10, 50, 50, 100]
    assert f.tick_size(5000, "UPCOM") == 100


# ---------- Kỹ thuật ----------

def test_sma_and_vs_ma():
    assert f.sma([1, 2, 3, 4], 2) == 3.5
    assert f.sma([1], 2) is None
    assert f.price_vs_ma([10, 10, 13], 3) == pytest.approx(13 / 11 - 1)


# Chuỗi ví dụ RSI kinh điển của Wilder/StockCharts, dùng rộng rãi để đối chiếu
RSI_SERIES = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03,
              45.61, 46.28, 46.28, 46.00, 46.03, 46.41, 46.22, 45.64]


def test_rsi_reference_series():
    assert f.rsi(RSI_SERIES[:15]) == pytest.approx(70.46, abs=0.1)
    assert f.rsi(RSI_SERIES[:16]) == pytest.approx(66.25, abs=0.1)
    assert f.rsi(RSI_SERIES) == pytest.approx(57.92, abs=0.2)


def test_rsi_extremes():
    assert f.rsi(list(range(1, 30))) == 100
    assert f.rsi(list(range(30, 1, -1))) == 0
    assert f.rsi([5.0] * 20) == 50
    assert f.rsi([1.0] * 14) is None


def test_volume_spike_excludes_current_session():
    assert f.volume_spike(300, [100] * 20) == 3
    assert f.volume_spike(300, [100] * 19) is None
    assert f.volume_spike(300, [0] * 20) is None


# ---------- Cơ bản ----------

def quarters(n=8, profit=100.0, revenue=1000.0, equity=2000.0, debt=500.0, start=(2025, 1)):
    base = start[0] * 4 + start[1] - 1
    return [Quarter((base + i) // 4, (base + i) % 4 + 1, revenue, profit, equity, debt) for i in range(n)]


def test_ttm_and_previous_ttm():
    qs = [Quarter(q.year, q.quarter, net_profit=i + 1) for i, q in enumerate(quarters(8))]
    assert f.ttm(qs, "net_profit") == 5 + 6 + 7 + 8
    assert f.ttm(qs, "net_profit", 4) == 1 + 2 + 3 + 4


def test_ttm_missing_quarter_is_none():
    qs = quarters(5)
    del qs[3]
    assert f.ttm(qs, "net_profit") is None


def test_ttm_crosses_year_end():
    assert f.ttm(quarters(4, start=(2025, 3)), "net_profit") == 400


def test_pe_pb_blank_when_meaningless():
    assert f.pe(1000, 100) == 10
    assert f.pe(1000, -5) is None and f.pe(1000, 0) is None and f.pe(None, 5) is None
    assert f.pb(1000, 500) == 2
    assert f.pb(1000, -1) is None


def test_roe_uses_average_equity():
    assert f.roe(150, 1100, 900) == pytest.approx(0.15)
    assert f.roe(-100, 1100, 900) == pytest.approx(-0.10)
    assert f.roe(100, 1000, None) is None
    assert f.roe(100, -10, 1000) is None


def test_growth():
    assert f.growth(120, 100) == pytest.approx(0.2)
    assert f.growth(-50, 100) == pytest.approx(-1.5)
    assert f.growth(50, -100) is None and f.growth(50, 0) is None


def test_debt_to_equity_not_for_banks():
    assert f.debt_to_equity(500, 1000, False) == 0.5
    assert f.debt_to_equity(0, 1000, False) == 0
    assert f.debt_to_equity(500, 1000, True) is None
    assert f.debt_to_equity(500, 0, False) is None


# ---------- Tổng hợp ----------

def test_compute_metrics_during_session():
    bars = [bar(i, 10000, volume=100, value=1e6) for i in range(200)]
    m = f.compute_metrics(bars, 11000, 250, 1_000_000, quarters(8, profit=5e8, equity=1e10, debt=2e9), False)
    assert m["market_cap"] == 11e9
    assert m["pe"] == pytest.approx(5.5)
    assert m["pb"] == pytest.approx(1.1)
    assert m["roe"] == pytest.approx(0.2)
    assert m["debt_to_equity"] == pytest.approx(0.2)
    assert m["avg_value_20"] == 1e6
    assert m["volume_spike"] == 2.5
    assert m["vs_ma20"] == pytest.approx(11000 / 10050 - 1)
    assert m["revenue_growth_ttm"] == 0


def test_compute_metrics_after_close_uses_last_session():
    bars = [bar(i, 10000, volume=100) for i in range(20)] + [bar(20, 12000, volume=400)]
    m = f.compute_metrics(bars, None, None, 1000, [], False)
    assert m["price"] == 12000 and m["volume_spike"] == 4
    assert m["pe"] is None and m["vs_ma200"] is None


def test_compute_metrics_new_listing_and_empty():
    m = f.compute_metrics([bar(0, 10000)], None, None, 1000, [], False)
    assert m["market_cap"] == 1e7 and m["rsi14"] is None and m["avg_value_20"] is None
    assert all(v is None for v in f.compute_metrics([], None, None, None, [], False).values())


# ---------- Hàng hóa ----------

def month(i):
    return date(2023 + i // 12, i % 12 + 1, 1)


def test_months_before():
    assert f.months_before(date(2026, 3, 31), 1) == date(2026, 2, 28)
    assert f.months_before(date(2024, 3, 31), 1) == date(2024, 2, 29)
    assert f.months_before(date(2026, 1, 15), 1) == date(2025, 12, 15)
    assert f.months_before(date(2026, 11, 1), 12) == date(2025, 11, 1)


def test_change_over_monthly_needs_exact_month():
    points = [(month(0), 100.0), (month(1), 80.0), (month(3), 120.0)]
    assert f.change_over(points, 3) == pytest.approx(0.2)
    assert f.change_over(points, 2) == pytest.approx(0.5)
    assert f.change_over(points, 1) is None  # thiếu tháng gốc thì không lấy tháng khác thay thế
    assert f.change_over(points, 12) is None and f.change_over([], 1) is None


def test_change_over_daily_uses_last_trading_day_before():
    points = [(date(2026, 11, 13), 50.0), (date(2026, 11, 16), 70.0), (date(2026, 12, 15), 60.0)]
    assert f.change_over(points, 1, 10) == pytest.approx(0.2)  # 15/11 là chủ nhật, gốc là 13/11
    assert f.change_over(points, 1, 1) is None


def test_change_ytd():
    points = [(date(2025, 11, 1), 10.0), (date(2025, 12, 1), 20.0), (date(2026, 1, 1), 25.0)]
    assert f.change_ytd(points) == pytest.approx(0.25)
    assert f.change_ytd([points[0], points[2]]) is None and f.change_ytd([]) is None


def test_range_position():
    assert f.range_position([10, 30, 20]) == 0.5
    assert f.range_position([10, 30]) == 1 and f.range_position([30, 10]) == 0
    assert f.range_position([5, 5]) is None and f.range_position([5]) is None


def test_monthly_average():
    assert f.monthly_average([(date(2026, 1, 5), 10), (date(2026, 1, 20), 20), (date(2026, 2, 1), 7)]) == {
        date(2026, 1, 1): 15, date(2026, 2, 1): 7}


def test_correlation():
    assert f.correlation([1, 2, 3], [2, 4, 6]) == pytest.approx(1)
    assert f.correlation([1, 2, 3], [3, 2, 1]) == pytest.approx(-1)
    assert f.correlation([1, 2, 3, 4], [2, 1, 4, 3]) == pytest.approx(0.6)  # tính tay: 3 / 5
    assert f.correlation([1, 1, 1], [1, 2, 3]) is None and f.correlation([1], [1]) is None


def test_monthly_correlation():
    a, b, down = {month(0): 100.0}, {month(0): 50.0}, {month(0): 50.0}
    for i in range(1, 40):
        move = 0.05 if i % 3 else -0.08
        a[month(i)] = a[month(i - 1)] * (1 + move)
        b[month(i)] = b[month(i - 1)] * (1 + 2 * move)
        down[month(i)] = down[month(i - 1)] * (1 - move)
    r, n = f.monthly_correlation(a, b)
    assert r == pytest.approx(1) and n == 36
    assert f.monthly_correlation(a, down)[0] == pytest.approx(-1)
    short = {m: v for m, v in b.items() if m >= month(20)}
    assert f.monthly_correlation(a, short) == (None, 19)
    assert f.monthly_correlation(a, {}) == (None, 0)
    # Khuyết một tháng làm mất hai mức thay đổi, không được nối qua chỗ khuyết
    gap = {m: v for m, v in b.items() if m != month(30)}
    assert f.monthly_correlation(a, gap)[1] == 34
