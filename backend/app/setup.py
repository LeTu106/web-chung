"""Hỏi mật khẩu và khóa API rồi ghi tệp .env. Những gì gõ vào không hiện trên màn hình."""

import getpass
import os
import re
import secrets
import sys
from pathlib import Path

from .auth import hash_password


def read_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    pairs = re.findall(r"^([A-Z_]+)='?(.*?)'?$", path.read_text(encoding="utf-8"), re.M)
    return dict(pairs)


def write_env(path: Path, values: dict[str, str]) -> None:
    for k, v in values.items():
        if "'" in v or "\n" in v:
            raise ValueError(f"{k} chứa ký tự không dùng được")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.writelines(f"{k}='{v}'\n" for k, v in values.items())
    os.chmod(path, 0o600)


def ask_secret(label: str, current: str) -> str:
    hint = " (Enter để giữ như cũ)" if current else " (Enter để bỏ qua)"
    return getpass.getpass(f"{label}{hint}: ").strip() or current


def main(path: Path) -> None:
    old = read_env(path)
    new = {
        "DATA_MODE": "sample",
        "POSTGRES_PASSWORD": old.get("POSTGRES_PASSWORD") or secrets.token_hex(24),
        "SESSION_SECRET": old.get("SESSION_SECRET") or secrets.token_hex(32),
        "APP_PASSWORD_HASH": old.get("APP_PASSWORD_HASH", ""),
        "COOKIE_SECURE": old.get("COOKIE_SECURE") or "0",
    }
    while True:
        keep = " (Enter để giữ như cũ)" if new["APP_PASSWORD_HASH"] else ", ít nhất 10 ký tự"
        password = getpass.getpass(f"Mật khẩu để vào trang web{keep}: ")
        if not password and new["APP_PASSWORD_HASH"]:
            break
        if len(password) < 10:
            print("Mật khẩu quá ngắn.")
        elif getpass.getpass("Gõ lại mật khẩu: ") != password:
            print("Hai lần gõ không khớp.")
        else:
            new["APP_PASSWORD_HASH"] = hash_password(password)
            break
    new["SSI_API_KEY"] = ask_secret("SSI API Key", old.get("SSI_API_KEY", ""))
    new["SSI_API_SECRET"] = ask_secret("SSI API Secret", old.get("SSI_API_SECRET", ""))
    new["FHSC_API_KEY"] = ask_secret("FHSC API Key", old.get("FHSC_API_KEY", ""))
    if new["SSI_API_KEY"] and new["SSI_API_SECRET"]:
        new["DATA_MODE"] = "live"
    write_env(path, new)
    mode = "DỮ LIỆU THẬT từ SSI" if new["DATA_MODE"] == "live" else "DỮ LIỆU MẪU (chưa có khóa SSI)"
    print(f"\nĐã lưu cấu hình. Trang web sẽ chạy với {mode}.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
