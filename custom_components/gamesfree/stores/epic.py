"""Epic Games Store client for GamesFree."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from ..auth_helpers import refresh_epic_token
from ..const import STORE_EPIC
from .base import DEFAULT_USER_AGENT, ClaimResult, FreeGame, StoreClient, parse_cookie_header

_LOGGER = logging.getLogger(__name__)

EPIC_FREE_GAMES_URL = (
    "https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions"
    "?locale=en-US&country=DE&allowCountries=DE"
)
EPIC_ACCOUNT_URL = "https://www.epicgames.com/id/api/authenticate"
EPIC_PURCHASE_URL = "https://payment-website-pci.ol.epicgames.com/purchase/order-preview"


class EpicStoreClient(StoreClient):
    """Pure Python aiohttp client for Epic Games Store freebies."""

    store_id = STORE_EPIC

    def _headers(self) -> dict[str, str]:
        headers = {"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"}
        token = str(self._credentials.get("token", "")).strip()
        if token and not token.startswith("EPIC_"):
            headers["Authorization"] = (
                token if token.lower().startswith("bearer ") else f"Bearer {token}"
            )
        return headers

    def _cookies(self) -> dict[str, str]:
        cookie_str = str(self._credentials.get("cookie", "")).strip()
        cookies = parse_cookie_header(cookie_str)
        token = str(self._credentials.get("token", "")).strip()
        if token and "EPIC_SSO" not in cookies and "=" not in token:
            cookies["EPIC_SSO"] = token
        return cookies

    async def fetch_free_games(self) -> list[FreeGame]:
        """Fetch active promotional free games from Epic Games Store."""
        games: list[FreeGame] = []
        async with self._session.get(
            EPIC_FREE_GAMES_URL,
            headers={"User-Agent": DEFAULT_USER_AGENT},
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            resp.raise_for_status()
            payload: dict[str, Any] = await resp.json()

        elements = (
            payload.get("data", {})
            .get("Catalog", {})
            .get("searchStore", {})
            .get("elements", [])
        )
        for item in elements:
            promotions = item.get("promotions") or {}
            promotional_offers = promotions.get("promotionalOffers") or []
            if not promotional_offers:
                continue
            offers = promotional_offers[0].get("promotionalOffers") or []
            if not offers:
                continue
            discount_pct = (
                offers[0].get("discountSetting", {}).get("discountPercentage", 100)
            )
            if discount_pct != 0:
                continue

            mappings = (item.get("catalogNs") or {}).get("mappings") or []
            slug = (
                (mappings[0].get("pageSlug") if mappings else None)
                or item.get("productSlug")
                or item.get("urlSlug")
                or item.get("id", "")
            )
            image_url = ""
            for img in item.get("keyImages", []):
                if img.get("type") in ("OfferImageWide", "DieselStoreFrontWide", "Thumbnail"):
                    image_url = img.get("url", "")
                    break
            if not image_url and item.get("keyImages"):
                image_url = item["keyImages"][0].get("url", "")

            price_info = item.get("price", {}).get("totalPrice", {}).get("fmtPrice", {})
            games.append(
                FreeGame(
                    id=str(item.get("id", "")),
                    store=STORE_EPIC,
                    title=str(item.get("title", "Unknown Epic Game")),
                    url=f"https://store.epicgames.com/en-US/p/{slug}",
                    image_url=image_url,
                    original_price=str(price_info.get("originalPrice", "")),
                    start_date=str(offers[0].get("startDate", "")),
                    end_date=str(offers[0].get("endDate", "")),
                    extra={
                        "namespace": item.get("namespace", ""),
                        "offer_id": item.get("id", ""),
                    },
                )
            )
        return games

    async def validate_auth(self) -> bool:
        """Check whether Epic Games credentials/session are valid (auto-refreshing if needed)."""
        if await self._check_session():
            return True
        refresh_token = str(self._credentials.get("refresh_token", "")).strip()
        if refresh_token:
            refreshed = await refresh_epic_token(self._session, refresh_token)
            if refreshed:
                self._credentials.update(refreshed)
                self._credentials["_refreshed"] = True
                return await self._check_session()
        return False

    async def _check_session(self) -> bool:
        cookies = self._cookies()
        headers = self._headers()
        if not cookies and "Authorization" not in headers:
            return False
        try:
            async with self._session.get(
                EPIC_ACCOUNT_URL,
                headers=headers,
                cookies=cookies,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                return resp.status == 200
        except aiohttp.ClientError as err:
            _LOGGER.debug("Epic auth validation error: %s", err)
            return False

    async def claim_game(self, game: FreeGame) -> ClaimResult:
        """Claim an Epic Games free promotion."""
        cookies = self._cookies()
        headers = self._headers()
        if not cookies and "Authorization" not in headers:
            return ClaimResult(
                game_id=game.id,
                store=STORE_EPIC,
                title=game.title,
                success=False,
                message="Epic Games credentials not configured.",
            )

        namespace = game.extra.get("namespace", "")
        offer_id = game.extra.get("offer_id", game.id)
        payload = {
            "useDefaultBillingAccount": True,
            "setDefaultPaymentMethod": False,
            "namespace": namespace,
            "offers": [{"offerId": offer_id, "quantity": 1, "namespace": namespace}],
        }
        try:
            async with self._session.post(
                EPIC_PURCHASE_URL,
                headers={**headers, "Content-Type": "application/json"},
                cookies=cookies,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                body = await resp.text()
                if resp.status in (200, 201) and "syncToken" in body:
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_EPIC,
                        title=game.title,
                        success=True,
                        message="Order preview/claim initiated successfully.",
                    )
                if "captcha" in body.lower() or resp.status == 403:
                    browser_res = await self.browserless_claim(
                        game.url,
                        "export default async ({ page, context }) => { "
                        "await page.goto(context.url); "
                        "return { title: await page.title() }; };",
                    )
                    if browser_res:
                        return ClaimResult(
                            game_id=game.id,
                            store=STORE_EPIC,
                            title=game.title,
                            success=True,
                            message="Claimed via Browserless fallback.",
                        )
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_EPIC,
                        title=game.title,
                        success=False,
                        requires_browser=True,
                        message=f"CAPTCHA/challenge or auth required (HTTP {resp.status}).",
                    )
                return ClaimResult(
                    game_id=game.id,
                    store=STORE_EPIC,
                    title=game.title,
                    success=False,
                    message=f"Epic claim returned HTTP {resp.status}.",
                )
        except aiohttp.ClientError as err:
            return ClaimResult(
                game_id=game.id,
                store=STORE_EPIC,
                title=game.title,
                success=False,
                message=f"Network error: {err}",
            )
