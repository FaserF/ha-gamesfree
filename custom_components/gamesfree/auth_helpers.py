"""Native OAuth2, Steam QR/RSA, and token refresh helpers for GamesFree."""

from __future__ import annotations

import base64
import io
import json
import logging
import re
import secrets
import time
from typing import Any
from urllib.parse import parse_qs, urlparse

import aiohttp
import segno
from cryptography.hazmat.primitives.asymmetric import padding, rsa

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
EPIC_OAUTH_VERIFY_URL = (
    "https://account-public-service-prod.ol.epicgames.com/account/api/oauth/verify"
)
EPIC_OAUTH_EXCHANGE_URL = (
    "https://account-public-service-prod.ol.epicgames.com/account/api/oauth/exchange"
)
FAB_AUTH_EXCHANGE_URL = "https://www.fab.com/i/auth/epic/login"
FAB_USER_ME_URL = "https://www.fab.com/i/users/me"

_QR_CACHE_TTL_SECONDS = 300.0
_QR_IMAGE_CACHE: dict[str, tuple[float, bytes]] = {}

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
_JSON_AUTH_CODE_RE = re.compile(
    r'"(?:authorizationCode|code|exchangeCode)"\s*:\s*"([a-fA-F0-9]{32})"'
)
_URL_CODE_RE = re.compile(r"code=([a-fA-F0-9]{32})")


def qr_to_svg_data_uri(data: str) -> str:
    """Render a QR code string into an inline SVG data URI."""
    qr = segno.make(data, error="m")
    svg_bytes = qr.svg_inline(
        scale=5, border=2, dark="#0f172a", light="#ffffff"
    ).encode("utf-8")
    encoded = base64.b64encode(svg_bytes).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def qr_to_png_bytes(data: str) -> bytes:
    """Render a QR code string into PNG bytes."""
    qr = segno.make(data, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=6, border=2, dark="#0f172a", light="#ffffff")
    return buf.getvalue()


def store_qr_image(data: str) -> str:
    """Cache a PNG QR image under an unguessable ephemeral token and return its API URL."""
    now = time.monotonic()
    expired = [k for k, (exp, _) in _QR_IMAGE_CACHE.items() if exp <= now]
    for key in expired:
        _QR_IMAGE_CACHE.pop(key, None)
    token = secrets.token_urlsafe(24)
    _QR_IMAGE_CACHE[token] = (now + _QR_CACHE_TTL_SECONDS, qr_to_png_bytes(data))
    return f"/api/gamesfree/auth/steam/qr/{token}.png"


def get_qr_image(token: str) -> bytes | None:
    """Retrieve a cached QR PNG image if present and not expired."""
    now = time.monotonic()
    entry = _QR_IMAGE_CACHE.get(token)
    if not entry:
        return None
    expires_at, png_bytes = entry
    if expires_at <= now:
        _QR_IMAGE_CACHE.pop(token, None)
        return None
    return png_bytes


def extract_epic_auth_code(raw: str) -> str:
    """Extract an Epic Games authorizationCode from raw code, full/partial JSON, or redirect URL."""
    text = raw.strip()
    if not text:
        return ""
    if "{" in text and "}" in text:
        start = text.find("{")
        end = text.rfind("}") + 1
        try:
            data = json.loads(text[start:end])
            if isinstance(data, dict):
                code = str(
                    data.get("authorizationCode")
                    or data.get("code")
                    or data.get("exchangeCode")
                    or ""
                ).strip()
                if code:
                    return code
                redirect_val = str(data.get("redirectUrl") or "").strip()
                if "code=" in redirect_val:
                    m = _URL_CODE_RE.search(redirect_val)
                    if m:
                        return m.group(1)
        except json.JSONDecodeError:
            pass
    json_match = _JSON_AUTH_CODE_RE.search(text)
    if json_match:
        return json_match.group(1)
    url_match = _URL_CODE_RE.search(text)
    if url_match:
        return url_match.group(1)
    if "code=" in text:
        parsed = urlparse(text)
        qs = parse_qs(parsed.query)
        if qs.get("code"):
            return qs["code"][0].strip()
    match = _HEX_CODE_RE.search(text)
    if match:
        return match.group(1)
    return text


