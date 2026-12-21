"""Config entry account persistence and setup guides for GamesFree."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_ACCOUNTS, CONF_CREDENTIALS, STORE_EPIC


def persist_refreshed_credentials(
    hass: HomeAssistant,
    entry: ConfigEntry,
    store_id: str,
    account_id: str,
    creds: dict[str, Any],
) -> None:
    """Persist refreshed credentials back into ConfigEntry options if changed."""
    all_creds = dict(
        entry.options.get(CONF_CREDENTIALS, entry.data.get(CONF_CREDENTIALS, {}))
    )
    raw_accounts = dict(
        entry.options.get(CONF_ACCOUNTS, entry.data.get(CONF_ACCOUNTS, {}))
    )
    store_list = list(raw_accounts.get(store_id) or [])

    changed = False
    if account_id == "default" and all_creds.get(store_id) != creds:
        all_creds[store_id] = dict(creds)
        changed = True

    updated_list = []
    for item in store_list:
        if isinstance(item, dict) and item.get("id") == account_id:
            if item.get("credentials") != creds:
                updated_list.append({**item, "credentials": dict(creds)})
                changed = True
            else:
                updated_list.append(item)
        else:
            updated_list.append(item)

    if changed:
        raw_accounts[store_id] = updated_list
        new_options = {
            **entry.options,
            CONF_CREDENTIALS: all_creds,
            CONF_ACCOUNTS: raw_accounts,
        }
        hass.config_entries.async_update_entry(entry, options=new_options)


def get_epic_fallback_credentials(entry: ConfigEntry) -> dict[str, Any]:
    """Return primary Epic Games credentials for Unreal/Fab auto-linking."""
    raw_accounts = entry.options.get(CONF_ACCOUNTS, entry.data.get(CONF_ACCOUNTS, {}))
    epic_list = raw_accounts.get(STORE_EPIC) if isinstance(raw_accounts, dict) else None
    if isinstance(epic_list, list):
        for acct in epic_list:
            if isinstance(acct, dict) and acct.get("credentials"):
                return dict(acct["credentials"])
    all_creds = entry.options.get(
        CONF_CREDENTIALS, entry.data.get(CONF_CREDENTIALS, {})
    )
    return dict(all_creds.get(STORE_EPIC) or {})


def remove_account_from_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    store_id: str,
    account_id: str,
    accounts: list[dict[str, Any]],
    credentials: dict[str, dict[str, Any]],
) -> None:
    """Remove an account from config entry options."""
    raw_accounts = dict(
        entry.options.get(CONF_ACCOUNTS, entry.data.get(CONF_ACCOUNTS, {})) or {}
    )
    raw_accounts[store_id] = [a for a in accounts if a["id"] != account_id]
    new_creds = dict(credentials)
    if account_id == "default":
        new_creds.pop(store_id, None)
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_ACCOUNTS: raw_accounts,
            CONF_CREDENTIALS: new_creds,
        },
    )


def upsert_account_in_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    store_id: str,
    account_id: str,
    label: str,
    accounts: list[dict[str, Any]],
    credentials: dict[str, Any],
    all_credentials: dict[str, dict[str, Any]],
    auto_claim: bool | None = None,
) -> None:
    """Insert or update a store account in config entry options."""
    raw_accounts = dict(
        entry.options.get(CONF_ACCOUNTS, entry.data.get(CONF_ACCOUNTS, {})) or {}
    )
    found = False
    updated: list[dict[str, Any]] = []
    for acct in accounts:
        if acct["id"] == account_id:
            found = True
            updated.append(
                {
                    "id": account_id,
                    "label": label or acct["label"],
                    "auto_claim": (
                        bool(auto_claim)
                        if auto_claim is not None
                        else bool(acct.get("auto_claim", False))
                    ),
                    "credentials": dict(credentials),
                }
            )
        else:
            updated.append(dict(acct))
    if not found:
        updated.append(
            {
                "id": account_id,
                "label": label or account_id,
                "auto_claim": bool(auto_claim) if auto_claim is not None else False,
                "credentials": dict(credentials),
            }
        )
    raw_accounts[store_id] = updated
    new_creds = dict(all_credentials)
    if account_id == "default" or store_id not in new_creds:
        new_creds[store_id] = dict(credentials)
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_ACCOUNTS: raw_accounts,
            CONF_CREDENTIALS: new_creds,
        },
    )


def auth_guide_text(
    store_id: str,
    epic_login_url: str,
    gog_login_url: str,
    browserless_url: str = "",
    qr_uri: str = "",
    method: str = "",
    qr_image_url: str = "",
) -> str:
    """Return concise user-facing setup instructions for a store config flow step."""
    img_src = qr_image_url or qr_uri
    if store_id == "steam":
        if method == "qr":
            qr_block = f"\n\n![Steam QR Code]({img_src})\n" if img_src else ""
            return (
                "Scan the QR code with your Steam Mobile App, then click Submit."
                + qr_block
            )
        if method == "credentials":
            return "Enter your Steam username and password. On the next submit you can provide a Steam Guard 2FA code if required."
        if method == "steam_online":
            return "Click Submit to import your API key and Steam ID from Home Assistant's official Steam integration (read-only owned-game detection)."
        if method == "cookie":
            return "Paste your `steamLoginSecure=...; sessionid=...` browser cookie header."
        qr_block = f"\n\n![Steam QR Code]({img_src})\n" if img_src else ""
        return (
            "Choose a Steam login method below. **QR Code** is recommended for full auto-claim."
            + qr_block
        )
    if store_id == STORE_EPIC:
        if method == "cookie":
            return "Paste your Epic Games `EPIC_SSO=...` session cookie header."
        return (
            f"1. Open [Epic Games Login]({epic_login_url}) and sign in.\n"
            "2. Copy the shown `authorizationCode` (or the full JSON text) and paste it below."
        )
    if store_id == "unreal":
        if method == "epic_link":
            return (
                "Click Submit to attempt a best-effort **Epic Games SSO exchange** for Fab. "
                "If Fab rejects or blocks it (HTTP 401/403), paste your **Fab Web Session Cookie** instead."
            )
        if method == "cookie":
            return (
                "1. Open [fab.com](https://www.fab.com) and sign in with Epic Games.\n"
                "2. Open DevTools (`F12`) → **Network**, reload, click any `www.fab.com` request, and copy the **Cookie** request header."
            )
        return (
            f"1. Open [Epic Games Login]({epic_login_url}) and sign in.\n"
            "2. Paste the returned `authorizationCode` or JSON below (will try best-effort Fab SSO exchange)."
        )
    if store_id == "gog":
        if method == "cookie":
            return "Paste your GOG browser session cookie header."
        return (
            f"1. Open [GOG Login]({gog_login_url}) and sign in.\n"
            "2. After redirect to the blank `embed.gog.com` page, copy the full URL from your address bar and paste it below."
        )
    if method == "cookie":
        return "Paste your Amazon Prime Gaming cookie header (`session-id=...; ubid-main=...; at-main=...`)."
    if browserless_url:
        return "Sign in with your Amazon Prime email, password, and optional 2FA OTP code via Browserless."
    return (
        "Amazon Prime Gaming requires a **Browserless URL** in General Options for credential login, "
        "or choose **Advanced: Manual Cookie Header**."
    )
