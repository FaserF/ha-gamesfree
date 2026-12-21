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

from .auth_helpers import (
    persist_refreshed_credentials,
    remove_account_from_entry,
    upsert_account_in_entry,
)
from .const import (
    ALL_STORES,
    CONF_ACCOUNTS,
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
            "accounts": {},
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
        """Return whether global auto-claim is enabled (opt-in default False)."""
        return bool(
            self.entry.options.get(
                CONF_AUTO_CLAIM, self.entry.data.get(CONF_AUTO_CLAIM, False)
            )
        )

    def is_store_auto_claim(self, store_id: str) -> bool:
        """Return whether auto-claim is enabled for a specific store."""
        per_store = self.entry.options.get(
            CONF_STORE_AUTO_CLAIM,
            self.entry.data.get(CONF_STORE_AUTO_CLAIM, {}),
        )
        if store_id in per_store:
            return bool(per_store[store_id])
        return any(
            bool(acct.get("auto_claim", False))
            for acct in self.get_store_accounts(store_id)
        )

    def get_store_accounts(self, store_id: str) -> list[dict[str, Any]]:
        """Return normalized account list for a store (migrating legacy credentials)."""
        raw_accounts = self.entry.options.get(
            CONF_ACCOUNTS, self.entry.data.get(CONF_ACCOUNTS, {})
        )
        store_list = (
            raw_accounts.get(store_id) if isinstance(raw_accounts, dict) else None
        )
        accounts: list[dict[str, Any]] = []
        if isinstance(store_list, list) and store_list:
            for idx, item in enumerate(store_list):
                if not isinstance(item, dict):
                    continue
                acct_id = str(item.get("id") or f"account_{idx + 1}").strip()
                acct_creds = dict(item.get("credentials") or {})
                label = str(
                    item.get("label")
                    or acct_creds.get("username")
                    or acct_creds.get("steam_id")
                    or acct_id
                ).strip()
                accounts.append(
                    {
                        "id": acct_id,
                        "label": label,
                        "auto_claim": bool(item.get("auto_claim", False)),
                        "credentials": acct_creds,
                    }
                )
        else:
            legacy_creds = self.credentials.get(store_id) or {}
            per_store = self.entry.options.get(
                CONF_STORE_AUTO_CLAIM,
                self.entry.data.get(CONF_STORE_AUTO_CLAIM, {}),
            )
            default_auto = bool(
                per_store.get(store_id, self.auto_claim_enabled)
                if isinstance(per_store, dict)
                else self.auto_claim_enabled
            )
            label = str(
                legacy_creds.get("username")
                or legacy_creds.get("steam_id")
                or "Primary"
            ).strip()
            accounts.append(
                {
                    "id": "default",
                    "label": label,
                    "auto_claim": default_auto,
                    "credentials": dict(legacy_creds),
                }
            )
        return accounts

    def get_all_accounts(self) -> list[tuple[str, dict[str, Any]]]:
        """Return all (store_id, account_dict) pairs across enabled stores."""
        result: list[tuple[str, dict[str, Any]]] = []
        for store_id in self.enabled_stores:
            for acct in self.get_store_accounts(store_id):
                result.append((store_id, acct))
        return result

    def is_account_auto_claim(self, store_id: str, account_id: str) -> bool:
        """Return whether opt-in auto-claim is enabled for a specific account."""
        for acct in self.get_store_accounts(store_id):
            if acct["id"] == account_id:
                return bool(acct.get("auto_claim", False))
        return False

    async def async_set_account_auto_claim(
        self, store_id: str, account_id: str, enabled: bool
    ) -> None:
        """Toggle opt-in auto-claim for a specific store account."""
        raw_accounts = dict(
            self.entry.options.get(
                CONF_ACCOUNTS, self.entry.data.get(CONF_ACCOUNTS, {})
            )
            or {}
        )
        updated: list[dict[str, Any]] = []
        for acct in self.get_store_accounts(store_id):
            entry_acct = dict(acct)
            if entry_acct["id"] == account_id:
                entry_acct["auto_claim"] = bool(enabled)
            updated.append(entry_acct)
        raw_accounts[store_id] = updated
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, CONF_ACCOUNTS: raw_accounts}
        )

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
            steam_id = (
                next(iter(accounts.keys()), "") if isinstance(accounts, dict) else ""
            )
            if not steam_id and isinstance(accounts, list) and accounts:
                steam_id = str(accounts[0])
            if api_key and steam_id:
                steam_creds = creds.setdefault("steam", {})
                steam_creds.setdefault("api_key", api_key)
                steam_creds.setdefault("steam_id", str(steam_id))
        if not creds.get("unreal") and creds.get("epic"):
            creds["unreal"] = dict(creds["epic"])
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
        accounts_data: dict[str, dict[str, Any]] = {}
        all_games: list[FreeGame] = []

        for store_id in self.enabled_stores:
            store_accounts = self.get_store_accounts(store_id)
            primary_creds = (
                store_accounts[0]["credentials"]
                if store_accounts
                else self.credentials.get(store_id)
            )
            client = create_store_client(
                store_id=store_id,
                session=session,
                credentials=primary_creds,
                browserless_url=self.browserless_url,
            )
            games: list[FreeGame] = []
            error_msg = ""
            try:
                games = await client.fetch_free_games()
            except Exception as err:
                error_msg = (
                    f"{type(err).__name__}: {err}" if str(err) else type(err).__name__
                )
                _LOGGER.warning("Failed to fetch %s games: %s", store_id, error_msg)

            store_authenticated = False
            store_has_creds = False
            store_can_claim = False
            store_auth_mode = ""
            store_auth_error = ""
            for acct in store_accounts:
                acct_id = acct["id"]
                acct_client = create_store_client(
                    store_id=store_id,
                    session=session,
                    credentials=acct["credentials"],
                    browserless_url=self.browserless_url,
                )
                acct_auth = False
                acct_error = ""
                if acct_client.has_credentials:
                    store_has_creds = True
                    acct_auth = await acct_client.validate_auth()
                    acct_error = acct_client.last_error
                    if acct["credentials"].pop("_refreshed", False):
                        persist_refreshed_credentials(
                            self.hass,
                            self.entry,
                            store_id,
                            acct_id,
                            acct["credentials"],
                        )
                    if acct_auth:
                        store_authenticated = True
                        if acct_client.can_claim:
                            store_can_claim = True
                    if not store_auth_mode and acct_client.auth_mode:
                        store_auth_mode = acct_client.auth_mode
                    if not acct_auth and acct_error and not store_auth_error:
                        store_auth_error = acct_error
                acct_hist = (self._history.get("accounts") or {}).get(
                    f"{store_id}:{acct_id}", {}
                )
                accounts_data[f"{store_id}:{acct_id}"] = {
                    "store": store_id,
                    "account_id": acct_id,
                    "label": acct["label"],
                    "auto_claim": bool(acct.get("auto_claim", False)),
                    "has_credentials": acct_client.has_credentials,
                    "authenticated": acct_auth,
                    "auth_mode": acct_client.auth_mode,
                    "can_claim": acct_auth and acct_client.can_claim,
                    "error": acct_error,
                    "claimed_count": int(acct_hist.get("claimed_count", 0)),
                    "recent_claimed": list(acct_hist.get("claimed_games", []))[:10],
                }

            if store_has_creds:
                if not store_authenticated:
                    create_auth_expired_issue(
                        self.hass,
                        self.entry.entry_id,
                        store_id,
                        error=store_auth_error,
                    )
                else:
                    clear_auth_expired_issue(self.hass, self.entry.entry_id, store_id)

            all_games.extend(games)
            stores_data[store_id] = {
                "authenticated": store_authenticated,
                "has_credentials": store_has_creds,
                "auth_mode": store_auth_mode,
                "can_claim": store_can_claim,
                "auth_error": store_auth_error,
                "games": [g.to_dict() for g in games],
                "error": error_msg,
                "accounts_count": len(store_accounts),
            }

        # Check if scheduled cron claim is due
        now = datetime.now(UTC)
        any_auto = self.auto_claim_enabled or any(
            self.is_account_auto_claim(s, a["id"]) for s, a in self.get_all_accounts()
        )
        if any_auto and self._next_claim_dt and now >= self._next_claim_dt:
            await self.async_claim_games(games=all_games, scheduled=True)
            self._update_next_claim()

        return {
            "stores": stores_data,
            "accounts": accounts_data,
            "history": dict(self._history),
            "next_claim": self._next_claim_dt.isoformat()
            if self._next_claim_dt
            else None,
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
        account_filter: str | None = None,
        scheduled: bool = False,
    ) -> list[ClaimResult]:
        """Claim available free games across enabled stores and accounts."""
        await self._ensure_storage_loaded()
        session = async_get_clientsession(self.hass)
        results: list[ClaimResult] = []
        acct_history = self._history.setdefault("accounts", {})
        known_global_ids = {
            item.get("id") for item in self._history.get("claimed_games", [])
        }

        target_stores = (
            [store_filter]
            if store_filter and store_filter in self.enabled_stores
            else self.enabled_stores
        )

        for store_id in target_stores:
            accounts = self.get_store_accounts(store_id)
            if account_filter:
                accounts = [a for a in accounts if a["id"] == account_filter]
            if not accounts:
                continue
            store_games: list[FreeGame] | None = (
                [g for g in games if g.store == store_id] if games is not None else None
            )
            for acct in accounts:
                acct_id = acct["id"]
                if scheduled and not (
                    self.is_account_auto_claim(store_id, acct_id)
                    or self.auto_claim_enabled
                ):
                    continue
                client = create_store_client(
                    store_id=store_id,
                    session=session,
                    credentials=acct["credentials"],
                    browserless_url=self.browserless_url,
                )
                if not client.has_credentials:
                    continue
                if store_games is None:
                    store_games = await client.fetch_free_games()
                acct_key = f"{store_id}:{acct_id}"
                acct_entry = acct_history.setdefault(
                    acct_key, {"claimed_count": 0, "claimed_games": []}
                )
                known_acct_ids = {
                    item.get("id") for item in acct_entry.get("claimed_games", [])
                }
                for game in store_games:
                    if game.claimed or game.id in known_acct_ids:
                        continue
                    res = await client.claim_game(game)
                    results.append(res)
                    if res.success:
                        known_acct_ids.add(game.id)
                        await self._record_claimed_game(
                            store_id, acct, acct_entry, known_global_ids, game, res
                        )
                    else:
                        _LOGGER.warning(
                            "Claim failed for %s (%s / %s): %s",
                            game.title,
                            store_id,
                            acct_id,
                            res.message,
                        )

        await self._save_storage()
        return results

    async def _record_claimed_game(
        self,
        store_id: str,
        acct: dict[str, Any],
        acct_entry: dict[str, Any],
        known_global_ids: set[Any],
        game: FreeGame,
        res: ClaimResult,
    ) -> None:
        """Record a claimed game in per-account and global history, fire event & notify."""
        now_iso = datetime.now(UTC).isoformat()
        item = {
            "id": game.id,
            "store": store_id,
            "account": acct["label"],
            "title": game.title,
            "url": game.url,
            "redeem_code": res.redeem_code,
            "claimed_at": now_iso,
        }
        acct_entry["claimed_count"] = int(acct_entry.get("claimed_count", 0)) + 1
        acct_entry.setdefault("claimed_games", []).insert(0, item)
        acct_entry["claimed_games"] = acct_entry["claimed_games"][:50]
        if game.id not in known_global_ids:
            known_global_ids.add(game.id)
            self._history["claimed_count"] = (
                int(self._history.get("claimed_count", 0)) + 1
            )
            self._history["last_claim_ts"] = datetime.now(UTC).timestamp()
            self._history.setdefault("claimed_games", []).insert(0, item)
            self._history["claimed_games"] = self._history["claimed_games"][:100]
        if res.redeem_code:
            self._history.setdefault("codes", []).insert(
                0,
                {
                    "store": store_id,
                    "account": acct["label"],
                    "title": game.title,
                    "code": res.redeem_code,
                    "claimed_at": now_iso,
                },
            )
        self.hass.bus.async_fire(
            EVENT_GAME_CLAIMED,
            {
                "store": store_id,
                "account": acct["id"],
                "account_label": acct["label"],
                "title": game.title,
                "url": game.url,
                "redeem_code": res.redeem_code,
            },
        )
        await self._send_notification(res)

    async def _send_notification(self, res: ClaimResult) -> None:
        raw = self.entry.options.get(
            CONF_NOTIFY_SERVICE, self.entry.data.get(CONF_NOTIFY_SERVICE)
        )
        notify_service = str(raw or "").strip()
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
            _LOGGER.warning(
                "Failed to send notification via %s: %s", notify_service, err
            )

    async def async_upsert_account(
        self,
        store_id: str,
        account_id: str,
        label: str,
        credentials: dict[str, Any],
        auto_claim: bool | None = None,
    ) -> bool:
        """Add or update an account for a store, validate auth, and refresh."""
        upsert_account_in_entry(
            self.hass,
            self.entry,
            store_id,
            account_id,
            label,
            self.get_store_accounts(store_id),
            credentials,
            self.credentials,
            auto_claim=auto_claim,
        )
        await self.async_request_refresh()
        client = create_store_client(
            store_id=store_id,
            session=async_get_clientsession(self.hass),
            credentials=credentials,
            browserless_url=self.browserless_url,
        )
        valid = await client.validate_auth()
        if credentials.pop("_refreshed", False):
            persist_refreshed_credentials(
                self.hass, self.entry, store_id, account_id, credentials
            )
        return valid

    async def async_set_store_credentials(
        self, store_id: str, credentials: dict[str, Any]
    ) -> bool:
        """Update primary credentials for a store in config entry options and validate."""
        label = str(
            credentials.get("username") or credentials.get("steam_id") or "Primary"
        ).strip()
        return await self.async_upsert_account(store_id, "default", label, credentials)

    async def async_remove_account(self, store_id: str, account_id: str) -> bool:
        """Remove or clear credentials for a store account."""
        remove_account_from_entry(
            self.hass,
            self.entry,
            store_id,
            account_id,
            self.get_store_accounts(store_id),
            self.credentials,
        )
        await self.async_request_refresh()
        return True

    async def async_import_legacy_addon(
        self, stop_addon: bool = True
    ) -> dict[str, Any]:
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
        self.hass.config_entries.async_update_entry(
            self.entry,
            options={
                **self.entry.options,
                CONF_AUTO_CLAIM: addon_data.auto_claim,
                CONF_CRON_SCHEDULE: addon_data.cron_schedule,
                CONF_CREDENTIALS: new_creds,
            },
        )
        stopped = bool(
            stop_addon
            and addon_data.running
            and addon_data.slug
            and await stop_legacy_addon(session, addon_data.slug)
        )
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
