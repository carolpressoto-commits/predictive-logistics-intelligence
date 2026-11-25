"""Runtime configuration. Credentials come only from environment variables (never frontend, never Git)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field


def _env(name: str, default: str | None = None) -> str | None:
    v = os.getenv(name)
    return v if v not in (None, "") else default


@dataclass(frozen=True)
class CarrierScheduleEndpoint:
    """One carrier that exposes DCSA Commercial Schedules. Paths and auth differ per carrier,
    so everything is configuration, validated against the carrier's own spec before go-live."""
    scac: str
    base_url: str
    auth_header: str = "Authorization"
    auth_env: str = ""            # name of the env var holding the secret, e.g. MSC_CS_TOKEN
    p2p_path: str = "/point-to-point-routes"
    origin_param: str = "placeOfReceipt"
    destination_param: str = "placeOfDelivery"
    api_version: str = "1"


@dataclass(frozen=True)
class Settings:
    aisstream_api_key: str | None = field(default_factory=lambda: _env("AISSTREAM_API_KEY"))
    aisstream_url: str = field(default_factory=lambda: _env("AISSTREAM_URL", "wss://stream.aisstream.io/v0/stream"))
    portwatch_ports_layer: str = field(default_factory=lambda: _env(
        "PORTWATCH_PORTS_LAYER",
        "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Ports_Data/FeatureServer/0"))
    db_path: str = field(default_factory=lambda: _env("DLI_DB_PATH", "dli.sqlite3"))
    http_timeout_s: float = float(_env("DLI_HTTP_TIMEOUT", "20"))
    http_retries: int = int(_env("DLI_HTTP_RETRIES", "3"))
    cache_ttl_s: int = int(_env("DLI_CACHE_TTL", "3600"))
    # JSON list of CarrierScheduleEndpoint dicts. Empty = no carrier schedules configured.
    carrier_endpoints_json: str = field(default_factory=lambda: _env("DLI_CARRIER_ENDPOINTS", "[]"))

    def carrier_endpoints(self) -> dict[str, CarrierScheduleEndpoint]:
        items = json.loads(self.carrier_endpoints_json or "[]")
        return {i["scac"].upper(): CarrierScheduleEndpoint(**i) for i in items}

    @staticmethod
    def secret(env_name: str) -> str | None:
        return _env(env_name) if env_name else None


def get_settings() -> Settings:
    return Settings()
