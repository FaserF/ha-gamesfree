"""Steam free-to-keep client for GamesFree."""

from __future__ import annotations

import logging
import re
from typing import Any

import aiohttp

from ..const import STORE_STEAM
from .base import DEFAULT_USER_AGENT, ClaimResult, FreeGame, StoreClient, parse_cookie_header

_LOGGER = logging.getLogger(__name__)

STEAM_SEARCH_URL = (
    "https://store.steampowered.com/search/results/"
    "?query&maxprice=free&specials=1&category1=998&json=1"
)
STEAM_ADD_LICENSE_URL = "https://store.steampowered.com/checkout/addfreelicense/{sub_id}"
STEAM_ACCOUNT_URL = "https://store.steampowered.com/account/"

_APP_ID_RE = re.compile(r"/apps?/(\d+)/")
_SUB_ID_RE = re.compile(r"data-ds-packageid=\"(\d+)\"")


class SteamStoreClient(StoreClient):
    """Pure Python aiohttp client for Steam free-to-keep promotions."""

    store_id = STORE_STEAM

    def _cookies(self) -> dict[str, str]:
        return parse_cookie_header(str(self._credentials.get("cookie", "")))

    async def fetch_free_games(self) -> list[FreeGame]:
        """Fetch 100%-discounted free-to-keep Steam promotions."""
        games: list[FreeGame] = []
        try:
            async with self._session.get(
                STEAM_SEARCH_URL,
                headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"},
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status != 200:
                    return games
                payload: dict[str, Any] = await resp.json()
        except aiohttp.ClientError as err:
            _LOGGER.debug("Steam search fetch error: %s", err)
            return games

        for item in payload.get("items") or []:
            logo = str(item.get("logo", ""))
            name = str(item.get("name", "Unknown Steam Game"))
            match = _APP_ID_RE.search(logo)
            app_id = match.group(1) if match else name
            games.append(
                FreeGame(
                    id=app_id,
                    store=STORE_STEAM,
                    title=name,
                    url=f"https://store.steampowered.com/app/{app_id}/",
                    image_url=logo,
                    extra={"app_id": app_id},
                )
            )
        return games

    async def validate_auth(self) -> bool:
        """Check whether Steam login cookies are valid."""
        cookies = self._cookies()
        if "steamLoginSecure" not in cookies or "sessionid" not in cookies:
            return False
        try:
            async with self._session.get(
                STEAM_ACCOUNT_URL,
                headers={"User-Agent": DEFAULT_USER_AGENT},
                cookies=cookies,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                return resp.status == 200
        except aiohttp.ClientError:
            return False

    async def claim_game(self, game: FreeGame) -> ClaimResult:
        """Claim a free-to-keep Steam package using AddFreeLicense."""
        cookies = self._cookies()
        sessionid = cookies.get("sessionid", "")
        if "steamLoginSecure" not in cookies or not sessionid:
            return ClaimResult(
                game_id=game.id,
                store=STORE_STEAM,
                title=game.title,
                success=False,
                message="Steam steamLoginSecure/sessionid cookies not configured.",
            )

        sub_id = str(game.extra.get("sub_id", ""))
        if not sub_id:
            try:
                async with self._session.get(
                    game.url,
                    headers={"User-Agent": DEFAULT_USER_AGENT},
                    cookies=cookies,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as page_resp:
                    html = await page_resp.text()
                    match = _SUB_ID_RE.search(html)
                    if match:
                        sub_id = match.group(1)
            except aiohttp.ClientError as err:
                return ClaimResult(
                    game_id=game.id,
                    store=STORE_STEAM,
                    title=game.title,
                    success=False,
                    message=f"Failed to resolve Steam package ID: {err}",
                )

        if not sub_id:
            return ClaimResult(
                game_id=game.id,
                store=STORE_STEAM,
                title=game.title,
                success=False,
                message="Could not determine Steam free license sub ID.",
            )

        try:
            async with self._session.post(
                STEAM_ADD_LICENSE_URL.format(sub_id=sub_id),
                headers={"User-Agent": DEFAULT_USER_AGENT},
                cookies=cookies,
                data={"ajax": "true", "sessionid": sessionid},
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status == 200:
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_STEAM,
                        title=game.title,
                        success=True,
                        message=f"Added Steam free license {sub_id}.",
                    )
                return ClaimResult(
                    game_id=game.id,
                    store=STORE_STEAM,
                    title=game.title,
                    success=False,
                    message=f"Steam AddFreeLicense returned HTTP {resp.status}.",
                )
        except aiohttp.ClientError as err:
            return ClaimResult(
                game_id=game.id,
                store=STORE_STEAM,
                title=game.title,
                success=False,
                message=f"Network error: {err}",
            )
