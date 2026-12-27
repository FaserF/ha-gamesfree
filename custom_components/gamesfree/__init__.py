"""The GamesFree integration."""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from pathlib import Path

import voluptuous as vol
from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .api import async_register_api_views
from .const import (
    ALL_STORES,
    CONF_AUTO_CLAIM,
    CONF_BROWSERLESS_URL,
    CONF_CRON_SCHEDULE,
    CONF_NOTIFY_SERVICE,
    CONF_SHOW_PANEL,
    CONF_STORES,
    DOMAIN,
    FRONTEND_STATIC_PATH,
    NAME,
    PANEL_ICON,
    PANEL_TITLE,
    PANEL_URL_PATH,
    STORE_LABELS,
    VERSION,
)
from .coordinator import GamesFreeCoordinator
from .pii_migration import async_sanitize_entry_and_registry

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SWITCH,
    Platform.BUTTON,
    Platform.CALENDAR,
    Platform.UPDATE,
]

_LOGGER = logging.getLogger(__name__)
_FRONTEND_REGISTERED_KEY = f"{DOMAIN}_frontend_registered"
_MARKETPLACE_CHECKED_KEY = f"{DOMAIN}_marketplace_checked"


def _iter_marketplace_repos(repos: object) -> list[object]:
    """Return repository objects from dict or MarketplaceRepositories manager."""
    if isinstance(repos, dict):
        return list(repos.values())
    list_all = getattr(repos, "list_all", None)
    if callable(list_all):
        return list(list_all() or [])
    if isinstance(list_all, (list, tuple, set)):
        return list(list_all)
    return []


def _get_marketplace_managers(hass: HomeAssistant) -> list[tuple[str, object]]:
    """Return active Marketplace/HACS manager objects from hass.data or runtime_data."""
    managers: list[tuple[str, object]] = []
    for domain in ("marketplace", "hacs"):
        if (mgr := hass.data.get(domain)) is not None:
            managers.append((domain, mgr))
        for ce in hass.config_entries.async_entries(domain):
            if (rd := getattr(ce, "runtime_data", None)) is not None:
                managers.append((domain, rd))
    return managers


async def _async_wait_for_marketplace(hass: HomeAssistant) -> None:
    """Wait for HA startup and Marketplace/HACS manager initialization."""
    if not hass.is_running:
        started = asyncio.Event()
        hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STARTED, lambda _ev: started.set()
        )
        try:
            await asyncio.wait_for(started.wait(), timeout=180)
        except TimeoutError:
            return
    for _ in range(12):
        if _get_marketplace_managers(hass):
            return
        await asyncio.sleep(5)


async def async_ensure_marketplace_repo(
    hass: HomeAssistant, repo_full_name: str = "FaserF/ha-gamesfree"
) -> bool:
    """Ensure the repository is registered in Home Assistant Marketplace (fka HACS)."""
    await _async_wait_for_marketplace(hass)
    registered = False
    for domain, manager in _get_marketplace_managers(hass):
        domain_registered = False
        for repo_obj in _iter_marketplace_repos(getattr(manager, "repositories", None)):
            full_name = getattr(getattr(repo_obj, "data", None), "full_name", "") or ""
            if full_name.lower() == repo_full_name.lower():
                domain_registered = True
                registered = True
                break
        if domain_registered:
            continue
        register_fn = getattr(manager, "async_register_repository", None)
        if callable(register_fn):
            try:
                await register_fn(repo_full_name, "integration")
                registered = True
                write_fn = getattr(getattr(manager, "data", None), "async_write", None)
                if callable(write_fn):
                    await write_fn()
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug(
                    "Could not register %s in %s: %s",
                    repo_full_name,
                    domain,
                    err,
                )
    return registered


