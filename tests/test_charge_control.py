"""Offline regression tests for the shipped templates, without a Modbus connection."""
import math
from pathlib import Path
import unittest

from jinja2 import Environment, StrictUndefined
import yaml


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "custom_components" / "wallbox_rs485" / "bundle"


class PackageLoader(yaml.SafeLoader):
    """Treat !secret as a symbolic key. No Home Assistant secrets are loaded."""


PackageLoader.add_constructor("!secret", lambda loader, node: loader.construct_scalar(node))


def package(path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=PackageLoader)


CONTROL = package(BUNDLE / "auto_rs485.yaml")
WALLBOX = package(ROOT / "packages" / "wallbox_modbus.yaml")
TEMPLATES = {
    item["name"]: item
    for config in (CONTROL, WALLBOX)
    for block in config["template"]
    for domain in ("sensor", "binary_sensor")
    for item in block.get(domain, [])
}


def is_number(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


class ChargeControlTests(unittest.TestCase):
    def setUp(self):
        self.states = {
            "input_select.auto_rs485_lademodus": "Smart",
            "input_select.auto_rs485_preisgrenze": "Günstig",
            "input_number.auto_rs485_smart_pv_anteil": "100",
            "sensor.vehicle_soc": "55",
            "sensor.vehicle_charge_target": "80",
            "sensor.wallbox_rs485_ev_connected": "1",
            "binary_sensor.wallbox_rs485_ev_verbunden": "on",
            "sensor.wallbox_rs485_minimum": "6",
            "sensor.wallbox_rs485_maximum": "16",
            "sensor.auto_rs485_solarueberschuss": "0",
            "sensor.auto_rs485_pv_schwelle": "4.14",
        }
        self.env = Environment(undefined=StrictUndefined)
        self.env.globals.update(
            states=lambda entity: self.states.get(entity, "unknown"),
            is_state=lambda entity, value: self.states.get(entity) == value,
            is_number=is_number,
            state_attr=lambda entity, attr: None,
        )

    def render(self, name, field="state"):
        template = self.env.from_string(TEMPLATES[name][field])
        return template.render().strip()

    def test_price(self):
        self.states.update({
            "sensor.electricity_price": "0.22",
            "sensor.electricity_price_level": "cheap",
            "binary_sensor.electricity_peak_price_period": "off",
        })
        decision = "Auto RS485 Ladeentscheidung"
        self.assertEqual(self.render(decision), "smart_preis")
        self.states["binary_sensor.electricity_peak_price_period"] = "on"
        self.assertEqual(self.render(decision), "wartet_pv_preis")
        self.states["sensor.electricity_price"] = "-0.01"
        self.assertEqual(self.render(decision), "smart_preis")
        del self.states["sensor.electricity_price"]
        self.assertEqual(self.render(decision), "wartet_pv_preis")

    def test_pv_budget_and_threshold(self):
        solar = "Auto RS485 Solarueberschuss"
        self.states.update({
            "sensor.grid_export_power": "1500",
            "sensor.grid_import_power": "0",
            "sensor.battery_charge_power": "700",
            "sensor.battery_discharge_power": "0",
            "sensor.wallbox_rs485_ladeleistung_geschaetzt": "4200",
        })
        self.assertEqual(self.render(solar, "availability"), "True")
        self.states["sensor.auto_rs485_solarueberschuss"] = self.render(solar)
        self.assertEqual(float(self.render(solar)), 6.4)
        self.assertEqual(float(self.render("Auto RS485 PV Schwelle")), 4.14)
        self.assertEqual(self.render("Auto RS485 Ladeentscheidung"), "smart")
        self.states["sensor.grid_import_power"] = "unavailable"
        self.assertEqual(self.render(solar, "availability"), "False")

    def test_current(self):
        for decision, solar, share, connected, expected in (
            ("aus", 0, 100, "on", 0),
            ("smart", 4.13, 100, "on", 0),
            ("smart", 4.14, 100, "on", 6),
            ("smart", 6.90, 100, "on", 10),
            ("smart", 14, 100, "on", 16),
            ("smart", 2.07, 50, "on", 6),
            ("smart", 0, 0, "on", 16),
            ("schnell", 0, 100, "on", 16),
            ("smart_preis", 0, 100, "off", 0),
        ):
            with self.subTest(decision=decision, solar=solar, share=share, connected=connected):
                self.states.update({
                    "sensor.auto_rs485_ladeentscheidung": decision,
                    "sensor.auto_rs485_solarueberschuss": str(solar),
                    "input_number.auto_rs485_smart_pv_anteil": str(share),
                    "binary_sensor.wallbox_rs485_ev_verbunden": connected,
                })
                self.assertEqual(float(self.render("Auto RS485 Zielstrom")), expected)

    def test_plug_feedback(self):
        for code, connected in ((2, False), (3, False), (4, True), (5, True), (6, True), (7, True)):
            with self.subTest(code=code):
                self.states["sensor.wallbox_ladestatus_rs485"] = str(code)
                self.assertEqual(self.render("Wallbox RS485 EV verbunden"), str(connected))
                self.assertEqual(self.render("Wallbox RS485 EV connected"), str(int(connected)))
        self.states["sensor.wallbox_ladestatus_rs485"] = "unavailable"
        for name in ("Wallbox RS485 EV verbunden", "Wallbox RS485 EV connected"):
            self.assertEqual(self.render(name, "availability"), "False")

    def test_controller_ownership(self):
        name = "Auto RS485 Steuerung erlaubt"
        for previous, expected in (("on", False), ("unavailable", False), ("unknown", False), ("off", True)):
            with self.subTest(previous=previous):
                self.states["automation.previous_ev_charge_control"] = previous
                self.assertEqual(self.render(name), str(expected))
        self.assertIn({
            "condition": "state",
            "entity_id": TEMPLATES[name]["default_entity_id"],
            "state": "on",
        }, CONTROL["automation"][0]["conditions"])

    def test_startup(self):
        self.assertIs(CONTROL["automation"][0]["initial_state"], False)
        mode = CONTROL["input_select"]["auto_rs485_lademodus"]["initial"]
        self.states["input_select.auto_rs485_lademodus"] = mode
        self.assertEqual(mode, "Aus")
        self.assertEqual(self.render("Auto RS485 Ladeentscheidung"), "aus")


if __name__ == "__main__":
    unittest.main()
