"""Tests for native store authentication, OAuth2 exchange, Steam QR, and auto-refresh."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.gamesfree.auth_helpers import (
    extract_epic_auth_code,
    extract_gog_auth_code,
    qr_to_svg_data_uri,
)
from custom_components.gamesfree.config_flow import _resolve_native_auth
from custom_components.gamesfree.const import STORE_PRIME, STORE_STEAM, STORE_UNREAL
from custom_components.gamesfree.stores.epic import EpicStoreClient
from custom_components.gamesfree.stores.gog import GogStoreClient
from custom_components.gamesfree.stores.prime import PrimeGamingClient
from custom_components.gamesfree.stores.steam import SteamStoreClient
from custom_components.gamesfree.stores.unreal import UnrealStoreClient


def _mock_resp(
    status: int = 200, json_data: Any = None, cookies: dict[str, str] | None = None
) -> MagicMock:
    resp = MagicMock()
    resp.status = status
    resp.json = AsyncMock(return_value=json_data or {})
    resp.text = AsyncMock(return_value="")
    resp.cookies = {}
    if cookies:
        for k, v in cookies.items():
            m = MagicMock()
            m.value = v
            resp.cookies[k] = m
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def test_extract_epic_auth_code() -> None:
    """Test Epic authorization code extraction from raw, JSON, and URL."""
    code = "a" * 32
    assert extract_epic_auth_code(code) == code
    assert extract_epic_auth_code(f'{{"authorizationCode": "{code}"}}') == code
    assert (
        extract_epic_auth_code(f"https://www.epicgames.com/id/api/redirect?code={code}")
        == code
    )


def test_extract_gog_auth_code() -> None:
    """Test GOG authorization code extraction from redirect URL and raw string."""
    assert (
        extract_gog_auth_code(
            "https://embed.gog.com/on_login_success?origin=client&code=xyz123"
        )
        == "xyz123"
    )
    assert extract_gog_auth_code("raw_code_456") == "raw_code_456"


def test_qr_to_svg_data_uri() -> None:
    """Test QR SVG data URI generation."""
    uri = qr_to_svg_data_uri("https://s.team/q/1/12345")
    assert uri.startswith("data:image/svg+xml;base64,")


async def test_epic_auto_refresh() -> None:
    """Test EpicStoreClient refreshes expired access token automatically."""
    session = MagicMock()
    session.get = MagicMock(side_effect=[_mock_resp(401), _mock_resp(200)])
    session.post = MagicMock(
        return_value=_mock_resp(
            200,
            {
                "access_token": "new_tok",
                "refresh_token": "new_ref",
                "displayName": "Fabian",
            },
        )
    )
    creds = {"token": "old_tok", "refresh_token": "old_ref"}
    client = EpicStoreClient(session=session, credentials=creds)
    assert await client.validate_auth() is True
    assert creds["token"] == "new_tok"
    assert creds["refresh_token"] == "new_ref"
    assert creds["_refreshed"] is True


async def test_gog_bearer_and_refresh() -> None:
    """Test GogStoreClient Bearer auth and refresh_token."""
    session = MagicMock()
    session.get = MagicMock(
        side_effect=[
            _mock_resp(401),
            _mock_resp(
                200,
                {
                    "access_token": "gog_new",
                    "refresh_token": "gog_ref2",
                    "user_id": "99",
                },
            ),
            _mock_resp(200, {"isLoggedIn": True}),
        ]
    )
    creds = {"token": "gog_old", "refresh_token": "gog_ref1"}
    client = GogStoreClient(session=session, credentials=creds)
    assert await client.validate_auth() is True
    assert creds["token"] == "gog_new"
    assert creds["_refreshed"] is True


async def test_unreal_validates_against_fab_api() -> None:
    """Test UnrealStoreClient validates against Fab user endpoint with Bearer token."""
    session = MagicMock()
    session.get = MagicMock(return_value=_mock_resp(200, {"id": "epic-123"}))
    client = UnrealStoreClient(
        session=session, credentials={"token": "epic_access_token"}
    )
    assert await client.validate_auth() is True
    session.get.assert_called_once()


async def test_steam_refresh_token_mints_cookies() -> None:
    """Test SteamStoreClient mints fresh cookies from refresh_token when cookies are missing."""
    session = MagicMock()
    session.get = MagicMock(return_value=_mock_resp(200))
    session.post = MagicMock(
        side_effect=[
            _mock_resp(
                200,
                {
                    "steamID": "76561198000000000",
                    "transfer_info": [
                        {
                            "url": "https://store.steampowered.com/login/settoken",
                            "params": {"nonce": "1"},
                        }
                    ],
                },
            ),
            _mock_resp(200, cookies={"steamLoginSecure": "76561198000000000%7C%7Cabc"}),
        ]
    )
    creds = {"refresh_token": "steam_ref_tok", "username": "gamer"}
    client = SteamStoreClient(session=session, credentials=creds)
    assert await client.validate_auth() is True
    assert "steamLoginSecure=" in creds["cookie"]
    assert creds["_refreshed"] is True


async def test_prime_browserless_gate_and_login() -> None:
    """Test PrimeGamingClient requires Browserless when no cookies exist."""
    session = MagicMock()
    client_no_bl = PrimeGamingClient(
        session=session, credentials={"email": "a@b.de", "password": "pw"}
    )
    assert await client_no_bl.validate_auth() is False

    session.post = MagicMock(
        return_value=_mock_resp(200, {"data": {"currentUser": {"id": "amzn1"}}})
    )
    client_bl = PrimeGamingClient(
        session=session,
        credentials={"email": "a@b.de", "password": "pw"},
        browserless_url="http://browserless:3000",
    )
    with patch.object(
        client_bl,
        "browserless_claim",
        AsyncMock(return_value={"cookie": "session-id=123; ubid-main=456"}),
    ):
        assert await client_bl.validate_auth() is True
        assert client_bl._credentials["_refreshed"] is True


async def test_resolve_native_auth_paths() -> None:
    """Test _resolve_native_auth for Unreal epic_link, Prime disabled, and Steam QR pending."""
    fake_hass = MagicMock()
    with (
        patch(
            "custom_components.gamesfree.config_flow.async_get_clientsession",
            return_value=MagicMock(),
        ),
        patch(
            "custom_components.gamesfree.config_flow.exchange_epic_for_fab_session",
            AsyncMock(return_value={"ok": True, "credentials": {"token": "epic_tok"}}),
        ),
    ):
        creds, err = await _resolve_native_auth(
            fake_hass,
            STORE_UNREAL,
            {"auth_method": "epic_link"},
            {},
            {"token": "epic_tok"},
        )
        assert err is None
        assert creds == {"token": "epic_tok"}

        creds, err = await _resolve_native_auth(
            fake_hass, STORE_PRIME, {"auth_method": "disabled"}, {}, {}
        )
        assert err == "browserless_required"

        with patch(
            "custom_components.gamesfree.config_flow.steam_poll_and_finalize",
            AsyncMock(return_value={"status": "pending", "credentials": {}}),
        ):
            creds, err = await _resolve_native_auth(
                fake_hass,
                STORE_STEAM,
                {"auth_method": "qr"},
                {"steam_qr": {"client_id": "1", "request_id": "2"}},
                {},
            )
            assert err == "qr_pending"
