"""Plug and charging state derived from the measured registers."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .entity import WallboxEntity

PARALLEL_UPDATES = 0

SENSORS = (
    ("ev_verbunden", "EV verbunden"),
    ("l1_in_verwendung", "L1 in Verwendung"),
    ("l2_in_verwendung", "L2 in Verwendung"),
    ("l3_in_verwendung", "L3 in Verwendung"),
    ("gesperrt", "Gesperrt"),
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(WallboxBinarySensor(entry.runtime_data, *spec) for spec in SENSORS)


class WallboxBinarySensor(WallboxEntity, BinarySensorEntity):
    def __init__(self, coordinator, key, name):
        super().__init__(coordinator, "binary_sensor", key, name)
        if key == "ev_verbunden":
            self._attr_device_class = BinarySensorDeviceClass.PLUG

    @property
    def is_on(self):
        return self.coordinator.data[self.key]
