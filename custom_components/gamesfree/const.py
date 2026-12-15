"""Constants for the GamesFree integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "gamesfree"
NAME: Final = "GamesFree"
VERSION: Final = "0.1.0"

STORE_EPIC: Final = "epic"
STORE_PRIME: Final = "prime"
STORE_GOG: Final = "gog"
STORE_STEAM: Final = "steam"
STORE_UNREAL: Final = "unreal"

ALL_STORES: Final[tuple[str, ...]] = (
    STORE_EPIC,
    STORE_PRIME,
    STORE_GOG,
    STORE_STEAM,
    STORE_UNREAL,
)

STORE_LABELS: Final[dict[str, str]] = {
    STORE_EPIC: "Epic Games Store",
    STORE_PRIME: "Amazon Prime Gaming",
    STORE_GOG: "GOG",
    STORE_STEAM: "Steam",
    STORE_UNREAL: "Unreal Engine / Fab",
}

STORE_URLS: Final[dict[str, str]] = {
    STORE_EPIC: "https://store.epicgames.com/en-US/free-games",
    STORE_PRIME: "https://gaming.amazon.com/home",
    STORE_GOG: "https://www.gog.com/en/games?priceRange=0,0&discounted=true",
    STORE_STEAM: "https://store.steampowered.com/search/?maxprice=free&specials=1",
    STORE_UNREAL: "https://www.fab.com/search?is_free=1",
}

CONF_STORES: Final = "stores"
CONF_AUTO_CLAIM: Final = "auto_claim"
CONF_STORE_AUTO_CLAIM: Final = "store_auto_claim"
CONF_ACCOUNTS: Final = "accounts"
CONF_CRON_SCHEDULE: Final = "cron_schedule"
CONF_BROWSERLESS_URL: Final = "browserless_url"
CONF_NOTIFY_SERVICE: Final = "notify_service"
CONF_SHOW_PANEL: Final = "show_panel"
CONF_CREDENTIALS: Final = "credentials"
CONF_MIGRATED_FROM_ADDON: Final = "migrated_from_addon"

DEFAULT_CRON_SCHEDULE: Final = "10 17 * * 4"
DEFAULT_SCAN_INTERVAL_MINUTES: Final = 60

EVENT_GAME_CLAIMED: Final = "gamesfree_game_claimed"

PANEL_URL_PATH: Final = "gamesfree"
PANEL_TITLE: Final = "GamesFree"
PANEL_ICON: Final = "mdi:gamepad-variant"
FRONTEND_STATIC_PATH: Final = "/gamesfree_frontend"

STORAGE_KEY: Final = f"{DOMAIN}_history"
STORAGE_VERSION: Final = 1

LEGACY_ADDON_SLUGS: Final[tuple[str, ...]] = (
    "605cee21_epicgamesfree",
    "edfe50eb_epicgamesfree",
    "local_epicgamesfree",
    "db21ed7f_epicgamesfree",
)

ISSUE_AUTH_EXPIRED: Final = "auth_expired"
ISSUE_LEGACY_ADDON_RUNNING: Final = "legacy_addon_running"
