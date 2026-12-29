#!/bin/sh
# Cài đặt và khởi động web-chung. Chạy lại bất cứ lúc nào để đổi mật khẩu hoặc khóa API.
set -e
cd "$(dirname "$0")"
if ! docker info >/dev/null 2>&1; then
  echo "Chưa thấy Docker. Hãy cài và mở Docker Desktop: https://www.docker.com/products/docker-desktop/"
  exit 1
fi
echo "Đang chuẩn bị, lần đầu có thể mất vài phút..."
docker build -q -t web-chung-backend ./backend >/dev/null
docker run --rm -it --user "$(id -u):$(id -g)" -v "$PWD:/cau-hinh" web-chung-backend python -m app.setup /cau-hinh/.env
docker compose up -d --build
echo
echo "Xong. Mở http://localhost:3000"
