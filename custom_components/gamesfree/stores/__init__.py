"""Store client factory for GamesFree."""

from __future__ import annotations

from typing import Any

import aiohttp

from ..const import STORE_EPIC, STORE_GOG, STORE_PRIME, STORE_STEAM, STORE_UNREAL
from .base import ClaimResult, FreeGame, StoreAuthError, StoreCaptchaError, StoreClient
from .epic import EpicStoreClient
from .gog import GogStoreClient
from .prime import PrimeGamingClient
from .steam import SteamStoreClient
from .unreal import UnrealStoreClient

STORE_CLIENTS: dict[str, type[StoreClient]] = {
    STORE_EPIC: EpicStoreClient,
    STORE_PRIME: PrimeGamingClient,
    STORE_GOG: GogStoreClient,
    STORE_STEAM: SteamStoreClient,
    STORE_UNREAL: UnrealStoreClient,
}


def create_store_client(
    store_id: str,
    session: aiohttp.ClientSession,
    credentials: dict[str, Any] | None = None,
    browserless_url: str = "",
) -> StoreClient:
    """Instantiate the appropriate StoreClient for a given store ID."""
    cls = STORE_CLIENTS.get(store_id)
    if cls is None:
        raise ValueError(f"Unsupported store_id: {store_id}")
    return cls(
        session=session,
        credentials=credentials,
        browserless_url=browserless_url,
    )


__all__ = [
    "ClaimResult",
    "FreeGame",
    "StoreAuthError",
    "StoreCaptchaError",
    "StoreClient",
    "create_store_client",
]
