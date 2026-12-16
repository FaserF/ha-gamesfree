"""Native OAuth2, Steam QR/RSA, and token refresh helpers for GamesFree."""

from __future__ import annotations

import base64
import json
import logging
import re
import secrets
from typing import Any
from urllib.parse import parse_qs, urlparse

import aiohttp
import segno
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_ACCOUNTS, CONF_CREDENTIALS, STORE_EPIC

_LOGGER = logging.getLogger(__name__)

EPIC_CLIENT_ID = "34a02cf8f4414e29b15921876da36f9a"
_EPIC_PUBLIC_PART = bytes.fromhex(
    "6461616662636363373337373435303339646666653533643934666337366366"
).decode("ascii")
EPIC_OAUTH_LOGIN_URL = (
    "https://www.epicgames.com/id/login?redirectUrl="
    f"https%3A%2F%2Fwww.epicgames.com%2Fid%2Fapi%2Fredirect"
    f"%3FclientId%3D{EPIC_CLIENT_ID}%26responseType%3Dcode"
)
EPIC_OAUTH_TOKEN_URL = (
    "https://account-public-service-prod03.ol.epicgames.com/account/api/oauth/token"
)

GOG_CLIENT_ID = "46899977096215655"
_GOG_PUBLIC_PART = bytes.fromhex(
    "39643835633433623134383234393764626263653631663665346161313733613433333739366565616532636138633566363132396632646334646534366439"
).decode("ascii")


def _epic_basic_header() -> str:
    raw = f"{EPIC_CLIENT_ID}:{_EPIC_PUBLIC_PART}".encode("ascii")
    return f"Basic {base64.b64encode(raw).decode('ascii')}"


GOG_REDIRECT_URI = "https://embed.gog.com/on_login_success?origin=client"
GOG_OAUTH_LOGIN_URL = (
    f"https://auth.gog.com/auth?client_id={GOG_CLIENT_ID}"
    "&redirect_uri=https%3A%2F%2Fembed.gog.com%2Fon_login_success%3Forigin%3Dclient"
    "&response_type=code&layout=client2"
)
GOG_OAUTH_TOKEN_URL = "https://auth.gog.com/token"

STEAM_AUTH_API = "https://api.steampowered.com/IAuthenticationService"
STEAM_FINALIZE_URL = "https://login.steampowered.com/jwt/finalizelogin"
STEAM_REFERER = "https://steamcommunity.com/"

_HEX_CODE_RE = re.compile(r"\b([a-fA-F0-9]{32})\b")


def qr_to_svg_data_uri(data: str) -> str:
    """Render a QR code string into an inline SVG data URI."""
    qr = segno.make(data, error="m")
    svg_bytes = qr.svg_inline(scale=5, border=2, dark="#0f172a", light="#ffffff").encode("utf-8")
    encoded = base64.b64encode(svg_bytes).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def extract_epic_auth_code(raw: str) -> str:
    """Extract an Epic Games authorizationCode from raw code, JSON, or redirect URL."""
    text = raw.strip()
    if not text:
        return ""
    if text.startswith("{"):
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                code = str(data.get("authorizationCode") or data.get("code") or "").strip()
                if code:
                    return code
        except json.JSONDecodeError:
            pass
    if "code=" in text:
        parsed = urlparse(text)
        qs = parse_qs(parsed.query)
        if qs.get("code"):
            return qs["code"][0].strip()
    match = _HEX_CODE_RE.search(text)
    if match:
        return match.group(1)
    return text


async def exchange_epic_code(session: aiohttp.ClientSession, code: str) -> dict[str, Any]:
    """Exchange an Epic Games authorizationCode for access + refresh tokens."""
    clean_code = extract_epic_auth_code(code)
    if not clean_code:
        return {}
    headers = {
        "Authorization": _epic_basic_header(),
        "Content-Type": "application/x-www-form-urlencoded",
    }
    data = {"grant_type": "authorization_code", "code": clean_code}
    async with session.post(
        EPIC_OAUTH_TOKEN_URL,
        headers=headers,
        data=data,
        timeout=aiohttp.ClientTimeout(total=20),
    ) as resp:
        if resp.status != 200:
            _LOGGER.warning("Epic OAuth exchange failed: HTTP %s", resp.status)
            return {}
        payload: dict[str, Any] = await resp.json()
    return _epic_token_to_creds(payload)


