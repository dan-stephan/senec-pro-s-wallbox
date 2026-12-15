"""Serialized, non-blocking access to a single Wallbox RS485 adapter."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from serial import Serial

from .rtu import Snapshot, read_snapshot, write_readback

_LOGGER = logging.getLogger(__name__)


def _open_port(port: str) -> Serial:
    return Serial(
        port=port,
        baudrate=19200,
        bytesize=8,
        parity="E",
        stopbits=1,
        timeout=1,
        write_timeout=1,
        exclusive=True,
    )


def read_wallbox(port: str, slave: int) -> Snapshot:
    """Probe or poll the wallbox in an executor job."""
    with _open_port(port) as stream:
        return read_snapshot(stream, slave)


def _write_wallbox(port: str, slave: int, register: int, value: int) -> Snapshot:
    with _open_port(port) as stream:
        return write_readback(stream, slave, register, value)


class WallboxCoordinator(DataUpdateCoordinator[Snapshot]):
    """One transaction at a time, including the readback after a command."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.domain,
            update_interval=timedelta(seconds=15),
            always_update=False,
        )
        self._port = entry.data["port"]
        self._slave = entry.data.get("slave", 1)
        self._bus_lock = asyncio.Lock()

    async def _transaction(self, operation, *args: int) -> Snapshot:
        async with self._bus_lock:
            job = self.hass.async_add_executor_job(operation, self._port, self._slave, *args)
            try:
                return await asyncio.shield(job)
            except asyncio.CancelledError:
                # Cancellation cannot stop a worker already using the serial port.
                # Keep the transaction lock until the worker has closed it.
                await asyncio.gather(job, return_exceptions=True)
                raise

    async def _async_update_data(self) -> Snapshot:
        try:
            return await self._transaction(read_wallbox)
        except (OSError, ValueError) as err:
            raise UpdateFailed(f"Wallbox RS485: {err}") from err

    async def async_write(self, register: int, value: int) -> None:
        """Publish confirmed register values, never optimistic switch states."""
        try:
            snapshot = await self._transaction(_write_wallbox, register, value)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except OSError as err:
            self.async_set_update_error(UpdateFailed(str(err)))
            raise HomeAssistantError(f"Wallbox RS485: {err}") from err
        self.async_set_updated_data(snapshot)
