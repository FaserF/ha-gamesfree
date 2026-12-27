"""Helper routines for GamesFree coordinator history, notifications, and import."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_AUTO_CLAIM,
    CONF_CRON_SCHEDULE,
    CONF_NOTIFY_SERVICE,
    EVENT_GAME_CLAIMED,
)
from .migration import detect_legacy_addon, stop_legacy_addon
from .repairs import clear_legacy_addon_issue

if TYPE_CHECKING:
    from .coordinator import GamesFreeCoordinator
    from .stores import ClaimResult, FreeGame

_LOGGER = logging.getLogger(__name__)


async def record_claimed_game(
    coord: GamesFreeCoordinator,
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
        coord._history["claimed_count"] = (
            int(coord._history.get("claimed_count", 0)) + 1
        )
        coord._history["last_claim_ts"] = datetime.now(UTC).timestamp()
        coord._history.setdefault("claimed_games", []).insert(0, item)
        coord._history["claimed_games"] = coord._history["claimed_games"][:100]
    if res.redeem_code:
        coord._history.setdefault("codes", []).insert(
            0,
            {
                "store": store_id,
                "account": acct["label"],
                "title": game.title,
                "code": res.redeem_code,
                "claimed_at": now_iso,
            },
        )
    coord.hass.bus.async_fire(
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
    await send_claim_notification(coord, res)


async def send_claim_notification(
    coord: GamesFreeCoordinator, res: ClaimResult
) -> None:
    """Send optional notification for a claimed free game."""
    raw = coord.entry.options.get(
        CONF_NOTIFY_SERVICE, coord.entry.data.get(CONF_NOTIFY_SERVICE)
    )
    notify_service = str(raw or "").strip()
    if not notify_service or "." not in notify_service:
        return
    domain, service = notify_service.split(".", 1)
    message = f"Claimed free game on {res.store}: {res.title}"
    if res.redeem_code:
        message += f"\nRedeem Code: {res.redeem_code}"
    try:
        await coord.hass.services.async_call(
            domain,
            service,
            {"title": "GamesFree", "message": message},
            blocking=False,
        )
    except Exception as err:
        _LOGGER.warning(
            "Failed to send notification via %s: %s", notify_service, err
        )


async def import_legacy_addon(
    coord: GamesFreeCoordinator, stop_addon: bool = True
) -> dict[str, Any]:
    """Import configuration and session from legacy epicgamesfree add-on."""
    session = async_get_clientsession(coord.hass)
    addon_data = await detect_legacy_addon(session)
    if not addon_data.found:
        return {"found": False, "imported": False}
    if addon_data.epic_token or addon_data.epic_username:
        epic_creds = dict(coord.auth_store.get_primary_credentials("epic"))
        if addon_data.epic_token:
            epic_creds["token"] = addon_data.epic_token
        if addon_data.epic_username:
            epic_creds["username"] = addon_data.epic_username
        await coord.auth_store.async_upsert_account(
            "epic",
            "default",
            addon_data.epic_username or "Primary",
            epic_creds,
        )
    coord.hass.config_entries.async_update_entry(
        coord.entry,
        options={
            **coord.entry.options,
            CONF_AUTO_CLAIM: addon_data.auto_claim,
            CONF_CRON_SCHEDULE: addon_data.cron_schedule,
        },
    )
    stopped = bool(
        stop_addon
        and addon_data.running
        and addon_data.slug
        and await stop_legacy_addon(session, addon_data.slug)
    )
    if stopped:
        clear_legacy_addon_issue(coord.hass, coord.entry.entry_id)
    await coord.async_request_refresh()
    return {
        "found": True,
        "imported": True,
        "slug": addon_data.slug,
        "stopped": stopped,
        "details": addon_data.details,
    }