async def _async_register_frontend(hass: HomeAssistant, show_panel: bool) -> None:
    """Register static frontend assets and optional sidebar panel."""
    panel_dir = Path(__file__).parent / "static" / "panel"
    bundle_file = panel_dir / "gamesfree-panel.js"
    bundle_exists = await hass.async_add_executor_job(bundle_file.is_file)
    if not hass.data.get(_FRONTEND_REGISTERED_KEY):
        if not bundle_exists:
            _LOGGER.warning("GamesFree frontend bundle not found at %s", panel_dir)
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    FRONTEND_STATIC_PATH, str(panel_dir), cache_headers=False
                )
            ]
        )
        async_register_api_views(hass)
        hass.data[_FRONTEND_REGISTERED_KEY] = True

    if PANEL_URL_PATH in hass.data.get("frontend_panels", {}):
        frontend.async_remove_panel(hass, PANEL_URL_PATH)
    cache_bust = (
        int((await hass.async_add_executor_job(bundle_file.stat)).st_mtime)
        if bundle_exists
        else VERSION
    )
    import inspect

    from homeassistant.components import panel_custom

    kwargs: dict[str, object] = {
        "webcomponent_name": "gamesfree-panel",
        "frontend_url_path": PANEL_URL_PATH,
        "sidebar_title": PANEL_TITLE if show_panel else None,
        "sidebar_icon": PANEL_ICON if show_panel else None,
        "module_url": f"{FRONTEND_STATIC_PATH}/gamesfree-panel.js?v={cache_bust}",
        "embed_iframe": False,
        "trust_external": False,
        "require_admin": False,
        "config_panel_domain": DOMAIN,
        "handle_safe_area": True,
    }
    with suppress(TypeError, ValueError):
        sig = inspect.signature(panel_custom.async_register_panel)
        if not any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
        ):
            kwargs = {k: v for k, v in kwargs.items() if k in sig.parameters}
    await panel_custom.async_register_panel(hass, **kwargs)  # type: ignore[arg-type]


