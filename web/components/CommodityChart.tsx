"use client";
import { createChart, LineSeries } from "lightweight-charts";
import { amount } from "@/lib/commodities";
import { useEffect, useRef, useState } from "react";

const RANGES = [["1 năm", 1], ["3 năm", 3], ["5 năm", 5], ["Từ 2000", 0]] as const;

export function CommodityChart({ series, name, unit }: { series: { time: string; value: number }[]; name: string; unit: string }) {
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<ReturnType<typeof createChart> | null>(null);
  const [years, setYears] = useState(5);

  useEffect(() => {
    if (!box.current) return;
    const css = getComputedStyle(document.documentElement);
    const c = (v: string) => css.getPropertyValue(v).trim();
    const ch = createChart(box.current, {
      autoSize: true,
      layout: { background: { color: c("--panel") }, textColor: c("--muted"), fontFamily: css.fontFamily },
      grid: { vertLines: { visible: false }, horzLines: { color: c("--line") } },
      rightPriceScale: { borderColor: c("--line") }, timeScale: { borderColor: c("--line") },
      localization: { locale: "vi-VN", priceFormatter: amount },
    });
    ch.addSeries(LineSeries, { color: c("--accent"), lineWidth: 2, priceLineVisible: false }).setData(series);
    chart.current = ch;
    return () => { chart.current = null; ch.remove(); };
  }, [series]);

  useEffect(() => {
    const scale = chart.current?.timeScale(), last = series.at(-1);
    if (!scale || !last) return;
    const from = `${Number(last.time.slice(0, 4)) - years}${last.time.slice(4)}`;
    const start = years ? series.findIndex((p) => p.time >= from) : 0;
    scale.setVisibleLogicalRange({ from: start, to: series.length });
  }, [years, series]);

  return (
    <div>
      <div className="chart-head">
        <h3>{name}, {unit}</h3>
        <div className="tabs" role="group" aria-label="Khoảng thời gian">
          {RANGES.map(([label, n]) => <button key={label} aria-pressed={years === n} onClick={() => setYears(n)}>{label}</button>)}
        </div>
      </div>
      <div ref={box} className="chart short" role="img" aria-label={`Biểu đồ giá ${name}`} />
    </div>
  );
}
