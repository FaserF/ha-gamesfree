"""Config flow for GamesFree integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from croniter import croniter
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from ..auth_guides import get_epic_fallback_credentials
from ..auth_helpers import (
    auth_guide_text as _auth_guide_text,
)
from ..auth_helpers import (
    steam_qr_start,
)
from ..config_flow_base import BaseOptionsFlow
from ..const import (
    ALL_STORES,
    CONF_ACCOUNTS,
    CONF_AUTO_CLAIM,
    CONF_BROWSERLESS_URL,
    CONF_CREDENTIALS,
    CONF_CRON_SCHEDULE,
    CONF_NOTIFY_SERVICE,
    CONF_SHOW_PANEL,
    CONF_STORES,
    DEFAULT_CRON_SCHEDULE,
    DOMAIN,
    STORE_EPIC,
    STORE_GOG,
    STORE_PRIME,
    STORE_STEAM,
    STORE_UNREAL,
)
from ..stores import create_store_client
from .auth_schemas import (
    _auth_method_picker_schema,
    _auth_schema,
    _default_auth_method,
    _resolve_native_auth,
    _store_options,
)

_LOGGER = logging.getLogger(__name__)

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
