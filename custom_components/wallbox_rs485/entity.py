"""Entity metadata shared by the native RS485 platforms."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import WallboxCoordinator


class WallboxEntity(CoordinatorEntity[WallboxCoordinator]):
    """Keep the original entity IDs regardless of the translated display name."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: WallboxCoordinator, domain: str, key: str, name: str
    ) -> None:
        super().__init__(coordinator)
        self.key = key
        self._attr_name = name
        self._attr_unique_id = f"wallbox_1_{key}"
        self.entity_id = f"{domain}.wallbox_rs485_{key}"
        if key == "ladestatus":
            self.entity_id = "sensor.wallbox_ladestatus_rs485"
        self._attr_device_info = DeviceInfo(
            identifiers={(coordinator.config_entry.domain, "wallbox_1")},
            name="Wallbox RS485",
            manufacturer="SENEC",
            model="Wallbox pro s",
        )

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data[self.key] is not None
