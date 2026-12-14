"""Config flow for GamesFree integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from croniter import croniter
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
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


def _auth_method_options(store_id: str) -> list[SelectOptionDict]:
    if store_id == STORE_STEAM:
        return [
            SelectOptionDict(value="steam_online", label="Official HA Steam Integration (auto-import)"),
            SelectOptionDict(value="api_key", label="Steam Web API Key + Steam64 ID"),
            SelectOptionDict(value="cookie", label="Cookie Header (steamLoginSecure + sessionid)"),
        ]
    if store_id == STORE_EPIC:
        return [
            SelectOptionDict(value="cookie", label="Cookie Header (EPIC_SSO=...)"),
            SelectOptionDict(value="token", label="EPIC_SSO / Bearer Token"),
            SelectOptionDict(value="credentials", label="Email + Password + 2FA (Browserless)"),
        ]
    return [
        SelectOptionDict(value="cookie", label="Cookie Header"),
        SelectOptionDict(value="token", label="Session / Auth Token (gog-al / session-id)"),
        SelectOptionDict(value="credentials", label="Email + Password + 2FA (Browserless)"),
    ]


def _normalize_auth_input(
    hass: HomeAssistant, store_id: str, user_input: dict[str, Any]
) -> dict[str, Any]:
    """Build normalized credentials dict from any selected auth method."""
    method = str(user_input.get("auth_method") or "").strip()
    cookie = str(user_input.get("cookie", "")).strip()
    token = str(user_input.get("token", "")).strip()
    api_key = str(user_input.get("api_key", "")).strip()
    steam_id = str(user_input.get("steam_id", "")).strip()
    email = str(user_input.get("email", "")).strip()
    password = str(user_input.get("password", "")).strip()
    otp = str(user_input.get("otp", "")).strip()

    if store_id == STORE_STEAM and method == "steam_online":
        for se in hass.config_entries.async_entries("steam_online"):
            se_data = {**se.data, **se.options}
            se_key = str(se_data.get("api_key", "")).strip()
            accts = se_data.get("accounts") or {}
            se_id = (
                next(iter(accts.keys()), "")
                if isinstance(accts, dict)
                else (str(accts[0]) if isinstance(accts, list) and accts else "")
            )
            if se_key and se_id:
                api_key, steam_id = se_key, str(se_id)
                break

    if token and not cookie and store_id != STORE_EPIC:
        if store_id == STORE_GOG and "=" not in token:
            cookie = f"gog-al={token}"
        elif store_id == STORE_PRIME and "=" not in token:
            cookie = f"session-id={token}"
        elif store_id == STORE_STEAM and "=" not in token:
            cookie = f"steamLoginSecure={token}"
        else:
            cookie = token

    creds: dict[str, Any] = {}
    if cookie:
        creds["cookie"] = cookie
    if token:
        creds["token"] = token
    if api_key:
        creds["api_key"] = api_key
    if steam_id:
        creds["steam_id"] = steam_id
    if email:
        creds["email"] = email
        creds["username"] = email
    if password:
        creds["password"] = password
    if otp:
        creds["otp"] = otp
    return creds


def _auth_schema(store_id: str, existing: dict[str, Any]) -> vol.Schema:
    default_method = (
        "api_key"
        if store_id == STORE_STEAM and existing.get("api_key")
        else ("token" if existing.get("token") and not existing.get("cookie") else "cookie")
    )
    fields: dict[Any, Any] = {
        vol.Required("auth_method", default=default_method): SelectSelector(
            SelectSelectorConfig(
                options=_auth_method_options(store_id),
                mode=SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Optional("cookie", default=str(existing.get("cookie", ""))): TextSelector(
            TextSelectorConfig(multiline=True)
        ),
        vol.Optional("token", default=str(existing.get("token", ""))): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
    if store_id == STORE_STEAM:
        fields[vol.Optional("api_key", default=str(existing.get("api_key", "")))] = (
            TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
        )
        fields[vol.Optional("steam_id", default=str(existing.get("steam_id", "")))] = str
    fields[vol.Optional("email", default=str(existing.get("email", "")))] = str
    fields[vol.Optional("password", default="")] = TextSelector(
        TextSelectorConfig(type=TextSelectorType.PASSWORD)
    )
    fields[vol.Optional("otp", default="")] = str
    return vol.Schema(fields)


class GamesFreeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for GamesFree."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize flow state."""
        self._pending_data: dict[str, Any] = {}
        self._auth_queue: list[str] = []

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
                return self.async_create_entry(title="GamesFree", data=self._pending_data)

        default_auto = addon_data.auto_claim if addon_data.found else False
        default_cron = addon_data.cron_schedule if addon_data.found else DEFAULT_CRON_SCHEDULE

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
                    else "Select stores and schedule. You can enter store cookies/tokens now or anytime later in Options / the GamesFree panel."
                )
            },
        )

    async def async_step_store_auth(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure authentication for each selected store sequentially."""
        if not self._auth_queue:
            return self.async_create_entry(title="GamesFree", data=self._pending_data)

        store_id = self._auth_queue[0]
        errors: dict[str, str] = {}
        existing = self._pending_data.get(CONF_CREDENTIALS, {}).get(store_id, {})

        if user_input is not None:
            creds = _normalize_auth_input(self.hass, store_id, user_input)
            if creds:
                session = async_get_clientsession(self.hass)
                client = create_store_client(
                    store_id=store_id,
                    session=session,
                    credentials=creds,
                    browserless_url=self._pending_data.get(CONF_BROWSERLESS_URL, ""),
                )
                if not await client.validate_auth():
                    errors["base"] = "invalid_auth"
                else:
                    self._pending_data.setdefault(CONF_CREDENTIALS, {})[store_id] = creds
            if not errors:
                self._auth_queue.pop(0)
                if not self._auth_queue:
                    return self.async_create_entry(
                        title="GamesFree", data=self._pending_data
                    )
                return await self.async_step_store_auth()

        return self.async_show_form(
            step_id=f"auth_{store_id}",
            data_schema=_auth_schema(store_id, existing),
            errors=errors,
        )

    async def async_step_auth_epic(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle Epic auth step alias."""
        return await self.async_step_store_auth(user_input)

    async def async_step_auth_prime(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle Prime auth step alias."""
        return await self.async_step_store_auth(user_input)

    async def async_step_auth_gog(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle GOG auth step alias."""
        return await self.async_step_store_auth(user_input)

    async def async_step_auth_steam(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle Steam auth step alias."""
        return await self.async_step_store_auth(user_input)

    async def async_step_auth_unreal(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle Unreal auth step alias."""
        return await self.async_step_store_auth(user_input)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return GamesFreeOptionsFlow()


class GamesFreeOptionsFlow(OptionsFlow):
    """Handle GamesFree options with menu for general settings and store logins."""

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
        return self.async_show_form(step_id="general", data_schema=schema, errors=errors)

    async def _handle_store_auth(
        self, store_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}
        all_creds = dict(current.get(CONF_CREDENTIALS) or {})
        existing = dict(all_creds.get(store_id) or {})
        raw_accounts = dict(current.get(CONF_ACCOUNTS) or {})
        store_accounts = list(raw_accounts.get(store_id) or [])

        if user_input is not None:
            account_id = str(user_input.get("account_id") or "default").strip() or "default"
            account_label = str(user_input.get("account_label") or account_id).strip()
            auto_claim = bool(user_input.get("auto_claim", False))
            creds = _normalize_auth_input(self.hass, store_id, user_input)
            if creds:
                session = async_get_clientsession(self.hass)
                client = create_store_client(
                    store_id=store_id,
                    session=session,
                    credentials=creds,
                    browserless_url=str(current.get(CONF_BROWSERLESS_URL, "")),
                )
                if not await client.validate_auth():
                    errors["base"] = "invalid_auth"
            if not errors:
                if account_id == "default" or store_id not in all_creds:
                    all_creds[store_id] = creds
                new_acct = {
                    "id": account_id,
                    "label": account_label,
                    "auto_claim": auto_claim,
                    "credentials": creds,
                }
                updated_list = [
                    a for a in store_accounts if isinstance(a, dict) and a.get("id") != account_id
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

        base_schema = _auth_schema(store_id, existing)
        schema = vol.Schema(
            {
                vol.Optional("account_id", default="default"): str,
                vol.Optional("account_label", default="Primary"): str,
                vol.Required("auto_claim", default=False): bool,
                **base_schema.schema,
            }
        )
        return self.async_show_form(
            step_id=f"auth_{store_id}",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_auth_epic(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Configure Epic Games Store login."""
        return await self._handle_store_auth(STORE_EPIC, user_input)

    async def async_step_auth_prime(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Configure Amazon Prime Gaming login."""
        return await self._handle_store_auth(STORE_PRIME, user_input)

    async def async_step_auth_gog(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Configure GOG login."""
        return await self._handle_store_auth(STORE_GOG, user_input)

    async def async_step_auth_steam(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Configure Steam login."""
        return await self._handle_store_auth(STORE_STEAM, user_input)

    async def async_step_auth_unreal(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Configure Unreal Engine / Fab login."""
        return await self._handle_store_auth(STORE_UNREAL, user_input)
