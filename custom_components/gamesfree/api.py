"""REST API views for the GamesFree embedded frontend panel."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .auth_helpers import (
    EPIC_OAUTH_LOGIN_URL,
    GOG_OAUTH_LOGIN_URL,
    exchange_epic_code_detailed,
    exchange_epic_for_fab_session,
    exchange_gog_code_detailed,
    get_epic_fallback_credentials,
    get_qr_image,
    steam_credentials_start,
    steam_poll_and_finalize,
    steam_qr_start,
    steam_submit_guard_code,
)
from .const import (
    ALL_STORES,
    DOMAIN,
    STORE_EPIC,
    STORE_GOG,
    STORE_LABELS,
    STORE_PRIME,
    STORE_STEAM,
    STORE_UNREAL,
)
from .coordinator import GamesFreeCoordinator
from .stores import create_store_client


def _get_coordinators(hass: HomeAssistant) -> list[GamesFreeCoordinator]:
    return list(hass.data.get(DOMAIN, {}).values())


def _extract_steam_online(hass: HomeAssistant) -> dict[str, str]:
    for se in hass.config_entries.async_entries("steam_online"):
        se_data = {**se.data, **se.options}
        api_key = str(se_data.get("api_key", "")).strip()
        accts = se_data.get("accounts") or {}
        steam_id = (
            next(iter(accts.keys()), "")
            if isinstance(accts, dict)
            else (str(accts[0]) if isinstance(accts, list) and accts else "")
        )
        if api_key and steam_id:
            return {"api_key": api_key, "steam_id": str(steam_id)}
    return {}


class GamesFreeStatusView(HomeAssistantView):
    """Return aggregated status, free games, and history for the panel."""

    url = "/api/gamesfree/status"
    name = "api:gamesfree:status"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        """Handle GET /api/gamesfree/status."""
        hass: HomeAssistant = request.app["hass"]
        coordinators = _get_coordinators(hass)
        if not coordinators:
            return self.json({"configured": False, "stores": {}, "history": {}})
        coord = coordinators[0]
        data = coord.data or {}
        raw_stores = data.get("stores") or {}
        raw_accounts = data.get("accounts") or {}
        stores_list: list[dict[str, Any]] = []
        offers_list: list[dict[str, Any]] = []
        for sid in coord.enabled_stores:
            sdata = raw_stores.get(sid) or {}
            games = sdata.get("games") or []
            unclaimed = sum(1 for g in games if not g.get("claimed"))
            claimed = sum(1 for g in games if g.get("claimed"))
            store_accounts = [
                acct_data
                for acct_data in raw_accounts.values()
                if isinstance(acct_data, dict) and acct_data.get("store") == sid
            ]
            if not store_accounts:
                store_accounts = [
                    {
                        "store": sid,
                        "account_id": a["id"],
                        "label": a["label"],
                        "auto_claim": bool(a.get("auto_claim", False)),
                        "has_credentials": bool(a.get("credentials")),
                        "authenticated": bool(sdata.get("authenticated")),
                        "claimed_count": 0,
                    }
                    for a in coord.get_store_accounts(sid)
                ]
            stores_list.append(
                {
                    "store": sid,
                    "label": STORE_LABELS.get(sid, sid),
                    "configured": bool(sdata.get("has_credentials")),
                    "authenticated": bool(sdata.get("authenticated")),
                    "auth_mode": sdata.get("auth_mode", ""),
                    "can_claim": bool(
                        sdata.get("can_claim", sdata.get("authenticated"))
                    ),
                    "auto_claim": coord.is_store_auto_claim(sid),
                    "unclaimed_count": unclaimed,
                    "claimed_count": claimed,
                    "error": sdata.get("error", ""),
                    "auth_error": sdata.get("auth_error", ""),
                    "accounts": store_accounts,
                }
            )
            for g in games:
                offers_list.append(
                    {
                        "id": g.get("id"),
                        "title": g.get("title", "Free Game"),
                        "store": sid,
                        "claimed": bool(g.get("claimed")),
                        "url": g.get("url", ""),
                        "expires_at": g.get("end_date", ""),
                        "image_url": g.get("image_url", ""),
                    }
                )
        legacy_addon = data.get("legacy_addon") or {}
        epic_store = raw_stores.get(STORE_EPIC, {})
        return self.json(
            {
                "configured": True,
                "entry_id": coord.entry.entry_id,
                "auto_claim": coord.auto_claim_enabled,
                "cron_schedule": coord.cron_schedule,
                "browserless_url": coord.browserless_url,
                "browserless_configured": bool(coord.browserless_url),
                "epic_configured": bool(
                    epic_store.get("authenticated")
                    or coord.auth_store.get_primary_credentials(STORE_EPIC)
                    or get_epic_fallback_credentials(coord.entry)
                ),
                "steam_online_available": bool(_extract_steam_online(hass)),
                "oauth_urls": {
                    STORE_EPIC: EPIC_OAUTH_LOGIN_URL,
                    STORE_GOG: GOG_OAUTH_LOGIN_URL,
                    STORE_UNREAL: EPIC_OAUTH_LOGIN_URL,
                },
                "store_labels": STORE_LABELS,
                "stores": stores_list,
                "offers": offers_list,
                "legacy_addon_detected": bool(
                    legacy_addon.get("found") and legacy_addon.get("running")
                ),
                "data": data,
            }
        )


class GamesFreeClaimView(HomeAssistantView):
    """Trigger claiming free games via the panel."""

    url = "/api/gamesfree/claim"
    name = "api:gamesfree:claim"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Handle POST /api/gamesfree/claim."""
        hass: HomeAssistant = request.app["hass"]
        coordinators = _get_coordinators(hass)
        if not coordinators:
            return self.json({"error": "Not configured"}, status_code=404)
        body: dict[str, Any] = {}
        if request.can_read_body:
            try:
                body = await request.json()
            except ValueError:
                body = {}
        store = body.get("store")
        coord = coordinators[0]
        results = await coord.async_claim_games(store_filter=store)
        await coord.async_request_refresh()
        return self.json({"results": [asdict(r) for r in results]})


