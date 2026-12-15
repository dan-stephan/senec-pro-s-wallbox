"""Exercise the actual RTU implementation without Home Assistant or a serial port."""

import importlib.util
from pathlib import Path
import struct
import sys
import unittest


MODULE = Path(__file__).resolve().parents[1] / "custom_components" / "wallbox_rs485" / "rtu.py"
spec = importlib.util.spec_from_file_location("wallbox_rtu", MODULE)
rtu = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = rtu
spec.loader.exec_module(rtu)


def frame(payload):
    """Append Modbus CRC using a nibble lookup table independent of the client."""
    table = (
        0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
        0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400,
    )
    crc = 0xFFFF
    for byte in payload:
        crc ^= byte
        crc = (crc >> 4) ^ table[crc & 15]
        crc = (crc >> 4) ^ table[crc & 15]
    return payload + crc.to_bytes(2, "little")


class WallboxStream:
    """Reply to two-word reads and single-register writes like a pro s."""

    def __init__(self):
        self.inputs = {
            4: 264, 5: 7, 6: 62, 7: 63, 8: 0, 9: 322,
            13: 1, 14: 2875, 100: 16, 101: 6,
        }
        self.holding = {258: 4, 259: 1, 261: 64, 262: 0}
        self.writes = []
        self.requests = []
        self.reply = b""
        self.transform = lambda reply: reply
        self.ignore_write = False

    def reset_input_buffer(self):
        self.reply = b""

    def write(self, request):
        if len(request) != 8 or frame(request[:-2]) != request:
            raise AssertionError(f"Invalid RTU request: {request.hex()}")
        slave, function, register, value = struct.unpack(">BBHH", request[:-2])
        self.requests.append((slave, function, register, value))
        if function in (3, 4):
            if value != 2:
                raise AssertionError("This device expects two-word reads")
            registers = self.holding if function == 3 else self.inputs
            payload = struct.pack(
                ">BBBHH", slave, function, 4, registers[register], registers[register + 1]
            )
        elif function == 6 and register in (259, 261):
            self.writes.append((register, value))
            if not self.ignore_write:
                self.holding[register] = value
            payload = request[:-2]
        else:
            raise AssertionError(f"Unexpected function or register: {function}, {register}")
        self.reply = self.transform(frame(payload))
        return len(request)

    def flush(self):
        pass

    def read(self, count):
        data, self.reply = self.reply[:count], self.reply[count:]
        return data


class RTUTests(unittest.TestCase):
    def setUp(self):
        self.stream = WallboxStream()

    def test_snapshot_is_read_only(self):
        data = rtu.read_snapshot(self.stream, 17)
        self.assertTrue(all(request[0] == 17 for request in self.stream.requests))
        self.assertEqual(self.stream.writes, [])
        expected = {
            "layout": 264, "ladestatus": 7,
            "l1_strom": 6.2, "l2_strom": 6.3, "l3_strom": 0.0,
            "scheinleistung": 2875, "externe_freigabe": 1,
            "minimum": 6, "maximum": 16,
            "fernsperre_rohwert": 1, "stromvorgabe": 6.4,
            "status": "C2 · Ladeanforderung, freigegeben", "ev_connected": 1,
            "ev_verbunden": True, "gesperrt": False, "fernfreigabe": True,
            "l1_in_verwendung": True, "l2_in_verwendung": True,
            "l3_in_verwendung": False, "ladeleistung_geschaetzt": 2875, "stromlimit": 6.4,
        }
        self.assertEqual(data, expected)

    def test_external_lock_and_unknown_state(self):
        self.stream.inputs.update({5: 9, 13: 0})
        data = rtu.read_snapshot(self.stream, 1)
        self.assertTrue(data["fernfreigabe"])
        self.assertTrue(data["gesperrt"])
        self.assertIsNone(data["ev_verbunden"])
        self.assertIsNone(data["ev_connected"])

    def test_invalid_address_never_contacts_device(self):
        for slave in (0, 248):
            with self.assertRaises(ValueError):
                rtu.read_snapshot(self.stream, slave)
        self.assertEqual(self.stream.requests, [])

    def test_corrupt_or_incomplete_responses(self):
        for fault, transform in {
            "bad CRC": lambda reply: reply[:-1] + bytes([reply[-1] ^ 1]),
            "wrong slave": lambda reply: frame(b"\x02" + reply[1:-2]),
            "wrong function": lambda reply: frame(reply[:1] + b"\x05" + reply[2:-2]),
            "wrong length": lambda reply: frame(reply[:2] + b"\x02" + reply[3:5]),
            "Modbus exception": lambda reply: frame(bytes([1, reply[1] | 0x80, 2])),
            "truncated": lambda reply: reply[:4],
            "timeout": lambda reply: b"",
        }.items():
            with self.subTest(fault=fault):
                self.stream.transform = transform
                with self.assertRaises(rtu.ModbusError):
                    rtu.read_snapshot(self.stream, 1)

    def test_writes_return_actual_readback(self):
        for register, value, key, expected in (
            (259, 0, "fernsperre_rohwert", 0), (261, 0, "stromvorgabe", 0.0),
            (261, 97, "stromvorgabe", 9.7), (259, 1, "fernsperre_rohwert", 1),
        ):
            with self.subTest(register=register, value=value):
                data = rtu.write_readback(self.stream, 1, register, value)
                self.assertEqual(self.stream.writes[-1], (register, value))
                self.assertEqual(data[key], expected)
        self.assertEqual(len(self.stream.writes), 4)

    def test_unchanged_values_do_not_trigger_writes(self):
        rtu.write_readback(self.stream, 1, 259, 1)
        rtu.write_readback(self.stream, 1, 261, 64)
        self.assertEqual(self.stream.writes, [])

    def test_only_allowed_values_are_written(self):
        for register, value in ((257, 0), (259, 2), (261, -1), (261, 59), (261, 161)):
            with self.subTest(register=register, value=value):
                with self.assertRaises(ValueError):
                    rtu.write_readback(self.stream, 1, register, value)
        self.stream.inputs.update({100: 12, 101: 8})
        for value in (79, 121):
            with self.assertRaises(ValueError):
                rtu.write_readback(self.stream, 1, 261, value)
        self.stream.inputs[4] = 259
        for register, value in ((259, 0), (261, 90)):
            with self.assertRaises(ValueError):
                rtu.write_readback(self.stream, 1, register, value)
        self.assertEqual(self.stream.writes, [])

    def test_invalid_write_echo_is_not_retried(self):
        def wrong_address(reply):
            if reply[1] == 6:
                return frame(reply[:2] + b"\x01\x03" + reply[4:-2])
            return reply

        self.stream.transform = wrong_address
        with self.assertRaises(rtu.ModbusError):
            rtu.write_readback(self.stream, 1, 261, 90)
        self.assertEqual(self.stream.writes, [(261, 90)])

    def test_modbus_echo_is_not_confirmation(self):
        self.stream.ignore_write = True
        with self.assertRaises(rtu.ModbusError):
            rtu.write_readback(self.stream, 1, 261, 90)
        self.assertEqual(self.stream.writes, [(261, 90)])


if __name__ == "__main__":
    unittest.main()
