"""REST API views for the GamesFree embedded frontend panel."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .const import DOMAIN, STORE_LABELS
from .coordinator import GamesFreeCoordinator


def _get_coordinators(hass: HomeAssistant) -> list[GamesFreeCoordinator]:
    return list(hass.data.get(DOMAIN, {}).values())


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
        return self.json(
            {
                "configured": True,
                "entry_id": coord.entry.entry_id,
                "auto_claim": coord.auto_claim_enabled,
                "cron_schedule": coord.cron_schedule,
                "browserless_url": coord.browserless_url,
                "store_labels": STORE_LABELS,
                "data": coord.data or {},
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
        body = await request.json()
        store = str(body.get("store", "")).strip()
        credentials = body.get("credentials") or {}
        if not store or not isinstance(credentials, dict):
            return self.json({"error": "Invalid store or credentials"}, status_code=400)
        token = str(credentials.get("token", "")).strip()
        if token and not credentials.get("cookie") and store != "epic":
            if store == "gog" and "=" not in token:
                credentials["cookie"] = f"gog-al={token}"
            elif store == "prime" and "=" not in token:
                credentials["cookie"] = f"session-id={token}"
            elif store == "steam" and "=" not in token:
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
        valid = await coordinators[0].async_upsert_account(
            store,
            account_id,
            account_label,
            credentials,
            auto_claim=bool(auto_claim) if auto_claim is not None else None,
        )
        return self.json({"store": store, "authenticated": valid})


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


def async_register_api_views(hass: HomeAssistant) -> None:
    """Register HTTP API views for the GamesFree panel."""
    hass.http.register_view(GamesFreeStatusView())
    hass.http.register_view(GamesFreeClaimView())
    hass.http.register_view(GamesFreeAuthView())
    hass.http.register_view(GamesFreeMigrateView())
