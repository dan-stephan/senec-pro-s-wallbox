"""Remote release switch with confirmed state."""

from homeassistant.components.switch import SwitchEntity

from .entity import WallboxEntity
from .rtu import REMOTE_LOCK

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([WallboxRelease(entry.runtime_data)])


class WallboxRelease(WallboxEntity, SwitchEntity):
    def __init__(self, coordinator):
        super().__init__(coordinator, "switch", "fernfreigabe", "Fernfreigabe")

    @property
    def is_on(self):
        return self.coordinator.data[self.key]

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_write(REMOTE_LOCK, 1)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_write(REMOTE_LOCK, 0)
