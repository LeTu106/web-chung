"use client";
import { CandlestickSeries, createChart, HistogramSeries, LineSeries } from "lightweight-charts";
import { useEffect, useRef, useState } from "react";
import type { Bar } from "@/lib/types";

const RANGES = [["6 tháng", 126], ["1 năm", 250], ["3 năm", 750], ["5 năm", 0]] as const;
const MAS = [[20, "--ma20"], [50, "--ma50"], [200, "--ma200"]] as const;

function average(bars: Bar[], n: number) {
  let sum = 0;
  return bars.flatMap((b, i) => {
    sum += b.close - (i >= n ? bars[i - n].close : 0);
    return i >= n - 1 ? [{ time: b.time, value: sum / n / 1000 }] : [];
  });
}

export function PriceChart({ bars }: { bars: Bar[] }) {
  const box = useRef<HTMLDivElement>(null);
  const [range, setRange] = useState(250);
  const chart = useRef<ReturnType<typeof createChart> | null>(null);

  useEffect(() => {
    if (!box.current) return;
    const css = getComputedStyle(document.documentElement);
    const c = (name: string) => css.getPropertyValue(name).trim();
    const ch = createChart(box.current, {
      autoSize: true,
      layout: { background: { color: c("--panel") }, textColor: c("--muted"), fontFamily: css.fontFamily },
      grid: { vertLines: { color: c("--line") }, horzLines: { color: c("--line") } },
      rightPriceScale: { borderColor: c("--line") },
      timeScale: { borderColor: c("--line") },
      localization: { locale: "vi-VN" },
    });
    const candles = ch.addSeries(CandlestickSeries, {
      upColor: c("--up"), downColor: c("--down"), wickUpColor: c("--up"), wickDownColor: c("--down"), borderVisible: false,
    });
    candles.setData(bars.map((b) => ({ time: b.time, open: b.open / 1000, high: b.high / 1000, low: b.low / 1000, close: b.close / 1000 })));
    candles.priceScale().applyOptions({ scaleMargins: { top: 0.06, bottom: 0.24 } });
    const volume = ch.addSeries(HistogramSeries, { priceScaleId: "", priceFormat: { type: "volume" }, color: c("--volume"), lastValueVisible: false, priceLineVisible: false });
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    volume.setData(bars.map((b) => ({ time: b.time, value: b.volume })));
    for (const [n, color] of MAS) {
      ch.addSeries(LineSeries, { color: c(color), lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false })
        .setData(average(bars, n));
    }
    chart.current = ch;
    return () => { chart.current = null; ch.remove(); };
  }, [bars]);

  useEffect(() => {
    const scale = chart.current?.timeScale();
    if (!scale) return;
    if (!range || range >= bars.length) scale.fitContent();
    else scale.setVisibleLogicalRange({ from: bars.length - range, to: bars.length + 3 });
  }, [range, bars]);

  return (
    <div>
      <div className="chart-head">
        <div className="tabs" role="group" aria-label="Khoảng thời gian">
          {RANGES.map(([label, n]) => <button key={label} aria-pressed={range === n} onClick={() => setRange(n)}>{label}</button>)}
        </div>
        <p className="legend">{MAS.map(([n, color]) => <span key={n}><i style={{ background: `var(${color})` }} />MA{n}</span>)}</p>
      </div>
      <div ref={box} className="chart" role="img" aria-label="Biểu đồ nến giá đã điều chỉnh, khối lượng và đường trung bình" />
    </div>
  );
}
