"""Install selected templates into the HA config directory, preserving local edits."""
from __future__ import annotations

import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

BUNDLE = Path(__file__).parent / "bundle"
DASHBOARDS = {
    "standard": "auto-rs485.yaml",
    "advanced": "auto-rs485-erweitert.yaml",
}
INPUTS = {
    "vehicle_soc": "sensor.vehicle_soc",
    "vehicle_charge_target": "sensor.vehicle_charge_target",
    "grid_export_power": "sensor.grid_export_power",
    "grid_import_power": "sensor.grid_import_power",
    "battery_charge_power": "sensor.battery_charge_power",
    "battery_discharge_power": "sensor.battery_discharge_power",
    "electricity_price": "sensor.electricity_price",
    "electricity_price_level": "sensor.electricity_price_level",
    "electricity_best_price_period": "binary_sensor.electricity_best_price_period",
    "electricity_peak_price_period": "binary_sensor.electricity_peak_price_period",
    "previous": "automation.previous_ev_charge_control",
    "house_consumption_power": "sensor.house_consumption_power",
}

DASHBOARD_PACKAGE = """lovelace:
  dashboards:
    auto-rs485:
      mode: yaml
      title: Auto-RS485
      icon: mdi:ev-station
      show_in_sidebar: true
      filename: wallbox_rs485/auto-rs485.yaml
"""


def render_template(filename: str, values: dict) -> bytes:
    """Replace entire entity IDs in one pass so mappings cannot cascade."""
    template = (BUNDLE / filename).read_text(encoding="utf-8")
    mapping = {}
    for key, placeholder in INPUTS.items():
        if entity_id := values.get(key):
            if not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", entity_id):
                raise ValueError(f"Invalid entity ID: {key}")
            mapping[placeholder] = entity_id
    if values.get("standalone"):
        mapping[INPUTS["previous"]] = ""
    if filename == "auto_rs485.yaml" and values.get("no_battery"):
        for field in ("battery_charge_power", "battery_discharge_power"):
            template = template.replace(f"states('{INPUTS[field]}')", "0")
    result = re.sub(
        r"\b[a-z_]+\.[a-z0-9_]+\b",
        lambda match: mapping.get(match[0], match[0]),
        template,
    )
    return result.encode("utf-8")


def selected_files(values: dict) -> dict[str, bytes]:
    """The UI can select resources but cannot supply output filenames."""
    files = {}
    dashboard = values.get("dashboard", "none")
    if values.get("automation"):
        files["packages/auto_rs485.yaml"] = render_template("auto_rs485.yaml", values)
    if dashboard in DASHBOARDS:
        if dashboard == "advanced":
            for asset in ("tuerstation-price-slider.js", "tuerstation-collapsible.js"):
                files[f"www/{asset}"] = (BUNDLE / asset).read_bytes()
        files["wallbox_rs485/auto-rs485.yaml"] = render_template(DASHBOARDS[dashboard], values)
        files["packages/auto_rs485_dashboard.yaml"] = DASHBOARD_PACKAGE.encode()
    if values.get("forecast"):
        files["packages/auto_rs485_pv_prognose.yaml"] = (BUNDLE / "auto_rs485_pv_prognose.yaml").read_bytes()
    return files


def install(config_dir: str, values: dict) -> None:
    """Create missing files atomically. Refuse conflicts before changing anything."""
    root = Path(config_dir).resolve()
    missing = {}
    for name, data in selected_files(values).items():
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise FileExistsError(name)
        if path.exists():
            if not path.is_file() or path.read_bytes() != data:
                raise FileExistsError(name)
        else:
            missing[path] = data

    created = []
    try:
        for path, data in missing.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=path.parent) as temp:
                temp.write(data)
                temp.flush()
                # Link only if no concurrent installer or user has created the file.
                os.link(temp.name, path)
                created.append((path, os.fstat(temp.fileno())))
    except OSError:
        for path, installed in reversed(created):
            if (path.exists() and os.path.samestat(installed, path.lstat())
                    and path.read_bytes() == missing[path]):
                path.unlink()
        raise
