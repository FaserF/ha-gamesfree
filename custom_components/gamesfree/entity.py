"""Base entity for GamesFree."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME, STORE_LABELS, VERSION
from .coordinator import GamesFreeCoordinator


class GamesFreeEntity(CoordinatorEntity[GamesFreeCoordinator]):
    """Base class for GamesFree entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GamesFreeCoordinator,
        store_id: str | None = None,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._store_id = store_id
        if store_id:
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, f"{coordinator.entry.entry_id}_{store_id}")},
                name=f"{NAME} - {STORE_LABELS.get(store_id, store_id)}",
                manufacturer="FaserF",
                model=STORE_LABELS.get(store_id, store_id),
                sw_version=VERSION,
                entry_type=DeviceEntryType.SERVICE,
            )
        else:
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, coordinator.entry.entry_id)},
                name=NAME,
                manufacturer="FaserF",
                model="Free Games Claimer",
                sw_version=VERSION,
                entry_type=DeviceEntryType.SERVICE,
            )
