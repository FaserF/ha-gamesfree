"""Epic Games Store client for GamesFree."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from ..auth_helpers import refresh_epic_token, verify_epic_oauth_token
from ..const import STORE_EPIC
from .base import (
    DEFAULT_USER_AGENT,
    ClaimResult,
    FreeGame,
    StoreClient,
    parse_cookie_header,
)

_LOGGER = logging.getLogger(__name__)

EPIC_FREE_GAMES_BASE_URL = (
    "https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions"
)
EPIC_FREE_GAMES_URL = (
    f"{EPIC_FREE_GAMES_BASE_URL}?locale=en-US&country=DE&allowCountries=DE"
)
EPIC_ACCOUNT_URL = "https://www.epicgames.com/id/api/authenticate"
EPIC_QUICK_PURCHASE_URL = (
    "https://orderprocessor-public-service-ecomprod01.ol.epicgames.com"
    "/orderprocessor/api/shared/accounts/{account_id}/orders/quickPurchase"
)
EPIC_PURCHASE_PREVIEW_URL = (
    "https://payment-website-pci.ol.epicgames.com/purchase/order-preview"
)
EPIC_PURCHASE_CONFIRM_URL = (
    "https://payment-website-pci.ol.epicgames.com/purchase/confirm-order"
)


class EpicStoreClient(StoreClient):
    """Pure Python aiohttp client for Epic Games Store freebies."""

    store_id = STORE_EPIC

    def _oauth_token(self) -> str:
        token = str(self._credentials.get("token", "")).strip()
        if token and not token.startswith("EPIC_") and "=" not in token:
            return token[7:].strip() if token.lower().startswith("bearer ") else token
        return ""

    def _headers(self) -> dict[str, str]:
        headers = {"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"}
        oauth = self._oauth_token()
        if oauth:
            headers["Authorization"] = f"Bearer {oauth}"
        return headers

    def _cookies(self) -> dict[str, str]:
        cookie_str = str(self._credentials.get("cookie", "")).strip()
        cookies = parse_cookie_header(cookie_str)
        token = str(self._credentials.get("token", "")).strip()
        if token.startswith("EPIC_") and "EPIC_SSO" not in cookies and "=" not in token:
            cookies["EPIC_SSO"] = token
        return cookies

    async def fetch_free_games(self) -> list[FreeGame]:
        """Fetch active claimable free games from Epic Games Store (with US fallback)."""
        games: list[FreeGame] = []
        elements: list[dict[str, Any]] = []
        for country in ("DE", "US"):
            async with self._session.get(
                EPIC_FREE_GAMES_BASE_URL,
                params={
                    "locale": "en-US",
                    "country": country,
                    "allowCountries": country,
                },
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
            if elements:
                break

        for item in elements:
            # Skip non-purchasable code-redemption placeholders (e.g. Holiday mystery teasers).
            if item.get("isCodeRedemptionOnly"):
                continue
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
                if img.get("type") in (
                    "OfferImageWide",
                    "DieselStoreFrontWide",
                    "Thumbnail",
                ):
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
                        "code_redemption_only": bool(item.get("isCodeRedemptionOnly")),
                    },
                )
            )
        return games

    async def validate_auth(self) -> bool:
        """Check whether Epic Games credentials/session are valid (auto-refreshing if needed)."""
        self.last_error = ""
        if await self._check_session():
            return True
        refresh_token = str(self._credentials.get("refresh_token", "")).strip()
        if refresh_token:
            refreshed = await refresh_epic_token(self._session, refresh_token)
            if refreshed:
                for key, val in refreshed.items():
                    if val or key not in self._credentials:
                        self._credentials[key] = val
                self._credentials["_refreshed"] = True
                if await self._check_session():
                    return True
            else:
                self.last_error = "Epic OAuth refresh token expired or rejected. Please reconnect via OAuth."
        return False

    async def _check_session(self) -> bool:
        oauth = self._oauth_token()
        if oauth:
            self.auth_mode = "oauth"
            verify = await verify_epic_oauth_token(self._session, oauth)
            if verify.get("ok"):
                if verify.get("display_name") and not self._credentials.get("username"):
                    self._credentials["username"] = verify["display_name"]
                if verify.get("account_id") and not self._credentials.get("account_id"):
                    self._credentials["account_id"] = verify["account_id"]
                self.last_error = ""
                return True
            self.last_error = str(verify.get("error") or "Epic OAuth token invalid.")
            return False

        cookies = self._cookies()
        if not cookies:
            self.auth_mode = ""
            self.last_error = "No Epic OAuth token or session cookie configured."
            return False

        self.auth_mode = "cookie"
        try:
            async with self._session.get(
                EPIC_ACCOUNT_URL,
                headers={
                    "User-Agent": DEFAULT_USER_AGENT,
                    "Accept": "application/json",
                },
                cookies=cookies,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 200:
                    self.last_error = ""
                    return True
                self.last_error = f"Epic web cookie check failed (HTTP {resp.status})."
                return False
        except (aiohttp.ClientError, TimeoutError) as err:
            self.last_error = f"Epic cookie check error: {type(err).__name__}: {err}"
            _LOGGER.debug("Epic auth validation error: %s", err)
            return False

    async def claim_game(self, game: FreeGame) -> ClaimResult:
        """Claim an Epic Games free promotion autonomously via orderprocessor quickPurchase."""
        if game.extra.get("code_redemption_only"):
            return ClaimResult(
                game_id=game.id,
                store=STORE_EPIC,
                title=game.title,
                success=False,
                message="Skipped: Epic offer is code-redemption-only (cannot be auto-claimed).",
            )

        oauth = self._oauth_token()
        account_id = str(self._credentials.get("account_id", "")).strip()
        if oauth and not account_id:
            verify = await verify_epic_oauth_token(self._session, oauth)
            if verify.get("ok") and verify.get("account_id"):
                account_id = str(verify["account_id"])
                self._credentials["account_id"] = account_id

        if oauth and account_id:
            return await self._claim_via_quick_purchase(game, oauth, account_id)

        cookies = self._cookies()
        if not cookies:
            return ClaimResult(
                game_id=game.id,
                store=STORE_EPIC,
                title=game.title,
                success=False,
                message="Epic Games credentials not configured.",
            )
        return await self._claim_via_web_checkout(game, cookies)

    async def _claim_via_quick_purchase(
        self, game: FreeGame, oauth: str, account_id: str
    ) -> ClaimResult:
        """Execute Epic Launcher quickPurchase using OAuth Bearer token (no CAPTCHA/Cloudflare)."""
        namespace = str(game.extra.get("namespace", ""))
        offer_id = str(game.extra.get("offer_id", game.id))
        url = EPIC_QUICK_PURCHASE_URL.format(account_id=account_id)
        payload = {
            "salesChannel": "Launcher-Windows",
            "entitlementSource": "EOS",
            "returnSplitPaymentItems": False,
            "lineOffers": [
                {"offerId": offer_id, "quantity": 1, "namespace": namespace}
            ],
        }
        headers = {
            "Authorization": f"Bearer {oauth}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": DEFAULT_USER_AGENT,
        }
        try:
            async with self._session.post(
                url,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                body = await resp.text()
                lower_body = body.lower()
                if resp.status in (200, 201):
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_EPIC,
                        title=game.title,
                        success=True,
                        message="Free game claimed autonomously via Epic quickPurchase.",
                    )
                if "already_owned" in lower_body or "already own" in lower_body:
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_EPIC,
                        title=game.title,
                        success=True,
                        already_owned=True,
                        message="Already owned in Epic Games library.",
                    )
                if "invalid_offers_code_redemption_only" in lower_body:
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_EPIC,
                        title=game.title,
                        success=False,
                        message="Offer is code-redemption-only on Epic (not claimable via API).",
                    )
                return ClaimResult(
                    game_id=game.id,
                    store=STORE_EPIC,
                    title=game.title,
                    success=False,
                    requires_browser="captcha" in lower_body or resp.status == 403,
                    message=f"Epic quickPurchase failed (HTTP {resp.status}): {body[:180]}",
                )
        except (aiohttp.ClientError, TimeoutError) as err:
            return ClaimResult(
                game_id=game.id,
                store=STORE_EPIC,
                title=game.title,
                success=False,
                message=f"Network error: {type(err).__name__}: {err}",
            )

    async def _claim_via_web_checkout(
        self, game: FreeGame, cookies: dict[str, str]
    ) -> ClaimResult:
        """Fallback checkout flow for legacy web cookie sessions."""
        namespace = str(game.extra.get("namespace", ""))
        offer_id = str(game.extra.get("offer_id", game.id))
        headers = {"User-Agent": DEFAULT_USER_AGENT, "Content-Type": "application/json"}
        preview_payload = {
            "useDefaultBillingAccount": True,
            "setDefaultPaymentMethod": False,
            "namespace": namespace,
            "offers": [{"offerId": offer_id, "quantity": 1, "namespace": namespace}],
        }
        try:
            async with self._session.post(
                EPIC_PURCHASE_PREVIEW_URL,
                headers=headers,
                cookies=cookies,
                json=preview_payload,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                body = await resp.text()
                lower_body = body.lower()
                if "already_owned" in lower_body or "already own" in lower_body:
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_EPIC,
                        title=game.title,
                        success=True,
                        already_owned=True,
                        message="Already owned in Epic Games library.",
                    )
                if resp.status not in (200, 201):
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_EPIC,
                        title=game.title,
                        success=False,
                        requires_browser="captcha" in lower_body or resp.status == 403,
                        message=f"Epic web preview failed (HTTP {resp.status}): {body[:160]}",
                    )
                preview_data = await resp.json()
                sync_token = str(preview_data.get("syncToken", "")).strip()
                if not sync_token:
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_EPIC,
                        title=game.title,
                        success=False,
                        message="Epic order preview returned no syncToken.",
                    )
                return await self._confirm_order(
                    game=game,
                    headers=headers,
                    cookies=cookies,
                    namespace=namespace,
                    offer_id=offer_id,
                    sync_token=sync_token,
                    preview_data=preview_data,
                )
        except (aiohttp.ClientError, TimeoutError) as err:
            return ClaimResult(
                game_id=game.id,
                store=STORE_EPIC,
                title=game.title,
                success=False,
                message=f"Network error: {type(err).__name__}: {err}",
            )

    async def _confirm_order(
        self,
        game: FreeGame,
        headers: dict[str, str],
        cookies: dict[str, str],
        namespace: str,
        offer_id: str,
        sync_token: str,
        preview_data: dict[str, Any],
    ) -> ClaimResult:
        confirm_payload = {
            "useDefaultBillingAccount": True,
            "setDefaultPaymentMethod": False,
            "namespace": namespace,
            "offers": [{"offerId": offer_id, "quantity": 1, "namespace": namespace}],
            "syncToken": sync_token,
            "country": preview_data.get("country", "DE"),
            "totalAmount": 0,
            "orderComplete": True,
            "orderPending": False,
        }
        async with self._session.post(
            EPIC_PURCHASE_CONFIRM_URL,
            headers=headers,
            cookies=cookies,
            json=confirm_payload,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            body = await resp.text()
            if resp.status in (200, 201):
                return ClaimResult(
                    game_id=game.id,
                    store=STORE_EPIC,
                    title=game.title,
                    success=True,
                    message="Free game claimed in Epic Games library.",
                )
            return ClaimResult(
                game_id=game.id,
                store=STORE_EPIC,
                title=game.title,
                success=False,
                requires_browser="captcha" in body.lower() or resp.status == 403,
                message=f"Epic confirm-order failed (HTTP {resp.status}): {body[:160]}",
            )
