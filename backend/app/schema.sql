CREATE TABLE IF NOT EXISTS meta (key text PRIMARY KEY, value text NOT NULL);

-- public_display: chỉ bật khi đã có hợp đồng cho phép hiển thị công khai.
CREATE TABLE IF NOT EXISTS sources (
  code text PRIMARY KEY, name text NOT NULL, url text,
  public_display boolean NOT NULL DEFAULT false,
  is_sample boolean NOT NULL DEFAULT false
);

CREATE TABLE IF NOT EXISTS securities (
  symbol text PRIMARY KEY, name text NOT NULL, industry text,
  listed_shares numeric, is_bank boolean NOT NULL DEFAULT false,
  source text NOT NULL REFERENCES sources, updated_at timestamptz NOT NULL
);

-- Sàn của mỗi mã theo từng giai đoạn: cổ phiếu HNX chuyển sang HOSE từ 28/12/2026.
CREATE TABLE IF NOT EXISTS listings (
  symbol text NOT NULL REFERENCES securities ON DELETE CASCADE,
  board text NOT NULL, segment text, valid_from date NOT NULL, valid_to date,
  PRIMARY KEY (symbol, valid_from)
);

-- Giá gốc chưa điều chỉnh, đơn vị đồng.
CREATE TABLE IF NOT EXISTS daily_bars (
  symbol text NOT NULL REFERENCES securities ON DELETE CASCADE, day date NOT NULL,
  open numeric NOT NULL, high numeric NOT NULL, low numeric NOT NULL, close numeric NOT NULL,
  volume bigint NOT NULL, value numeric NOT NULL, ref numeric, average numeric,
  foreign_buy_value numeric, foreign_sell_value numeric,
  source text NOT NULL REFERENCES sources, updated_at timestamptz NOT NULL,
  PRIMARY KEY (symbol, day)
);

CREATE TABLE IF NOT EXISTS corporate_actions (
  symbol text NOT NULL, exright_date date NOT NULL, title text NOT NULL, ratio text,
  source text NOT NULL REFERENCES sources, updated_at timestamptz NOT NULL,
  PRIMARY KEY (symbol, exright_date, title)
);

-- quarter = 0 là số cả năm.
CREATE TABLE IF NOT EXISTS financials (
  symbol text NOT NULL REFERENCES securities ON DELETE CASCADE,
  year int NOT NULL, quarter int NOT NULL CHECK (quarter BETWEEN 0 AND 4),
  revenue numeric, net_profit numeric, total_assets numeric, equity numeric, interest_debt numeric,
  source text NOT NULL REFERENCES sources, updated_at timestamptz NOT NULL,
  PRIMARY KEY (symbol, year, quarter)
);

CREATE TABLE IF NOT EXISTS quotes (
  symbol text PRIMARY KEY REFERENCES securities ON DELETE CASCADE,
  day date NOT NULL, ref numeric, ceiling numeric, floor numeric, price numeric,
  volume bigint, value numeric, foreign_buy_value numeric, foreign_sell_value numeric,
  source text NOT NULL REFERENCES sources, updated_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS metrics (
  symbol text PRIMARY KEY REFERENCES securities ON DELETE CASCADE,
  price numeric, market_cap numeric, avg_value_20 numeric, pe numeric, pb numeric, roe numeric,
  revenue_growth_q numeric, revenue_growth_ttm numeric, profit_growth_q numeric, profit_growth_ttm numeric,
  debt_to_equity numeric, vs_ma20 numeric, vs_ma50 numeric, vs_ma200 numeric, rsi14 numeric,
  volume_spike numeric,
  period text, sources text[] NOT NULL, price_at timestamptz, updated_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS watchlist (symbol text PRIMARY KEY REFERENCES securities ON DELETE CASCADE, added_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS saved_filters (id serial PRIMARY KEY, name text NOT NULL UNIQUE, criteria jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
