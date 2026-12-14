"""DataUpdateCoordinator for GamesFree."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from croniter import croniter
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    ALL_STORES,
    CONF_AUTO_CLAIM,
    CONF_BROWSERLESS_URL,
    CONF_CREDENTIALS,
    CONF_CRON_SCHEDULE,
    CONF_NOTIFY_SERVICE,
    CONF_STORE_AUTO_CLAIM,
    CONF_STORES,
    DEFAULT_CRON_SCHEDULE,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DOMAIN,
    EVENT_GAME_CLAIMED,
    STORAGE_KEY,
    STORAGE_VERSION,
)
from .migration import detect_legacy_addon, stop_legacy_addon
from .repairs import (
    clear_auth_expired_issue,
    clear_legacy_addon_issue,
    create_auth_expired_issue,
    create_legacy_addon_issue,
)
from .stores import ClaimResult, FreeGame, create_store_client

_LOGGER = logging.getLogger(__name__)


class GamesFreeCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinate free-game discovery, scheduled claiming, and storage."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(minutes=DEFAULT_SCAN_INTERVAL_MINUTES),
        )
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{STORAGE_KEY}_{entry.entry_id}"
        )
        self._history: dict[str, Any] = {
            "claimed_games": [],
            "codes": [],
            "last_claim_ts": 0.0,
            "claimed_count": 0,
        }
        self._loaded_storage = False
        self._next_claim_dt: datetime | None = None
        self._update_next_claim()

    @property
    def enabled_stores(self) -> list[str]:
        """Return enabled store IDs."""
        stores = self.entry.options.get(
            CONF_STORES, self.entry.data.get(CONF_STORES, list(ALL_STORES))
        )
        return [s for s in stores if s in ALL_STORES]

    @property
    def auto_claim_enabled(self) -> bool:
        """Return whether global auto-claim is enabled."""
        return bool(
            self.entry.options.get(
                CONF_AUTO_CLAIM, self.entry.data.get(CONF_AUTO_CLAIM, True)
            )
        )

    def is_store_auto_claim(self, store_id: str) -> bool:
        """Return whether auto-claim is enabled for a specific store."""
        per_store = self.entry.options.get(
            CONF_STORE_AUTO_CLAIM,
            self.entry.data.get(CONF_STORE_AUTO_CLAIM, {}),
        )
        return bool(per_store.get(store_id, True))

    @property
    def cron_schedule(self) -> str:
        """Return configured cron expression."""
        return str(
            self.entry.options.get(
                CONF_CRON_SCHEDULE,
                self.entry.data.get(CONF_CRON_SCHEDULE, DEFAULT_CRON_SCHEDULE),
            )
        )

    @property
    def browserless_url(self) -> str:
        """Return optional Browserless URL."""
        return str(
            self.entry.options.get(
                CONF_BROWSERLESS_URL,
                self.entry.data.get(CONF_BROWSERLESS_URL, ""),
            )
        )

    @property
    def credentials(self) -> dict[str, dict[str, Any]]:
        """Return per-store credentials dict, auto-linking official steam_online if present."""
        raw = self.entry.options.get(
            CONF_CREDENTIALS, self.entry.data.get(CONF_CREDENTIALS, {})
        )
        creds: dict[str, dict[str, Any]] = (
            {k: dict(v) for k, v in raw.items() if isinstance(v, dict)}
            if isinstance(raw, dict)
            else {}
        )
        steam_entries = self.hass.config_entries.async_entries("steam_online")
        if steam_entries:
            se = steam_entries[0]
            se_data = {**se.data, **se.options}
            api_key = str(se_data.get("api_key", "")).strip()
            accounts = se_data.get("accounts") or {}
            steam_id = next(iter(accounts.keys()), "") if isinstance(accounts, dict) else ""
            if not steam_id and isinstance(accounts, list) and accounts:
                steam_id = str(accounts[0])
            if api_key and steam_id:
                steam_creds = creds.setdefault("steam", {})
                steam_creds.setdefault("api_key", api_key)
                steam_creds.setdefault("steam_id", str(steam_id))
        return creds

    @property
    def next_claim_dt(self) -> datetime | None:
        """Return next scheduled claim datetime in UTC."""
        return self._next_claim_dt

    def _update_next_claim(self) -> None:
        now = datetime.now(UTC)
        try:
            cron = croniter(self.cron_schedule, now)
            self._next_claim_dt = cron.get_next(datetime)
        except Exception as err:
            _LOGGER.warning("Invalid cron expression '%s': %s", self.cron_schedule, err)
            self._next_claim_dt = now + timedelta(days=7)

    async def _ensure_storage_loaded(self) -> None:
        if self._loaded_storage:
            return
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            self._history.update(stored)
        self._loaded_storage = True

    async def _save_storage(self) -> None:
        await self._store.async_save(self._history)

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch free games, validate auth, and run cron auto-claim if due."""
        await self._ensure_storage_loaded()
        session = async_get_clientsession(self.hass)

        # Check for running legacy addon and raise repair issue if found
        addon_info = await detect_legacy_addon(session)
        if addon_info.found and addon_info.running:
            create_legacy_addon_issue(self.hass, self.entry.entry_id, addon_info.slug)
        else:
            clear_legacy_addon_issue(self.hass, self.entry.entry_id)

        stores_data: dict[str, dict[str, Any]] = {}
        all_games: list[FreeGame] = []

        for store_id in self.enabled_stores:
            client = create_store_client(
                store_id=store_id,
                session=session,
                credentials=self.credentials.get(store_id),
                browserless_url=self.browserless_url,
            )
            games: list[FreeGame] = []
            error_msg = ""
            try:
                games = await client.fetch_free_games()
            except Exception as err:
                error_msg = str(err)
                _LOGGER.warning("Failed to fetch %s games: %s", store_id, err)

            authenticated = False
            if client.has_credentials:
                authenticated = await client.validate_auth()
                if not authenticated:
                    create_auth_expired_issue(self.hass, self.entry.entry_id, store_id)
                else:
                    clear_auth_expired_issue(self.hass, self.entry.entry_id, store_id)

            all_games.extend(games)
            stores_data[store_id] = {
                "authenticated": authenticated,
                "has_credentials": client.has_credentials,
                "games": [g.to_dict() for g in games],
                "error": error_msg,
            }

        # Check if scheduled cron claim is due
        now = datetime.now(UTC)
        if self.auto_claim_enabled and self._next_claim_dt and now >= self._next_claim_dt:
            await self.async_claim_games(games=all_games)
            self._update_next_claim()

        return {
            "stores": stores_data,
            "history": dict(self._history),
            "next_claim": self._next_claim_dt.isoformat() if self._next_claim_dt else None,
            "legacy_addon": {
                "found": addon_info.found,
                "slug": addon_info.slug,
                "running": addon_info.running,
            },
        }

    async def async_claim_games(
        self,
        store_filter: str | None = None,
        games: list[FreeGame] | None = None,
    ) -> list[ClaimResult]:
        """Claim available free games across enabled stores."""
        await self._ensure_storage_loaded()
        session = async_get_clientsession(self.hass)
        results: list[ClaimResult] = []
        known_claimed_ids = {
            item.get("id") for item in self._history.get("claimed_games", [])
        }

        target_stores = (
            [store_filter]
            if store_filter and store_filter in self.enabled_stores
            else self.enabled_stores
        )

        for store_id in target_stores:
            if games is None and not self.is_store_auto_claim(store_id) and store_filter is None:
                continue
            client = create_store_client(
                store_id=store_id,
                session=session,
                credentials=self.credentials.get(store_id),
                browserless_url=self.browserless_url,
            )
            if not client.has_credentials:
                continue
            store_games = (
                [g for g in games if g.store == store_id]
                if games is not None
                else await client.fetch_free_games()
            )
            for game in store_games:
                if game.claimed or game.id in known_claimed_ids:
                    continue
                res = await client.claim_game(game)
                results.append(res)
                if res.success:
                    known_claimed_ids.add(game.id)
                    self._history["claimed_count"] = int(
                        self._history.get("claimed_count", 0)
                    ) + 1
                    self._history["last_claim_ts"] = datetime.now(UTC).timestamp()
                    self._history.setdefault("claimed_games", []).insert(
                        0,
                        {
                            "id": game.id,
                            "store": store_id,
                            "title": game.title,
                            "url": game.url,
                            "redeem_code": res.redeem_code,
                            "claimed_at": datetime.now(UTC).isoformat(),
                        },
                    )
                    self._history["claimed_games"] = self._history["claimed_games"][:100]
                    if res.redeem_code:
                        self._history.setdefault("codes", []).insert(
                            0,
                            {
                                "store": store_id,
                                "title": game.title,
                                "code": res.redeem_code,
                                "claimed_at": datetime.now(UTC).isoformat(),
                            },
                        )
                    self.hass.bus.async_fire(
                        EVENT_GAME_CLAIMED,
                        {
                            "store": store_id,
                            "title": game.title,
                            "url": game.url,
                            "redeem_code": res.redeem_code,
                        },
                    )
                    await self._send_notification(res)

        await self._save_storage()
        return results

    async def _send_notification(self, res: ClaimResult) -> None:
        notify_service = str(
            self.entry.options.get(
                CONF_NOTIFY_SERVICE, self.entry.data.get(CONF_NOTIFY_SERVICE, "")
            )
        ).strip()
        if not notify_service or "." not in notify_service:
            return
        domain, service = notify_service.split(".", 1)
        message = f"Claimed free game on {res.store}: {res.title}"
        if res.redeem_code:
            message += f"\nRedeem Code: {res.redeem_code}"
        try:
            await self.hass.services.async_call(
                domain,
                service,
                {"title": "GamesFree", "message": message},
                blocking=False,
            )
        except Exception as err:
            _LOGGER.warning("Failed to send notification via %s: %s", notify_service, err)

    async def async_set_store_credentials(
        self, store_id: str, credentials: dict[str, Any]
    ) -> bool:
        """Update credentials for a store in config entry options and validate."""
        new_creds = dict(self.credentials)
        new_creds[store_id] = credentials
        new_options = {**self.entry.options, CONF_CREDENTIALS: new_creds}
        self.hass.config_entries.async_update_entry(self.entry, options=new_options)
        await self.async_request_refresh()
        session = async_get_clientsession(self.hass)
        client = create_store_client(
            store_id=store_id,
            session=session,
            credentials=credentials,
            browserless_url=self.browserless_url,
        )
        return await client.validate_auth()

    async def async_import_legacy_addon(self, stop_addon: bool = True) -> dict[str, Any]:
        """Import configuration and session from legacy epicgamesfree add-on."""
        session = async_get_clientsession(self.hass)
        addon_data = await detect_legacy_addon(session)
        if not addon_data.found:
            return {"found": False, "imported": False}

        new_creds = dict(self.credentials)
        if addon_data.epic_token or addon_data.epic_username:
            epic_creds = dict(new_creds.get("epic", {}))
            if addon_data.epic_token:
                epic_creds["token"] = addon_data.epic_token
            if addon_data.epic_username:
                epic_creds["username"] = addon_data.epic_username
            new_creds["epic"] = epic_creds

        new_options = {
            **self.entry.options,
            CONF_AUTO_CLAIM: addon_data.auto_claim,
            CONF_CRON_SCHEDULE: addon_data.cron_schedule,
            CONF_CREDENTIALS: new_creds,
        }
        self.hass.config_entries.async_update_entry(self.entry, options=new_options)

        stopped = False
        if stop_addon and addon_data.running and addon_data.slug:
            stopped = await stop_legacy_addon(session, addon_data.slug)
            if stopped:
                clear_legacy_addon_issue(self.hass, self.entry.entry_id)

        await self.async_request_refresh()
        return {
            "found": True,
            "imported": True,
            "slug": addon_data.slug,
            "stopped": stopped,
            "details": addon_data.details,
        }
