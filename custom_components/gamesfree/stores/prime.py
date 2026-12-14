"""Amazon Prime Gaming client for GamesFree."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from ..const import STORE_PRIME
from .base import DEFAULT_USER_AGENT, ClaimResult, FreeGame, StoreClient, parse_cookie_header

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

    async def validate_auth(self) -> bool:
        """Check whether Amazon Prime session cookies are present and accepted."""
        cookies = self._cookies()
        if not cookies or "session-id" not in cookies:
            return False
        try:
            async with self._session.post(
                PRIME_GRAPHQL_URL,
                headers=self._headers(),
                cookies=cookies,
                json={"query": "{ currentUser { id isPrime } }"},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status != 200:
                    return False
                data = await resp.json()
                user = data.get("data", {}).get("currentUser") or {}
                return bool(user.get("id"))
        except aiohttp.ClientError:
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
