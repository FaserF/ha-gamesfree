"""Unreal Engine / Fab free assets client for GamesFree."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from ..auth_helpers import refresh_epic_token
from ..const import STORE_UNREAL
from .base import (
    DEFAULT_USER_AGENT,
    ClaimResult,
    FreeGame,
    StoreClient,
    parse_cookie_header,
)

_LOGGER = logging.getLogger(__name__)

FAB_FREE_LISTINGS_URL = (
    "https://www.fab.com/i/listings/search?is_free=1&sort_by=-publishedAt&count=24"
)
FAB_USER_URL = "https://www.fab.com/i/users/me"
FAB_CLAIM_URL = "https://www.fab.com/i/listings/{uid}/add-to-library"


class UnrealStoreClient(StoreClient):
    """Pure Python aiohttp client for Unreal Engine / Fab free monthly assets."""

    store_id = STORE_UNREAL

    def _cookies(self) -> dict[str, str]:
        return parse_cookie_header(str(self._credentials.get("cookie", "")))

    def _headers(self) -> dict[str, str]:
        headers = {"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"}
        token = str(self._credentials.get("token", "")).strip()
        if token and not token.startswith("EPIC_") and "=" not in token:
            headers["Authorization"] = (
                token if token.lower().startswith("bearer ") else f"Bearer {token}"
            )
        return headers

    async def fetch_free_games(self) -> list[FreeGame]:
        """Fetch current free Unreal Engine / Fab assets."""
        games: list[FreeGame] = []
        try:
            async with self._session.get(
                FAB_FREE_LISTINGS_URL,
                headers={
                    "User-Agent": DEFAULT_USER_AGENT,
                    "Accept": "application/json",
                },
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status != 200:
                    return games
                payload: dict[str, Any] = await resp.json()
        except aiohttp.ClientError as err:
            _LOGGER.debug("Fab/Unreal fetch error: %s", err)
            return games

        for item in payload.get("results") or []:
            uid = str(item.get("uid", ""))
            title = str(item.get("title", "Unknown Unreal Asset"))
            thumbs = item.get("thumbnails") or []
            image_url = str(thumbs[0].get("mediaUrl", "")) if thumbs else ""
            games.append(
                FreeGame(
                    id=uid,
                    store=STORE_UNREAL,
                    title=title,
                    url=f"https://www.fab.com/listings/{uid}",
                    image_url=image_url,
                )
            )
        return games

    async def _check_session(self) -> bool:
        cookies = self._cookies()
        headers = self._headers()
        if "Authorization" in headers:
            self.auth_mode = "oauth"
        elif cookies:
            self.auth_mode = "cookie"
        else:
            self.auth_mode = ""
            self.last_error = "No Fab/Epic session cookie or OAuth token configured."
            return False
        try:
            async with self._session.get(
                FAB_USER_URL,
                headers=headers,
                cookies=cookies or None,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 200:
                    self.last_error = ""
                    return True
                if resp.status in (401, 403) and self.auth_mode == "oauth":
                    self.last_error = (
                        f"Fab rejected the Epic OAuth token (HTTP {resp.status}). "
                        "Use a Fab web session cookie (Advanced) or Browserless."
                    )
                else:
                    self.last_error = f"Fab auth check failed (HTTP {resp.status})."
                return False
        except (aiohttp.ClientError, TimeoutError) as err:
            self.last_error = f"Fab auth check error: {type(err).__name__}: {err}"
            _LOGGER.debug("Fab auth validation error: %s", err)
            return False

    async def validate_auth(self) -> bool:
        """Check whether Fab/Epic session is valid (auto-refreshing if needed)."""
        self.last_error = ""
        if await self._check_session():
            return True
        refresh_token = str(self._credentials.get("refresh_token", "")).strip()
        if refresh_token:
            refreshed = await refresh_epic_token(self._session, refresh_token)
            if refreshed:
                self._credentials.update(refreshed)
                self._credentials["_refreshed"] = True
                return await self._check_session()
            self.last_error = "Epic OAuth refresh token expired or rejected for Fab."
        return False

    async def claim_game(self, game: FreeGame) -> ClaimResult:
        """Claim a free Unreal Engine / Fab asset."""
        cookies = self._cookies()
        headers = self._headers()
        if not cookies and "Authorization" not in headers:
            return ClaimResult(
                game_id=game.id,
                store=STORE_UNREAL,
                title=game.title,
                success=False,
                message="Fab/Epic credentials not configured.",
            )
        try:
            async with self._session.post(
                FAB_CLAIM_URL.format(uid=game.id),
                headers=headers,
                cookies=cookies,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status in (200, 201, 204):
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_UNREAL,
                        title=game.title,
                        success=True,
                        message="Added Fab/Unreal asset to library.",
                    )
                return ClaimResult(
                    game_id=game.id,
                    store=STORE_UNREAL,
                    title=game.title,
                    success=False,
                    message=f"Fab claim returned HTTP {resp.status}.",
                )
        except aiohttp.ClientError as err:
            return ClaimResult(
                game_id=game.id,
                store=STORE_UNREAL,
                title=game.title,
                success=False,
                message=f"Network error: {err}",
            )
