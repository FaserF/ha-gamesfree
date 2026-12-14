"""Home Assistant Repairs for GamesFree integration."""

from __future__ import annotations

import inspect
from typing import Any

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
    """Create a repair issue when the deprecated epicgamesfree add-on is still running."""
    _async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE_LEGACY_ADDON_RUNNING}_{entry_id}",
        config_entry_id=entry_id,
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_LEGACY_ADDON_RUNNING,
        translation_placeholders={"slug": slug},
    )


def clear_legacy_addon_issue(hass: HomeAssistant, entry_id: str) -> None:
    """Clear the legacy add-on repair issue."""
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_LEGACY_ADDON_RUNNING}_{entry_id}")
