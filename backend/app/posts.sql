-- Bài do chủ trang tự viết. Luôn nằm ở cơ sở dữ liệu thật, kể cả khi bảng giá chạy DỮ LIỆU MẪU,
-- nên bài không mất khi chuyển sang dữ liệu thật.
CREATE TABLE IF NOT EXISTS posts (
  id serial PRIMARY KEY,
  kind text NOT NULL CHECK (kind IN ('company', 'market')),
  status text NOT NULL CHECK (status IN ('draft', 'published')),
  title text NOT NULL, body text NOT NULL,
  symbols text[] NOT NULL DEFAULT '{}',
  market_day date,
  source_name text NOT NULL DEFAULT '', source_url text NOT NULL DEFAULT '', data_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), published_at timestamptz,
  CHECK (status = 'draft' OR (source_name <> '' AND data_at IS NOT NULL AND published_at IS NOT NULL))
);
