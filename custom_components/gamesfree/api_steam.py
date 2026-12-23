"""Extracted sensor classes (steam) for api."""

from __future__ import annotations

from typing import Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    GamesFreeAuthView,
    GamesFreeAutoClaimView,
    GamesFreeClaimView,
    GamesFreeStatusView,
    _get_coordinators,
)
from .auth_helpers import (
    get_qr_image,
    steam_credentials_start,
    steam_poll_and_finalize,
    steam_qr_start,
    steam_submit_guard_code,
)
from .const import (
    ALL_STORES,
    STORE_STEAM,
)
from .stores import create_store_client


class GamesFreeSteamQRView(HomeAssistantView):
    """Start a Steam QR authentication session."""

    url = "/api/gamesfree/auth/steam/qr"
    name = "api:gamesfree:auth_steam_qr"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Handle POST /api/gamesfree/auth/steam/qr."""
        hass: HomeAssistant = request.app["hass"]
        try:
            res = await steam_qr_start(async_get_clientsession(hass))
            return self.json(res)
        except Exception as err:
            return self.json(
                {"error": f"Failed to start Steam QR login: {err}"}, status_code=502
            )


class GamesFreeSteamQRImageView(HomeAssistantView):
    """Serve an ephemeral token-gated Steam QR PNG for HA Config Flow Markdown."""

    url = "/api/gamesfree/auth/steam/qr/{token}.png"
    name = "api:gamesfree:auth_steam_qr_image"
    requires_auth = False

    async def get(self, request: web.Request, token: str) -> web.Response:
        """Handle GET /api/gamesfree/auth/steam/qr/{token}.png."""
        png_bytes = get_qr_image(token)
        if png_bytes is None:
            return web.Response(status=404, text="QR code expired or not found")
        return web.Response(
            body=png_bytes,
            content_type="image/png",
            headers={"Cache-Control": "no-store, max-age=0"},
        )


class GamesFreeSteamPollView(HomeAssistantView):
    """Poll Steam QR/credentials auth session and save on completion."""

    url = "/api/gamesfree/auth/steam/poll"
    name = "api:gamesfree:auth_steam_poll"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Handle POST /api/gamesfree/auth/steam/poll."""
        hass: HomeAssistant = request.app["hass"]
        coordinators = _get_coordinators(hass)
        if not coordinators:
            return self.json({"error": "Not configured"}, status_code=404)
        body = await request.json()
        client_id = str(body.get("client_id", "")).strip()
        request_id = str(body.get("request_id", "")).strip()
        if not client_id or not request_id:
            return self.json(
                {"error": "Missing client_id or request_id"}, status_code=400
            )

        res = await steam_poll_and_finalize(
            async_get_clientsession(hass), client_id, request_id
        )
        if res["status"] != "complete":
            return self.json({"status": res["status"], "authenticated": False})

        creds = res["credentials"]
        account_id = str(body.get("account_id") or "default").strip() or "default"
        account_label = str(
            body.get("account_label")
            or creds.get("username")
            or creds.get("steam_id")
            or "Primary"
        ).strip()
        auto_claim = body.get("auto_claim")
        valid = await coordinators[0].async_upsert_account(
            STORE_STEAM,
            account_id,
            account_label,
            creds,
            auto_claim=bool(auto_claim) if auto_claim is not None else None,
        )
        return self.json(
            {
                "status": "complete",
                "authenticated": valid,
                "username": creds.get("username", ""),
                "steam_id": creds.get("steam_id", ""),
            }
        )


