from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Laufzeit-Konfiguration aus VITALBOARD_*-Umgebungsvariablen."""

    model_config = SettingsConfigDict(env_prefix="VITALBOARD_", extra="ignore")

    database_url: SecretStr = SecretStr("postgresql+psycopg://vitalboard@localhost/vitalboard")
    # Adresse, unter der die App im Browser geöffnet wird. Steuert Cookies, Passkeys und Links.
    public_url: str = "http://localhost:8000"
    upload_dir: Path = Path("uploads")
    static_dir: Path | None = None
    # Zusätzlich zur Konsole in rotierende Dateien schreiben.
    log_dir: Path | None = None
    # OTLP/HTTP-Ziel, zum Beispiel http://collector:4318. Leer: aus.
    otel_endpoint: str = ""
    timezone: str = "Europe/Berlin"

    host: str = "127.0.0.1"
    port: int = 8000
    # Adressen von Reverse-Proxys, deren X-Forwarded-*-Header geglaubt wird.
    trusted_proxies: str = "127.0.0.1"

    # Kürzer ist bequemer, aber leichter zu erraten.
    min_password_length: int = Field(default=8, ge=4, le=128)
    session_days: int = 30
    session_idle_days: int = 14
    invite_hours: int = 72
    max_upload_mb: int = 2048
    # Obergrenze für entpackte Daten, schützt vor ZIP-Bomben.
    max_unpacked_mb: int = 16384

    @field_validator("public_url")
    @classmethod
    def _strip_slash(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ValueError("public_url muss mit http:// oder https:// beginnen")
        return f"{parts.scheme}://{parts.netloc}"

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def secure(self) -> bool:
        return self.public_url.startswith("https://")

    @property
    def session_cookie(self) -> str:
        # __Host- bindet das Cookie an genau diesen Host und verlangt HTTPS.
        return "__Host-session" if self.secure else "session"

    @property
    def rp_id(self) -> str:
        return urlsplit(self.public_url).hostname or "localhost"

    @property
    def passkeys_available(self) -> bool:
        """WebAuthn verlangt einen sicheren Kontext und einen echten Hostnamen."""
        if self.rp_id == "localhost":
            return True
        try:
            ip_address(self.rp_id)
        except ValueError:
            return self.secure
        return False


@lru_cache
def get_settings() -> Settings:
    return Settings()
