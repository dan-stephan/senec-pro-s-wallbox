"""Measurement, status and raw register values."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)

from .entity import WallboxEntity

PARALLEL_UPDATES = 0

# Key, display name, unit, device class. Raw status codes stay numeric.
SENSORS = (
    ("ladestatus", "Ladestatus RS485", None, None),
    ("layout", "Layout", None, None),
    ("l1_strom", "L1 Strom", "A", SensorDeviceClass.CURRENT),
    ("l2_strom", "L2 Strom", "A", SensorDeviceClass.CURRENT),
    ("l3_strom", "L3 Strom", "A", SensorDeviceClass.CURRENT),
    ("scheinleistung", "Scheinleistung", "VA", SensorDeviceClass.APPARENT_POWER),
    ("minimum", "Minimum", "A", SensorDeviceClass.CURRENT),
    ("maximum", "Maximum", "A", SensorDeviceClass.CURRENT),
    ("externe_freigabe", "Externe Freigabe", None, None),
    ("stromvorgabe", "Stromvorgabe", "A", SensorDeviceClass.CURRENT),
    ("fernsperre_rohwert", "Fernsperre Rohwert", None, None),
    ("status", "Status", None, None),
    ("ev_connected", "EV connected", None, None),
    ("ladeleistung_geschaetzt", "Ladeleistung (geschätzt)", "W", SensorDeviceClass.POWER),
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(WallboxSensor(entry.runtime_data, *spec) for spec in SENSORS)


class WallboxSensor(WallboxEntity, SensorEntity):
    def __init__(self, coordinator, key, name, unit, device_class):
        super().__init__(coordinator, "sensor", key, name)
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        if key in {"l1_strom", "l2_strom", "l3_strom", "scheinleistung", "ladeleistung_geschaetzt"}:
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self):
        return self.coordinator.data[self.key]
