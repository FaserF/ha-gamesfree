"""Switch platform for GamesFree."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_AUTO_CLAIM, CONF_STORE_AUTO_CLAIM, DOMAIN, STORE_LABELS
from .coordinator import GamesFreeCoordinator
from .entity import GamesFreeEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GamesFree switches."""
    coordinator: GamesFreeCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SwitchEntity] = [GamesFreeAutoClaimSwitch(coordinator)]
    for store_id in coordinator.enabled_stores:
        entities.append(GamesFreeStoreAutoClaimSwitch(coordinator, store_id))
        for acct in coordinator.get_store_accounts(store_id):
            entities.append(
                GamesFreeAccountAutoClaimSwitch(
                    coordinator, store_id, acct["id"], acct["label"]
                )
            )
    async_add_entities(entities)


class GamesFreeAutoClaimSwitch(GamesFreeEntity, SwitchEntity):
    """Global auto-claim switch."""

    _attr_translation_key = "auto_claim"
    _attr_icon = "mdi:auto-fix"

    def __init__(self, coordinator: GamesFreeCoordinator) -> None:
        """Initialize the switch."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_auto_claim"

    @property
    def is_on(self) -> bool:
        """Return True if global auto-claim is enabled."""
        return self.coordinator.auto_claim_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable global auto-claim."""
        new_options = {**self.coordinator.entry.options, CONF_AUTO_CLAIM: True}
        self.hass.config_entries.async_update_entry(
            self.coordinator.entry, options=new_options
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable global auto-claim."""
        new_options = {**self.coordinator.entry.options, CONF_AUTO_CLAIM: False}
        self.hass.config_entries.async_update_entry(
            self.coordinator.entry, options=new_options
        )


class GamesFreeStoreAutoClaimSwitch(GamesFreeEntity, SwitchEntity):
    """Per-store auto-claim switch."""

    _attr_translation_key = "store_auto_claim"
    _attr_icon = "mdi:store-check"

    def __init__(self, coordinator: GamesFreeCoordinator, store_id: str) -> None:
        """Initialize the store switch."""
        super().__init__(coordinator, store_id=store_id)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{store_id}_auto_claim"
        self._attr_translation_placeholders = {
            "store": STORE_LABELS.get(store_id, store_id)
        }

    @property
    def is_on(self) -> bool:
        """Return True if auto-claim is enabled for this store."""
        return self.coordinator.is_store_auto_claim(self._store_id or "")

    async def _set_state(self, state: bool) -> None:
        per_store = dict(
            self.coordinator.entry.options.get(
                CONF_STORE_AUTO_CLAIM,
                self.coordinator.entry.data.get(CONF_STORE_AUTO_CLAIM, {}),
            )
        )
        per_store[self._store_id or ""] = state
        new_options = {**self.coordinator.entry.options, CONF_STORE_AUTO_CLAIM: per_store}
        self.hass.config_entries.async_update_entry(
            self.coordinator.entry, options=new_options
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable auto-claim for this store."""
        await self._set_state(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable auto-claim for this store."""
        await self._set_state(False)


class GamesFreeAccountAutoClaimSwitch(GamesFreeEntity, SwitchEntity):
    """Per-account opt-in auto-claim switch on the Account sub-device."""

    _attr_translation_key = "account_auto_claim"
    _attr_icon = "mdi:auto-fix"

    def __init__(
        self,
        coordinator: GamesFreeCoordinator,
        store_id: str,
        account_id: str,
        account_label: str,
    ) -> None:
        """Initialize the account auto-claim switch."""
        super().__init__(
            coordinator,
            store_id=store_id,
            account_id=account_id,
            account_label=account_label,
        )
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_{store_id}_{account_id}_auto_claim"
        )

    @property
    def is_on(self) -> bool:
        """Return True if opt-in auto-claim is enabled for this account."""
        return self.coordinator.is_account_auto_claim(
            self._store_id or "", self._account_id or ""
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable auto-claim for this account."""
        await self.coordinator.async_set_account_auto_claim(
            self._store_id or "", self._account_id or "", True
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable auto-claim for this account."""
        await self.coordinator.async_set_account_auto_claim(
            self._store_id or "", self._account_id or "", False
        )
