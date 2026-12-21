"""Calendar platform for GamesFree."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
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
    """Set up GamesFree calendar."""
    coordinator: GamesFreeCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([GamesFreeCalendar(coordinator)])


def _parse_dt(raw: str, fallback: datetime) -> datetime:
    if not raw:
        return fallback
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt
    except ValueError:
        return fallback


class GamesFreeCalendar(GamesFreeEntity, CalendarEntity):
    """Calendar showing active free-game claim windows."""

    _attr_translation_key = "free_games_calendar"

    def __init__(self, coordinator: GamesFreeCoordinator) -> None:
        """Initialize the calendar."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_calendar"
        self._cached_events: list[CalendarEvent] | None = None

    def _handle_coordinator_update(self) -> None:
        """Invalidate cached events on coordinator update."""
        self._cached_events = None
        super()._handle_coordinator_update()

    def _build_events(self) -> list[CalendarEvent]:
        if self._cached_events is not None:
            return self._cached_events
        events: list[CalendarEvent] = []
        now = datetime.now(UTC)
        stores = (self.coordinator.data or {}).get("stores") or {}
        for store_id, store_data in stores.items():
            label = STORE_LABELS.get(store_id, store_id)
            for game in store_data.get("games") or []:
                start = _parse_dt(str(game.get("start_date", "")), now)
                end = _parse_dt(
                    str(game.get("end_date", "")), start + timedelta(days=7)
                )
                if end <= start:
                    end = start + timedelta(hours=1)
                events.append(
                    CalendarEvent(
                        start=start,
                        end=end,
                        summary=f"[{label}] {game.get('title', 'Free Game')}",
                        description=str(game.get("url", "")),
                    )
                )
        self._cached_events = events
        return events

    @property
    def event(self) -> CalendarEvent | None:
        """Return the next upcoming or active event."""
        events = self._build_events()
        return events[0] if events else None

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return calendar events within a datetime range."""
        return [
            ev
            for ev in self._build_events()
            if ev.end >= start_date and ev.start <= end_date
        ]
