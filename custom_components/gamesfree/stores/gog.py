"""GOG Store client for GamesFree."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from ..auth_helpers import refresh_gog_token
from ..const import STORE_GOG
from .base import (
    DEFAULT_USER_AGENT,
    ClaimResult,
    FreeGame,
    StoreClient,
    parse_cookie_header,
)

_LOGGER = logging.getLogger(__name__)

GOG_CATALOG_URL = (
    "https://catalog.gog.com/v1/catalog"
    "?limit=24&price=between:0,0&order=desc:trending&productType=in:game,pack"
)
GOG_GIVEAWAY_CLAIM_URL = "https://www.gog.com/giveaway/claim"
GOG_USER_URL = "https://menu.gog.com/v1/account/basic"
GOG_USERDATA_URL = "https://embed.gog.com/userData.json"
GOG_API_USER_URL = "https://api.gog.com/users/{user_id}"


class GogStoreClient(StoreClient):
    """Pure Python aiohttp client for GOG free giveaways."""

    store_id = STORE_GOG

    def _cookies(self) -> dict[str, str]:
        return parse_cookie_header(str(self._credentials.get("cookie", "")))

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {"User-Agent": DEFAULT_USER_AGENT}
        token = str(self._credentials.get("token", "")).strip()
        if token and "=" not in token:
            headers["Authorization"] = f"Bearer {token}"
        if extra:
            headers.update(extra)
        return headers

    async def fetch_free_games(self) -> list[FreeGame]:
        """Fetch 100%-off giveaways or free games from GOG catalog."""
        games: list[FreeGame] = []
        try:
            async with self._session.get(
                GOG_CATALOG_URL,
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
            _LOGGER.debug("GOG catalog fetch error: %s", err)
            return games

        for product in payload.get("products") or []:
            price = product.get("price") or {}
            discount = price.get("discountPercentage")
            # Prioritize promotional giveaways (100% discount) over permanently free titles
            if discount != 100:
                continue
            slug = str(product.get("slug", "")).replace("-", "_")
            cover = str(
                product.get("coverHorizontal") or product.get("coverVertical") or ""
            )
            if cover.startswith("//"):
                cover = f"https:{cover}"
            games.append(
                FreeGame(
                    id=str(product.get("id", slug)),
                    store=STORE_GOG,
                    title=str(product.get("title", "Unknown GOG Game")),
                    url=f"https://www.gog.com/en/game/{slug}",
                    image_url=cover,
                    original_price=str(price.get("base", "")),
                )
            )
        return games

    async def validate_auth(self) -> bool:
        """Check whether GOG session cookies or OAuth token are valid."""
        self.last_error = ""
        if await self._check_session():
            return True
        refresh_token = str(self._credentials.get("refresh_token", "")).strip()
        if refresh_token:
            refreshed = await refresh_gog_token(self._session, refresh_token)
            if refreshed:
                self._credentials.update(refreshed)
                self._credentials["_refreshed"] = True
                return await self._check_session()
            self.last_error = (
                "GOG OAuth refresh token expired or rejected. Please reconnect."
            )
        return False

    async def _check_session(self) -> bool:
        cookies = self._cookies()
        headers = self._headers({"Accept": "application/json"})
        if "Authorization" in headers:
            self.auth_mode = "oauth"
            if await self._check_oauth_session(headers, cookies or None):
                return True
            if cookies:
                self.auth_mode = "cookie"
                return await self._check_cookie_session(cookies)
            return False
        if cookies:
            self.auth_mode = "cookie"
            return await self._check_cookie_session(cookies)
        self.auth_mode = ""
        self.last_error = "No GOG OAuth token or session cookie configured."
        return False

    async def _check_oauth_session(
        self, headers: dict[str, str], cookies: dict[str, str] | None
    ) -> bool:
        """Validate a GOG Galaxy OAuth Bearer token via embed.gog.com/userData.json (+ api.gog.com fallback)."""
        try:
            async with self._session.get(
                GOG_USERDATA_URL,
                headers=headers,
                cookies=cookies,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get("isLoggedIn") or data.get("userId"):
                        self._capture_user_meta(data)
                        self.last_error = ""
                        return True
                last_status = resp.status
        except (aiohttp.ClientError, TimeoutError) as err:
            self.last_error = f"GOG OAuth check error: {type(err).__name__}: {err}"
            last_status = 0

        user_id = str(self._credentials.get("user_id", "")).strip()
        if user_id:
            try:
                async with self._session.get(
                    GOG_API_USER_URL.format(user_id=user_id),
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as api_resp:
                    if api_resp.status == 200:
                        api_data = await api_resp.json()
                        if api_data.get("id") or api_data.get("username"):
                            self._capture_user_meta(api_data)
                            self.last_error = ""
                            return True
                    last_status = api_resp.status
            except (aiohttp.ClientError, TimeoutError) as err:
                self.last_error = (
                    f"GOG API fallback check error: {type(err).__name__}: {err}"
                )
                return False

        if last_status:
            self.last_error = (
                f"GOG OAuth session check failed (HTTP {last_status}). "
                "Please reconnect via OAuth or paste fresh web cookies."
            )
        elif not self.last_error:
            self.last_error = "GOG returned an anonymous session. Reconnect via OAuth or paste fresh cookies."
        return False

    async def _check_cookie_session(self, cookies: dict[str, str]) -> bool:
        """Validate a GOG web session cookie via menu.gog.com."""
        try:
            async with self._session.get(
                GOG_USER_URL,
                headers={
                    "User-Agent": DEFAULT_USER_AGENT,
                    "Accept": "application/json",
                },
                cookies=cookies,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status != 200:
                    self.last_error = f"GOG session check failed (HTTP {resp.status})."
                    return False
                data = await resp.json()
                if data.get("isLoggedIn") or data.get("userId"):
                    self._capture_user_meta(data)
                    self.last_error = ""
                    return True
                self.last_error = "GOG returned an anonymous session. Reconnect via OAuth or paste fresh cookies."
                return False
        except (aiohttp.ClientError, TimeoutError) as err:
            self.last_error = f"GOG session check error: {type(err).__name__}: {err}"
            return False

    def _capture_user_meta(self, data: dict[str, Any]) -> None:
        """Capture user_id and username from GOG user endpoints when available."""
        username = str(data.get("username") or "").strip()
        user_id = str(data.get("userId") or data.get("id") or "").strip()
        if username and self._credentials.get("username") != username:
            self._credentials["username"] = username
            self._credentials["_refreshed"] = True
        if user_id and self._credentials.get("user_id") != user_id:
            self._credentials["user_id"] = user_id
            self._credentials["_refreshed"] = True

    async def claim_game(self, game: FreeGame) -> ClaimResult:
        """Claim the active GOG giveaway banner."""
        cookies = self._cookies()
        headers = self._headers({"Referer": "https://www.gog.com/en"})
        if not cookies and "Authorization" not in headers:
            return ClaimResult(
                game_id=game.id,
                store=STORE_GOG,
                title=game.title,
                success=False,
                message="GOG credentials not configured.",
            )
        try:
            async with self._session.post(
                GOG_GIVEAWAY_CLAIM_URL,
                headers=headers,
                cookies=cookies or None,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status in (200, 201, 204):
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_GOG,
                        title=game.title,
                        success=True,
                        message="GOG giveaway claimed.",
                    )
                if resp.status == 409:
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_GOG,
                        title=game.title,
                        success=True,
                        already_owned=True,
                        message="Already claimed on GOG.",
                    )
                if resp.status in (401, 403) and not cookies:
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_GOG,
                        title=game.title,
                        success=False,
                        requires_browser=True,
                        message=(
                            f"GOG giveaway claim rejected OAuth-only auth (HTTP {resp.status}). "
                            "Add a GOG web session cookie (Advanced) or configure Browserless."
                        ),
                    )
                return ClaimResult(
                    game_id=game.id,
                    store=STORE_GOG,
                    title=game.title,
                    success=False,
                    message=f"GOG claim returned HTTP {resp.status}.",
                )
        except aiohttp.ClientError as err:
            return ClaimResult(
                game_id=game.id,
                store=STORE_GOG,
                title=game.title,
                success=False,
                message=f"Network error: {err}",
            )
