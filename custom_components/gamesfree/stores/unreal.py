"""Unreal Engine / Fab free assets client for GamesFree."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from ..const import STORE_UNREAL
from .base import DEFAULT_USER_AGENT, ClaimResult, FreeGame, StoreClient, parse_cookie_header

_LOGGER = logging.getLogger(__name__)

FAB_FREE_LISTINGS_URL = (
    "https://www.fab.com/i/listings/search"
    "?is_free=1&sort_by=-publishedAt&count=24"
)
FAB_CLAIM_URL = "https://www.fab.com/i/listings/{uid}/add-to-library"


class UnrealStoreClient(StoreClient):
    """Pure Python aiohttp client for Unreal Engine / Fab free monthly assets."""

    store_id = STORE_UNREAL

    def _cookies(self) -> dict[str, str]:
        return parse_cookie_header(str(self._credentials.get("cookie", "")))

    async def fetch_free_games(self) -> list[FreeGame]:
        """Fetch current free Unreal Engine / Fab assets."""
        games: list[FreeGame] = []
        try:
            async with self._session.get(
                FAB_FREE_LISTINGS_URL,
                headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"},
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

    async def validate_auth(self) -> bool:
        """Check whether Epic/Fab session cookies are configured."""
        return bool(self._cookies())

    async def claim_game(self, game: FreeGame) -> ClaimResult:
        """Claim a free Unreal Engine / Fab asset."""
        cookies = self._cookies()
        if not cookies:
            return ClaimResult(
                game_id=game.id,
                store=STORE_UNREAL,
                title=game.title,
                success=False,
                message="Fab/Epic cookies not configured.",
            )
        try:
            async with self._session.post(
                FAB_CLAIM_URL.format(uid=game.id),
                headers={"User-Agent": DEFAULT_USER_AGENT},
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
