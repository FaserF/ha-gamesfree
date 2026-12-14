"""Home Assistant Repairs for GamesFree integration."""

from __future__ import annotations

import inspect
from typing import Any

import voluptuous as vol
from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN, ISSUE_AUTH_EXPIRED, ISSUE_LEGACY_ADDON_RUNNING, STORE_LABELS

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
    hass: HomeAssistant, entry_id: str, store_id: str
) -> None:
    """Create a repair issue when a store's authentication has expired."""
    _async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE_AUTH_EXPIRED}_{entry_id}_{store_id}",
        config_entry_id=entry_id,
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_AUTH_EXPIRED,
        translation_placeholders={"store": STORE_LABELS.get(store_id, store_id)},
    )


def clear_auth_expired_issue(
    hass: HomeAssistant, entry_id: str, store_id: str
) -> None:
    """Clear an expired auth repair issue."""
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_AUTH_EXPIRED}_{entry_id}_{store_id}")


def create_legacy_addon_issue(
    hass: HomeAssistant, entry_id: str, slug: str
) -> None:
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


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Create repair fix flow for GamesFree."""
    return LegacyAddonMigrationFlow()
