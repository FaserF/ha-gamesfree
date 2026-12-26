"""Sensor platform for GamesFree."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, STORE_LABELS
from .coordinator import GamesFreeCoordinator
from .entity import GamesFreeEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GamesFree sensors."""
    coordinator: GamesFreeCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        GamesFreeClaimedCountSensor(coordinator),
        GamesFreeNextClaimSensor(coordinator),
    ]
    for store_id in coordinator.enabled_stores:
        entities.append(GamesFreeStoreCountSensor(coordinator, store_id))
        for acct in coordinator.get_store_accounts(store_id):
            entities.append(
                GamesFreeAccountAuthSensor(
                    coordinator, store_id, acct["id"], acct["label"]
                )
            )
            entities.append(
                GamesFreeAccountClaimedSensor(
                    coordinator, store_id, acct["id"], acct["label"]
                )
            )
    async_add_entities(entities)


class GamesFreeClaimedCountSensor(GamesFreeEntity, SensorEntity):
    """Total number of claimed free games."""

    _attr_translation_key = "claimed_count"
    _attr_icon = "mdi:trophy-award"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _unrecorded_attributes = frozenset({"redeem_codes"})

    def __init__(self, coordinator: GamesFreeCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_claimed_count"

    @property
    def native_value(self) -> int:
        """Return total claimed games count."""
        history = (self.coordinator.data or {}).get("history") or {}
        return int(history.get("claimed_count", 0))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return recent claimed games and redeem codes."""
        history = (self.coordinator.data or {}).get("history") or {}
        return {
            "recent_claimed": history.get("claimed_games", [])[:10],
            "redeem_codes": history.get("codes", [])[:10],
        }


class GamesFreeNextClaimSensor(GamesFreeEntity, SensorEntity):
    """Timestamp of the next scheduled claim run."""

    _attr_translation_key = "next_claim"
    _attr_icon = "mdi:calendar-clock"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: GamesFreeCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_next_claim"

    @property
    def native_value(self) -> datetime | None:
        """Return next scheduled claim datetime."""
        return self.coordinator.next_claim_dt


class GamesFreeStoreCountSensor(GamesFreeEntity, SensorEntity):
    """Number of currently available free games for a store."""

    _attr_translation_key = "store_free_games"
    _attr_icon = "mdi:gamepad-variant"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: GamesFreeCoordinator, store_id: str) -> None:
        """Initialize the store sensor."""
        super().__init__(coordinator, store_id=store_id)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{store_id}_free_games"
        self._attr_translation_placeholders = {
            "store": STORE_LABELS.get(store_id, store_id)
        }

    @property
    def native_value(self) -> int:
        """Return number of currently available free games."""
        stores = (self.coordinator.data or {}).get("stores") or {}
        store_data = stores.get(self._store_id or "") or {}
        return len(store_data.get("games") or [])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return list of available free games."""
        stores = (self.coordinator.data or {}).get("stores") or {}
        store_data = stores.get(self._store_id or "") or {}
        games = store_data.get("games") or []
        return {
            "games": [
                {
                    "title": g.get("title"),
                    "url": g.get("url"),
                    "end_date": g.get("end_date"),
                    "claimed": g.get("claimed"),
                }
                for g in games
            ],
            "error": store_data.get("error", ""),
            "accounts_count": store_data.get("accounts_count", 1),
        }


class GamesFreeAccountAuthSensor(GamesFreeEntity, SensorEntity):
    """Authentication status sensor for a store account sub-device."""

    _attr_translation_key = "account_auth_status"
    _attr_icon = "mdi:account-check"

    def __init__(
        self,
        coordinator: GamesFreeCoordinator,
        store_id: str,
        account_id: str,
        account_label: str,
    ) -> None:
        """Initialize the account auth status sensor."""
        super().__init__(
            coordinator,
            store_id=store_id,
            account_id=account_id,
            account_label=account_label,
        )
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_{store_id}_{account_id}_auth_status"
        )

    @property
    def native_value(self) -> str:
        """Return authentication state for this account."""
        acct = ((self.coordinator.data or {}).get("accounts") or {}).get(
            f"{self._store_id}:{self._account_id}", {}
        )
        if not acct.get("has_credentials"):
            return "unconfigured"
        return "authenticated" if acct.get("authenticated") else "auth_expired"


class GamesFreeAccountClaimedSensor(GamesFreeEntity, SensorEntity):
    """Claimed games count sensor for a store account sub-device."""

    _attr_translation_key = "account_claimed_count"
    _attr_icon = "mdi:trophy-award"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _unrecorded_attributes = frozenset({"redeem_codes"})

    def __init__(
        self,
        coordinator: GamesFreeCoordinator,
        store_id: str,
        account_id: str,
        account_label: str,
    ) -> None:
        """Initialize the account claimed count sensor."""
        super().__init__(
            coordinator,
            store_id=store_id,
            account_id=account_id,
            account_label=account_label,
        )
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_{store_id}_{account_id}_claimed_count"
        )

    @property
    def native_value(self) -> int:
        """Return total games claimed for this account."""
        acct = ((self.coordinator.data or {}).get("accounts") or {}).get(
            f"{self._store_id}:{self._account_id}", {}
        )
        return int(acct.get("claimed_count", 0))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return recent games claimed by this account."""
        acct = ((self.coordinator.data or {}).get("accounts") or {}).get(
            f"{self._store_id}:{self._account_id}", {}
        )
        return {"recent_claimed": acct.get("recent_claimed", [])}
