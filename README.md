# web-chung

Web chứng khoán riêng: bảng giá, chi tiết cổ phiếu, bộ lọc cho HOSE và UPCoM, cùng trang tin và nhận định bạn tự viết.

## Cài đặt trên máy của bạn

1. Cài [Docker Desktop](https://www.docker.com/products/docker-desktop/) và mở ứng dụng này lên.
2. Mở Terminal ở thư mục dự án, chạy `./cai-dat.sh`.
3. Đặt mật khẩu vào web. Dán khóa SSI nếu đã có, hoặc bấm Enter để chạy bằng DỮ LIỆU MẪU.
4. Mở http://localhost:3000.

Khóa API chỉ nằm trong tệp `.env` trên máy bạn. Tệp này không được đưa lên GitHub. Có khóa mới thì chạy lại `./cai-dat.sh`.

Lần đầu chạy với dữ liệu thật, hệ thống phải tải 5 năm lịch sử của toàn thị trường nên cần chờ. Máy phải bật và Docker phải chạy thì giá mới được cập nhật.

## Tin và nhận định

Vào mục "Tin và nhận định", bấm "Viết bài", chọn loại bài rồi lưu nháp hoặc đăng. Muốn đăng phải ghi nguồn và thời điểm của số liệu. Tin gắn mã nào sẽ hiện ở trang chi tiết của mã đó. Hiện chỉ bạn đọc được các bài này, vì web chỉ mở trên máy bạn và cần đăng nhập.

Bài viết luôn nằm ở cơ sở dữ liệu thật `webchung_live`, nên vẫn còn khi chuyển từ DỮ LIỆU MẪU sang dữ liệu thật. Để sao lưu bài viết ra tệp `bai-viet.sql`:

```
docker compose exec -T db pg_dump -U postgres -t posts webchung_live > bai-viet.sql
```

## Kiểm tra nguồn trước khi tin dùng

```
docker compose stop worker
docker compose run --rm worker python -m app.check_source ssi
docker compose run --rm worker python -m app.check_source fhsc FPT
docker compose start worker
```

Phải dừng `worker` trước, vì SSI chỉ cho một phiên đăng nhập trên mỗi khóa.

## Cách tính

| Tiêu chí | Công thức |
| --- | --- |
| Giá điều chỉnh | Giá trước ngày không hưởng quyền nhân với (tham chiếu ngày đó / giá cơ sở phiên trước). Giá cơ sở là giá đóng cửa ở HOSE, giá bình quân ở UPCoM |
| GTGD bình quân | Trung bình 20 phiên đã kết thúc |
| P/E | Vốn hóa / lợi nhuận công ty mẹ 4 quý. Trống khi lỗ |
| P/B | Vốn hóa / vốn chủ công ty mẹ quý gần nhất |
| ROE | Lợi nhuận 4 quý / trung bình vốn chủ hiện tại và 4 quý trước |
| Tăng trưởng | So cùng quý năm trước, và 4 quý so với 4 quý trước đó. Trống khi kỳ gốc không dương |
| Nợ/vốn chủ | Nợ vay chịu lãi / vốn chủ. Không áp dụng cho ngân hàng |
| So với MA | Giá / trung bình động 20, 50, 200 phiên − 1 |
| RSI(14) | Phương pháp Wilder |
| KL đột biến | Khối lượng hôm nay / trung bình 20 phiên trước |

Giới hạn đã biết: vốn hóa dùng số cổ phiếu niêm yết, có thể cao hơn số đang lưu hành nếu có cổ phiếu quỹ. Khối lượng không điều chỉnh theo chia tách, nên chỉ số đột biến có thể lệch trong 20 phiên sau ngày chia.

## Cấu trúc

- `backend/app/formulas.py`: công thức tài chính
- `backend/app/providers/`: mỗi nguồn dữ liệu một tệp
- `backend/app/worker.py`: nạp lịch sử và nhận giá trong phiên
- `backend/app/api.py`: máy chủ dữ liệu, cần đăng nhập
- `backend/app/posts.py`: tin doanh nghiệp và nhận định
- `web/`: giao diện Next.js

Biểu đồ dùng [Lightweight Charts](https://www.tradingview.com/lightweight-charts/) của TradingView.
