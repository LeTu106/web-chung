"""Cấu hình, đọc từ biến môi trường. Không đặt giá trị bí mật nào trong mã nguồn."""

import os
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

VN = ZoneInfo("Asia/Ho_Chi_Minh")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: _env("DATABASE_URL"), repr=False)
    # Nơi lưu bài viết. Để trống thì dùng chung với DATABASE_URL.
    posts_database_url: str = field(default_factory=lambda: _env("POSTS_DATABASE_URL"), repr=False)
    data_mode: str = field(default_factory=lambda: _env("DATA_MODE", "sample"))  # sample | live
    password_hash: str = field(default_factory=lambda: _env("APP_PASSWORD_HASH"), repr=False)
    session_secret: str = field(default_factory=lambda: _env("SESSION_SECRET"), repr=False)
    cookie_secure: bool = field(default_factory=lambda: _env("COOKIE_SECURE", "0") == "1")
    ssi_api_key: str = field(default_factory=lambda: _env("SSI_API_KEY"), repr=False)
    ssi_api_secret: str = field(default_factory=lambda: _env("SSI_API_SECRET"), repr=False)
    fhsc_api_key: str = field(default_factory=lambda: _env("FHSC_API_KEY"), repr=False)
    history_years: int = field(default_factory=lambda: int(_env("HISTORY_YEARS", "5")))

    def __post_init__(self):
        if self.data_mode not in ("sample", "live"):
            raise ValueError("DATA_MODE phải là 'sample' hoặc 'live'")
