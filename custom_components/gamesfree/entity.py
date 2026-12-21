"""Base entity for GamesFree."""

from __future__ import annotations

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME, STORE_LABELS, STORE_URLS, VERSION
from .coordinator import GamesFreeCoordinator


class GamesFreeEntity(CoordinatorEntity[GamesFreeCoordinator]):
    """Base class for GamesFree entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GamesFreeCoordinator,
        store_id: str | None = None,
        account_id: str | None = None,
        account_label: str | None = None,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._store_id = store_id
        self._account_id = account_id
        if store_id and account_id:
            store_name = STORE_LABELS.get(store_id, store_id)
            acct_name = account_label or account_id
            parent = dr.async_get(coordinator.hass).async_get_device_by_identifier(
                (DOMAIN, f"{coordinator.entry.entry_id}_{store_id}"),
                coordinator.entry.entry_id,
            )
            self._attr_device_info = DeviceInfo(
                identifiers={
                    (DOMAIN, f"{coordinator.entry.entry_id}_{store_id}_{account_id}")
                },
                name=f"{store_name} ({acct_name})",
                manufacturer="FaserF",
                model=f"{store_name} Account",
                sw_version=VERSION,
                configuration_url=STORE_URLS.get(store_id),
                via_device_id=parent.id if parent else None,
                entry_type=DeviceEntryType.SERVICE,
            )
        elif store_id:
            parent = dr.async_get(coordinator.hass).async_get_device_by_identifier(
                (DOMAIN, coordinator.entry.entry_id),
                coordinator.entry.entry_id,
            )
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, f"{coordinator.entry.entry_id}_{store_id}")},
                name=f"{NAME} - {STORE_LABELS.get(store_id, store_id)}",
                manufacturer="FaserF",
                model=STORE_LABELS.get(store_id, store_id),
                sw_version=VERSION,
                configuration_url=STORE_URLS.get(store_id),
                via_device_id=parent.id if parent else None,
                entry_type=DeviceEntryType.SERVICE,
            )
        else:
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, coordinator.entry.entry_id)},
                name=NAME,
                manufacturer="FaserF",
                model="Free Games Claimer",
                sw_version=VERSION,
                configuration_url="https://github.com/FaserF/ha-gamesfree",
                entry_type=DeviceEntryType.SERVICE,
            )