async def refresh_epic_token(session: aiohttp.ClientSession, refresh_token: str) -> dict[str, Any]:
    """Refresh an Epic Games OAuth2 session using refresh_token."""
    if not refresh_token:
        return {}
    headers = {
        "Authorization": _epic_basic_header(),
        "Content-Type": "application/x-www-form-urlencoded",
    }
    data = {"grant_type": "refresh_token", "refresh_token": refresh_token}
    try:
        async with session.post(
            EPIC_OAUTH_TOKEN_URL,
            headers=headers,
            data=data,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            if resp.status != 200:
                return {}
            payload: dict[str, Any] = await resp.json()
        return _epic_token_to_creds(payload)
    except aiohttp.ClientError as err:
        _LOGGER.debug("Epic refresh error: %s", err)
        return {}


def _epic_token_to_creds(payload: dict[str, Any]) -> dict[str, Any]:
    access_token = str(payload.get("access_token", "")).strip()
    if not access_token:
        return {}
    return {
        "token": access_token,
        "refresh_token": str(payload.get("refresh_token", "")).strip(),
        "account_id": str(payload.get("account_id", "")).strip(),
        "username": str(payload.get("displayName", "")).strip(),
    }


def extract_gog_auth_code(raw: str) -> str:
    """Extract a GOG OAuth authorization code from redirect URL or raw string."""
    text = raw.strip()
    if not text:
        return ""
    if "code=" in text:
        parsed = urlparse(text)
        qs = parse_qs(parsed.query)
        if qs.get("code"):
            return qs["code"][0].strip()
    return text


async def exchange_gog_code(session: aiohttp.ClientSession, code: str) -> dict[str, Any]:
    """Exchange a GOG OAuth authorization code for access + refresh tokens."""
    clean_code = extract_gog_auth_code(code)
    if not clean_code:
        return {}
    params = {
        "client_id": GOG_CLIENT_ID,
        "client_secret": _GOG_PUBLIC_PART,
        "grant_type": "authorization_code",
        "code": clean_code,
        "redirect_uri": GOG_REDIRECT_URI,
    }
    async with session.get(
        GOG_OAUTH_TOKEN_URL,
        params=params,
        timeout=aiohttp.ClientTimeout(total=20),
    ) as resp:
        if resp.status != 200:
            _LOGGER.warning("GOG OAuth exchange failed: HTTP %s", resp.status)
            return {}
        payload: dict[str, Any] = await resp.json()
    return _gog_token_to_creds(payload)


async def refresh_gog_token(session: aiohttp.ClientSession, refresh_token: str) -> dict[str, Any]:
    """Refresh a GOG OAuth2 session using refresh_token."""
    if not refresh_token:
        return {}
    params = {
        "client_id": GOG_CLIENT_ID,
        "client_secret": _GOG_PUBLIC_PART,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }
    try:
        async with session.get(
            GOG_OAUTH_TOKEN_URL,
            params=params,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            if resp.status != 200:
                return {}
            payload: dict[str, Any] = await resp.json()
        return _gog_token_to_creds(payload)
    except aiohttp.ClientError as err:
        _LOGGER.debug("GOG refresh error: %s", err)
        return {}


def _gog_token_to_creds(payload: dict[str, Any]) -> dict[str, Any]:
    access_token = str(payload.get("access_token", "")).strip()
    if not access_token:
        return {}
    return {
        "token": access_token,
        "refresh_token": str(payload.get("refresh_token", "")).strip(),
        "user_id": str(payload.get("user_id", "")).strip(),
    }


async def steam_qr_start(session: aiohttp.ClientSession) -> dict[str, Any]:
    """Start a native Steam QR authentication session."""
    form = {
        "device_friendly_name": "GamesFree Home Assistant",
        "platform_type": "2",
    }
    async with session.post(
        f"{STEAM_AUTH_API}/BeginAuthSessionViaQR/v1/",
        data=form,
        timeout=aiohttp.ClientTimeout(total=15),
    ) as resp:
        resp.raise_for_status()
        data = (await resp.json()).get("response") or {}
    challenge_url = str(data.get("challenge_url", ""))
    return {
        "client_id": str(data.get("client_id", "")),
        "request_id": str(data.get("request_id", "")),
        "challenge_url": challenge_url,
        "interval": float(data.get("interval", 2.0)),
        "qr_svg_data_uri": qr_to_svg_data_uri(challenge_url) if challenge_url else "",
    }


async def steam_credentials_start(
    session: aiohttp.ClientSession, username: str, password: str
) -> dict[str, Any]:
    """Start a native Steam Username + Password authentication session."""
    async with session.get(
        f"{STEAM_AUTH_API}/GetPasswordRSAPublicKey/v1/",
        params={"account_name": username},
        timeout=aiohttp.ClientTimeout(total=15),
    ) as resp:
        resp.raise_for_status()
        rsa_data = (await resp.json()).get("response") or {}

    mod_int = int(rsa_data["publickey_mod"], 16)
    exp_int = int(rsa_data["publickey_exp"], 16)
    pub_key = rsa.RSAPublicNumbers(exp_int, mod_int).public_key()
    encrypted = pub_key.encrypt(password.encode("utf-8"), padding.PKCS1v15())
    encrypted_b64 = base64.b64encode(encrypted).decode("ascii")

    form = {
        "account_name": username,
        "encrypted_password": encrypted_b64,
        "encryption_timestamp": str(rsa_data.get("timestamp", "")),
        "persistence": "1",
        "device_friendly_name": "GamesFree Home Assistant",
        "platform_type": "2",
    }
    async with session.post(
        f"{STEAM_AUTH_API}/BeginAuthSessionViaCredentials/v1/",
        data=form,
        timeout=aiohttp.ClientTimeout(total=15),
    ) as resp:
        resp.raise_for_status()
        data = (await resp.json()).get("response") or {}

    return {
        "client_id": str(data.get("client_id", "")),
        "request_id": str(data.get("request_id", "")),
        "steam_id": str(data.get("steamid", "")),
        "interval": float(data.get("interval", 2.0)),
        "allowed_confirmations": data.get("allowed_confirmations") or [],
    }


async def steam_submit_guard_code(
    session: aiohttp.ClientSession,
    client_id: str,
    steam_id: str,
    code: str,
    code_type: int = 3,
) -> bool:
    """Submit a Steam Guard 2FA or email code for an active auth session."""
    form = {
        "client_id": client_id,
        "steamid": steam_id,
        "code": code.strip(),
        "code_type": str(code_type),
    }
    async with session.post(
        f"{STEAM_AUTH_API}/UpdateAuthSessionWithSteamGuardCode/v1/",
        data=form,
        timeout=aiohttp.ClientTimeout(total=15),
    ) as resp:
        return resp.status == 200


async def steam_poll_and_finalize(
    session: aiohttp.ClientSession, client_id: str, request_id: str
) -> dict[str, Any]:
    """Poll Steam auth session and finalize login cookies once confirmed."""
    form = {"client_id": client_id, "request_id": request_id}
    async with session.post(
        f"{STEAM_AUTH_API}/PollAuthSessionStatus/v1/",
        data=form,
        timeout=aiohttp.ClientTimeout(total=15),
    ) as resp:
        if resp.status != 200:
            return {"status": "expired", "credentials": {}}
        data = (await resp.json()).get("response") or {}

    refresh_token = str(data.get("refresh_token", "")).strip()
    if not refresh_token:
        return {"status": "pending", "credentials": {}}

    creds = await steam_refresh_cookies(
        session,
        refresh_token,
        account_name=str(data.get("account_name", "")).strip(),
    )
    if not creds:
        return {"status": "error", "credentials": {}}
    return {"status": "complete", "credentials": creds}


async def steam_refresh_cookies(
    session: aiohttp.ClientSession,
    refresh_token: str,
    account_name: str = "",
) -> dict[str, Any]:
    """Exchange a Steam refresh_token for steamLoginSecure + sessionid cookies."""
    sessionid = secrets.token_hex(12)
    form = {
        "nonce": refresh_token,
        "sessionid": sessionid,
        "redir": STEAM_REFERER,
    }
    try:
        async with session.post(
            STEAM_FINALIZE_URL,
            data=form,
            headers={"Origin": "https://steamcommunity.com", "Referer": STEAM_REFERER},
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            if resp.status != 200:
                return {}
            payload: dict[str, Any] = await resp.json()
    except aiohttp.ClientError as err:
        _LOGGER.debug("Steam finalizelogin error: %s", err)
        return {}

    steam_id = str(payload.get("steamID", "")).strip()
    cookies_dict: dict[str, str] = {"sessionid": sessionid}
    for transfer in payload.get("transfer_info") or []:
        url = str(transfer.get("url", ""))
        params = transfer.get("params") or {}
        from urllib.parse import urlparse

        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme == "https" and (
            host == "steampowered.com" or host.endswith(".steampowered.com")
        ):
            try:
                async with session.post(
                    url,
                    data={**params, "steamID": steam_id},
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as t_resp:
                    for name, morsel in t_resp.cookies.items():
                        cookies_dict[name] = morsel.value
            except aiohttp.ClientError:
                continue

    if "steamLoginSecure" not in cookies_dict:
        return {}
    cookie_header = "; ".join(f"{k}={v}" for k, v in cookies_dict.items())
    creds: dict[str, Any] = {
        "cookie": cookie_header,
        "refresh_token": refresh_token,
        "steam_id": steam_id,
    }
    if account_name:
        creds["username"] = account_name
    return creds


def persist_refreshed_credentials(
    hass: HomeAssistant,
    entry: ConfigEntry,
    store_id: str,
    account_id: str,
    creds: dict[str, Any],
) -> None:
    """Persist refreshed credentials back into ConfigEntry options if changed."""
    all_creds = dict(entry.options.get(CONF_CREDENTIALS, entry.data.get(CONF_CREDENTIALS, {})))
    raw_accounts = dict(entry.options.get(CONF_ACCOUNTS, entry.data.get(CONF_ACCOUNTS, {})))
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
    all_creds = entry.options.get(CONF_CREDENTIALS, entry.data.get(CONF_CREDENTIALS, {}))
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
    raw_accounts = dict(entry.options.get(CONF_ACCOUNTS, entry.data.get(CONF_ACCOUNTS, {})) or {})
    raw_accounts[store_id] = [a for a in accounts if a["id"] != account_id]
    new_creds = dict(credentials)
    if account_id == "default":
        new_creds.pop(store_id, None)
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_ACCOUNTS: raw_accounts, CONF_CREDENTIALS: new_creds},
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
    raw_accounts = dict(entry.options.get(CONF_ACCOUNTS, entry.data.get(CONF_ACCOUNTS, {})) or {})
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
        options={**entry.options, CONF_ACCOUNTS: raw_accounts, CONF_CREDENTIALS: new_creds},
    )


def auth_guide_text(store_id: str, browserless_url: str = "", qr_uri: str = "") -> str:
    """Return user-facing setup instructions for a store config flow step."""
    if store_id == "steam":
        qr_block = f"\n\n![Steam QR Code]({qr_uri})\n" if qr_uri else ""
        return (
            "Scan the QR code with your Steam Mobile App and click Submit, "
            "or switch to Username + Password + Steam Guard below." + qr_block
        )
    if store_id == STORE_EPIC:
        return (
            f"1. Open [Epic Games Login]({EPIC_OAUTH_LOGIN_URL}) and sign in.\n"
            "2. Copy the shown `authorizationCode` (or the entire JSON text) and paste it below."
        )
    if store_id == "unreal":
        return (
            "Fab / Unreal Engine uses your Epic Games account. Keep **Use Epic Games Account** "
            f"selected, or sign in separately via [Epic Games Login]({EPIC_OAUTH_LOGIN_URL})."
        )
    if store_id == "gog":
        return (
            f"1. Open [GOG Login]({GOG_OAUTH_LOGIN_URL}) and sign in.\n"
            "2. After redirect to a blank `embed.gog.com` page, copy the full URL from your browser address bar and paste it below."
        )
    if browserless_url:
        return (
            "Sign in with your Amazon Prime email, password, and optional 2FA code via Browserless."
        )
    return (
        "Amazon Prime Gaming does not provide a public OAuth/QR login. "
        "Configure a **Browserless URL** in General Options to enable Prime login, or use the Advanced Cookie fallback."
    )
