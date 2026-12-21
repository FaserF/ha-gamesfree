"""Automatic migration from the legacy epicgamesfree Home Assistant add-on."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import aiohttp

from .const import DEFAULT_CRON_SCHEDULE, LEGACY_ADDON_SLUGS

_LOGGER = logging.getLogger(__name__)

SUPERVISOR_URL = "http://supervisor"


@dataclass(slots=True)
class AddonMigrationData:
    """Data extracted from a legacy epicgamesfree add-on installation."""

    found: bool = False
    slug: str = ""
    running: bool = False
    auto_claim: bool = True
    cron_schedule: str = DEFAULT_CRON_SCHEDULE
    epic_token: str = ""
    epic_username: str = ""
    stopped: bool = False
    details: list[str] = field(default_factory=list)


def _supervisor_headers() -> dict[str, str]:
    token = os.environ.get("SUPERVISOR_TOKEN", "")
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def _read_session_files() -> tuple[str, str]:
    """Search known mount paths for legacy epicgamesfree session.json."""
    candidate_paths = [
        Path("/config/.migrated_addons"),
        Path("/addon_configs"),
        Path("/config/addon_configs"),
        Path("/data"),
    ]
    for base in candidate_paths:
        if not base.exists():
            continue
        for path in base.glob("*epicgamesfree*/session.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                token = str(data.get("token", "")).strip()
                username = str(data.get("username", "")).strip()
                if token or username:
                    return token, username
            except (OSError, json.JSONDecodeError) as err:
                _LOGGER.debug("Could not read %s: %s", path, err)
    direct_session = Path("/data/session.json")
    if direct_session.exists():
        try:
            data = json.loads(direct_session.read_text(encoding="utf-8"))
            return str(data.get("token", "")), str(data.get("username", ""))
        except (OSError, json.JSONDecodeError) as err:
            _LOGGER.debug("Could not read /data/session.json: %s", err)
    return "", ""


async def detect_legacy_addon(
    session: aiohttp.ClientSession,
) -> AddonMigrationData:
    """Detect installed legacy epicgamesfree add-on via Supervisor API & disk."""
    result = AddonMigrationData()
    headers = _supervisor_headers()

    if headers:
        for slug in LEGACY_ADDON_SLUGS:
            try:
                async with session.get(
                    f"{SUPERVISOR_URL}/addons/{slug}/info",
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=8),
                ) as resp:
                    if resp.status != 200:
                        continue
                    payload: dict[str, Any] = await resp.json()
                    info = payload.get("data") or {}
                    if not info.get("version"):
                        continue
                    result.found = True
                    result.slug = slug
                    result.running = info.get("state") == "started"
                    options = info.get("options") or {}
                    result.auto_claim = bool(options.get("auto_claim", True))
                    result.cron_schedule = str(
                        options.get("cron_schedule", DEFAULT_CRON_SCHEDULE)
                    )
                    result.details.append(
                        f"Detected add-on {slug} (state={info.get('state')})"
                    )
                    break
            except aiohttp.ClientError as err:
                _LOGGER.debug("Supervisor check for %s failed: %s", slug, err)

    token, username = await asyncio.to_thread(_read_session_files)
    if token or username:
        result.found = True
        result.epic_token = token
        result.epic_username = username
        result.details.append("Imported session credentials from legacy session.json")

    return result


async def stop_legacy_addon(
    session: aiohttp.ClientSession,
    slug: str,
    *,
    uninstall: bool = True,
) -> bool:
    """Stop and optionally uninstall the legacy epicgamesfree add-on via Supervisor API."""
    headers = _supervisor_headers()
    if not headers or not slug:
        return False
    try:
        async with session.post(
            f"{SUPERVISOR_URL}/addons/{slug}/stop",
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            if resp.status not in (200, 400):
                _LOGGER.warning(
                    "Supervisor failed to stop %s (HTTP %s)",
                    slug,
                    resp.status,
                )
        if uninstall:
            async with session.post(
                f"{SUPERVISOR_URL}/addons/{slug}/uninstall",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as uninst_resp:
                if uninst_resp.status == 200:
                    _LOGGER.info("Uninstalled legacy add-on %s after migration", slug)
                    return True
                _LOGGER.warning(
                    "Supervisor failed to uninstall %s (HTTP %s)",
                    slug,
                    uninst_resp.status,
                )
                return False
        _LOGGER.info("Stopped legacy add-on %s after migration", slug)
        return True
    except aiohttp.ClientError as err:
        _LOGGER.warning("Error stopping/uninstalling legacy add-on %s: %s", slug, err)
    return False
