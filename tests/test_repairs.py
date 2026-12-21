"""Unit tests for GamesFree fixable repair issues and flows."""

from __future__ import annotations

import importlib
import sys
import types
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.gamesfree.const import (
    DOMAIN,
    ISSUE_AUTH_EXPIRED,
    ISSUE_LEGACY_ADDON_RUNNING,
)


class _DummyRepairsFlow:
    """Minimal stand-in for Home Assistant RepairsFlow in unit tests."""

    hass: MagicMock
    data: dict[str, object] | None

    def async_create_entry(self, *, data: dict[str, object]) -> dict[str, object]:
        return {"type": "create_entry", "data": data}

    def async_show_form(self, **kwargs: object) -> dict[str, object]:
        return {"type": "form", **kwargs}

    def async_show_menu(self, **kwargs: object) -> dict[str, object]:
        return {"type": "menu", **kwargs}


def _load_repairs_module() -> types.ModuleType:
    stub = types.ModuleType("homeassistant.components.repairs")
    stub.RepairsFlow = _DummyRepairsFlow  # type: ignore[attr-defined]
    stub.RepairsFlowResult = dict  # type: ignore[attr-defined]
    sys.modules["homeassistant.components.repairs"] = stub
    sys.modules.pop("custom_components.gamesfree.repairs", None)
    return importlib.import_module("custom_components.gamesfree.repairs")


def test_create_auth_expired_issue_is_fixable() -> None:
    """create_auth_expired_issue must mark auth_expired repairs as fixable with store data."""
    repairs = _load_repairs_module()
    hass = MagicMock()
    with patch.object(repairs.ir, "async_create_issue") as mock_create:
        repairs.create_auth_expired_issue(
            hass, "entry1", "steam", error="Cookie expired"
        )
    mock_create.assert_called_once()
    kwargs = mock_create.call_args.kwargs
    assert kwargs["is_fixable"] is True
    assert kwargs["is_persistent"] is True
    assert kwargs["data"]["entry_id"] == "entry1"
    assert kwargs["data"]["store_id"] == "steam"
    assert kwargs["data"]["error"] == "Cookie expired"


async def test_async_create_fix_flow_routes_auth_and_legacy() -> None:
    """async_create_fix_flow must dispatch auth_expired and legacy_addon issues properly."""
    repairs = _load_repairs_module()
    hass = MagicMock()
    auth_flow = await repairs.async_create_fix_flow(
        hass, f"{ISSUE_AUTH_EXPIRED}_e1_steam", {}
    )
    legacy_flow = await repairs.async_create_fix_flow(
        hass, f"{ISSUE_LEGACY_ADDON_RUNNING}_e1", {}
    )
    assert isinstance(auth_flow, repairs.StoreAuthExpiredRepairFlow)
    assert isinstance(legacy_flow, repairs.LegacyAddonMigrationFlow)


async def test_store_auth_repair_flow_retry_clears_when_authenticated() -> None:
    """Retry clears the repair issue when coordinator reports authenticated=True."""
    repairs = _load_repairs_module()
    hass = MagicMock()
    coord = MagicMock()
    coord.async_request_refresh = AsyncMock()
    coord.data = {"stores": {"steam": {"authenticated": True}}}
    hass.data = {DOMAIN: {"e1": coord}}

    flow = repairs.StoreAuthExpiredRepairFlow()
    flow.hass = hass
    flow.data = {"entry_id": "e1", "store_id": "steam", "store": "Steam"}

    with patch.object(repairs, "clear_auth_expired_issue") as mock_clear:
        res = await flow.async_step_retry()
    mock_clear.assert_called_once_with(hass, "e1", "steam")
    assert res["type"] == "create_entry"


async def test_store_auth_repair_flow_reauth_starts_reauth() -> None:
    """Re-auth step triggers entry.async_start_reauth when supported."""
    repairs = _load_repairs_module()
    hass = MagicMock()
    entry = MagicMock()
    entry.async_start_reauth = MagicMock()
    hass.config_entries.async_get_entry = MagicMock(return_value=entry)

    flow = repairs.StoreAuthExpiredRepairFlow()
    flow.hass = hass
    flow.data = {"entry_id": "e1", "store_id": "unreal", "store": "Unreal Engine / Fab"}

    res = await flow.async_step_reauth()
    entry.async_start_reauth.assert_called_once_with(hass)
    assert res["type"] == "create_entry"
