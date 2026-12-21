"""Steam free-to-keep client for GamesFree."""

from __future__ import annotations

import logging
import re
from typing import Any

import aiohttp

from ..auth_helpers import steam_refresh_cookies
from ..const import STORE_STEAM
from .base import (
    DEFAULT_USER_AGENT,
    ClaimResult,
    FreeGame,
    StoreClient,
    parse_cookie_header,
)

_LOGGER = logging.getLogger(__name__)

STEAM_SEARCH_URL = (
    "https://store.steampowered.com/search/results/"
    "?query&maxprice=free&specials=1&category1=998&json=1"
)
STEAM_ADD_LICENSE_URL = (
    "https://store.steampowered.com/checkout/addfreelicense/{sub_id}"
)
STEAM_ACCOUNT_URL = "https://store.steampowered.com/account/"
STEAM_PLAYER_SUMMARY_URL = (
    "https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/"
)
STEAM_OWNED_GAMES_URL = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"

_APP_ID_RE = re.compile(r"/apps?/(\d+)/")
_SUB_ID_RE = re.compile(r"data-ds-packageid=\"(\d+)\"")


class SteamStoreClient(StoreClient):
    """Pure Python aiohttp client for Steam free-to-keep promotions."""

    store_id = STORE_STEAM

    def _cookies(self) -> dict[str, str]:
        return parse_cookie_header(str(self._credentials.get("cookie", "")))

    def _api_key(self) -> str:
        return str(self._credentials.get("api_key", "")).strip()

    def _steam_id(self) -> str:
        return str(self._credentials.get("steam_id", "")).strip()

    async def _fetch_owned_app_ids(self) -> set[str]:
        api_key = self._api_key()
        steam_id = self._steam_id()
        if not api_key or not steam_id:
            return set()
        try:
            async with self._session.get(
                STEAM_OWNED_GAMES_URL,
                params={
                    "key": api_key,
                    "steamid": steam_id,
                    "include_played_free_games": "1",
                    "format": "json",
                },
                headers={"User-Agent": DEFAULT_USER_AGENT},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status != 200:
                    return set()
                data = await resp.json()
                games = data.get("response", {}).get("games") or []
                return {str(g.get("appid")) for g in games if g.get("appid")}
        except aiohttp.ClientError:
            return set()

    async def fetch_free_games(self) -> list[FreeGame]:
        """Fetch 100%-discounted free-to-keep Steam promotions."""
        games: list[FreeGame] = []
        try:
            async with self._session.get(
                STEAM_SEARCH_URL,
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
            _LOGGER.debug("Steam search fetch error: %s", err)
            return games

        owned_ids = await self._fetch_owned_app_ids()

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
                    claimed=app_id in owned_ids,
                    extra={"app_id": app_id},
                )
            )
        return games

    async def _check_cookies(self, cookies: dict[str, str]) -> bool:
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

    async def validate_auth(self) -> bool:
        """Check whether Steam cookies, refresh token, or steam_online API key are valid."""
        self.last_error = ""
        if await self._check_cookies(self._cookies()):
            self.auth_mode = "cookie"
            self.can_claim = True
            return True

        refresh_token = str(self._credentials.get("refresh_token", "")).strip()
        if refresh_token:
            refreshed = await steam_refresh_cookies(
                self._session,
                refresh_token,
                account_name=str(self._credentials.get("username", "")),
            )
            if refreshed:
                self._credentials.update(refreshed)
                self._credentials["_refreshed"] = True
                if await self._check_cookies(self._cookies()):
                    self.auth_mode = "refresh_token"
                    self.can_claim = True
                    return True
            self.last_error = "Steam session expired; please scan the QR code again."

        api_key = self._api_key()
        steam_id = self._steam_id()
        if api_key and steam_id:
            try:
                async with self._session.get(
                    STEAM_PLAYER_SUMMARY_URL,
                    params={"key": api_key, "steamids": steam_id},
                    headers={"User-Agent": DEFAULT_USER_AGENT},
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        players = data.get("response", {}).get("players") or []
                        if players:
                            self.auth_mode = "api_key_only"
                            self.can_claim = False
                            self.last_error = ""
                            return True
                    self.last_error = (
                        f"Steam Web API key check failed (HTTP {resp.status})."
                    )
            except (aiohttp.ClientError, TimeoutError) as err:
                self.last_error = f"Steam API check error: {type(err).__name__}: {err}"
                return False
        if not self.last_error:
            self.last_error = (
                "Steam cookies expired or missing. Scan the QR code to reconnect."
            )
        self.auth_mode = ""
        self.can_claim = False
        return False

    async def claim_game(self, game: FreeGame) -> ClaimResult:
        """Claim a free-to-keep Steam package using AddFreeLicense."""
        cookies = self._cookies()
        sessionid = cookies.get("sessionid", "")
        if "steamLoginSecure" not in cookies or not sessionid:
            msg = (
                "Steam API key linked (owned games detected), but claiming requires "
                "steamLoginSecure & sessionid browser cookies."
                if self._api_key()
                else "Steam steamLoginSecure/sessionid cookies not configured."
            )
            return ClaimResult(
                game_id=game.id,
                store=STORE_STEAM,
                title=game.title,
                success=False,
                message=msg,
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
