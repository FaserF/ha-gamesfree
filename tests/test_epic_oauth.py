"""Unit tests for Epic Games OAuth2 verification and autonomous quickPurchase claiming."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

from custom_components.gamesfree.auth_helpers import (
    EPIC_OAUTH_VERIFY_URL,
    exchange_epic_code_detailed,
    extract_epic_auth_code,
)
from custom_components.gamesfree.const import STORE_EPIC
from custom_components.gamesfree.stores.base import FreeGame
from custom_components.gamesfree.stores.epic import (
    EPIC_PURCHASE_CONFIRM_URL,
    EPIC_PURCHASE_PREVIEW_URL,
    EPIC_QUICK_PURCHASE_URL,
    EpicStoreClient,
)


def _mock_resp(status: int = 200, json_data: Any = None, text: str = "") -> MagicMock:
    resp = MagicMock()
    resp.status = status
    resp.json = AsyncMock(return_value=json_data if json_data is not None else {})
    resp.text = AsyncMock(return_value=text)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


async def test_epic_oauth_verify_uses_bearer_not_cookie() -> None:
    """EpicStoreClient must verify OAuth access tokens via oauth/verify without EPIC_SSO cookie."""
    session = MagicMock()
    session.get = MagicMock(
        return_value=_mock_resp(200, {"account_id": "acc1", "display_name": "TestUser"})
    )
    creds = {"token": "oauth_access_token_value"}
    client = EpicStoreClient(session=session, credentials=creds)
    assert await client.validate_auth() is True
    assert client.auth_mode == "oauth"
    assert creds["username"] == "TestUser"
    assert creds["account_id"] == "acc1"
    args, kwargs = session.get.call_args
    assert args[0] == EPIC_OAUTH_VERIFY_URL
    assert kwargs["headers"]["Authorization"] == "Bearer oauth_access_token_value"
    assert "cookies" not in kwargs or not kwargs["cookies"]


async def test_epic_exchange_detailed_returns_error_message() -> None:
    """exchange_epic_code_detailed must expose HTTP error details from Epic."""
    session = MagicMock()
    session.post = MagicMock(
        return_value=_mock_resp(
            400,
            text='{"errorCode":"errors.com.epicgames.account.oauth.authorization_code_not_found","errorMessage":"Code expired"}',
        )
    )
    res = await exchange_epic_code_detailed(session, "a" * 32)
    assert res["ok"] is False
    assert "HTTP 400" in res["error"]
    assert "Code expired" in res["error"]


async def test_epic_claim_uses_quick_purchase_for_oauth() -> None:
    """OAuth sessions must claim autonomously via orderprocessor quickPurchase."""
    session = MagicMock()
    session.post = MagicMock(return_value=_mock_resp(200, text='{"orderId":"ord-1"}'))
    client = EpicStoreClient(
        session=session, credentials={"token": "tok123", "account_id": "acc-42"}
    )
    game = FreeGame(
        id="offer-1",
        store=STORE_EPIC,
        title="Free Test Game",
        url="https://store.epicgames.com/en-US/p/test",
        extra={"namespace": "ns-1", "offer_id": "offer-1"},
    )
    res = await client.claim_game(game)
    assert res.success is True
    assert session.post.call_count == 1
    assert session.post.call_args.args[0] == EPIC_QUICK_PURCHASE_URL.format(
        account_id="acc-42"
    )


async def test_epic_claim_skips_code_redemption_only() -> None:
    """Placeholder code-redemption-only offers must be skipped cleanly."""
    session = MagicMock()
    client = EpicStoreClient(
        session=session, credentials={"token": "tok123", "account_id": "acc-42"}
    )
    game = FreeGame(
        id="offer-2",
        store=STORE_EPIC,
        title="Holiday Placeholder",
        url="https://store.epicgames.com/en-US/p/placeholder",
        extra={
            "namespace": "ns-2",
            "offer_id": "offer-2",
            "code_redemption_only": True,
        },
    )
    res = await client.claim_game(game)
    assert res.success is False
    assert "code-redemption-only" in res.message.lower()


async def test_epic_web_cookie_fallback_runs_preview_then_confirm() -> None:
    """Legacy web cookie sessions must fall back to order-preview + confirm-order."""
    session = MagicMock()
    session.post = MagicMock(
        side_effect=[
            _mock_resp(
                200,
                json_data={
                    "syncToken": "sync-123",
                    "country": "DE",
                    "orderResponse": {"totalPrice": 0},
                },
                text='{"syncToken":"sync-123"}',
            ),
            _mock_resp(200, text='{"orderId":"ord-2"}'),
        ]
    )
    client = EpicStoreClient(session=session, credentials={"cookie": "EPIC_SSO=abc"})
    game = FreeGame(
        id="offer-3",
        store=STORE_EPIC,
        title="Cookie Game",
        url="https://store.epicgames.com/en-US/p/cookie",
        extra={"namespace": "ns-3", "offer_id": "offer-3"},
    )
    res = await client.claim_game(game)
    assert res.success is True
    assert session.post.call_count == 2
    assert session.post.call_args_list[0].args[0] == EPIC_PURCHASE_PREVIEW_URL
    assert session.post.call_args_list[1].args[0] == EPIC_PURCHASE_CONFIRM_URL


def test_extract_epic_auth_code_full_and_broken_json() -> None:
    """extract_epic_auth_code must handle full JSON, broken OCR JSON, and redirect URLs."""
    dummy = "b" * 32
    full_json = (
        '{"warning":"Do not share","redirectUrl":"https://localhost/authorize?code='
        + dummy
        + '","authorizationCode":"'
        + dummy
        + '","exchangeCode":null,"sid":null}'
    )
    assert extract_epic_auth_code(full_json) == dummy
    broken_ocr = (
        '{"redirectUrl":"https://localhost/] uthorize code='
        + dummy
        + '", "authorizationCode":"'
        + dummy
        + '"}'
    )
    assert extract_epic_auth_code(broken_ocr) == dummy
    assert (
        extract_epic_auth_code(
            f"https://www.epicgames.com/id/api/redirect?code={dummy}"
        )
        == dummy
    )
    assert extract_epic_auth_code(dummy) == dummy
