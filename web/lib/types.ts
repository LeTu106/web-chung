export type Source = { code: string; name: string; url: string | null; is_sample: boolean; public_display: boolean };
export type Status = {
  data_mode: "sample" | "live"; now: string; in_session: boolean; quotes_at: string | null; stale: boolean;
  synced_day: string | null; has_financials: boolean; sources: Source[];
};
export type Quote = {
  day: string | null; ref: number | null; ceiling: number | null; floor: number | null; price: number | null;
  volume: number | null; value: number | null; foreign_buy_value: number | null; foreign_sell_value: number | null;
  source: string | null; updated_at: string | null;
};
export type BoardRow = Quote & { symbol: string; name: string; board: string; segment: string | null; watched: boolean };
export type Metrics = Record<MetricKey, number | null> & {
  period: string | null; sources: string[]; price_at: string | null; updated_at: string;
};
export type MetricKey =
  | "price" | "market_cap" | "avg_value_20" | "pe" | "pb" | "roe" | "revenue_growth_q" | "revenue_growth_ttm"
  | "profit_growth_q" | "profit_growth_ttm" | "debt_to_equity" | "vs_ma20" | "vs_ma50" | "vs_ma200" | "rsi14" | "volume_spike";
export type ScreenRow = Metrics & { symbol: string; name: string; board: string; segment: string | null };
export type Bar = { time: string; open: number; high: number; low: number; close: number; volume: number };
export type Financial = {
  year: number; quarter: number; revenue: number | null; net_profit: number | null; total_assets: number | null;
  equity: number | null; interest_debt: number | null; source: string; updated_at: string;
};
export type Stock = {
  info: { symbol: string; name: string; industry: string | null; listed_shares: number | null; is_bank: boolean;
    source: string; updated_at: string; board: string; segment: string | null; watched: boolean };
  quote: Quote | null; metrics: Metrics | null; bars: Bar[]; bars_at: string | null;
  foreign: { day: string; buy: number; sell: number; source: string }[];
  financials: Financial[]; actions: { exright_date: string; title: string; ratio: string; source: string }[];
};
export type Criterion = { field: MetricKey; min: number | null; max: number | null };
export type Screen = { criteria: Criterion[]; boards: string[] };
export type SavedFilter = { id: number; name: string; criteria: Screen };
export type PostKind = "company" | "market";
export type PostInput = {
  kind: PostKind; status: "draft" | "published"; title: string; body: string; symbols: string[];
  market_day: string | null; source_name: string; source_url: string; data_at: string | null;
};
type PostMeta = { id: number; created_at: string; updated_at: string; published_at: string | null };
export type PostRow = Omit<PostInput, "body"> & PostMeta & { excerpt: string };
export type Post = PostInput & PostMeta & { known_symbols: string[] };
export type Effect = "up" | "down" | "mixed";
export type Commodity = {
  code: string; name: string; group: string; unit: string; note: string; source: string | null; daily: boolean;
  day: string | null; value: number | null; change_1m: number | null; change_3m: number | null; change_ytd: number | null; change_12m: number | null;
  low_5y: number | null; high_5y: number | null; position_5y: number | null; links: { symbol: string; effect: Effect }[];
};
export type CommoditySource = { code: string; name: string; url: string; published: string | null; fetched_at: string | null; tried_at: string | null; error: string | null };
export type RelatedStock = {
  symbol: string; effect: Effect; reason: string; article: { title: string; url: string; day: string }; known: boolean; name: string | null;
  price: number | null; change: number | null; price_at: string | null; price_source: string | null; correlation: number | null; correlation_months: number;
};
export type CommodityDetail = { info: Commodity; series: { time: string; value: number }[]; stocks: RelatedStock[] };
