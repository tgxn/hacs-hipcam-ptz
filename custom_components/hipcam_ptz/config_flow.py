"""Config + options flow for Hipcam PTZ."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import make_api
from .api import HipcamAuthError, HipcamError
from .const import (
    CONF_NUDGE_MS,
    CONF_SPEED,
    DEFAULT_NUDGE_MS,
    DEFAULT_SPEED,
    DOMAIN,
)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): TextSelector(),
        vol.Required(CONF_USERNAME, default="admin"): TextSelector(),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SPEED, default=DEFAULT_SPEED): NumberSelector(
            NumberSelectorConfig(min=1, max=63, step=1, mode=NumberSelectorMode.SLIDER)
        ),
        vol.Required(CONF_NUDGE_MS, default=DEFAULT_NUDGE_MS): NumberSelector(
            NumberSelectorConfig(
                min=50, max=5000, step=50, unit_of_measurement="ms",
                mode=NumberSelectorMode.BOX,
            )
        ),
    }
)

DEFAULT_OPTIONS = {
    CONF_SPEED: DEFAULT_SPEED,
    CONF_NUDGE_MS: DEFAULT_NUDGE_MS,
}


class HipcamConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a camera."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_HOST] = user_input[CONF_HOST].strip().removeprefix("http://").rstrip("/")
            self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})
            try:
                await make_api(self.hass, user_input).motor_info()
            except HipcamAuthError:
                errors["base"] = "invalid_auth"
            except HipcamError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title=f"PTZ camera {user_input[CONF_HOST]}",
                    data=user_input,
                    options=DEFAULT_OPTIONS,
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change host / credentials."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_HOST] = user_input[CONF_HOST].strip().removeprefix("http://").rstrip("/")
            try:
                await make_api(self.hass, user_input).motor_info()
            except HipcamAuthError:
                errors["base"] = "invalid_auth"
            except HipcamError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return HipcamOptionsFlow()


class HipcamOptionsFlow(OptionsFlow):
    """Speed and nudge length."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                data={
                    CONF_SPEED: int(user_input[CONF_SPEED]),
                    CONF_NUDGE_MS: int(user_input[CONF_NUDGE_MS]),
                }
            )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, {**DEFAULT_OPTIONS, **self.config_entry.options}
            ),
        )
