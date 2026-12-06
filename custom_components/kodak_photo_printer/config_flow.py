from bleak.exc import BleakError
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.core import callback
from homeassistant.helpers.selector import NumberSelector, NumberSelectorConfig, NumberSelectorMode
from .connection import UnsupportedPrinter, printer_connection, read_identity, read_status
from .const import CONF_POLL_MINUTES, DEFAULT_POLL_MINUTES, DOMAIN


class KodakFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return KodakOptionsFlow()

    async def async_step_bluetooth(self, discovery_info):
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        self.address = discovery_info.address
        self.name = discovery_info.name
        self.context["title_placeholders"] = {"name": self.name}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                async with printer_connection(self.hass, self.address) as client:
                    await read_status(client)
                    await read_identity(client)
            except UnsupportedPrinter:
                return self.async_abort(reason="unsupported_model")
            except (TimeoutError, OSError, ValueError, RuntimeError, BleakError):
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title=self.name, data={"address": self.address})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}), errors=errors,
                                    description_placeholders={"name": self.name})

    async def async_step_user(self, user_input=None):
        if user_input:
            info = bluetooth.async_last_service_info(self.hass, user_input["address"], connectable=True)
            if info and info.name and info.name.startswith("Kodak Instant-"):
                return await self.async_step_bluetooth(info)
        choices = {i.address: i.name for i in bluetooth.async_discovered_service_info(self.hass, connectable=True)
                   if i.name and i.name.startswith("Kodak Instant-") and i.address not in self._async_current_ids()}
        if not choices:
            return self.async_abort(reason="no_devices_found")
        return self.async_show_form(step_id="user", data_schema=vol.Schema({vol.Required("address"): vol.In(choices)}))

class KodakOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        current = self.config_entry.options.get(CONF_POLL_MINUTES, DEFAULT_POLL_MINUTES)
        selector = NumberSelector(NumberSelectorConfig(
            mode=NumberSelectorMode.BOX, min=1, max=60, step=1
        ))
        schema = vol.Schema({vol.Required(CONF_POLL_MINUTES, default=current): selector})
        errors = {}
        if user_input is not None:
            try:
                value = schema(user_input)[CONF_POLL_MINUTES]
                if isinstance(user_input[CONF_POLL_MINUTES], bool) or not value.is_integer():
                    raise vol.Invalid("Expected a whole number")
            except vol.Invalid:
                errors[CONF_POLL_MINUTES] = "invalid_interval"
            else:
                return self.async_create_entry(title="", data={
                    **self.config_entry.options, CONF_POLL_MINUTES: int(value)
                })
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
