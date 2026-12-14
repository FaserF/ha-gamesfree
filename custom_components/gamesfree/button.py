"""Button platform for GamesFree."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    """Set up GamesFree buttons."""
    coordinator: GamesFreeCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[ButtonEntity] = [
        GamesFreeClaimAllButton(coordinator),
        GamesFreeRefreshButton(coordinator),
    ]
    for store_id in coordinator.enabled_stores:
        entities.append(GamesFreeClaimStoreButton(coordinator, store_id))
        for acct in coordinator.get_store_accounts(store_id):
            entities.append(
                GamesFreeClaimAccountButton(
                    coordinator, store_id, acct["id"], acct["label"]
                )
            )
    async_add_entities(entities)


class GamesFreeClaimAllButton(GamesFreeEntity, ButtonEntity):
    """Button to claim all available free games across all enabled stores."""

    _attr_translation_key = "claim_all"
    _attr_icon = "mdi:gift-open"

    def __init__(self, coordinator: GamesFreeCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_claim_all"

    async def async_press(self) -> None:
        """Trigger claiming all free games."""
        await self.coordinator.async_claim_games()
        await self.coordinator.async_request_refresh()


class GamesFreeRefreshButton(GamesFreeEntity, ButtonEntity):
    """Button to refresh free games across all stores."""

    _attr_translation_key = "refresh_games"
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator: GamesFreeCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_refresh_games"

    async def async_press(self) -> None:
        """Refresh coordinator data."""
        await self.coordinator.async_request_refresh()


class GamesFreeClaimStoreButton(GamesFreeEntity, ButtonEntity):
    """Button to claim free games for a specific store."""

    _attr_translation_key = "claim_store"
    _attr_icon = "mdi:download"

    def __init__(self, coordinator: GamesFreeCoordinator, store_id: str) -> None:
        """Initialize the store claim button."""
        super().__init__(coordinator, store_id=store_id)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{store_id}_claim"
        self._attr_translation_placeholders = {
            "store": STORE_LABELS.get(store_id, store_id)
        }

    async def async_press(self) -> None:
        """Trigger claiming free games for this store."""
        await self.coordinator.async_claim_games(store_filter=self._store_id)
        await self.coordinator.async_request_refresh()


class GamesFreeClaimAccountButton(GamesFreeEntity, ButtonEntity):
    """Button on an Account sub-device to claim all free games for that account."""

    _attr_translation_key = "claim_account"
    _attr_icon = "mdi:gift-open"

    def __init__(
        self,
        coordinator: GamesFreeCoordinator,
        store_id: str,
        account_id: str,
        account_label: str,
    ) -> None:
        """Initialize the account claim button."""
        super().__init__(
            coordinator,
            store_id=store_id,
            account_id=account_id,
            account_label=account_label,
        )
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_{store_id}_{account_id}_claim_all"
        )

    async def async_press(self) -> None:
        """Trigger claiming all free games for this specific account."""
        await self.coordinator.async_claim_games(
            store_filter=self._store_id, account_filter=self._account_id
        )
        await self.coordinator.async_request_refresh()
