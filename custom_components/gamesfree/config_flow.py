"""Config flow for GamesFree integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from croniter import croniter
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    ALL_STORES,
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
    STORE_LABELS,
)
from .migration import detect_legacy_addon, stop_legacy_addon


def _store_options() -> list[SelectOptionDict]:
    return [
        SelectOptionDict(value=store_id, label=STORE_LABELS[store_id])
        for store_id in ALL_STORES
    ]


class GamesFreeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for GamesFree."""

    VERSION = 1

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
                        credentials["epic"] = {
                            "token": addon_data.epic_token,
                            "username": addon_data.epic_username,
                        }
                    if addon_data.running and addon_data.slug:
                        await stop_legacy_addon(session, addon_data.slug)

                data = {
                    CONF_STORES: user_input.get(CONF_STORES, list(ALL_STORES)),
                    CONF_AUTO_CLAIM: user_input.get(CONF_AUTO_CLAIM, True),
                    CONF_CRON_SCHEDULE: cron_expr,
                    CONF_BROWSERLESS_URL: user_input.get(CONF_BROWSERLESS_URL, ""),
                    CONF_NOTIFY_SERVICE: user_input.get(CONF_NOTIFY_SERVICE, ""),
                    CONF_SHOW_PANEL: user_input.get(CONF_SHOW_PANEL, True),
                    CONF_CREDENTIALS: credentials,
                    CONF_MIGRATED_FROM_ADDON: migrated,
                }
                return self.async_create_entry(title="GamesFree", data=data)

        default_auto = addon_data.auto_claim if addon_data.found else True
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
                    else "Configure stores and schedule. Store cookies/tokens can be added in the GamesFree panel."
                )
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return GamesFreeOptionsFlow()


class GamesFreeOptionsFlow(OptionsFlow):
    """Handle GamesFree options."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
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
                    CONF_AUTO_CLAIM, default=current.get(CONF_AUTO_CLAIM, True)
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
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
