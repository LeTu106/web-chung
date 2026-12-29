"use client";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { PostList } from "@/components/PostList";
import { PriceChart } from "@/components/PriceChart";
import { Shell } from "@/components/Shell";
import { Star } from "@/components/Star";
import { usePolling } from "@/lib/api";
import { FIELDS } from "@/lib/fields";
import { billions, billionsSigned, boardName, day, EMPTY, integer, percentSigned, price, priceChange, time, tone } from "@/lib/format";
import type { Financial, PostRow, Stock } from "@/lib/types";

const LINES: [string, (f: Financial) => number | null][] = [
  ["Doanh thu", (f) => f.revenue], ["Lợi nhuận sau thuế công ty mẹ", (f) => f.net_profit], ["Tổng tài sản", (f) => f.total_assets],
  ["Vốn chủ công ty mẹ", (f) => f.equity], ["Nợ vay chịu lãi", (f) => f.interest_debt],
];

export default function StockPage() {
  const { symbol } = useParams<{ symbol: string }>();
  const { data: d, error, setData } = usePolling<Stock>(`/stocks/${encodeURIComponent(symbol)}`, 15_000);
  const { data: news } = usePolling<{ rows: PostRow[] }>(`/posts?limit=10&symbol=${encodeURIComponent(symbol)}`, 60_000);
  const [annual, setAnnual] = useState(false);
  // Giữ nguyên biểu đồ khi lịch sử không đổi, để không mất vị trí đang xem
  const key = d ? `${d.info.symbol}|${d.bars.length}|${d.bars_at}|${d.bars[0]?.close}` : "";
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const bars = useMemo(() => d?.bars ?? [], [key]);

  if (!d) return <Shell><p className="empty">{error ?? "Đang tải"}</p></Shell>;
  const { info, quote: q, metrics: m } = d;
  const last = d.bars.at(-1);
  const p = q?.price ?? last?.close ?? null, ref = q?.price != null ? q.ref : null;
  const t = tone(p, ref, q?.ceiling, q?.floor);
  const periods = d.financials.filter((f) => (f.quarter === 0) === annual).slice(0, annual ? 5 : 8);
  const net = q?.foreign_buy_value != null && q.foreign_sell_value != null ? q.foreign_buy_value - q.foreign_sell_value : null;

  return (
    <Shell>
      <div className="stock">
        <header className="stock-head">
          <div>
            <h1>{info.symbol} <Star symbol={info.symbol} on={info.watched} onChange={(watched) => setData((s) => s && { ...s, info: { ...s.info, watched } })} /></h1>
            <p>{info.name}</p>
            <p className="muted">{boardName(info.board, info.segment)}{info.industry ? `. ${info.industry}` : ""}</p>
          </div>
          <div className="now">
            <p className={`big ${t}`}>{price(p)}</p>
            {ref != null && p != null && <p className={t}>{priceChange(p - ref)} ({percentSigned((p - ref) / ref)})</p>}
            <p className="muted">nghìn đồng, {q?.price != null ? `lúc ${time(q.updated_at)}` : `đóng cửa ngày ${day(last?.time)}`}</p>
          </div>
          <dl className="facts">
            <div><dt>Trần</dt><dd className="ceil">{price(q?.ceiling)}</dd></div>
            <div><dt>Sàn</dt><dd className="floor">{price(q?.floor)}</dd></div>
            <div><dt>Tham chiếu</dt><dd className="flat">{price(q?.ref)}</dd></div>
            <div><dt>Khối lượng</dt><dd>{integer(q?.volume)}</dd></div>
            <div><dt>Giá trị, tỷ</dt><dd>{billions(q?.value)}</dd></div>
            <div><dt>NN ròng, tỷ</dt><dd>{billionsSigned(net)}</dd></div>
          </dl>
        </header>

        <section aria-label="Biểu đồ giá">
          {bars.length ? <PriceChart bars={bars} /> : <p className="empty">Chưa có lịch sử giá</p>}
          <p className="muted note">Giá đã điều chỉnh cổ tức và chia tách, khối lượng là số gốc. Nguồn: {info.source === "sample" ? "DỮ LIỆU MẪU" : "SSI FastConnect"}, cập nhật {time(d.bars_at)}.</p>
        </section>

        <section>
          <h2>Định giá và tín hiệu</h2>
          {m ? (
            <>
              <dl className="metrics">
                <div><dt>Vốn hóa</dt><dd>{billions(m.market_cap)} <small>tỷ đồng</small></dd></div>
                {FIELDS.map((f) => <div key={f.key} title={f.note}><dt>{f.label}</dt><dd>{f.format(m[f.key])}{f.unit !== "%" && m[f.key] != null && <small> {f.unit}</small>}</dd></div>)}
              </dl>
              <p className="muted note">Báo cáo tài chính đến {m.period ?? "chưa có"}. Giá lúc {time(m.price_at)}. Tính lúc {time(m.updated_at)}. Ô trống là thiếu dữ liệu hoặc phép tính không có ý nghĩa.</p>
            </>
          ) : <p className="empty">Chưa tính tiêu chí cho mã này</p>}
        </section>

        <section>
          <div className="section-head"><h2>Báo cáo tài chính</h2>
            <div className="tabs" role="group" aria-label="Kỳ báo cáo">
              <button aria-pressed={!annual} onClick={() => setAnnual(false)}>Theo quý</button><button aria-pressed={annual} onClick={() => setAnnual(true)}>Theo năm</button>
            </div></div>
          {periods.length ? (
            <>
              <div className="wide"><table>
                <thead><tr><th>Tỷ đồng</th>{periods.map((f) => <th key={`${f.year}${f.quarter}`}>{f.quarter ? `Q${f.quarter}/${f.year}` : f.year}</th>)}</tr></thead>
                <tbody>{LINES.map(([label, get]) => <tr key={label}><th scope="row">{label}</th>{periods.map((f) => <td key={`${f.year}${f.quarter}`} className={(get(f) ?? 0) < 0 ? "down" : ""}>{billions(get(f))}</td>)}</tr>)}</tbody>
              </table></div>
              <p className="muted note">Nguồn: {periods[0].source === "sample" ? "DỮ LIỆU MẪU" : "FHSC Open API"}, cập nhật {time(periods[0].updated_at)}.</p>
            </>
          ) : <p className="empty">Chưa có báo cáo tài chính cho mã này. Các tiêu chí P/E, P/B, ROE, tăng trưởng và nợ vay sẽ để trống.</p>}
        </section>

        <section>
          <h2>Tin và nhận định về {info.symbol}</h2>
          {news?.rows.length ? <PostList rows={news.rows} /> : <p className="empty">{news ? "Chưa có bài nào gắn mã này" : "Đang tải"}</p>}
        </section>

        <div className="pair">
          <section>
            <h2>Khối ngoại 20 phiên gần nhất</h2>
            {d.foreign.length ? <div className="tall"><table>
              <thead><tr><th>Ngày</th><th>Mua (tỷ)</th><th>Bán (tỷ)</th><th>Ròng (tỷ)</th></tr></thead>
              <tbody>{d.foreign.slice(0, 20).map((f) => <tr key={f.day}><td>{day(f.day)}</td><td>{billions(f.buy)}</td><td>{billions(f.sell)}</td><td className={f.buy >= f.sell ? "up" : "down"}>{billionsSigned(f.buy - f.sell)}</td></tr>)}</tbody>
            </table></div> : <p className="empty">Chưa có dữ liệu khối ngoại</p>}
          </section>
          <section>
            <h2>Sự kiện quyền</h2>
            {d.actions.length ? <div className="tall"><table>
              <thead><tr><th>Ngày không hưởng quyền</th><th className="text">Sự kiện</th><th>Tỷ lệ</th></tr></thead>
              <tbody>{d.actions.map((a) => <tr key={a.exright_date + a.title}><td>{day(a.exright_date)}</td><td className="text">{a.title}</td><td>{a.ratio || EMPTY}</td></tr>)}</tbody>
            </table></div> : <p className="empty">Không có sự kiện quyền trong giai đoạn này</p>}
          </section>
        </div>
      </div>
    </Shell>
  );
}
