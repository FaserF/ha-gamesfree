"""Re-authentication flow mixin for GamesFree integration."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from ..auth_helpers import auth_guide_text as _auth_guide_text
from ..auth_helpers import steam_qr_start
from ..const import (
    ALL_STORES,
    CONF_ACCOUNTS,
    CONF_BROWSERLESS_URL,
    CONF_CREDENTIALS,
    CONF_STORES,
    DOMAIN,
    STORE_EPIC,
    STORE_LABELS,
    STORE_STEAM,
)
from ..repairs import clear_auth_expired_issue
from ..stores import create_store_client

_LOGGER = logging.getLogger(__name__)


class GamesFreeReauthMixin:
    """Mixin adding native HA reauth steps to GamesFreeConfigFlow."""

    _reauth_entry: ConfigEntry | None = None
    _reauth_store: str = ""
    _flow_state: dict[str, Any]
    hass: Any
    context: dict[str, Any]

    def _resolve_reauth_entry(self) -> ConfigEntry | None:
        """Return the config entry being re-authenticated."""
        if self._reauth_entry is not None:
            return self._reauth_entry
        getter = getattr(self, "_get_reauth_entry", None)
        if callable(getter):
            try:
                entry = getter()
                if entry is not None:
                    self._reauth_entry = entry
                    return entry
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Falling back to context entry_id for reauth lookup")
        entry_id = str(self.context.get("entry_id") or "")
        if entry_id:
            entry = self.hass.config_entries.async_get_entry(entry_id)
            if entry is not None:
                self._reauth_entry = entry
                return entry
        entries = self.hass.config_entries.async_entries(DOMAIN)
        if entries:
            self._reauth_entry = entries[0]
            return entries[0]
        return None

    def _enabled_stores_for_entry(self, entry: ConfigEntry | None) -> list[str]:
        if entry is None:
            return list(ALL_STORES)
        configured = entry.data.get(CONF_STORES)
        if isinstance(configured, list):
            valid = [str(s) for s in configured if s in ALL_STORES]
            if valid:
                return valid
        return list(ALL_STORES)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle re-authentication initiated by a repair issue or HA UI."""
        self._reauth_entry = self._resolve_reauth_entry()
        store_id = str(
            entry_data.get("store_id") or self.context.get("store_id") or ""
        ).strip()
        if store_id in ALL_STORES:
            self._reauth_store = store_id
            return await self.async_step_reauth_auth()
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user choose which store account to re-authenticate."""
        entry = self._resolve_reauth_entry()
        stores = self._enabled_stores_for_entry(entry)
        if user_input is not None:
            selected = str(user_input.get("store_id") or "").strip()
            if selected in ALL_STORES:
                self._reauth_store = selected
                return await self.async_step_reauth_auth()
        options = [
            SelectOptionDict(value=s, label=STORE_LABELS.get(s, s)) for s in stores
        ]
        schema = vol.Schema(
            {
                vol.Required("store_id", default=stores[0]): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id="reauth_confirm",
            data_schema=schema,
        )

    async def async_step_reauth_auth(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect and validate updated credentials for the selected store."""
        from ..config_flow import _auth_schema, _resolve_native_auth  # noqa: PLC0415

        entry = self._resolve_reauth_entry()
        if entry is None:
            return self.async_abort(reason="unknown")  # type: ignore[attr-defined]

        store_id = self._reauth_store or self._enabled_stores_for_entry(entry)[0]
        browserless_url = str(entry.data.get(CONF_BROWSERLESS_URL, ""))
        existing = (
            (entry.options.get(CONF_CREDENTIALS) or {}).get(store_id)
            or (entry.data.get(CONF_CREDENTIALS) or {}).get(store_id)
            or {}
        )
        session = async_get_clientsession(self.hass)
        if store_id == STORE_STEAM and (
            not self._flow_state.get("steam_qr") or user_input is None
        ):
            try:
                self._flow_state["steam_qr"] = await steam_qr_start(session)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Steam QR start failed in reauth flow: %s", err)
                self._flow_state["steam_qr"] = {}

        errors: dict[str, str] = {}
        if user_input is not None:
            coord = (self.hass.data.get(DOMAIN) or {}).get(entry.entry_id)
            epic_fb = (
                coord.auth_store.get_primary_credentials(STORE_EPIC)
                if coord is not None
                else (
                    (entry.options.get(CONF_CREDENTIALS) or {}).get(STORE_EPIC)
                    or (entry.data.get(CONF_CREDENTIALS) or {}).get(STORE_EPIC)
                    or {}
                )
            )
            creds, err_key = await _resolve_native_auth(
                self.hass, store_id, user_input, self._flow_state, epic_fb
            )
            if err_key:
                errors["base"] = err_key
            elif not creds:
                errors["base"] = "invalid_auth"
            else:
                client = create_store_client(
                    store_id=store_id,
                    session=session,
                    credentials=creds,
                    browserless_url=browserless_url,
                )
                if not await client.validate_auth():
                    errors["base"] = "invalid_auth"
                    _LOGGER.warning(
                        "Re-auth validation failed for %s: %s",
                        store_id,
                        client.last_error,
                    )
                else:
                    creds.pop("_refreshed", None)
                    await self._persist_reauth_credentials(
                        entry, coord, store_id, creds
                    )
                    self._flow_state.clear()
                    clear_auth_expired_issue(self.hass, entry.entry_id, store_id)
                    if coord is not None:
                        await coord.async_request_refresh()
                    return self.async_abort(reason="reauth_successful")  # type: ignore[attr-defined]

        qr_state = self._flow_state.get("steam_qr") or {}
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id="reauth_auth",
            data_schema=_auth_schema(store_id, existing, browserless_url),
            errors=errors,
            description_placeholders={
                "store": STORE_LABELS.get(store_id, store_id),
                "auth_guide": _auth_guide_text(
                    store_id,
                    browserless_url,
                    qr_uri=qr_state.get("qr_svg_data_uri", ""),
                    qr_image_url=qr_state.get("qr_image_url", ""),
                ),
            },
        )

    async def _persist_reauth_credentials(
        self,
        entry: ConfigEntry,
        coord: Any,
        store_id: str,
        creds: dict[str, Any],
    ) -> None:
        """Persist validated credentials via coordinator or config entry options."""
        if coord is not None:
            await coord.async_upsert_account(
                store_id,
                "default",
                "Primary",
                creds,
                auto_claim=coord.is_account_auto_claim(store_id, "default"),
                prevalidated=True,
            )
            return
        new_options = dict(entry.options or {})
        all_creds = dict(new_options.get(CONF_CREDENTIALS) or {})
        all_creds[store_id] = creds
        raw_accounts = dict(new_options.get(CONF_ACCOUNTS) or {})
        store_accounts = list(raw_accounts.get(store_id) or [])
        updated_list = [
            a
            for a in store_accounts
            if isinstance(a, dict) and a.get("id") != "default"
        ]
        updated_list.append(
            {
                "id": "default",
                "label": "Primary",
                "auto_claim": bool(entry.data.get("auto_claim", False)),
                "credentials": creds,
            }
        )
        raw_accounts[store_id] = updated_list
        new_options[CONF_CREDENTIALS] = all_creds
        new_options[CONF_ACCOUNTS] = raw_accounts
        self.hass.config_entries.async_update_entry(entry, options=new_options)
