"""Modbus RTU frames and data model for one SENEC.Wallbox pro s.

All I/O is synchronous and must run in a worker. Reads cover two registers as
in the verified YAML configuration. No write retries are issued on timeouts.
"""

from __future__ import annotations

import struct
from time import sleep
from typing import TYPE_CHECKING, Union

if TYPE_CHECKING:
    from serial import Serial

REMOTE_LOCK = 259
CURRENT_LIMIT = 261
STATUS = {
    1: "Unbestimmt",
    2: "A1 · abgezogen, gesperrt",
    3: "A2 · abgezogen, freigegeben",
    4: "B1 · verbunden, gesperrt",
    5: "B2 · verbunden, freigegeben",
    6: "C1 · Ladeanforderung, gesperrt",
    7: "C2 · Ladeanforderung, freigegeben",
    8: "Leistungsreduzierung",
    9: "Fehler E",
    10: "Gesperrt oder nicht bereit",
    11: "Fehler",
}

Snapshot = dict[str, Union[int, float, str, bool, None]]


class ModbusError(OSError):
    """The device did not return a valid response matching the request."""


def _crc(data: bytes) -> bytes:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xA001 if crc & 1 else 0)
    return struct.pack("<H", crc)


def _exchange(stream: Serial, slave: int, code: int, address: int, value: int) -> bytes:
    if not 1 <= slave <= 247:
        raise ValueError("Die Modbus-Adresse muss zwischen 1 und 247 liegen.")
    request = struct.pack(">BBHH", slave, code, address, value)
    # Leave more than 3.5 character times between RTU frames at 19200 8E1.
    sleep(0.005)
    stream.reset_input_buffer()
    frame = request + _crc(request)
    if stream.write(frame) != len(frame):
        raise ModbusError("Unvollständige Modbus-Anfrage")
    stream.flush()
    header = stream.read(3)
    if len(header) != 3 or header[0] != slave:
        raise ModbusError("Keine Antwort von der konfigurierten Wallbox")
    if header[1] == (code | 0x80):
        remaining = 2
    elif header[1] != code:
        raise ModbusError("Unerwarteter Modbus-Funktionscode")
    elif code == 6:
        remaining = 5
    elif header[2] == 4:
        remaining = 6
    else:
        raise ModbusError("Ungültige Registeranzahl")
    reply = header + stream.read(remaining)
    if len(reply) != 3 + remaining or _crc(reply[:-2]) != reply[-2:]:
        raise ModbusError("Unvollständige oder beschädigte Modbus-Antwort")
    if header[1] & 0x80:
        raise ModbusError(f"Register {address}: Modbus-Fehler {header[2]}")
    if code == 6 and reply != frame:
        raise ModbusError(f"Register {address}: Schreibantwort stimmt nicht überein")
    return reply[3:-2]


def read_snapshot(stream: Serial, slave: int = 1) -> Snapshot:
    """Read registers and compute the same values as the original HA package."""
    def pair(code: int, address: int) -> tuple[int, int]:
        return struct.unpack(">HH", _exchange(stream, slave, code, address, 2))

    layout, state = pair(4, 4)
    l1, l2 = pair(4, 6)
    l3, _ = pair(4, 8)
    external, apparent = pair(4, 13)
    maximum, minimum = pair(4, 100)
    _, remote = pair(3, 258)
    limit, _ = pair(3, 261)

    known_plug = 2 <= state <= 7
    connected = state >= 4 if known_plug else None
    locked = None
    if known_plug or (remote in (0, 1) and external in (0, 1)):
        locked = not remote or not external or state in (2, 4, 6)

    return {
        "ladestatus": state,
        "layout": layout,
        "l1_strom": l1 / 10,
        "l2_strom": l2 / 10,
        "l3_strom": l3 / 10,
        "scheinleistung": apparent,
        "minimum": minimum,
        "maximum": maximum,
        "externe_freigabe": external,
        "stromvorgabe": limit / 10,
        "fernsperre_rohwert": remote,
        "status": STATUS.get(state),
        "ev_connected": int(connected) if known_plug else None,
        "ladeleistung_geschaetzt": apparent,
        "ev_verbunden": connected,
        "l1_in_verwendung": l1 > 0,
        "l2_in_verwendung": l2 > 0,
        "l3_in_verwendung": l3 > 0,
        "gesperrt": locked,
        "fernfreigabe": bool(remote) if layout >= 260 and remote in (0, 1) else None,
        "stromlimit": limit / 10 if layout >= 263 and minimum <= maximum <= 16 else None,
    }


def write_readback(stream: Serial, slave: int, register: int, value: int) -> Snapshot:
    """Validate the device limits, write one register, then verify its readback."""
    if register not in (REMOTE_LOCK, CURRENT_LIMIT) or not isinstance(value, int):
        raise ValueError("Ungültiges Register oder ungültiger Wert")
    before = read_snapshot(stream, slave)
    if register == REMOTE_LOCK:
        if before["fernfreigabe"] is None or value not in (0, 1):
            raise ValueError("Fernfreigabe nicht verfügbar oder ungültig")
        key, expected = "fernsperre_rohwert", value
    else:
        minimum = max(6, before["minimum"]) * 10
        maximum = before["maximum"] * 10
        if before["stromlimit"] is None or (value != 0 and not minimum <= value <= maximum):
            raise ValueError("Zulässig sind 0 A oder Werte innerhalb der Hardwaregrenzen ab 6 A.")
        key, expected = "stromvorgabe", value / 10
    if before[key] == expected:
        return before
    _exchange(stream, slave, 6, register, value)
    after = read_snapshot(stream, slave)
    if after[key] != expected:
        raise ModbusError(f"Wallbox hat die Vorgabe für Register {register} nicht bestätigt")
    return after
