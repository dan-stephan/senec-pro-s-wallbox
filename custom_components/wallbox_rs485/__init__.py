"""SENEC.Wallbox pro s over RS485, with support for existing YAML installs."""
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryError

from .const import DOMAIN
from .coordinator import WallboxCoordinator
from .legacy import attach_existing, has_existing_package

PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH, Platform.NUMBER)
CONFIG_SCHEMA = vol.Schema({vol.Optional(DOMAIN): vol.Any(None, {})}, extra=vol.ALLOW_EXTRA)


async def async_setup(hass, config):
    """Import the empty entry used with the previous Modbus package."""
    if DOMAIN in config and not hass.config_entries.async_entries(DOMAIN):
        hass.async_create_task(
            hass.config_entries.flow.async_init(
                DOMAIN, context={"source": config_entries.SOURCE_IMPORT}, data={}
            )
        )
    return True


async def async_setup_entry(hass, entry):
    """An existing YAML installation keeps sole ownership of its adapter."""
    if "port" not in entry.data:
        attach_existing(hass, entry)
        return True

    if has_existing_package(hass):
        raise ConfigEntryError(
            "Das frühere Modbus-Package ist registriert. Verwende den Bestandsmodus."
        )

    coordinator = WallboxCoordinator(hass, entry)
    entry.runtime_data = coordinator
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    """Unload only native platforms; legacy subscriptions belong to the entry."""
    if "port" not in entry.data:
        return True
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
