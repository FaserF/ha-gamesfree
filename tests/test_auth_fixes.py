"""Regression tests for GamesFree auth fixes (Steam, GOG, Unreal/Fab, QR PNG, AuthStore)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import urlparse

import pytest

from custom_components.gamesfree.auth_guides import auth_guide_text
from custom_components.gamesfree.auth_helpers import (
    get_qr_image,
    qr_to_png_bytes,
    steam_refresh_cookies,
    store_qr_image,
)
from custom_components.gamesfree.auth_storage import GamesFreeAuthStore
from custom_components.gamesfree.stores.base import FreeGame
from custom_components.gamesfree.stores.gog import GogStoreClient
from custom_components.gamesfree.stores.unreal import UnrealStoreClient


class _FakeResp:
    def __init__(
        self,
        status: int = 200,
        json_data: dict | None = None,
        cookies: dict[str, str] | None = None,
        text_data: str = "",
    ) -> None:
        self.status = status
        self._json = json_data or {}
        self._text = text_data
        self.cookies = {k: SimpleNamespace(value=v) for k, v in (cookies or {}).items()}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def json(self):
        return self._json

    async def text(self):
        return self._text


@pytest.mark.asyncio
async def test_steam_refresh_cookies_keeps_store_domain_tokens() -> None:
    """Subdomains like checkout/help must NOT overwrite store.steampowered.com cookies."""
    session = MagicMock()

    def fake_post(url: str, **kwargs):
        if "finalizelogin" in url:
            return _FakeResp(
                200,
                json_data={
                    "steamID": "76561198000000001",
                    "transfer_info": [
                        {
                            "url": "https://store.steampowered.com/login/settoken",
                            "params": {"auth": "a"},
                        },
                        {
                            "url": "https://help.steampowered.com/login/settoken",
                            "params": {"auth": "b"},
                        },
                        {
                            "url": "https://checkout.steampowered.com/login/settoken",
                            "params": {"auth": "c"},
                        },
                    ],
                },
            )
        host = (urlparse(url).hostname or "").lower()
        if host == "store.steampowered.com":
            return _FakeResp(
                200,
                cookies={
                    "steamLoginSecure": "store_jwt_token",
                    "sessionid": "store_sess_123",
                },
            )
        if host == "help.steampowered.com":
            return _FakeResp(
                200,
                cookies={
                    "steamLoginSecure": "help_jwt_token",
                    "sessionid": "help_sess_BAD",
                },
            )
        return _FakeResp(200, cookies={"steamLoginSecure": "checkout_jwt_BAD"})

    session.post = MagicMock(side_effect=fake_post)
    creds = await steam_refresh_cookies(session, "rt_abc", account_name="tester")

    assert "steamLoginSecure=store_jwt_token" in creds["cookie"]
    assert "sessionid=store_sess_123" in creds["cookie"]
    assert "checkout_jwt_BAD" not in creds["cookie"]
    assert "help_sess_BAD" not in creds["cookie"]
    assert creds["steam_id"] == "76561198000000001"
    assert creds["username"] == "tester"


def test_qr_png_cache_and_guide_prefers_image_url() -> None:
    """QR PNG helper generates valid PNG bytes and auth guide prefers image URL."""
    png = qr_to_png_bytes("https://s.team/q/1/test")
    assert png.startswith(b"\x89PNG\r\n\x1a\n")

    url = store_qr_image("https://s.team/q/1/test")
    assert url.startswith("/api/gamesfree/auth/steam/qr/")
    assert url.endswith(".png")
    token = url.rsplit("/", 1)[-1].removesuffix(".png")
    assert get_qr_image(token) == png
    assert get_qr_image("nonexistent-token") is None

    guide = auth_guide_text(
        "steam",
        "https://epic.example",
        "https://gog.example",
        qr_uri="data:image/svg+xml;base64,OLD",
        qr_image_url=url,
        method="qr",
    )
    assert url in guide
    assert "data:image/svg+xml" not in guide


@pytest.mark.asyncio
async def test_gog_oauth_validates_via_userdata_and_captures_username() -> None:
    """GOG OAuth validates via embed.gog.com/userData.json instead of menu.gog.com."""
    called_urls: list[str] = []
    session = MagicMock()

    def fake_get(url: str, **kwargs):
        called_urls.append(url)
        if "embed.gog.com/userData.json" in url:
            return _FakeResp(
                200,
                json_data={"isLoggedIn": True, "userId": "42", "username": "GogUser"},
            )
        return _FakeResp(401)

    session.get = MagicMock(side_effect=fake_get)
    creds = {"token": "gog_oauth_tok"}
    client = GogStoreClient(session=session, credentials=creds)
    assert await client.validate_auth() is True
    assert client.auth_mode == "oauth"
    assert creds["username"] == "GogUser"
    assert creds["user_id"] == "42"
    assert any("embed.gog.com/userData.json" in u for u in called_urls)


@pytest.mark.asyncio
async def test_gog_claim_oauth_only_reports_cookie_requirement() -> None:
    """GOG giveaway 401/403 with OAuth-only returns clear web-cookie guidance."""
    session = MagicMock()
    session.post = MagicMock(return_value=_FakeResp(403))
    client = GogStoreClient(session=session, credentials={"token": "gog_oauth_tok"})
    res = await client.claim_game(
        FreeGame(id="1", store="gog", title="Test Game", url="https://www.gog.com")
    )
    assert res.success is False
    assert res.requires_browser is True
    assert "cookie" in res.message.lower()


@pytest.mark.asyncio
async def test_unreal_rejects_epic_oauth_and_validates_fab_cookie() -> None:
    """Unreal/Fab accepts valid Fab cookie and surfaces error when SSO exchange fails."""
    session = MagicMock()
    session.get = MagicMock(
        return_value=_FakeResp(200, json_data={"displayName": "FabArtist"})
    )
    creds = {"cookie": "fab_sessionid=abc; fab_csrftoken=xyz"}
    client = UnrealStoreClient(session=session, credentials=creds)
    assert await client.validate_auth() is True
    assert client.auth_mode == "cookie"
    assert creds["username"] == "FabArtist"

    session_401 = MagicMock()
    session_401.get = MagicMock(return_value=_FakeResp(401))
    epic_only = UnrealStoreClient(
        session=session_401, credentials={"token": "epic_tok"}
    )
    with patch(
        "custom_components.gamesfree.stores.unreal.exchange_epic_for_fab_session",
        new=AsyncMock(
            return_value={
                "ok": False,
                "credentials": {},
                "error": "Fab rejected automatic Epic SSO exchange (HTTP 403).",
            }
        ),
    ):
        assert await epic_only.validate_auth() is False
    assert "SSO" in epic_only.last_error or "cookie" in epic_only.last_error.lower()


@pytest.mark.asyncio
async def test_auth_store_migration_and_zero_entry_mutation() -> None:
    """GamesFreeAuthStore migrates legacy entry options cleanly and skips Epic token for Unreal."""
    hass = MagicMock()
    entry = SimpleNamespace(
        entry_id="entry123",
        data={},
        options={
            "accounts": {
                "epic": [
                    {
                        "id": "default",
                        "label": "EpicUser",
                        "auto_claim": True,
                        "credentials": {"token": "ep_tok", "refresh_token": "ep_rt"},
                    }
                ],
                "unreal": [
                    {
                        "id": "default",
                        "label": "Primary",
                        "auto_claim": True,
                        "credentials": {"token": "ep_tok"},
                    }
                ],
            }
        },
    )
    auth_store = GamesFreeAuthStore(hass, entry)
    saved_payloads: list[dict] = []

    async def fake_load():
        return None

    async def fake_save(data):
        saved_payloads.append(data)

    auth_store._store = SimpleNamespace(async_load=fake_load, async_save=fake_save)
    await auth_store.async_load()

    epic_accts = auth_store.get_accounts("epic")
    assert len(epic_accts) == 1
    assert epic_accts[0]["credentials"]["token"] == "ep_tok"

    # Epic-only OAuth token must NOT be migrated into Unreal/Fab
    unreal_accts = auth_store.get_accounts("unreal")
    assert unreal_accts[0]["credentials"] == {}
    assert len(saved_payloads) == 1

    # Updating credentials persists to store only (no ConfigEntry mutation)
    await auth_store.async_update_credentials(
        "epic", "default", {"token": "ep_tok_2", "refresh_token": "ep_rt_2"}
    )
    assert auth_store.get_primary_credentials("epic")["token"] == "ep_tok_2"
    assert len(saved_payloads) == 2
