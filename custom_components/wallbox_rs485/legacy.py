"""Link the existing YAML entities without opening their serial port."""
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN

YAML_ENTITIES = {
    "senec_wallbox_pro_s_rs485_ladestatus": "modbus",
    "wallbox_rs485_layout": "modbus",
    "wallbox_rs485_l1_strom": "modbus",
    "wallbox_rs485_l2_strom": "modbus",
    "wallbox_rs485_l3_strom": "modbus",
    "wallbox_rs485_scheinleistung": "modbus",
    "wallbox_rs485_minimum": "modbus",
    "wallbox_rs485_maximum": "modbus",
    "wallbox_rs485_externe_freigabe": "modbus",
    "wallbox_rs485_stromvorgabe": "modbus",
    "wallbox_rs485_fernsperre_rohwert": "modbus",
    "wb1_rs485_status": "template",
    "wb1_rs485_ev_connected": "template",
    "wb1_rs485_ladeleistung_geschaetzt": "template",
    "wb1_rs485_ev_verbunden": "template",
    "wb1_rs485_l1_in_verwendung": "template",
    "wb1_rs485_l2_in_verwendung": "template",
    "wb1_rs485_l3_in_verwendung": "template",
    "wb1_rs485_gesperrt": "template",
    "wb1_rs485_stromlimit": "template",
    "wb1_rs485_fernfreigabe": "template",
}


@callback
def has_existing_package(hass):
    """Recognize the previous installation, including disabled registry entries."""
    registry = er.async_get(hass)
    return bool(registry.async_get_entity_id(
        "sensor", "modbus", "senec_wallbox_pro_s_rs485_ladestatus"
    ))


@callback
def attach_existing(hass, entry):
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "wallbox_1")},
        name="Wallbox RS485",
        manufacturer="SENEC",
        model="Wallbox pro s",
    )
    registry = er.async_get(hass)

    @callback
    def attach(entity):
        if (entity and YAML_ENTITIES.get(entity.unique_id) == entity.platform
                and entity.device_id is None):
            registry.async_update_entity(entity.entity_id, device_id=device.id)

    @callback
    def scan(event=None):
        for entity in list(registry.entities.values()):
            attach(entity)

    @callback
    def changed(event):
        attach(registry.async_get(event.data["entity_id"]))

    entry.async_on_unload(hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, changed))
    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, scan))
    scan()
