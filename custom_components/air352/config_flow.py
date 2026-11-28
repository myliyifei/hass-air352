import logging

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_USERNAME, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.helpers import selector

from .api import Air352ApiClient, Air352AuthError, Air352ConnectionError
from .const import (
    DOMAIN, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, MIN_SCAN_INTERVAL, MAX_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


class Air352ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Air352OptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            session = aiohttp.ClientSession()
            try:
                api = Air352ApiClient(session, user_input[CONF_USERNAME], user_input[CONF_PASSWORD])
                await api.authenticate()
                devices = await api.get_device_list()
            except Air352AuthError:
                errors["base"] = "invalid_auth"
            except (Air352ConnectionError, Exception) as e:
                _LOGGER.exception("Connection error: %s", e)
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(user_input[CONF_USERNAME])
                self._abort_if_unique_id_configured()
                title = f"352 ({user_input[CONF_USERNAME]}) - {len(devices)} devices"
                return self.async_create_entry(title=title, data=user_input)
            finally:
                await session.close()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_USERNAME): str,
                vol.Required(CONF_PASSWORD): str,
            }),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        errors = {}
        if user_input is not None:
            entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
            session = aiohttp.ClientSession()
            try:
                api = Air352ApiClient(session, entry.data[CONF_USERNAME], user_input[CONF_PASSWORD])
                await api.authenticate()
            except Air352AuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                errors["base"] = "cannot_connect"
            else:
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
                )
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
            finally:
                await session.close()

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            errors=errors,
        )


class Air352OptionsFlow(config_entries.OptionsFlow):
    """Polling interval. Updates reload the entry (see __init__.py)."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            # NumberSelector yields a float; store whole seconds.
            return self.async_create_entry(
                data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])}
            )

        current = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(CONF_SCAN_INTERVAL, default=current): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL, step=1,
                        unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX,
                    )
                ),
            }),
        )
