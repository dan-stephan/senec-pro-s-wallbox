"""Check add-on materialization independently of Home Assistant and the wallbox."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yaml


COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "wallbox_rs485"
spec = importlib.util.spec_from_file_location("installer", COMPONENT / "installer.py")
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class InstallerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.options = {
            "automation": True,
            "dashboard": "standard",
            "previous": "automation.old_controller",
            "vehicle_soc": "sensor.my_car",
            "vehicle_charge_target": "number.my_limit",
            "grid_import_power": "sensor.imported",
            "grid_export_power": "sensor.exported",
            "no_battery": True,
        }

    def test_complete_and_repeatable(self):
        installer.install(self.root, self.options)
        package = self.root / "packages/auto_rs485.yaml"
        source = package.read_text()
        self.assertIn("automation.old_controller", source)
        self.assertNotIn("states('sensor.battery_charge_power')", source)
        self.assertFalse(yaml.safe_load(source)["automation"][0]["initial_state"])
        dashboard = self.root / "wallbox_rs485/auto-rs485.yaml"
        self.assertIn("sensor.my_car", dashboard.read_text())
        self.assertIn("number.my_limit", dashboard.read_text())
        self.assertFalse((self.root / "www").exists())
        previous = package.stat()
        installer.install(self.root, self.options)
        self.assertEqual(package.stat().st_ino, previous.st_ino)

    def test_optional_assets(self):
        options = dict(self.options, dashboard="advanced", forecast=True, standalone=True)
        del options["previous"]
        files = installer.selected_files(options)
        self.assertEqual(len(files), 6)
        self.assertIn(b"set previous = ''", files["packages/auto_rs485.yaml"])
        self.assertIn("www/tuerstation-price-slider.js", files)
        self.assertIn("www/tuerstation-collapsible.js", files)
        for path, content in files.items():
            if path.endswith(".yaml"):
                self.assertIsInstance(yaml.safe_load(content), dict)

    def test_conflict_blocks_every_file(self):
        folder = self.root / "wallbox_rs485"
        folder.mkdir()
        existing = folder / "auto-rs485.yaml"
        existing.write_text("custom configuration")
        with self.assertRaises(FileExistsError):
            installer.install(self.root, self.options)
        self.assertEqual(existing.read_text(), "custom configuration")
        self.assertFalse((self.root / "packages").exists())

    def test_write_failure_rolls_back(self):
        real_link = installer.os.link
        def fail_on_dashboard(source, dest):
            if dest.name == "auto-rs485.yaml":
                raise OSError("no space")
            real_link(source, dest)

        with patch.object(installer.os, "link", fail_on_dashboard), self.assertRaises(OSError):
            installer.install(self.root, self.options)
        self.assertEqual(list(self.root.rglob("*.yaml")), [])

    def test_mapping_cannot_insert_yaml(self):
        with self.assertRaises(ValueError):
            installer.install(self.root, {**self.options, "vehicle_soc": "sensor.x\nscript: {}"})
        self.assertEqual(list(self.root.iterdir()), [])
