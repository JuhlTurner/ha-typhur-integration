"""Config flow for the Typhur integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD

from .api import TyphurApiClient, TyphurAuthError, TyphurConnectionError
from .const import (
    CONF_COUNTRY,
    CONF_REGION,
    DOMAIN,
    REGION_EU,
    REGION_US,
)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): str,
        vol.Required(CONF_REGION, default=REGION_EU): vol.In({REGION_EU: "Europe", REGION_US: "US / Americas / Oceania"}),
        vol.Optional(CONF_COUNTRY): str,
    }
)


class TyphurConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Typhur."""

    VERSION = 1

    async def _async_validate(
        self, email: str, password: str, region: str, country: str | None
    ) -> list[dict[str, Any]]:
        """Validate credentials against the Typhur cloud and return devices."""
        client = TyphurApiClient(self.hass, email, password, region, country)
        try:
            await client.async_login()
            return await client.async_get_devices()
        finally:
            await client.async_close()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input[CONF_EMAIL].strip()
            await self.async_set_unique_id(email.lower())
            self._abort_if_unique_id_configured()
            try:
                devices = await self._async_validate(
                    email,
                    user_input[CONF_PASSWORD],
                    user_input[CONF_REGION],
                    (user_input.get(CONF_COUNTRY) or "").strip() or None,
                )
            except TyphurAuthError:
                errors["base"] = "invalid_auth"
            except TyphurConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=email,
                    data={
                        CONF_EMAIL: email,
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_REGION: user_input[CONF_REGION],
                        CONF_COUNTRY: (user_input.get(CONF_COUNTRY) or "").strip(),
                    },
                    options={"device_count": len(devices)},
                )
        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Handle re-authentication when credentials stop working."""
        self._reauth_entry = self._get_reauth_entry()
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for updated credentials."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                await self._async_validate(
                    self._reauth_entry.data[CONF_EMAIL],
                    user_input[CONF_PASSWORD],
                    self._reauth_entry.data[CONF_REGION],
                    self._reauth_entry.data.get(CONF_COUNTRY) or None,
                )
            except TyphurAuthError:
                errors["base"] = "invalid_auth"
            except TyphurConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    self._reauth_entry,
                    data={**self._reauth_entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]},
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            errors=errors,
        )