class GamesFreeAutoClaimView(HomeAssistantView):
    """Toggle per-store/account auto-claim from the panel."""

    url = "/api/gamesfree/auto_claim"
    name = "api:gamesfree:auto_claim"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Handle POST /api/gamesfree/auto_claim."""
        hass: HomeAssistant = request.app["hass"]
        coordinators = _get_coordinators(hass)
        if not coordinators:
            return self.json({"error": "Not configured"}, status_code=404)
        body = await request.json()
        store = str(body.get("store", "")).strip()
        account_id = str(body.get("account_id") or "default").strip() or "default"
        enabled = bool(body.get("enabled", False))
        if not store:
            return self.json({"error": "Missing store"}, status_code=400)
        await coordinators[0].async_set_account_auto_claim(store, account_id, enabled)
        await coordinators[0].async_request_refresh()
        return self.json(
            {"store": store, "account_id": account_id, "auto_claim": enabled}
        )


class GamesFreeAuthView(HomeAssistantView):
    """Save and validate store credentials from the panel."""

    url = "/api/gamesfree/auth"
    name = "api:gamesfree:auth"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        """Handle POST /api/gamesfree/auth."""
        hass: HomeAssistant = request.app["hass"]
        coordinators = _get_coordinators(hass)
        if not coordinators:
            return self.json({"error": "Not configured"}, status_code=404)
        coord = coordinators[0]
        body = await request.json()
        store = str(body.get("store", "")).strip()
        credentials = dict(body.get("credentials") or {})
        if store not in ALL_STORES:
            return self.json({"error": "Invalid store"}, status_code=400)

        session = async_get_clientsession(hass)
        oauth_code = str(
            body.get("oauth_code") or credentials.get("oauth_code") or ""
        ).strip()

        if store in (STORE_EPIC, STORE_UNREAL) and body.get("use_epic_account"):
            epic_creds = coord.auth_store.get_primary_credentials(
                STORE_EPIC
            ) or get_epic_fallback_credentials(coord.entry)
            if not epic_creds:
                return self.json(
                    {
                        "store": store,
                        "authenticated": False,
                        "error": "Epic Games account not connected yet.",
                    }
                )
            if store == STORE_UNREAL:
                exchanged = await exchange_epic_for_fab_session(
                    session, str(epic_creds.get("token", ""))
                )
                if not exchanged.get("ok"):
                    return self.json(
                        {
                            "store": store,
                            "authenticated": False,
                            "error": str(
                                exchanged.get("error")
                                or "Fab rejected automatic Epic SSO exchange. Paste a Fab web session cookie instead."
                            ),
                        }
                    )
                credentials = dict(exchanged.get("credentials") or {})
            else:
                credentials = epic_creds
        elif store in (STORE_EPIC, STORE_UNREAL) and oauth_code:
            res = await exchange_epic_code_detailed(session, oauth_code)
            if not res.get("ok"):
                return self.json(
                    {
                        "store": store,
                        "authenticated": False,
                        "error": str(
                            res.get("error")
                            or "Invalid or expired Epic authorization code."
                        ),
                    }
                )
            credentials = dict(res.get("credentials") or {})
        elif store == STORE_GOG and oauth_code:
            res = await exchange_gog_code_detailed(session, oauth_code)
            if not res.get("ok"):
                return self.json(
                    {
                        "store": store,
                        "authenticated": False,
                        "error": str(
                            res.get("error")
                            or "Invalid or expired GOG authorization code."
                        ),
                    }
                )
            credentials = dict(res.get("credentials") or {})
        elif store == STORE_STEAM and body.get("steam_online"):
            steam_creds = _extract_steam_online(hass)
            if not steam_creds:
                return self.json(
                    {
                        "store": store,
                        "authenticated": False,
                        "error": "Official Steam integration not found.",
                    }
                )
            credentials = steam_creds
        elif (
            store == STORE_PRIME
            and not credentials.get("cookie")
            and not coord.browserless_url
        ):
            return self.json(
                {
                    "store": store,
                    "authenticated": False,
                    "error": "Prime Gaming requires a Browserless URL in Integration Options.",
                }
            )

        token = str(credentials.get("token", "")).strip()
        if (
            token
            and not credentials.get("cookie")
            and store not in (STORE_EPIC, STORE_UNREAL, STORE_GOG)
        ):
            if store == STORE_PRIME and "=" not in token:
                credentials["cookie"] = f"session-id={token}"
            elif store == STORE_STEAM and "=" not in token:
                credentials["cookie"] = f"steamLoginSecure={token}"

        account_id = str(body.get("account_id") or "default").strip() or "default"
        account_label = str(
            body.get("account_label")
            or credentials.get("username")
            or credentials.get("email")
            or credentials.get("steam_id")
            or "Primary"
        ).strip()
        auto_claim = body.get("auto_claim")
        client = create_store_client(
            store_id=store,
            session=session,
            credentials=credentials,
            browserless_url=coord.browserless_url,
        )
        diag = await client.diagnose_auth()
        if (
            not diag.get("ok")
            and store == STORE_UNREAL
            and not credentials.get("cookie")
        ):
            return self.json(
                {
                    "store": store,
                    "account_id": account_id,
                    "authenticated": False,
                    "auth_mode": diag.get("auth_mode", ""),
                    "can_claim": False,
                    "error": str(
                        diag.get("error")
                        or "Fab requires a valid web session cookie or Browserless."
                    ),
                }
            )
        credentials.pop("_refreshed", None)
        valid = await coord.async_upsert_account(
            store,
            account_id,
            account_label,
            credentials,
            auto_claim=bool(auto_claim) if auto_claim is not None else None,
            prevalidated=bool(diag.get("ok")),
        )
        payload: dict[str, Any] = {
            "store": store,
            "account_id": account_id,
            "authenticated": valid,
            "auth_mode": diag.get("auth_mode", ""),
            "can_claim": bool(diag.get("can_claim", valid)),
        }
        if not valid:
            payload["error"] = str(
                diag.get("error")
                or f"Could not validate {STORE_LABELS.get(store, store)} credentials. "
                "Please check your code/credentials and try again."
            )
        return self.json(payload)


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
