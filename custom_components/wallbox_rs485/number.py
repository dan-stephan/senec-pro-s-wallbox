"""Maximum current per phase, expressed in amperes."""

from math import isfinite

from homeassistant.components.number import NumberDeviceClass, NumberEntity
from homeassistant.exceptions import ServiceValidationError

from .entity import WallboxEntity
from .rtu import CURRENT_LIMIT

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([WallboxCurrentLimit(entry.runtime_data)])


class WallboxCurrentLimit(WallboxEntity, NumberEntity):
    _attr_device_class = NumberDeviceClass.CURRENT
    _attr_native_unit_of_measurement = "A"
    _attr_native_min_value = 0
    _attr_native_step = 0.1

    def __init__(self, coordinator):
        super().__init__(coordinator, "number", "stromlimit", "Stromlimit")

    @property
    def native_max_value(self):
        return min(16, self.coordinator.data["maximum"])

    @property
    def native_value(self):
        return self.coordinator.data[self.key]

    async def async_set_native_value(self, value: float) -> None:
        if not isfinite(value) or not 0 <= value <= self.native_max_value:
            raise ServiceValidationError("Stromlimit außerhalb des zulässigen Bereichs")
        deciamps = round(value * 10)
        if abs(deciamps / 10 - value) > 1e-8:
            raise ServiceValidationError("Stromlimit in Schritten von 0,1 A angeben")
        await self.coordinator.async_write(CURRENT_LIMIT, deciamps)
