"""Shared adapter plumbing: retries with backoff, TTL cache, health state.
A failing provider degrades its own feature; it never takes the platform down."""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import Settings


class ProviderError(Exception):
    def __init__(self, provider: str, message: str, retryable: bool = False):
        super().__init__(f"[{provider}] {message}")
        self.provider = provider
        self.retryable = retryable


class ProviderNotConfigured(ProviderError):
    pass


@dataclass
class ProviderHealth:
    name: str
    configured: bool
    last_ok: float | None = None
    last_error: str | None = None
    last_error_at: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"provider": self.name, "configured": self.configured,
                "status": "not_configured" if not self.configured else
                          "degraded" if self.last_error_at and (not self.last_ok or self.last_error_at > self.last_ok) else
                          "ok" if self.last_ok else "unknown",
                "last_ok": self.last_ok, "last_error": self.last_error}


@dataclass
class TTLCache:
    ttl_s: int
    _data: dict[str, tuple[float, Any]] = field(default_factory=dict)

    def get(self, key: str) -> Any | None:
        hit = self._data.get(key)
        if not hit:
            return None
        ts, value = hit
        if time.time() - ts > self.ttl_s:
            self._data.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        self._data[key] = (time.time(), value)


RETRYABLE_STATUS = {429, 500, 502, 503, 504}


async def get_json(client: httpx.AsyncClient, provider: str, url: str, *, params: dict | None = None,
                   headers: dict | None = None, retries: int = 3, backoff_s: float = 0.5) -> Any:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = await client.get(url, params=params, headers=headers)
            if r.status_code in RETRYABLE_STATUS:
                raise ProviderError(provider, f"HTTP {r.status_code}", retryable=True)
            if r.status_code >= 400:
                raise ProviderError(provider, f"HTTP {r.status_code}: {r.text[:200]}", retryable=False)
            return r.json()
        except (httpx.TransportError, ProviderError) as e:
            last = e
            if isinstance(e, ProviderError) and not e.retryable:
                raise
            if attempt < retries - 1:
                await asyncio.sleep(backoff_s * (2 ** attempt))
        except ValueError as e:  # invalid JSON
            raise ProviderError(provider, f"resposta não é JSON: {e}") from e
    raise ProviderError(provider, f"falhou após {retries} tentativas: {last}", retryable=True)


class BaseProvider:
    name = "base"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None):
        self.settings = settings
        self.client = client or httpx.AsyncClient(timeout=settings.http_timeout_s)
        self.cache = TTLCache(settings.cache_ttl_s)
        self.health = ProviderHealth(self.name, self.is_configured())

    def is_configured(self) -> bool:
        return True

    def _ok(self) -> None:
        self.health.last_ok = time.time()

    def _fail(self, e: Exception) -> None:
        self.health.last_error, self.health.last_error_at = str(e), time.time()
