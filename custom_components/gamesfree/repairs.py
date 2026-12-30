"""Home Assistant Repairs for GamesFree integration."""

from __future__ import annotations

import inspect
from typing import Any

import voluptuous as vol
from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import (
    ALL_STORES,
    DOMAIN,
    ISSUE_AUTH_EXPIRED,
    ISSUE_LEGACY_ADDON_RUNNING,
    STORE_LABELS,
)


def _extract_auth_issue_target(
    issue_id: str | None, data: dict[str, Any] | None
) -> tuple[str, str]:
    """Resolve (entry_id, store_id) from repair data or legacy issue_id."""
    payload = data or {}
    entry_id = str(payload.get("entry_id") or "").strip()
    store_id = str(payload.get("store_id") or "").strip()
    prefix = f"{ISSUE_AUTH_EXPIRED}_"
    if (not entry_id or not store_id) and issue_id and issue_id.startswith(prefix):
        remainder = issue_id[len(prefix) :]
        for candidate in ALL_STORES:
            suffix = f"_{candidate}"
            if remainder.endswith(suffix):
                if not store_id:
                    store_id = candidate
                if not entry_id:
                    entry_id = remainder[: -len(suffix)]
                break
    return entry_id, store_id

_SUPPORTS_ISSUE_CONFIG_ENTRY_ID = (
    "config_entry_id" in inspect.signature(ir.async_create_issue).parameters
)


def _async_create_issue(
    hass: HomeAssistant,
    domain: str,
    issue_id: str,
    *,
    config_entry_id: str | None = None,
    **kwargs: Any,
) -> None:
    """Create a repair issue compatible with HA 2026.12+ and earlier."""
    if _SUPPORTS_ISSUE_CONFIG_ENTRY_ID and config_entry_id is not None:
        kwargs["config_entry_id"] = config_entry_id
    ir.async_create_issue(hass, domain, issue_id, **kwargs)


def create_auth_expired_issue(
    hass: HomeAssistant,
    entry_id: str,
    store_id: str,
    error: str = "",
) -> None:
    """Create a fixable repair issue when a store's authentication has expired."""
    store_label = STORE_LABELS.get(store_id, store_id)
    _async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE_AUTH_EXPIRED}_{entry_id}_{store_id}",
        config_entry_id=entry_id,
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_AUTH_EXPIRED,
        translation_placeholders={"store": store_label},
        data={
            "entry_id": entry_id,
            "store_id": store_id,
            "store": store_label,
            "error": error,
        },
    )


def clear_auth_expired_issue(hass: HomeAssistant, entry_id: str, store_id: str) -> None:
    """Clear an expired auth repair issue."""
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_AUTH_EXPIRED}_{entry_id}_{store_id}")


def create_legacy_addon_issue(hass: HomeAssistant, entry_id: str, slug: str) -> None:
    """Create a fixable repair issue when the deprecated epicgamesfree add-on is running."""
    _async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE_LEGACY_ADDON_RUNNING}_{entry_id}",
        config_entry_id=entry_id,
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_LEGACY_ADDON_RUNNING,
        translation_placeholders={"slug": slug},
        data={"entry_id": entry_id, "slug": slug},
    )


def clear_legacy_addon_issue(hass: HomeAssistant, entry_id: str) -> None:
    """Clear the legacy add-on repair issue."""
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_LEGACY_ADDON_RUNNING}_{entry_id}")