def _async_register_services(hass: HomeAssistant) -> None:
    """Register GamesFree domain services."""
    if hass.services.has_service(DOMAIN, "claim_games"):
        return

    async def handle_claim_games(call: ServiceCall) -> None:
        store = call.data.get("store")
        account = call.data.get("account")
        for coord in list(hass.data.get(DOMAIN, {}).values()):
            await coord.async_claim_games(store_filter=store, account_filter=account)
            await coord.async_request_refresh()

    async def handle_set_account_auto_claim(call: ServiceCall) -> None:
        store = str(call.data["store"])
        account = str(call.data.get("account") or "default")
        enabled = bool(call.data["enabled"])
        for coord in list(hass.data.get(DOMAIN, {}).values()):
            await coord.async_set_account_auto_claim(store, account, enabled)

    async def handle_refresh_games(call: ServiceCall) -> None:
        for coord in list(hass.data.get(DOMAIN, {}).values()):
            await coord.async_request_refresh()

    async def handle_import_addon_data(call: ServiceCall) -> None:
        stop_addon = bool(call.data.get("stop_addon", True))
        for coord in list(hass.data.get(DOMAIN, {}).values()):
            await coord.async_import_legacy_addon(stop_addon=stop_addon)

    hass.services.async_register(
        DOMAIN,
        "claim_games",
        handle_claim_games,
        schema=vol.Schema(
            {
                vol.Optional("store"): vol.In(ALL_STORES),
                vol.Optional("account"): str,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "set_account_auto_claim",
        handle_set_account_auto_claim,
        schema=vol.Schema(
            {
                vol.Required("store"): vol.In(ALL_STORES),
                vol.Optional("account", default="default"): str,
                vol.Required("enabled"): bool,
            }
        ),
    )
    hass.services.async_register(DOMAIN, "refresh_games", handle_refresh_games)
    hass.services.async_register(
        DOMAIN,
        "import_addon_data",
        handle_import_addon_data,
        schema=vol.Schema({vol.Optional("stop_addon", default=True): bool}),
    )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up GamesFree from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    await async_sanitize_entry_and_registry(hass, entry, "GamesFree")

    coordinator = GamesFreeCoordinator(hass, entry)
    hass.data[DOMAIN][entry.entry_id] = coordinator

    show_panel = bool(
        entry.options.get(CONF_SHOW_PANEL, entry.data.get(CONF_SHOW_PANEL, True))
    )
    await _async_register_frontend(hass, show_panel)
    _async_register_services(hass)

    dev_reg = dr.async_get(hass)
    hub_dev = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=NAME,
        manufacturer="FaserF",
        model="Free Games Claimer",
        sw_version=VERSION,
        entry_type=dr.DeviceEntryType.SERVICE,
    )
    for store_id in coordinator.enabled_stores:
        dev_reg.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, f"{entry.entry_id}_{store_id}")},
            name=f"{NAME} - {STORE_LABELS.get(store_id, store_id)}",
            manufacturer="FaserF",
            model=STORE_LABELS.get(store_id, store_id),
            sw_version=VERSION,
            via_device_id=hub_dev.id,
            entry_type=dr.DeviceEntryType.SERVICE,
        )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_cleanup_duplicate_store_entities(hass, entry)

    async def _async_deferred_refresh() -> None:
        if not hass.is_running:
            started = asyncio.Event()
            unsub = hass.bus.async_listen_once(
                EVENT_HOMEASSISTANT_STARTED, lambda _ev: started.set()
            )
            try:
                await asyncio.wait_for(started.wait(), timeout=120)
            except TimeoutError:
                unsub()
            jitter = 1.0 + (hash(entry.entry_id) % 140) / 10.0
            await asyncio.sleep(jitter)
        await coordinator.async_refresh()

    entry.async_create_background_task(
        hass,
        _async_deferred_refresh(),
        f"{DOMAIN}_deferred_refresh_{entry.entry_id}",
    )
    if not hass.data.get(_MARKETPLACE_CHECKED_KEY):
        hass.data[_MARKETPLACE_CHECKED_KEY] = True
        entry.async_create_background_task(
            hass, async_ensure_marketplace_repo(hass), "gamesfree_marketplace_check"
        )
    hass.data.setdefault(_LAST_OPTIONS_KEY, {})[entry.entry_id] = _structural_options(
        entry
    )
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


_RELOAD_OPTION_KEYS = (
    CONF_STORES,
    CONF_AUTO_CLAIM,
    CONF_CRON_SCHEDULE,
    CONF_BROWSERLESS_URL,
    CONF_NOTIFY_SERVICE,
    CONF_SHOW_PANEL,
)
_LAST_OPTIONS_KEY = f"{DOMAIN}_last_structural_options"


def _structural_options(entry: ConfigEntry) -> dict[str, object]:
    return {
        key: entry.options.get(key, entry.data.get(key)) for key in _RELOAD_OPTION_KEYS
    }


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload entry only when structural options change (never on auth/credential edits)."""
    last_map: dict[str, dict[str, object]] = hass.data.setdefault(_LAST_OPTIONS_KEY, {})
    current = _structural_options(entry)
    previous = last_map.get(entry.entry_id)
    last_map[entry.entry_id] = current
    if previous is not None and previous == current:
        _LOGGER.debug(
            "Skipping GamesFree reload for %s (non-structural option update)",
            entry.entry_id,
        )
        return
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if not hass.data[DOMAIN]:
            frontend.async_remove_panel(hass, PANEL_URL_PATH)
    return unload_ok


def _async_cleanup_duplicate_store_entities(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Remove superseded per-store switches/buttons moved to Account sub-devices."""
    ent_reg = er.async_get(hass)
    for store_id in ALL_STORES:
        for platform, suffix in (("switch", "auto_claim"), ("button", "claim")):
            uid = f"{entry.entry_id}_{store_id}_{suffix}"
            if entity_id := ent_reg.async_get_entity_id(platform, DOMAIN, uid):
                ent_reg.async_remove(entity_id)
