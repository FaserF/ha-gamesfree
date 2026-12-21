"""Dedicated persistent authentication storage for GamesFree.

Stores account credentials and refreshed tokens in HA `.storage/gamesfree_auth_<entry_id>`
so credential updates and token refreshes never mutate ConfigEntry.options or trigger
full integration reloads.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    CONF_ACCOUNTS,
    CONF_AUTO_CLAIM,
    CONF_CREDENTIALS,
    CONF_STORE_AUTO_CLAIM,
    STORE_UNREAL,
)

_LOGGER = logging.getLogger(__name__)

AUTH_STORAGE_VERSION = 1
AUTH_STORAGE_KEY_PREFIX = "gamesfree_auth"


def _strip_internal_flags(creds: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow copy of credentials without transient internal keys."""
    return {k: v for k, v in creds.items() if not str(k).startswith("_")}


class GamesFreeAuthStore:
    """Persistent `.storage`-backed store for GamesFree account credentials."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the auth store for a config entry."""
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass,
            AUTH_STORAGE_VERSION,
            f"{AUTH_STORAGE_KEY_PREFIX}_{entry.entry_id}",
        )
        self._data: dict[str, list[dict[str, Any]]] = {}
        self._loaded = False

    async def async_load(self) -> None:
        """Load stored accounts, migrating once from ConfigEntry options/data if needed."""
        if self._loaded:
            return
        stored = await self._store.async_load()
        if isinstance(stored, dict) and isinstance(stored.get("accounts"), dict):
            self._data = {
                str(sid): [dict(a) for a in accts if isinstance(a, dict)]
                for sid, accts in stored["accounts"].items()
                if isinstance(accts, list)
            }
            self._loaded = True
            return

        # One-time migration from ConfigEntry options/data.
        self._data = self._migrate_from_entry()
        self._loaded = True
        if self._data:
            await self._async_save()
            _LOGGER.info(
                "Migrated GamesFree account credentials into dedicated storage for %s",
                self.entry.entry_id,
            )

    def _migrate_from_entry(self) -> dict[str, list[dict[str, Any]]]:
        """Build initial accounts map from legacy ConfigEntry options/data."""
        migrated: dict[str, list[dict[str, Any]]] = {}
        raw_accounts = self.entry.options.get(
            CONF_ACCOUNTS, self.entry.data.get(CONF_ACCOUNTS, {})
        )
        raw_creds = self.entry.options.get(
            CONF_CREDENTIALS, self.entry.data.get(CONF_CREDENTIALS, {})
        )
        per_store_auto = self.entry.options.get(
            CONF_STORE_AUTO_CLAIM, self.entry.data.get(CONF_STORE_AUTO_CLAIM, {})
        )
        global_auto = bool(
            self.entry.options.get(
                CONF_AUTO_CLAIM, self.entry.data.get(CONF_AUTO_CLAIM, False)
            )
        )

        if isinstance(raw_accounts, dict):
            for store_id, items in raw_accounts.items():
                if not isinstance(items, list):
                    continue
                norm_list: list[dict[str, Any]] = []
                for idx, item in enumerate(items):
                    if not isinstance(item, dict):
                        continue
                    acct_id = str(item.get("id") or f"account_{idx + 1}").strip()
                    creds = _strip_internal_flags(dict(item.get("credentials") or {}))
                    # Do not carry over Epic-only OAuth tokens into Unreal/Fab (Fab returns 401).
                    if store_id == STORE_UNREAL and creds and not creds.get("cookie"):
                        _LOGGER.info(
                            "Skipping incompatible Epic OAuth token during Unreal/Fab auth migration"
                        )
                        creds = {}
                    label = str(
                        item.get("label")
                        or creds.get("username")
                        or creds.get("steam_id")
                        or acct_id
                    ).strip()
                    norm_list.append(
                        {
                            "id": acct_id,
                            "label": label,
                            "auto_claim": bool(item.get("auto_claim", False)),
                            "credentials": creds,
                        }
                    )
                if norm_list:
                    migrated[str(store_id)] = norm_list

        if isinstance(raw_creds, dict):
            for store_id, creds_obj in raw_creds.items():
                sid = str(store_id)
                if sid in migrated or not isinstance(creds_obj, dict):
                    continue
                creds = _strip_internal_flags(dict(creds_obj))
                if sid == STORE_UNREAL and creds and not creds.get("cookie"):
                    continue
                default_auto = (
                    bool(per_store_auto.get(sid, global_auto))
                    if isinstance(per_store_auto, dict)
                    else global_auto
                )
                label = str(
                    creds.get("username") or creds.get("steam_id") or "Primary"
                ).strip()
                migrated[sid] = [
                    {
                        "id": "default",
                        "label": label,
                        "auto_claim": default_auto,
                        "credentials": creds,
                    }
                ]
        return migrated

    async def _async_save(self) -> None:
        """Persist current accounts map to `.storage`."""
        await self._store.async_save({"accounts": self._data})

    def get_accounts(self, store_id: str) -> list[dict[str, Any]]:
        """Return normalized accounts list for a store (in-memory view)."""
        if not self._loaded:
            # Fallback view before async_load completes (e.g. sync property reads).
            raw_source = self._migrate_from_entry()
            items = raw_source.get(store_id) or []
        else:
            items = self._data.get(store_id) or []
        if items:
            return [
                {
                    "id": str(a.get("id") or f"account_{idx + 1}").strip(),
                    "label": str(a.get("label") or a.get("id") or "Primary").strip(),
                    "auto_claim": bool(a.get("auto_claim", False)),
                    "credentials": _strip_internal_flags(
                        dict(a.get("credentials") or {})
                    ),
                }
                for idx, a in enumerate(items)
                if isinstance(a, dict)
            ]
        return []

    def get_primary_credentials(self, store_id: str) -> dict[str, Any]:
        """Return primary account credentials for a store, or empty dict."""
        for acct in self.get_accounts(store_id):
            if acct["credentials"]:
                return dict(acct["credentials"])
        return {}

    async def async_upsert_account(
        self,
        store_id: str,
        account_id: str,
        label: str,
        credentials: dict[str, Any],
        auto_claim: bool | None = None,
    ) -> None:
        """Insert or update an account without modifying ConfigEntry options."""
        await self.async_load()
        clean_creds = _strip_internal_flags(credentials)
        items = list(self._data.get(store_id) or [])
        found = False
        updated: list[dict[str, Any]] = []
        for acct in items:
            if isinstance(acct, dict) and acct.get("id") == account_id:
                found = True
                updated.append(
                    {
                        "id": account_id,
                        "label": label or str(acct.get("label") or account_id),
                        "auto_claim": (
                            bool(auto_claim)
                            if auto_claim is not None
                            else bool(acct.get("auto_claim", False))
                        ),
                        "credentials": clean_creds,
                    }
                )
            elif isinstance(acct, dict):
                updated.append(dict(acct))
        if not found:
            updated.append(
                {
                    "id": account_id,
                    "label": label or account_id,
                    "auto_claim": bool(auto_claim) if auto_claim is not None else False,
                    "credentials": clean_creds,
                }
            )
        self._data[store_id] = updated
        await self._async_save()

    async def async_update_credentials(
        self, store_id: str, account_id: str, credentials: dict[str, Any]
    ) -> bool:
        """Persist refreshed credentials if they actually changed."""
        await self.async_load()
        clean_creds = _strip_internal_flags(credentials)
        items = list(self._data.get(store_id) or [])
        changed = False
        updated: list[dict[str, Any]] = []
        for acct in items:
            if isinstance(acct, dict) and acct.get("id") == account_id:
                if acct.get("credentials") != clean_creds:
                    updated.append({**acct, "credentials": clean_creds})
                    changed = True
                else:
                    updated.append(acct)
            elif isinstance(acct, dict):
                updated.append(acct)
        if changed:
            self._data[store_id] = updated
            await self._async_save()
        return changed

    async def async_set_auto_claim(
        self, store_id: str, account_id: str, enabled: bool
    ) -> None:
        """Toggle auto-claim for an account inside the dedicated auth store."""
        await self.async_load()
        items = list(self._data.get(store_id) or [])
        found = False
        updated: list[dict[str, Any]] = []
        for acct in items:
            if isinstance(acct, dict) and acct.get("id") == account_id:
                found = True
                updated.append({**acct, "auto_claim": bool(enabled)})
            elif isinstance(acct, dict):
                updated.append(dict(acct))
        if not found:
            updated.append(
                {
                    "id": account_id,
                    "label": "Primary" if account_id == "default" else account_id,
                    "auto_claim": bool(enabled),
                    "credentials": {},
                }
            )
        self._data[store_id] = updated
        await self._async_save()

    async def async_remove_account(self, store_id: str, account_id: str) -> None:
        """Remove an account from the dedicated auth store."""
        await self.async_load()
        items = list(self._data.get(store_id) or [])
        self._data[store_id] = [
            a for a in items if isinstance(a, dict) and a.get("id") != account_id
        ]
        await self._async_save()
