"""Base classes and models for GamesFree store clients."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0"
)


class StoreAuthError(Exception):
    """Raised when store authentication is missing or expired."""


class StoreCaptchaError(Exception):
    """Raised when a store requires interactive CAPTCHA solving."""


@dataclass(slots=True)
class FreeGame:
    """Representation of a free game or asset offer."""

    id: str
    store: str
    title: str
    url: str
    image_url: str = ""
    original_price: str = ""
    start_date: str = ""
    end_date: str = ""
    claimed: bool = False
    redeem_code: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible dictionary."""
        return asdict(self)


@dataclass(slots=True)
class ClaimResult:
    """Result of a single game claim attempt."""

    game_id: str
    store: str
    title: str
    success: bool
    already_owned: bool = False
    redeem_code: str = ""
    message: str = ""
    requires_browser: bool = False


def parse_cookie_header(raw_cookie: str) -> dict[str, str]:
    """Parse a raw Cookie header string or JSON cookie dict into key/value pairs."""
    raw = raw_cookie.strip()
    if not raw:
        return {}
    if raw.startswith("{"):
        import json

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    cookies: dict[str, str] = {}
    for part in raw.split(";"):
        if "=" in part:
            name, value = part.split("=", 1)
            name = name.strip()
            if name:
                cookies[name] = value.strip()
    return cookies


class StoreClient(ABC):
    """Abstract base class for a free-games store client."""

    store_id: str

    def __init__(
        self,
        session: aiohttp.ClientSession,
        credentials: dict[str, Any] | None = None,
        browserless_url: str = "",
    ) -> None:
        """Initialize the store client."""
        self._session = session
        self._credentials = credentials or {}
        self._browserless_url = browserless_url.strip().rstrip("/")
        self.last_error: str = ""
        self.auth_mode: str = ""
        self.can_claim: bool = True

    @property
    def has_credentials(self) -> bool:
        """Return True if any non-empty credential is configured."""
        return any(
            bool(v) for k, v in self._credentials.items() if not str(k).startswith("_")
        )

    async def diagnose_auth(self) -> dict[str, Any]:
        """Validate authentication and return structured diagnostics."""
        ok = await self.validate_auth()
        return {
            "ok": ok,
            "store": self.store_id,
            "auth_mode": self.auth_mode,
            "can_claim": self.can_claim and ok,
            "username": str(
                self._credentials.get("username")
                or self._credentials.get("email")
                or self._credentials.get("steam_id")
                or ""
            ),
            "error": "" if ok else (self.last_error or "Authentication check failed."),
        }

    @abstractmethod
    async def fetch_free_games(self) -> list[FreeGame]:
        """Fetch currently available free games/assets."""

    @abstractmethod
    async def validate_auth(self) -> bool:
        """Verify whether the configured session/credentials are valid."""

    @abstractmethod
    async def claim_game(self, game: FreeGame) -> ClaimResult:
        """Attempt to claim a single free game/asset."""

    async def browserless_claim(
        self,
        url: str,
        script: str,
        extra_context: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """Execute an optional remote Browserless /function fallback if configured."""
        if not self._browserless_url:
            return None
        from urllib.parse import urlparse

        parsed = urlparse(self._browserless_url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            _LOGGER.warning(
                "Rejected invalid Browserless URL scheme for %s", self.store_id
            )
            return None
        endpoint = f"{self._browserless_url}/function"
        context: dict[str, Any] = {"url": url}
        if extra_context:
            context.update(extra_context)
        payload = {"code": script, "context": context}
        try:
            async with self._session.post(
                endpoint,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=45),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data if isinstance(data, dict) else {"result": data}
                _LOGGER.warning(
                    "Browserless fallback returned HTTP %s for %s",
                    resp.status,
                    self.store_id,
                )
        except aiohttp.ClientError as err:
            _LOGGER.warning(
                "Browserless fallback failed for %s: %s", self.store_id, err
            )
        return None