class StoreAuthExpiredRepairFlow(RepairsFlow):
    """Actionable fix flow for expired or missing store authentication."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        """Show remediation menu for the affected store."""
        data = self.data or {}
        _entry_id, store_id = _extract_auth_issue_target(
            getattr(self, "issue_id", None), data
        )
        return self.async_show_menu(
            step_id="init",
            menu_options=["retry", "reauth", "dismiss"],
            description_placeholders={
                "store": str(
                    data.get("store") or STORE_LABELS.get(store_id, store_id) or "Store"
                ),
                "error": str(data.get("error") or "Session missing or expired."),
            },
        )

    async def async_step_retry(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        """Refresh coordinator and clear the repair if the store validates."""
        data = self.data or {}
        entry_id, store_id = _extract_auth_issue_target(
            getattr(self, "issue_id", None), data
        )
        coord = self.hass.data.get(DOMAIN, {}).get(entry_id)
        if coord is not None:
            await coord.async_request_refresh()
            store_state = (coord.data or {}).get("stores", {}).get(store_id, {})
            if store_state.get("authenticated"):
                clear_auth_expired_issue(self.hass, entry_id, store_id)
                return self.async_create_entry(data={})
            return self.async_show_form(
                step_id="retry",
                data_schema=vol.Schema({}),
                errors={"base": "still_expired"},
                description_placeholders={
                    "store": str(
                        data.get("store") or STORE_LABELS.get(store_id, store_id)
                    ),
                    "error": str(
                        store_state.get("auth_error") or "Still unauthenticated."
                    ),
                },
            )
        if entry_id and store_id:
            clear_auth_expired_issue(self.hass, entry_id, store_id)
        return self.async_create_entry(data={})

    async def async_step_reauth(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        """Open re-auth / store configuration for the affected config entry."""
        data = self.data or {}
        entry_id, store_id = _extract_auth_issue_target(
            getattr(self, "issue_id", None), data
        )
        entry = self.hass.config_entries.async_get_entry(entry_id) if entry_id else None
        if entry is not None and hasattr(entry, "async_start_reauth"):
            params = inspect.signature(entry.async_start_reauth).parameters
            kwargs: dict[str, Any] = {}
            if "context" in params and store_id:
                kwargs["context"] = {"source": "reauth", "store_id": store_id}
            if "data" in params and store_id:
                kwargs["data"] = {"store_id": store_id}
            entry.async_start_reauth(self.hass, **kwargs)
            return self.async_create_entry(data={})
        if user_input is not None:
            return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="reauth",
            data_schema=vol.Schema({}),
            description_placeholders={
                "store": str(
                    data.get("store") or STORE_LABELS.get(store_id, store_id) or "Store"
                ),
            },
        )

    async def async_step_dismiss(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        """Dismiss the auth repair issue without deleting credentials."""
        data = self.data or {}
        entry_id, store_id = _extract_auth_issue_target(
            getattr(self, "issue_id", None), data
        )
        if entry_id and store_id:
            clear_auth_expired_issue(self.hass, entry_id, store_id)
        return self.async_create_entry(data={})


class LegacyAddonMigrationFlow(RepairsFlow):
    """Unified fix flow to import legacy add-on data and stop the add-on."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        """Confirm migration options (import data & stop legacy add-on)."""
        if user_input is not None:
            entry_id = str((self.data or {}).get("entry_id", ""))
            slug = str((self.data or {}).get("slug", ""))
            import_data = bool(user_input.get("import_data", True))
            stop_addon = bool(user_input.get("stop_addon", True))

            coord = self.hass.data.get(DOMAIN, {}).get(entry_id)
            if coord is not None and import_data:
                await coord.async_import_legacy_addon(stop_addon=stop_addon)
            elif stop_addon and slug:
                from homeassistant.helpers.aiohttp_client import async_get_clientsession

                from .migration import stop_legacy_addon

                await stop_legacy_addon(async_get_clientsession(self.hass), slug)

            clear_legacy_addon_issue(self.hass, entry_id)
            return self.async_create_entry(data={})

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required("import_data", default=True): bool,
                    vol.Required("stop_addon", default=True): bool,
                }
            ),
            description_placeholders={"slug": str((self.data or {}).get("slug", ""))},
        )


class ConfirmRepairFlow(RepairsFlow):
    """Confirm restarting Home Assistant after an integration update."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> Any:
        return await self.async_step_confirm(user_input)

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> Any:
        if user_input is not None:
            await self.hass.services.async_call("homeassistant", "restart")
            return self.async_create_entry(title="", data={})
        return self.async_show_form(step_id="confirm")


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Create repair fix flow for GamesFree."""
    if issue_id.startswith("restart_required_"):
        return ConfirmRepairFlow()
    del hass, data
    if issue_id.startswith(f"{ISSUE_AUTH_EXPIRED}_"):
        return StoreAuthExpiredRepairFlow()
    return LegacyAddonMigrationFlow()
