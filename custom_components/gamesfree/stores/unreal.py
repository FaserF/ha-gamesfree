"""Unreal Engine / Fab free assets client for GamesFree."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from ..auth_helpers import exchange_epic_for_fab_session, refresh_epic_token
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
        if cookies:
            self.auth_mode = "cookie"
            return await self._check_fab_endpoint(
                {"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"},
                cookies,
            )
        if "Authorization" in headers:
            self.auth_mode = "oauth"
            return await self._check_fab_endpoint(headers, None)
        self.auth_mode = ""
        self.last_error = (
            "No Fab web session cookie configured. Paste your fab.com Cookie header "
            "or configure Browserless."
        )
        return False

    async def _check_fab_endpoint(
        self, headers: dict[str, str], cookies: dict[str, str] | None
    ) -> bool:
        try:
            async with self._session.get(
                FAB_USER_URL,
                headers=headers,
                cookies=cookies,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 200:
                    try:
                        data = await resp.json()
                        uname = str(
                            data.get("displayName") or data.get("username") or ""
                        ).strip()
                        if uname and self._credentials.get("username") != uname:
                            self._credentials["username"] = uname
                            self._credentials["_refreshed"] = True
                    except (ValueError, aiohttp.ContentTypeError) as exc:
                        _LOGGER.debug("Unreal profile JSON parse skipped: %s", exc)
                    self.last_error = ""
                    return True
                if resp.status in (401, 403) and self.auth_mode == "oauth":
                    self.last_error = (
                        f"Fab rejected the Epic OAuth token (HTTP {resp.status}). "
                        "Paste a Fab web session cookie (fab.com) or configure Browserless."
                    )
                else:
                    self.last_error = (
                        f"Fab session cookie rejected (HTTP {resp.status}). "
                        "Copy a fresh Cookie header from fab.com DevTools."
                    )
                return False
        except (aiohttp.ClientError, TimeoutError) as err:
            self.last_error = f"Fab auth check error: {type(err).__name__}: {err}"
            _LOGGER.debug("Fab auth validation error: %s", err)
            return False

    async def validate_auth(self) -> bool:
        """Check whether Fab web session cookie is valid (with best-effort Epic SSO exchange)."""
        self.last_error = ""
        if await self._check_session():
            return True
        if not self._cookies():
            oauth_token = str(self._credentials.get("token", "")).strip()
            refresh_token = str(self._credentials.get("refresh_token", "")).strip()
            if oauth_token:
                exchanged = await exchange_epic_for_fab_session(
                    self._session, oauth_token
                )
                if exchanged.get("ok"):
                    self._credentials.update(exchanged["credentials"])
                    self._credentials["_refreshed"] = True
                    self.auth_mode = "cookie"
                    self.last_error = ""
                    return True
                if exchanged.get("error"):
                    self.last_error = str(exchanged["error"])
            if refresh_token:
                refreshed = await refresh_epic_token(self._session, refresh_token)
                if refreshed:
                    self._credentials.update(refreshed)
                    self._credentials["_refreshed"] = True
                    exchanged = await exchange_epic_for_fab_session(
                        self._session, str(refreshed.get("token", ""))
                    )
                    if exchanged.get("ok"):
                        self._credentials.update(exchanged["credentials"])
                        self._credentials["_refreshed"] = True
                        self.auth_mode = "cookie"
                        self.last_error = ""
                        return True
                    if exchanged.get("error"):
                        self.last_error = str(exchanged["error"])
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
