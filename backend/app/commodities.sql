-- Giá hàng hóa thế giới. Luôn là số thật và nằm ở cơ sở dữ liệu thật, kể cả khi bảng giá chạy DỮ LIỆU MẪU.
CREATE TABLE IF NOT EXISTS commodity_prices (
  code text NOT NULL, source text NOT NULL, day date NOT NULL, value numeric NOT NULL, updated_at timestamptz NOT NULL,
  PRIMARY KEY (code, source, day)
);
-- published: ngày nguồn công bố bản số liệu đang dùng. error: lỗi của lần lấy gần nhất, trống nếu thành công.
CREATE TABLE IF NOT EXISTS commodity_fetches (
  source text PRIMARY KEY, published date, fetched_at timestamptz, tried_at timestamptz NOT NULL, error text
);
