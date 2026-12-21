"""Binary sensor platform for GamesFree."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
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
    """Set up GamesFree binary sensors."""
    coordinator: GamesFreeCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        GamesFreeStoreAuthBinarySensor(coordinator, store_id)
        for store_id in coordinator.enabled_stores
    ]
    async_add_entities(entities)


class GamesFreeStoreAuthBinarySensor(GamesFreeEntity, BinarySensorEntity):
    """Binary sensor indicating whether store authentication is valid."""

    _attr_translation_key = "store_authenticated"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: GamesFreeCoordinator, store_id: str) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, store_id=store_id)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{store_id}_authenticated"
        self._attr_translation_placeholders = {
            "store": STORE_LABELS.get(store_id, store_id)
        }

    @property
    def is_on(self) -> bool:
        """Return True if store session is authenticated."""
        stores = (self.coordinator.data or {}).get("stores") or {}
        store_data = stores.get(self._store_id or "") or {}
        return bool(store_data.get("authenticated", False))
