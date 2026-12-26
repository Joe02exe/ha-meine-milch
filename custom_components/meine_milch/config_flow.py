"""Config flow: phone number, then SMS code."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_CODE, CONF_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import MilkApiError, MilkClient, MilkConnectionError
from .const import CONF_PHONE_NUMBER, DOMAIN, LOGGER


class MilkConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle setup and re-authentication."""

    VERSION = 1

    _client: MilkClient
    _phone_number: str = ""

    async def _request_code(self) -> dict[str, str]:
        """Send the SMS and return form errors."""
        self._client = MilkClient(async_get_clientsession(self.hass))
        try:
            await self._client.request_code(self._phone_number)
        except MilkConnectionError:
            return {"base": "cannot_connect"}
        except MilkApiError as err:
            LOGGER.debug("Requesting a code failed: %s", err)
            return {"base": "phone_not_accepted"}
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the phone number."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._phone_number = user_input[CONF_PHONE_NUMBER].strip()
            errors = await self._request_code()
            if not errors:
                return await self.async_step_code()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_PHONE_NUMBER, default=self._phone_number): str}
            ),
            errors=errors,
        )

    async def async_step_code(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the SMS code and finish."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                token = await self._client.log_in(
                    self._phone_number, user_input[CONF_CODE].strip()
                )
                member = await self._client.get_member()
            except MilkConnectionError:
                errors["base"] = "cannot_connect"
            except MilkApiError as err:
                LOGGER.debug("Login failed: %s", err)
                errors["base"] = "invalid_code"
            else:
                await self.async_set_unique_id(member.id)
                data = {CONF_PHONE_NUMBER: self._phone_number, CONF_TOKEN: token}
                if self.source == SOURCE_REAUTH:
                    self._abort_if_unique_id_mismatch(reason="wrong_account")
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data=data
                    )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=member.farm_name or member.dairy_name or "Meine Milch",
                    data=data,
                )
        return self.async_show_form(
            step_id="code",
            data_schema=vol.Schema({vol.Required(CONF_CODE): str}),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start re-authentication."""
        self._phone_number = entry_data[CONF_PHONE_NUMBER]
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Only send an SMS once the user is actually there."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await self._request_code()
            if not errors:
                return await self.async_step_code()
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema({}), errors=errors
        )
