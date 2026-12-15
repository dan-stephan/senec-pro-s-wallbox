"""Set up a local serial connection and install optional Home Assistant packages."""
from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import DOMAIN, TITLE, UNIQUE_ID
from .coordinator import read_wallbox
from .installer import INPUTS, install
from .legacy import has_existing_package

_LOGGER = logging.getLogger(__name__)


def _probe(port, slave):
    """Only allow device nodes. Never send serial traffic to a regular file."""
    path = Path(port).resolve()
    if not path.is_relative_to("/dev") or not path.is_char_device():
        raise ValueError("Invalid serial device")
    return read_wallbox(port, slave)


class WallboxFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """One physical bus and a stable device identifier per installation."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return WallboxOptionsFlow()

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


class WallboxOptionsFlow(config_entries.OptionsFlow):
    """Prepare optional assets without touching configuration.yaml or .storage."""

    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            self.selection = dict(user_input)
            existing = self.hass.states.get("automation.auto_ladesteuerung_rs485")
            if not user_input["automation"] and user_input["dashboard"] == "none" and not user_input["forecast"]:
                errors["base"] = "select_something"
            elif user_input["automation"] and existing:
                errors["base"] = "already_installed"
            elif not user_input["automation"] and user_input["dashboard"] != "none" and not existing:
                errors["base"] = "needs_automation"
            elif user_input["automation"] or user_input["dashboard"] != "none":
                return await self.async_step_inputs()
            else:
                return await self.async_step_confirm()

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required("automation", default=False): bool,
                vol.Required("dashboard", default="none"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=["none", "standard", "advanced"],
                        translation_key="dashboard",
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required("forecast", default=False): bool,
            }),
            errors=errors,
        )

    async def async_step_inputs(self, user_input=None):
        errors = {}
        automatic = self.selection["automation"]
        advanced = self.selection["dashboard"] == "advanced"
        if user_input is not None:
            if automatic and bool(user_input.get("previous")) == user_input["standalone"]:
                errors["base"] = "previous"
            elif automatic and not user_input["no_battery"] and not (
                user_input.get("battery_charge_power") and user_input.get("battery_discharge_power")
            ):
                errors["base"] = "battery"
            elif automatic and user_input.get("previous") == "automation.auto_ladesteuerung_rs485":
                errors["base"] = "self_reference"
            else:
                self.selection.update(user_input)
                return await self.async_step_confirm()

        fields = {}
        for key, placeholder in INPUTS.items():
            vehicle = key in ("vehicle_soc", "vehicle_charge_target")
            if not automatic and not vehicle and not (
                advanced and key in ("house_consumption_power", "electricity_price")
            ):
                continue
            if key == "house_consumption_power" and not advanced:
                continue
            required = vehicle or key in ("grid_import_power", "grid_export_power")
            domain = placeholder.split(".")[0]
            if key in ("vehicle_soc", "vehicle_charge_target"):
                domain = ["sensor", "number", "input_number"]
            fields[(vol.Required if required else vol.Optional)(key)] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain=domain)
            )
        if automatic:
            fields[vol.Required("standalone", default=False)] = bool
            fields[vol.Required("no_battery", default=False)] = bool
        schema = self.add_suggested_values_to_schema(
            vol.Schema(fields), user_input or self.config_entry.options
        )
        return self.async_show_form(step_id="inputs", data_schema=schema, errors=errors)

    async def async_step_confirm(self, user_input=None):
        if user_input is None:
            return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))
        try:
            await self.hass.async_add_executor_job(
                install, self.hass.config.config_dir, self.selection
            )
        except FileExistsError as err:
            return self.async_abort(reason="conflict", description_placeholders={"file": str(err)})
        except (OSError, ValueError):
            _LOGGER.exception("Failed to install optional Wallbox files")
            return self.async_abort(reason="install_failed")
        return self.async_create_entry(title="", data={**self.config_entry.options, **self.selection})
