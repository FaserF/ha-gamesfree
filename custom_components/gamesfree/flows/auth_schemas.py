"""Auth schemas and native auth resolution helpers for GamesFree options flow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from ..auth_helpers import (
    exchange_epic_code,
    exchange_epic_for_fab_session,
    exchange_gog_code,
    steam_credentials_start,
    steam_poll_and_finalize,
    steam_submit_guard_code,
)
from ..const import (
    ALL_STORES,
    STORE_EPIC,
    STORE_GOG,
    STORE_LABELS,
    STORE_PRIME,
    STORE_STEAM,
    STORE_UNREAL,
)


def _store_options() -> list[SelectOptionDict]:
    return [
        SelectOptionDict(value=store_id, label=STORE_LABELS[store_id])
        for store_id in ALL_STORES
    ]


def _auth_method_options(
    store_id: str, browserless_url: str = ""
) -> list[SelectOptionDict]:
    if store_id == STORE_STEAM:
        opts = [
            ("qr", "QR Code (Scan with Steam Mobile App)"),
            ("credentials", "Steam Username + Password + Steam Guard"),
            ("steam_online", "Official HA Steam Integration (auto-import)"),
        ]
    elif store_id == STORE_EPIC:
        opts = [("oauth", "Epic Games Login (OAuth Code — Recommended)")]
    elif store_id == STORE_UNREAL:
        opts = [
            ("cookie", "Fab Web Session Cookie (Recommended)"),
            ("epic_link", "Try Epic Games Account SSO (Best-Effort)"),
            ("oauth", "Separate Epic Games Login (OAuth Code)"),
        ]
    elif store_id == STORE_GOG:
        opts = [("oauth", "GOG Login (OAuth Redirect URL / Code)")]
    elif browserless_url:
        opts = [("credentials", "Email + Password + 2FA (Browserless)")]
    else:
        opts = [("disabled", "Requires Browserless URL in Options")]
    if store_id != STORE_UNREAL:
        opts.append(("cookie", "Advanced: Manual Cookie Header"))
    return [SelectOptionDict(value=v, label=lbl) for v, lbl in opts]


def _default_auth_method(store_id: str, browserless_url: str = "") -> str:
    return {
        STORE_STEAM: "qr",
        STORE_EPIC: "oauth",
        STORE_UNREAL: "cookie",
        STORE_GOG: "oauth",
        STORE_PRIME: "credentials" if browserless_url else "disabled",
    }.get(store_id, "cookie")


def _auth_method_picker_schema(store_id: str, browserless_url: str = "") -> vol.Schema:
    default_method = _default_auth_method(store_id, browserless_url)
    return vol.Schema(
        {
            vol.Optional("account_id", default="default"): str,
            vol.Optional("account_label", default="Primary"): str,
            vol.Required("auto_claim", default=False): bool,
            vol.Required("auth_method", default=default_method): SelectSelector(
                SelectSelectorConfig(
                    options=_auth_method_options(store_id, browserless_url),
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
        }
    )


def _auth_schema(
    store_id: str,
    existing: dict[str, Any],
    browserless_url: str = "",
    method: str | None = None,
    need_guard: bool = False,
) -> vol.Schema:
    active_method = method or _default_auth_method(store_id, browserless_url)
    fields: dict[Any, Any] = {}
    if not method:
        fields[vol.Required("auth_method", default=active_method)] = SelectSelector(
            SelectSelectorConfig(
                options=_auth_method_options(store_id, browserless_url),
                mode=SelectSelectorMode.DROPDOWN,
            )
        )
    if active_method == "oauth" and store_id in (STORE_EPIC, STORE_UNREAL, STORE_GOG):
        fields[vol.Required("oauth_code", default="")] = str
    elif active_method == "cookie":
        fields[vol.Required("cookie", default=str(existing.get("cookie", "")))] = (
            TextSelector(TextSelectorConfig(multiline=True))
        )
    elif active_method == "credentials" and store_id == STORE_STEAM:
        if need_guard:
            fields[vol.Required("guard_code", default="")] = str
        else:
            fields[
                vol.Required("username", default=str(existing.get("username", "")))
            ] = str
            fields[vol.Required("password", default="")] = TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            )
    elif active_method == "credentials" and store_id == STORE_PRIME and browserless_url:
        fields[vol.Required("email", default=str(existing.get("email", "")))] = str
        fields[vol.Required("password", default="")] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
        fields[vol.Optional("otp", default="")] = str
    return vol.Schema(fields)


def _extract_steam_online(hass: HomeAssistant) -> dict[str, str]:
    for se in hass.config_entries.async_entries("steam_online"):
        se_data = {**se.data, **se.options}
        api_key = str(se_data.get("api_key", "")).strip()
        accts = se_data.get("accounts") or {}
        steam_id = (
            next(iter(accts.keys()), "")
            if isinstance(accts, dict)
            else (str(accts[0]) if isinstance(accts, list) and accts else "")
        )
        if api_key and steam_id:
            return {"api_key": api_key, "steam_id": str(steam_id)}
    return {}


async def _resolve_native_auth(
    hass: HomeAssistant,
    store_id: str,
    user_input: dict[str, Any],
    flow_state: dict[str, Any],
    epic_fallback: dict[str, Any],
) -> tuple[dict[str, Any], str | None]:
    """Resolve native auth input into normalized credentials or an error key."""
    method = str(user_input.get("auth_method") or "").strip()
    cookie = str(user_input.get("cookie", "")).strip()
    session = async_get_clientsession(hass)

    if method == "disabled":
        return {}, "browserless_required"
    if method == "cookie" or (
        cookie and method not in ("qr", "oauth", "epic_link", "steam_online")
    ):
        return ({"cookie": cookie} if cookie else {}), None

    if store_id == STORE_STEAM:
        if method == "steam_online":
            creds = _extract_steam_online(hass)
            return (creds, None) if creds else ({}, "invalid_auth")
        if method == "qr":
            qr = flow_state.get("steam_qr") or {}
            if not qr.get("client_id") or not qr.get("request_id"):
                return {}, "qr_pending"
            res = await steam_poll_and_finalize(
                session, qr["client_id"], qr["request_id"]
            )
            if res["status"] == "complete":
                return res["credentials"], None
            return {}, ("qr_expired" if res["status"] == "expired" else "qr_pending")
        if method == "credentials":
            guard = str(user_input.get("guard_code", "")).strip()
            cred_sess = flow_state.get("steam_cred")
            if cred_sess and guard:
                await steam_submit_guard_code(
                    session, cred_sess["client_id"], cred_sess["steam_id"], guard
                )
                res = await steam_poll_and_finalize(
                    session, cred_sess["client_id"], cred_sess["request_id"]
                )
                return (
                    (res["credentials"], None)
                    if res["status"] == "complete"
                    else ({}, "steam_guard_required")
                )
            uname = str(user_input.get("username", "")).strip()
            pw = str(user_input.get("password", ""))
            if not uname or not pw:
                return {}, None
            started = await steam_credentials_start(session, uname, pw)
            flow_state["steam_cred"] = started
            res = await steam_poll_and_finalize(
                session, started["client_id"], started["request_id"]
            )
            if res["status"] == "complete":
                return res["credentials"], None
            return {}, "steam_guard_required"

    if store_id in (STORE_EPIC, STORE_UNREAL):
        if method == "epic_link":
            if not epic_fallback:
                return {}, "epic_not_configured"
            if store_id == STORE_UNREAL:
                exchanged = await exchange_epic_for_fab_session(
                    session, str(epic_fallback.get("token", ""))
                )
                return (
                    (dict(exchanged["credentials"]), None)
                    if exchanged.get("ok")
                    else ({}, "invalid_auth")
                )
            return dict(epic_fallback), None
        if method == "oauth":
            code = str(user_input.get("oauth_code", "")).strip()
            if not code:
                return {}, None
            creds = await exchange_epic_code(session, code)
            return (creds, None) if creds else ({}, "invalid_auth")

    if store_id == STORE_GOG and method == "oauth":
        code = str(user_input.get("oauth_code", "")).strip()
        if not code:
            return {}, None
        creds = await exchange_gog_code(session, code)
        return (creds, None) if creds else ({}, "invalid_auth")

    if store_id == STORE_PRIME and method == "credentials":
        email = str(user_input.get("email", "")).strip()
        pw = str(user_input.get("password", ""))
        otp = str(user_input.get("otp", "")).strip()
        if not email or not pw:
            return {}, None
        return {"email": email, "username": email, "password": pw, "otp": otp}, None

    return ({"cookie": cookie} if cookie else {}), None

