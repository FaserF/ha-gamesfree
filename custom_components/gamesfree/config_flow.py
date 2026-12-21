"""Config flow for GamesFree integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from croniter import croniter
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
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

from .auth_helpers import (
    auth_guide_text as _auth_guide_text,
)
from .auth_helpers import (
    exchange_epic_code,
    exchange_epic_for_fab_session,
    exchange_gog_code,
    get_epic_fallback_credentials,
    steam_credentials_start,
    steam_poll_and_finalize,
    steam_qr_start,
    steam_submit_guard_code,
)

_LOGGER = logging.getLogger(__name__)
from .config_flow_base import BaseConfigFlow, BaseOptionsFlow
from .const import (
    ALL_STORES,
    CONF_ACCOUNTS,
    CONF_AUTO_CLAIM,
    CONF_BROWSERLESS_URL,
    CONF_CREDENTIALS,
    CONF_CRON_SCHEDULE,
    CONF_MIGRATED_FROM_ADDON,
    CONF_NOTIFY_SERVICE,
    CONF_SHOW_PANEL,
    CONF_STORES,
    DEFAULT_CRON_SCHEDULE,
    DOMAIN,
    STORE_EPIC,
    STORE_GOG,
    STORE_LABELS,
    STORE_PRIME,
    STORE_STEAM,
    STORE_UNREAL,
)
from .migration import detect_legacy_addon, stop_legacy_addon
from .stores import create_store_client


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


class GamesFreeConfigFlow(BaseConfigFlow, domain=DOMAIN):
    """Handle a config flow for GamesFree."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize flow state."""
        self._pending_data: dict[str, Any] = {}
        self._auth_queue: list[str] = []
        self._flow_state: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial setup step with automatic legacy add-on detection."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        session = async_get_clientsession(self.hass)
        addon_data = await detect_legacy_addon(session)

        errors: dict[str, str] = {}
        if user_input is not None:
            cron_expr = str(user_input.get(CONF_CRON_SCHEDULE, DEFAULT_CRON_SCHEDULE))
            if not croniter.is_valid(cron_expr):
                errors[CONF_CRON_SCHEDULE] = "invalid_cron"
            else:
                credentials: dict[str, Any] = {}
                migrated = False
                if addon_data.found:
                    migrated = True
                    if addon_data.epic_token or addon_data.epic_username:
                        credentials[STORE_EPIC] = {
                            "token": addon_data.epic_token,
                            "username": addon_data.epic_username,
                        }
                    if addon_data.running and addon_data.slug:
                        await stop_legacy_addon(session, addon_data.slug)

                stores = list(user_input.get(CONF_STORES, list(ALL_STORES)))
                self._pending_data = {
                    CONF_STORES: stores,
                    CONF_AUTO_CLAIM: user_input.get(CONF_AUTO_CLAIM, False),
                    CONF_CRON_SCHEDULE: cron_expr,
                    CONF_BROWSERLESS_URL: user_input.get(CONF_BROWSERLESS_URL, ""),
                    CONF_NOTIFY_SERVICE: user_input.get(CONF_NOTIFY_SERVICE, ""),
                    CONF_SHOW_PANEL: user_input.get(CONF_SHOW_PANEL, True),
                    CONF_CREDENTIALS: credentials,
                    CONF_MIGRATED_FROM_ADDON: migrated,
                }
                if user_input.get("configure_auth_now", False) and stores:
                    self._auth_queue = list(stores)
                    return await self.async_step_store_auth()
                return await self.async_finish_with_privacy(
                    title="GamesFree", data=self._pending_data
                )

        default_auto = addon_data.auto_claim if addon_data.found else False
        default_cron = (
            addon_data.cron_schedule if addon_data.found else DEFAULT_CRON_SCHEDULE
        )

        schema = vol.Schema(
            {
                vol.Required(CONF_STORES, default=list(ALL_STORES)): SelectSelector(
                    SelectSelectorConfig(
                        options=_store_options(),
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(CONF_AUTO_CLAIM, default=default_auto): bool,
                vol.Required(CONF_CRON_SCHEDULE, default=default_cron): str,
                vol.Optional(CONF_BROWSERLESS_URL, default=""): str,
                vol.Optional(CONF_NOTIFY_SERVICE, default=""): str,
                vol.Required(CONF_SHOW_PANEL, default=True): bool,
                vol.Required("configure_auth_now", default=False): bool,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "migration_status": (
                    f"Detected legacy add-on ({addon_data.slug}). Settings & session will be migrated automatically."
                    if addon_data.found
                    else "Select stores and schedule. You can sign in natively now or anytime later in Options / the GamesFree panel."
                )
            },
        )

    async def async_step_store_auth(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure authentication for each selected store sequentially."""
        if not self._auth_queue:
            return await self.async_finish_with_privacy(
                title="GamesFree", data=self._pending_data
            )
        store_id = self._auth_queue[0]
        errors: dict[str, str] = {}
        browserless_url = str(self._pending_data.get(CONF_BROWSERLESS_URL, ""))
        existing = self._pending_data.get(CONF_CREDENTIALS, {}).get(store_id, {})
        session = async_get_clientsession(self.hass)
        if store_id == STORE_STEAM and (
            not self._flow_state.get("steam_qr") or user_input is None
        ):
            try:
                self._flow_state["steam_qr"] = await steam_qr_start(session)
            except Exception as err:
                _LOGGER.warning("Steam QR start failed in config flow: %s", err)
                self._flow_state["steam_qr"] = {}

        if user_input is not None:
            epic_fb = self._pending_data.get(CONF_CREDENTIALS, {}).get(STORE_EPIC, {})
            creds, err_key = await _resolve_native_auth(
                self.hass, store_id, user_input, self._flow_state, epic_fb
            )
            if err_key:
                errors["base"] = err_key
            elif creds:
                client = create_store_client(
                    store_id=store_id,
                    session=session,
                    credentials=creds,
                    browserless_url=browserless_url,
                )
                if not await client.validate_auth():
                    errors["base"] = "invalid_auth"
                else:
                    self._pending_data.setdefault(CONF_CREDENTIALS, {})[store_id] = (
                        creds
                    )
            if not errors:
                self._flow_state.clear()
                self._auth_queue.pop(0)
                if not self._auth_queue:
                    return await self.async_finish_with_privacy(
                        title="GamesFree", data=self._pending_data
                    )
                return await self.async_step_store_auth()

        qr_state = self._flow_state.get("steam_qr") or {}
        qr_uri = qr_state.get("qr_svg_data_uri", "")
        qr_image_url = qr_state.get("qr_image_url", "")
        return self.async_show_form(
            step_id=f"auth_{store_id}",
            data_schema=_auth_schema(store_id, existing, browserless_url),
            errors=errors,
            description_placeholders={
                "auth_guide": _auth_guide_text(
                    store_id,
                    browserless_url,
                    qr_uri=qr_uri,
                    qr_image_url=qr_image_url,
                )
            },
        )

    async def async_step_auth_epic(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle Epic auth step alias."""
        return await self.async_step_store_auth(user_input)

    async def async_step_auth_prime(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle Prime auth step alias."""
        return await self.async_step_store_auth(user_input)

    async def async_step_auth_gog(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle GOG auth step alias."""
        return await self.async_step_store_auth(user_input)

    async def async_step_auth_steam(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle Steam auth step alias."""
        return await self.async_step_store_auth(user_input)

    async def async_step_auth_unreal(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle Unreal auth step alias."""
        return await self.async_step_store_auth(user_input)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return GamesFreeOptionsFlow()


class GamesFreeOptionsFlow(BaseOptionsFlow):
    """Handle GamesFree options with menu for general settings and store logins."""

    def __init__(self) -> None:
        """Initialize options flow state."""
        self._flow_state: dict[str, Any] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show options menu."""
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "general",
                "auth_epic",
                "auth_prime",
                "auth_gog",
                "auth_steam",
                "auth_unreal",
            ],
        )

    async def async_step_general(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage general schedule, stores, and Browserless options."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            cron_expr = str(user_input.get(CONF_CRON_SCHEDULE, DEFAULT_CRON_SCHEDULE))
            if not croniter.is_valid(cron_expr):
                errors[CONF_CRON_SCHEDULE] = "invalid_cron"
            else:
                merged = {**self.config_entry.options, **user_input}
                return self.async_create_entry(title="", data=merged)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_STORES, default=current.get(CONF_STORES, list(ALL_STORES))
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=_store_options(),
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(
                    CONF_AUTO_CLAIM, default=current.get(CONF_AUTO_CLAIM, False)
                ): bool,
                vol.Required(
                    CONF_CRON_SCHEDULE,
                    default=current.get(CONF_CRON_SCHEDULE, DEFAULT_CRON_SCHEDULE),
                ): str,
                vol.Optional(
                    CONF_BROWSERLESS_URL,
                    default=current.get(CONF_BROWSERLESS_URL, ""),
                ): str,
                vol.Optional(
                    CONF_NOTIFY_SERVICE,
                    default=current.get(CONF_NOTIFY_SERVICE, ""),
                ): str,
                vol.Required(
                    CONF_SHOW_PANEL, default=current.get(CONF_SHOW_PANEL, True)
                ): bool,
            }
        )
        return self.async_show_form(
            step_id="general", data_schema=schema, errors=errors
        )

    async def _handle_store_auth(
        self, store_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Step 1: pick login method and account metadata."""
        current = {**self.config_entry.data, **self.config_entry.options}
        browserless_url = str(current.get(CONF_BROWSERLESS_URL, ""))
        if user_input is not None:
            method = str(
                user_input.get("auth_method")
                or _default_auth_method(store_id, browserless_url)
            ).strip()
            if method == "disabled":
                return self.async_show_form(
                    step_id=f"auth_{store_id}",
                    data_schema=_auth_method_picker_schema(store_id, browserless_url),
                    errors={"base": "browserless_required"},
                    description_placeholders={
                        "auth_guide": _auth_guide_text(store_id, browserless_url)
                    },
                )
            self._flow_state = {
                "store_id": store_id,
                "method": method,
                "account_id": str(user_input.get("account_id") or "default").strip()
                or "default",
                "account_label": str(
                    user_input.get("account_label") or "Primary"
                ).strip(),
                "auto_claim": bool(user_input.get("auto_claim", False)),
            }
            return await self.async_step_auth_submit()

        return self.async_show_form(
            step_id=f"auth_{store_id}",
            data_schema=_auth_method_picker_schema(store_id, browserless_url),
            description_placeholders={
                "auth_guide": _auth_guide_text(store_id, browserless_url)
            },
        )

    async def async_step_auth_submit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 2: render only the inputs required for the selected login method."""
        store_id = str(self._flow_state.get("store_id") or STORE_EPIC)
        method = str(self._flow_state.get("method") or _default_auth_method(store_id))
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}
        all_creds = dict(current.get(CONF_CREDENTIALS) or {})
        existing = dict(all_creds.get(store_id) or {})
        raw_accounts = dict(current.get(CONF_ACCOUNTS) or {})
        store_accounts = list(raw_accounts.get(store_id) or [])
        browserless_url = str(current.get(CONF_BROWSERLESS_URL, ""))
        session = async_get_clientsession(self.hass)

        if (
            store_id == STORE_STEAM
            and method == "qr"
            and not self._flow_state.get("steam_qr")
        ):
            try:
                self._flow_state["steam_qr"] = await steam_qr_start(session)
            except Exception as err:
                _LOGGER.warning("Steam QR start failed in options flow: %s", err)
                self._flow_state["steam_qr"] = {}

        if user_input is not None:
            merged_input = {**user_input, "auth_method": method}
            account_id = (
                str(self._flow_state.get("account_id") or "default").strip()
                or "default"
            )
            account_label = str(
                self._flow_state.get("account_label") or account_id
            ).strip()
            auto_claim = bool(self._flow_state.get("auto_claim", False))
            coord = (self.hass.data.get(DOMAIN) or {}).get(self.config_entry.entry_id)
            epic_fb = (
                coord.auth_store.get_primary_credentials(STORE_EPIC)
                if coord is not None
                else get_epic_fallback_credentials(self.config_entry)
            )
            creds, err_key = await _resolve_native_auth(
                self.hass, store_id, merged_input, self._flow_state, epic_fb
            )
            if err_key:
                errors["base"] = err_key
            elif creds:
                client = create_store_client(
                    store_id=store_id,
                    session=session,
                    credentials=creds,
                    browserless_url=browserless_url,
                )
                if not await client.validate_auth():
                    errors["base"] = "invalid_auth"
                    _LOGGER.warning(
                        "Auth validation failed for %s: %s",
                        store_id,
                        client.last_error,
                    )
            if not errors:
                self._flow_state.clear()
                creds.pop("_refreshed", None)
                if coord is not None:
                    await coord.async_upsert_account(
                        store_id,
                        account_id,
                        account_label,
                        creds,
                        auto_claim=auto_claim,
                        prevalidated=bool(creds),
                    )
                    return self.async_create_entry(
                        title="", data=dict(self.config_entry.options)
                    )
                if account_id == "default" or store_id not in all_creds:
                    all_creds[store_id] = creds
                new_acct = {
                    "id": account_id,
                    "label": account_label,
                    "auto_claim": auto_claim,
                    "credentials": creds,
                }
                updated_list = [
                    a
                    for a in store_accounts
                    if isinstance(a, dict) and a.get("id") != account_id
                ]
                if creds or account_id == "default":
                    updated_list.append(new_acct)
                raw_accounts[store_id] = updated_list
                merged = {
                    **self.config_entry.options,
                    CONF_CREDENTIALS: all_creds,
                    CONF_ACCOUNTS: raw_accounts,
                }
                return self.async_create_entry(title="", data=merged)

        need_guard = bool(self._flow_state.get("steam_cred"))
        qr_state = self._flow_state.get("steam_qr") or {}
        qr_uri = qr_state.get("qr_svg_data_uri", "")
        qr_image_url = qr_state.get("qr_image_url", "")
        return self.async_show_form(
            step_id="auth_submit",
            data_schema=_auth_schema(
                store_id,
                existing,
                browserless_url,
                method=method,
                need_guard=need_guard,
            ),
            errors=errors,
            description_placeholders={
                "auth_guide": _auth_guide_text(
                    store_id,
                    browserless_url,
                    qr_uri=qr_uri,
                    method=method,
                    qr_image_url=qr_image_url,
                )
            },
        )

    async def async_step_auth_epic(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure Epic Games Store login."""
        return await self._handle_store_auth(STORE_EPIC, user_input)

    async def async_step_auth_prime(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure Amazon Prime Gaming login."""
        return await self._handle_store_auth(STORE_PRIME, user_input)

    async def async_step_auth_gog(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure GOG login."""
        return await self._handle_store_auth(STORE_GOG, user_input)

    async def async_step_auth_steam(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure Steam login."""
        return await self._handle_store_auth(STORE_STEAM, user_input)

    async def async_step_auth_unreal(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure Unreal Engine / Fab login."""
        return await self._handle_store_auth(STORE_UNREAL, user_input)