async def verify_epic_oauth_token(
    session: aiohttp.ClientSession, token: str
) -> dict[str, Any]:
    """Verify an Epic Games OAuth2 Bearer access token against the OAuth verify endpoint."""
    clean = token.strip()
    if clean.lower().startswith("bearer "):
        clean = clean[7:].strip()
    if not clean:
        return {"ok": False, "status": 0, "error": "Missing Epic OAuth access token."}
    headers = {"Authorization": f"Bearer {clean}", "Accept": "application/json"}
    try:
        async with session.get(
            EPIC_OAUTH_VERIFY_URL,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            if resp.status == 200:
                payload: dict[str, Any] = await resp.json()
                return {
                    "ok": True,
                    "status": 200,
                    "account_id": str(payload.get("account_id", "")),
                    "display_name": str(payload.get("display_name", "")),
                    "error": "",
                }
            detail = await _extract_http_error(resp)
            return {
                "ok": False,
                "status": resp.status,
                "error": f"Epic OAuth verify failed (HTTP {resp.status}): {detail}",
            }
    except aiohttp.ClientError as err:
        return {
            "ok": False,
            "status": 0,
            "error": f"Epic OAuth verify network error: {type(err).__name__}: {err}",
        }
    except TimeoutError:
        return {"ok": False, "status": 0, "error": "Epic OAuth verify timed out."}


async def _extract_http_error(resp: aiohttp.ClientResponse) -> str:
    """Extract concise human-readable error message from an HTTP error response."""
    try:
        body = await resp.text()
    except Exception:
        return f"HTTP {resp.status}"
    text = body.strip()
    if not text:
        return f"HTTP {resp.status}"
    if text.startswith("{"):
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                msg = (
                    data.get("errorMessage")
                    or data.get("error_description")
                    or data.get("message")
                    or data.get("error")
                )
                code = data.get("errorCode")
                if msg and code:
                    return f"{code}: {msg}"
                if msg:
                    return str(msg)
        except json.JSONDecodeError:
            pass
    return text[:200]


async def exchange_epic_code_detailed(
    session: aiohttp.ClientSession, code: str
) -> dict[str, Any]:
    """Exchange an Epic Games authorizationCode and return credentials plus error diagnostics."""
    clean_code = extract_epic_auth_code(code)
    if not clean_code:
        return {
            "ok": False,
            "credentials": {},
            "error": "No Epic authorization code detected.",
        }
    headers = {
        "Authorization": _epic_basic_header(),
        "Content-Type": "application/x-www-form-urlencoded",
    }
    data = {"grant_type": "authorization_code", "code": clean_code}
    try:
        async with session.post(
            EPIC_OAUTH_TOKEN_URL,
            headers=headers,
            data=data,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            if resp.status != 200:
                detail = await _extract_http_error(resp)
                _LOGGER.warning(
                    "Epic OAuth exchange failed: HTTP %s (%s)", resp.status, detail
                )
                return {
                    "ok": False,
                    "credentials": {},
                    "error": f"Epic OAuth exchange failed (HTTP {resp.status}): {detail}",
                }
            payload: dict[str, Any] = await resp.json()
    except (aiohttp.ClientError, TimeoutError) as err:
        return {
            "ok": False,
            "credentials": {},
            "error": f"Epic OAuth network error: {type(err).__name__}: {err}",
        }
    creds = _epic_token_to_creds(payload)
    if not creds:
        return {
            "ok": False,
            "credentials": {},
            "error": "Epic OAuth response did not include an access_token.",
        }
    return {"ok": True, "credentials": creds, "error": ""}


async def exchange_epic_code(
    session: aiohttp.ClientSession, code: str
) -> dict[str, Any]:
    """Exchange an Epic Games authorizationCode for access + refresh tokens."""
    res = await exchange_epic_code_detailed(session, code)
    return dict(res.get("credentials") or {})


async def refresh_epic_token(
    session: aiohttp.ClientSession, refresh_token: str
) -> dict[str, Any]:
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


async def exchange_epic_for_fab_session(
    session: aiohttp.ClientSession, epic_access_token: str
) -> dict[str, Any]:
    """Best-effort exchange of an Epic OAuth token for a Fab web session cookie."""
    clean = epic_access_token.strip()
    if clean.lower().startswith("bearer "):
        clean = clean[7:].strip()
    if not clean:
        return {
            "ok": False,
            "credentials": {},
            "error": "No Epic OAuth token available for Fab SSO exchange.",
        }
    try:
        async with session.get(
            EPIC_OAUTH_EXCHANGE_URL,
            headers={"Authorization": f"Bearer {clean}", "Accept": "application/json"},
            timeout=aiohttp.ClientTimeout(total=15),
        ) as ex_resp:
            if ex_resp.status != 200:
                detail = await _extract_http_error(ex_resp)
                return {
                    "ok": False,
                    "credentials": {},
                    "error": f"Epic exchange code failed (HTTP {ex_resp.status}): {detail}. Paste a Fab web session cookie instead.",
                }
            ex_data: dict[str, Any] = await ex_resp.json()
    except (aiohttp.ClientError, TimeoutError) as err:
        return {
            "ok": False,
            "credentials": {},
            "error": f"Epic exchange code error: {type(err).__name__}: {err}",
        }

    exchange_code = str(ex_data.get("code", "")).strip()
    if not exchange_code:
        return {
            "ok": False,
            "credentials": {},
            "error": "Epic did not return an exchange code for Fab SSO. Paste a Fab web session cookie instead.",
        }

    # Try Fab's Epic SSO callback; Cloudflare or missing web OAuth may reject this.
    try:
        async with session.get(
            "https://www.epicgames.com/id/exchange",
            params={
                "exchangeCode": exchange_code,
                "redirectUrl": FAB_AUTH_EXCHANGE_URL,
            },
            allow_redirects=True,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as fab_resp:
            fab_cookies: dict[str, str] = {}
            for hist in (*fab_resp.history, fab_resp):
                host = (hist.url.host or "").lower()
                if host == "fab.com" or host.endswith(".fab.com"):
                    for name, morsel in hist.cookies.items():
                        if morsel.value:
                            fab_cookies[name] = morsel.value
            if fab_cookies:
                async with session.get(
                    FAB_USER_ME_URL,
                    headers={"Accept": "application/json"},
                    cookies=fab_cookies,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as me_resp:
                    if me_resp.status == 200:
                        me_data: dict[str, Any] = await me_resp.json()
                        cookie_header = "; ".join(
                            f"{k}={v}" for k, v in fab_cookies.items()
                        )
                        return {
                            "ok": True,
                            "credentials": {
                                "cookie": cookie_header,
                                "username": str(
                                    me_data.get("displayName")
                                    or me_data.get("username")
                                    or ""
                                ).strip(),
                            },
                            "error": "",
                        }
            return {
                "ok": False,
                "credentials": {},
                "error": (
                    f"Fab rejected automatic Epic SSO exchange (HTTP {fab_resp.status}). "
                    "Please paste your Fab web session cookie (fab.com DevTools) or configure Browserless."
                ),
            }
    except (aiohttp.ClientError, TimeoutError) as err:
        return {
            "ok": False,
            "credentials": {},
            "error": (
                f"Fab SSO exchange error ({type(err).__name__}: {err}). "
                "Please paste your Fab web session cookie or configure Browserless."
            ),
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


async def exchange_gog_code_detailed(
    session: aiohttp.ClientSession, code: str
) -> dict[str, Any]:
    """Exchange a GOG OAuth authorization code and return credentials plus error diagnostics."""
    clean_code = extract_gog_auth_code(code)
    if not clean_code:
        return {
            "ok": False,
            "credentials": {},
            "error": "No GOG authorization code detected.",
        }
    params = {
        "client_id": GOG_CLIENT_ID,
        "client_secret": _GOG_PUBLIC_PART,
        "grant_type": "authorization_code",
        "code": clean_code,
        "redirect_uri": GOG_REDIRECT_URI,
    }
    try:
        async with session.get(
            GOG_OAUTH_TOKEN_URL,
            params=params,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            if resp.status != 200:
                detail = await _extract_http_error(resp)
                _LOGGER.warning(
                    "GOG OAuth exchange failed: HTTP %s (%s)", resp.status, detail
                )
                return {
                    "ok": False,
                    "credentials": {},
                    "error": f"GOG OAuth exchange failed (HTTP {resp.status}): {detail}",
                }
            payload: dict[str, Any] = await resp.json()
    except (aiohttp.ClientError, TimeoutError) as err:
        return {
            "ok": False,
            "credentials": {},
            "error": f"GOG OAuth network error: {type(err).__name__}: {err}",
        }
    creds = _gog_token_to_creds(payload)
    if not creds:
        return {
            "ok": False,
            "credentials": {},
            "error": "GOG OAuth response did not include an access_token.",
        }
    return {"ok": True, "credentials": creds, "error": ""}


async def exchange_gog_code(
    session: aiohttp.ClientSession, code: str
) -> dict[str, Any]:
    """Exchange a GOG OAuth authorization code for access + refresh tokens."""
    res = await exchange_gog_code_detailed(session, code)
    return dict(res.get("credentials") or {})


async def refresh_gog_token(
    session: aiohttp.ClientSession, refresh_token: str
) -> dict[str, Any]:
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
        "qr_image_url": store_qr_image(challenge_url) if challenge_url else "",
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
    # Keep cookies scoped to store.steampowered.com so other subdomains
    # (e.g. checkout/help/steamcommunity) never overwrite store steamLoginSecure or sessionid.
    store_cookies: dict[str, str] = {"sessionid": sessionid}
    fallback_cookies: dict[str, str] = {"sessionid": sessionid}
    for transfer in payload.get("transfer_info") or []:
        url = str(transfer.get("url", ""))
        params = transfer.get("params") or {}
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
                    if host == "store.steampowered.com":
                        for name, morsel in t_resp.cookies.items():
                            if morsel.value:
                                store_cookies[name] = morsel.value
                    else:
                        for name, morsel in t_resp.cookies.items():
                            if morsel.value and name not in (
                                "steamLoginSecure",
                                "sessionid",
                            ):
                                fallback_cookies[name] = morsel.value
                            elif morsel.value and name not in fallback_cookies:
                                fallback_cookies[name] = morsel.value
            except aiohttp.ClientError:
                continue

    cookies_dict = (
        store_cookies if "steamLoginSecure" in store_cookies else fallback_cookies
    )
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


from .auth_guides import (  # noqa: E402, I001
    auth_guide_text as _auth_guide_text,
    get_epic_fallback_credentials,
    persist_refreshed_credentials,
    remove_account_from_entry,
    upsert_account_in_entry,
)

__all__ = [
    "EPIC_OAUTH_EXCHANGE_URL",
    "EPIC_OAUTH_LOGIN_URL",
    "EPIC_OAUTH_TOKEN_URL",
    "EPIC_OAUTH_VERIFY_URL",
    "GOG_OAUTH_LOGIN_URL",
    "GOG_OAUTH_TOKEN_URL",
    "auth_guide_text",
    "exchange_epic_code",
    "exchange_epic_code_detailed",
    "exchange_epic_for_fab_session",
    "exchange_gog_code",
    "exchange_gog_code_detailed",
    "extract_epic_auth_code",
    "extract_gog_auth_code",
    "get_epic_fallback_credentials",
    "get_qr_image",
    "persist_refreshed_credentials",
    "qr_to_png_bytes",
    "qr_to_svg_data_uri",
    "refresh_epic_token",
    "refresh_gog_token",
    "remove_account_from_entry",
    "steam_credentials_start",
    "steam_poll_and_finalize",
    "steam_qr_start",
    "steam_refresh_cookies",
    "steam_submit_guard_code",
    "store_qr_image",
    "upsert_account_in_entry",
    "verify_epic_oauth_token",
]


def auth_guide_text(
    store_id: str,
    browserless_url: str = "",
    qr_uri: str = "",
    method: str = "",
    qr_image_url: str = "",
) -> str:
    """Return user-facing setup instructions for a store config flow step."""
    return _auth_guide_text(
        store_id,
        EPIC_OAUTH_LOGIN_URL,
        GOG_OAUTH_LOGIN_URL,
        browserless_url=browserless_url,
        qr_uri=qr_uri,
        method=method,
        qr_image_url=qr_image_url,
    )
