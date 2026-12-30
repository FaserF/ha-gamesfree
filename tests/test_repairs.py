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


async def test_store_auth_repair_flow_reauth_passes_store_id_and_legacy_parse() -> None:
    """Re-auth passes store_id when supported and recovers target from legacy issue_id."""
    repairs = _load_repairs_module()
    hass = MagicMock()
    entry = MagicMock()

    def _start_reauth(
        _hass: object,
        context: dict[str, object] | None = None,
        data: dict[str, object] | None = None,
    ) -> None:
        _start_reauth.calls.append((_hass, context, data))  # type: ignore[attr-defined]

    _start_reauth.calls = []  # type: ignore[attr-defined]
    entry.async_start_reauth = _start_reauth
    hass.config_entries.async_get_entry = MagicMock(return_value=entry)

    flow = repairs.StoreAuthExpiredRepairFlow()
    flow.hass = hass
    flow.data = None
    flow.issue_id = f"{ISSUE_AUTH_EXPIRED}_LEGACYENTRY_unreal"

    res = await flow.async_step_reauth()
    assert res["type"] == "create_entry"
    hass.config_entries.async_get_entry.assert_called_once_with("LEGACYENTRY")
    assert _start_reauth.calls == [
        (hass, {"source": "reauth", "store_id": "unreal"}, {"store_id": "unreal"})
    ]


async def test_reauth_mixin_routes_with_and_without_store_id() -> None:
    """GamesFreeReauthMixin routes directly with store_id or shows picker without it."""
    from custom_components.gamesfree.flows.reauth import GamesFreeReauthMixin

    class _DummyFlow(GamesFreeReauthMixin):
        def __init__(self) -> None:
            self.hass = MagicMock()
            self.context = {"entry_id": "e1"}
            self._flow_state = {}

        def _get_reauth_entry(self) -> object:
            return entry

        def async_show_form(self, **kwargs: object) -> dict[str, object]:
            return {"type": "form", **kwargs}

        def async_abort(self, *, reason: str) -> dict[str, object]:
            return {"type": "abort", "reason": reason}

    entry = MagicMock()
    entry.entry_id = "e1"
    entry.data = {"stores": ["epic", "unreal"], "browserless_url": ""}
    entry.options = {"credentials": {}}

    flow = _DummyFlow()
    res_pick = await flow.async_step_reauth({})
    assert res_pick["type"] == "form"
    assert res_pick["step_id"] == "reauth_confirm"

    flow2 = _DummyFlow()
    with patch.object(
        flow2, "async_step_reauth_auth", new=AsyncMock(return_value={"type": "form", "step_id": "reauth_auth"})
    ) as mock_auth:
        res_direct = await flow2.async_step_reauth({"store_id": "unreal"})
    assert flow2._reauth_store == "unreal"
    assert res_direct["step_id"] == "reauth_auth"
    mock_auth.assert_awaited_once()


async def test_coordinator_clears_auth_expired_when_no_credentials() -> None:
    """Coordinator clears stale auth_expired repairs for stores without credentials."""
    from custom_components.gamesfree.coordinator import GamesFreeCoordinator

    hass = MagicMock()
    entry = MagicMock()
    entry.entry_id = "e1"
    entry.data = {"stores": ["unreal"], "browserless_url": "", "auto_claim": False}
    entry.options = {"credentials": {}, "accounts": {}}

    with (
        patch(
            "custom_components.gamesfree.coordinator.GamesFreeAuthStore"
        ) as mock_store_cls,
        patch("custom_components.gamesfree.coordinator.async_get_clientsession"),
        patch(
            "custom_components.gamesfree.coordinator.create_store_client"
        ) as mock_client_fn,
        patch(
            "custom_components.gamesfree.coordinator.clear_auth_expired_issue"
        ) as mock_clear,
        patch(
            "custom_components.gamesfree.coordinator.create_auth_expired_issue"
        ) as mock_create,
    ):
        mock_store = mock_store_cls.return_value
        mock_store.async_load = AsyncMock()
        mock_store.get_store_accounts = MagicMock(
            return_value=[{"id": "default", "label": "Primary", "credentials": {}}]
        )
        mock_store.get_all_accounts = MagicMock(return_value=[])
        mock_client = mock_client_fn.return_value
        mock_client.fetch_free_games = AsyncMock(return_value=[])
        mock_client.has_credentials = False
        mock_client.auth_mode = ""
        mock_client.can_claim = False

        coord = GamesFreeCoordinator.__new__(GamesFreeCoordinator)
        coord.hass = hass
        coord.entry = entry
        coord.logger = MagicMock()
        coord.auth_store = mock_store
        coord._loaded_storage = True
        coord._history = {"claimed_games": [], "codes": {}, "accounts": {}}
        coord._next_claim_dt = None
        coord._auto_claim_enabled = False
        coord.get_store_accounts = MagicMock(
            return_value=[{"id": "default", "label": "Primary", "credentials": {}}]
        )
        coord.get_all_accounts = MagicMock(return_value=[])
        coord._sync_legacy_addon_issue = AsyncMock()
        coord._save_storage = AsyncMock()
        await coord._async_update_data()

    mock_create.assert_not_called()
    mock_clear.assert_called_once_with(hass, "e1", "unreal")