class GamesFreeSteamCredentialsView(HomeAssistantView):
    """Handle Steam Username + Password + Steam Guard 2FA login."""

    url = "/api/gamesfree/auth/steam/credentials"
    name = "api:gamesfree:auth_steam_credentials"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Handle POST /api/gamesfree/auth/steam/credentials."""
        hass: HomeAssistant = request.app["hass"]
        session = async_get_clientsession(hass)
        body = await request.json()
        client_id = str(body.get("client_id", "")).strip()
        steam_id = str(body.get("steam_id", "")).strip()
        guard_code = str(body.get("guard_code", "")).strip()

        if client_id and steam_id and guard_code:
            code_type = int(body.get("code_type", 3))
            ok = await steam_submit_guard_code(
                session, client_id, steam_id, guard_code, code_type
            )
            if not ok:
                return self.json(
                    {
                        "submitted": False,
                        "error": "Steam Guard code rejected. Please try again.",
                    },
                    status_code=400,
                )
            return self.json({"submitted": True})

        username = str(body.get("username", "")).strip()
        password = str(body.get("password", ""))
        if not username or not password:
            return self.json(
                {"error": "Username and password required"}, status_code=400
            )
        try:
            res = await steam_credentials_start(session, username, password)
            return self.json(res)
        except Exception as err:
            return self.json({"error": f"Steam login failed: {err}"}, status_code=502)


class GamesFreeRemoveAccountView(HomeAssistantView):
    """Remove a store account from the panel."""

    url = "/api/gamesfree/account/remove"
    name = "api:gamesfree:account_remove"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Handle POST /api/gamesfree/account/remove."""
        hass: HomeAssistant = request.app["hass"]
        coordinators = _get_coordinators(hass)
        if not coordinators:
            return self.json({"error": "Not configured"}, status_code=404)
        body = await request.json()
        store = str(body.get("store", "")).strip()
        account_id = str(body.get("account_id", "")).strip()
        if not store or not account_id:
            return self.json({"error": "Missing store or account_id"}, status_code=400)
        await coordinators[0].async_remove_account(store, account_id)
        return self.json({"removed": True, "store": store, "account_id": account_id})


class GamesFreeMigrateView(HomeAssistantView):
    """Trigger legacy epicgamesfree add-on migration & stop."""

    url = "/api/gamesfree/migrate"
    name = "api:gamesfree:migrate"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Handle POST /api/gamesfree/migrate."""
        hass: HomeAssistant = request.app["hass"]
        coordinators = _get_coordinators(hass)
        if not coordinators:
            return self.json({"error": "Not configured"}, status_code=404)
        res = await coordinators[0].async_import_legacy_addon(stop_addon=True)
        return self.json(res)


class GamesFreeAuthTestView(HomeAssistantView):
    """Run live auth diagnostics for an existing store account."""

    url = "/api/gamesfree/auth/test"
    name = "api:gamesfree:auth_test"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Handle POST /api/gamesfree/auth/test."""
        hass: HomeAssistant = request.app["hass"]
        coordinators = _get_coordinators(hass)
        if not coordinators:
            return self.json({"error": "Not configured"}, status_code=404)
        coord = coordinators[0]
        body = await request.json()
        store = str(body.get("store", "")).strip()
        account_id = str(body.get("account_id") or "default").strip() or "default"
        if store not in ALL_STORES:
            return self.json({"error": "Invalid store"}, status_code=400)
        creds: dict[str, Any] = {}
        for acct in coord.get_store_accounts(store):
            if acct["id"] == account_id:
                creds = dict(acct.get("credentials") or {})
                break
        if not creds:
            return self.json(
                {
                    "ok": False,
                    "store": store,
                    "account_id": account_id,
                    "auth_mode": "",
                    "can_claim": False,
                    "error": "No credentials stored for this account.",
                }
            )
        client = create_store_client(
            store_id=store,
            session=async_get_clientsession(hass),
            credentials=creds,
            browserless_url=coord.browserless_url,
        )
        diag = await client.diagnose_auth()
        if creds.pop("_refreshed", False):
            await coord.auth_store.async_update_credentials(store, account_id, creds)
        diag["account_id"] = account_id
        return self.json(diag)


def async_register_api_views(hass: HomeAssistant) -> None:
    """Register HTTP API views for the GamesFree panel."""
    hass.http.register_view(GamesFreeStatusView())
    hass.http.register_view(GamesFreeClaimView())
    hass.http.register_view(GamesFreeAutoClaimView())
    hass.http.register_view(GamesFreeAuthView())
    hass.http.register_view(GamesFreeAuthTestView())
    hass.http.register_view(GamesFreeSteamQRView())
    hass.http.register_view(GamesFreeSteamQRImageView())
    hass.http.register_view(GamesFreeSteamPollView())
    hass.http.register_view(GamesFreeSteamCredentialsView())
    hass.http.register_view(GamesFreeRemoveAccountView())
    hass.http.register_view(GamesFreeMigrateView())
