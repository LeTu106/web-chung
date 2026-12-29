# web-chung

Web chứng khoán Việt Nam (HOSE, UPCoM) cho một người dùng. Chủ dự án là nhà đầu tư, không phải lập trình viên.

- Trả lời bằng tiếng Việt, giải thích quyết định kỹ thuật dễ hiểu. Giao diện và chú thích bằng tiếng Việt.
- Múi giờ Asia/Ho_Chi_Minh. Mọi số liệu hiển thị phải kèm nguồn và thời điểm cập nhật.
- Không bịa số liệu. Dữ liệu mẫu phải ghi "DỮ LIỆU MẪU" và nằm ở cơ sở dữ liệu riêng.
- Công thức tài chính nằm trong `backend/app/formulas.py` và phải có kiểm thử. Thiếu dữ liệu thì trả None, không trả 0.
- Không đưa mật khẩu, khóa API hay dữ liệu lấy từ SSI vào kho mã. Kho mã này đang công khai.
- Điều khoản SSI cấm cung cấp dữ liệu cho bên thứ ba. Không mở trang cho người khác khi nguồn chưa có `public_display`.
- `providers/ssi.py` chỉ đọc dữ liệu. Không thêm chức năng đặt lệnh, OTP hay khóa ký lệnh.

Kiểm thử: `cd backend && TEST_DATABASE_URL=... python -m pytest -q`, `cd web && npm test && npm run build`.
