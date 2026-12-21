"""Amazon Prime Gaming client for GamesFree."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from ..const import STORE_PRIME
from .base import (
    DEFAULT_USER_AGENT,
    ClaimResult,
    FreeGame,
    StoreClient,
    parse_cookie_header,
)

_LOGGER = logging.getLogger(__name__)

PRIME_GRAPHQL_URL = "https://gaming.amazon.com/graphql"

OFFERS_QUERY = """
query Offers($dateOverride: Time) {
  primeOffers(dateOverride: $dateOverride) {
    id
    title
    offerSelfConnection {
      eligibility {
        canClaim
        isClaimed
        confiscated
      }
      claimedOffer {
        claimCode
      }
    }
    assets {
      type
      location
    }
    endTime
    linkedJourney {
      offers {
        id
      }
    }
  }
}
"""

CLAIM_MUTATION = """
mutation ClaimOffer($input: ClaimOfferInput!) {
  claimOffer(input: $input) {
    id
    claimedOffer {
      claimCode
    }
  }
}
"""


class PrimeGamingClient(StoreClient):
    """Pure Python aiohttp client for Amazon Prime Gaming."""

    store_id = STORE_PRIME

    def _cookies(self) -> dict[str, str]:
        return parse_cookie_header(str(self._credentials.get("cookie", "")))

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": DEFAULT_USER_AGENT,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": "https://gaming.amazon.com",
            "Referer": "https://gaming.amazon.com/home",
        }

    async def fetch_free_games(self) -> list[FreeGame]:
        """Fetch active Prime Gaming offers."""
        cookies = self._cookies()
        games: list[FreeGame] = []
        try:
            async with self._session.post(
                PRIME_GRAPHQL_URL,
                headers=self._headers(),
                cookies=cookies,
                json={"query": OFFERS_QUERY, "variables": {}},
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status != 200:
                    _LOGGER.debug("Prime Gaming GraphQL returned HTTP %s", resp.status)
                    return games
                payload: dict[str, Any] = await resp.json()
        except aiohttp.ClientError as err:
            _LOGGER.debug("Prime Gaming fetch error: %s", err)
            return games

        offers = payload.get("data", {}).get("primeOffers") or []
        for offer in offers:
            offer_id = str(offer.get("id", ""))
            title = str(offer.get("title", "Unknown Prime Offer"))
            conn = offer.get("offerSelfConnection") or {}
            elig = conn.get("eligibility") or {}
            claimed = bool(elig.get("isClaimed", False))
            claim_code = str((conn.get("claimedOffer") or {}).get("claimCode", ""))
            image_url = ""
            for asset in offer.get("assets") or []:
                if asset.get("type") in ("DETAIL_COVER", "CARD_COVER", "HERO"):
                    image_url = str(asset.get("location", ""))
                    break
            games.append(
                FreeGame(
                    id=offer_id,
                    store=STORE_PRIME,
                    title=title,
                    url=f"https://gaming.amazon.com/home?offerId={offer_id}",
                    image_url=image_url,
                    end_date=str(offer.get("endTime", "")),
                    claimed=claimed,
                    redeem_code=claim_code,
                )
            )
        return games

    async def login_with_browserless(self) -> bool:
        """Sign in to Amazon Prime Gaming via Browserless using email, password, and optional 2FA."""
        email = str(
            self._credentials.get("email") or self._credentials.get("username") or ""
        ).strip()
        password = str(self._credentials.get("password", ""))
        otp = str(self._credentials.get("otp", "")).strip()
        if not self._browserless_url:
            self.last_error = "Browserless URL not configured in Integration Settings."
            return False
        if not email or not password:
            self.last_error = "Amazon email and password are required."
            return False
        script = (
            "export default async ({ page, context }) => {"
            " await page.goto('https://gaming.amazon.com/home', { waitUntil: 'networkidle2' });"
            ' const signIn = await page.$(\'[data-a-target="sign-in-button"], a[href*="signin"]\');'
            " if (signIn) { await signIn.click(); await page.waitForSelector('#ap_email, #ap_password', { timeout: 10000 }).catch(() => {}); }"
            " const emailInput = await page.$('#ap_email'); if (emailInput) { await emailInput.type(String(context.email || '')); const cont = await page.$('#continue'); if (cont) { await cont.click(); await page.waitForSelector('#ap_password', { timeout: 10000 }).catch(() => {}); } }"
            " const pwInput = await page.$('#ap_password'); if (pwInput) { await pwInput.type(String(context.password || '')); const sub = await page.$('#signInSubmit'); if (sub) { await sub.click(); await page.waitForNavigation({ waitUntil: 'networkidle2', timeout: 15000 }).catch(() => {}); } }"
            " if (context.otp) { const otpInput = await page.$('#auth-mfa-otpcode'); if (otpInput) { await otpInput.type(String(context.otp)); const mfaBtn = await page.$('#auth-signin-button'); if (mfaBtn) { await mfaBtn.click(); await page.waitForNavigation({ waitUntil: 'networkidle2', timeout: 15000 }).catch(() => {}); } } }"
            " const html = (await page.content()).toLowerCase();"
            " if (html.includes('auth-captcha-image') || html.includes('puzzle')) return { error: 'Amazon requested a CAPTCHA challenge. Use manual session cookies instead.' };"
            " if (await page.$('#auth-mfa-otpcode')) return { error: 'Amazon requested a 2FA OTP code.' };"
            " const cookies = await page.cookies('https://gaming.amazon.com');"
            " return { cookie: cookies.map(c => `${c.name}=${c.value}`).join('; ') };"
            "};"
        )
        res = await self.browserless_claim(
            "https://gaming.amazon.com/home",
            script,
            extra_context={"email": email, "password": password, "otp": otp},
        )
        if not res:
            self.last_error = "Browserless login failed or returned no response."
            return False
        if res.get("error"):
            self.last_error = str(res["error"])
            return False
        cookie_str = str(res.get("cookie", "")).strip()
        if cookie_str and "session-id=" in cookie_str:
            self._credentials["cookie"] = cookie_str
            self._credentials["_refreshed"] = True
            self.auth_mode = "browserless"
            self.last_error = ""
            return True
        self.last_error = "Amazon did not return a valid session-id cookie."
        return False

    async def validate_auth(self) -> bool:
        """Check whether Amazon Prime session cookies are present and accepted."""
        self.last_error = ""
        cookies = self._cookies()
        if (not cookies or "session-id" not in cookies) and self._browserless_url:
            await self.login_with_browserless()
            cookies = self._cookies()
        if not cookies or "session-id" not in cookies:
            self.auth_mode = ""
            if not self.last_error:
                self.last_error = "Missing Amazon session-id cookie."
            return False
        self.auth_mode = self.auth_mode or "cookie"
        try:
            async with self._session.post(
                PRIME_GRAPHQL_URL,
                headers=self._headers(),
                cookies=cookies,
                json={"query": "{ currentUser { id isPrime } }"},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status != 200:
                    self.last_error = (
                        f"Prime Gaming auth check failed (HTTP {resp.status})."
                    )
                    return False
                data = await resp.json()
                user = data.get("data", {}).get("currentUser") or {}
                if user.get("id"):
                    self.last_error = ""
                    return True
                self.last_error = (
                    "Prime Gaming session cookie is expired or not signed in."
                )
                return False
        except (aiohttp.ClientError, TimeoutError) as err:
            self.last_error = f"Prime Gaming check error: {type(err).__name__}: {err}"
            return False

    async def claim_game(self, game: FreeGame) -> ClaimResult:
        """Claim a Prime Gaming offer and extract any redeem code."""
        cookies = self._cookies()
        if not cookies:
            return ClaimResult(
                game_id=game.id,
                store=STORE_PRIME,
                title=game.title,
                success=False,
                message="Amazon Prime Gaming cookies not configured.",
            )
        try:
            async with self._session.post(
                PRIME_GRAPHQL_URL,
                headers=self._headers(),
                cookies=cookies,
                json={
                    "query": CLAIM_MUTATION,
                    "variables": {"input": {"offerId": game.id}},
                },
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status != 200:
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_PRIME,
                        title=game.title,
                        success=False,
                        message=f"Prime Gaming claim failed with HTTP {resp.status}.",
                    )
                data = await resp.json()
                claimed_data = (data.get("data") or {}).get("claimOffer")
                if claimed_data:
                    code = str(
                        (claimed_data.get("claimedOffer") or {}).get("claimCode", "")
                    )
                    return ClaimResult(
                        game_id=game.id,
                        store=STORE_PRIME,
                        title=game.title,
                        success=True,
                        redeem_code=code,
                        message="Claimed Prime Gaming offer."
                        + (f" Code: {code}" if code else ""),
                    )
                errors = data.get("errors") or []
                return ClaimResult(
                    game_id=game.id,
                    store=STORE_PRIME,
                    title=game.title,
                    success=False,
                    message=str(errors[0].get("message", "Unknown Prime error"))
                    if errors
                    else "Claim did not succeed.",
                )
        except aiohttp.ClientError as err:
            return ClaimResult(
                game_id=game.id,
                store=STORE_PRIME,
                title=game.title,
                success=False,
                message=f"Network error: {err}",
            )
