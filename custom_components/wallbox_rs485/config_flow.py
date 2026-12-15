"""Set up the local serial connection or link an existing Modbus installation."""
from __future__ import annotations

from pathlib import Path

import voluptuous as vol

from homeassistant import config_entries

from .const import DOMAIN, TITLE, UNIQUE_ID
from .coordinator import read_wallbox
from .legacy import has_existing_package


def _probe(port, slave):
    """Only allow device nodes. Never send serial traffic to a regular file."""
    path = Path(port).resolve()
    if not path.is_relative_to("/dev") or not path.is_char_device():
        raise ValueError("Invalid serial device")
    return read_wallbox(port, slave)


class WallboxFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """One physical bus and a stable device identifier per installation."""

    VERSION = 1

    async def async_step_import(self, user_input=None):
        await self.async_set_unique_id(UNIQUE_ID)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=TITLE, data={})

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(UNIQUE_ID)
        self._abort_if_unique_id_configured()
        if has_existing_package(self.hass):
            return await self.async_step_existing()
        return await self._serial_form("user", user_input)

    async def async_step_existing(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title=TITLE, data={})
        return self.async_show_form(step_id="existing", data_schema=vol.Schema({}))

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        if "port" not in entry.data or has_existing_package(self.hass):
            return self.async_abort(reason="managed_by_yaml")
        return await self._serial_form("reconfigure", user_input, entry)

    async def _serial_form(self, step_id, user_input, entry=None):
        errors = {}
        values = user_input or (entry.data if entry else {})
        if user_input is not None:
            try:
                snapshot = await self.hass.async_add_executor_job(
                    _probe, user_input["port"], user_input["slave"]
                )
            except ValueError:
                errors["base"] = "invalid_port"
            except OSError:
                errors["base"] = "cannot_connect"
            else:
                if snapshot["layout"] < 264 or snapshot["status"] is None:
                    errors["base"] = "unsupported"
                elif entry:
                    return self.async_update_reload_and_abort(entry, data=user_input)
                else:
                    return self.async_create_entry(title=TITLE, data=user_input)

        schema = vol.Schema({
            vol.Required("port", default=values.get("port", "")): str,
            vol.Required("slave", default=values.get("slave", 1)): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=247)
            ),
        })
        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors)
