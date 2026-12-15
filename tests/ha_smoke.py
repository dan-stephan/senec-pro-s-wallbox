"""Test both setup paths with HA Core and a simulated serial device in a temp dir."""
import asyncio
from contextlib import nullcontext
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

from homeassistant import bootstrap, config_entries, core, loader
from homeassistant.config import async_hass_config_yaml
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from test_rtu import WallboxStream


ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "wallbox_rs485"


async def test_native(hass):
    from custom_components.wallbox_rs485 import coordinator

    stream = WallboxStream()
    flow = hass.config_entries.flow
    start = await flow.async_init(DOMAIN, context={"source": "user"})
    assert start["step_id"] == "user"
    form = await flow.async_configure(start["flow_id"], {"port": "/invalid", "slave": 1})
    assert form["errors"]["base"] == "invalid_port"
    with patch.object(coordinator, "_open_port", side_effect=lambda port: nullcontext(stream)):
        result = await flow.async_configure(start["flow_id"], {"port": "/dev/null", "slave": 1})
        entry = result["result"]
        await hass.async_block_till_done()
        assert not stream.writes
        entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        assert len(entities) == 21 and len({e.device_id for e in entities}) == 1
        assert entities[0].device_id and hass.states.get("sensor.wallbox_ladestatus_rs485").state == "7"
        for domain, action, entity_id, params in [
            ("number", "set_value", "number.wallbox_rs485_stromlimit", {"value": 8.6}),
            ("switch", "turn_off", "switch.wallbox_rs485_fernfreigabe", {}),
            ("switch", "turn_on", "switch.wallbox_rs485_fernfreigabe", {}),
        ]:
            await hass.services.async_call(
                domain, action, dict(params, entity_id=entity_id), blocking=True
            )
        assert stream.writes == [(261, 86), (259, 0), (259, 1)]
        assert hass.states.get("number.wallbox_rs485_stromlimit").state == "8.6"
        assert hass.states.get("switch.wallbox_rs485_fernfreigabe").state == "on"
        await test_options(hass, entry)
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_options(hass, entry):
    options = hass.config_entries.options
    start = await options.async_init(entry.entry_id)
    form = await options.async_configure(start["flow_id"], {
        "automation": True, "dashboard": "standard", "forecast": False,
    })
    assert form["step_id"] == "inputs"
    fields = {
        "vehicle_soc": "sensor.car_soc", "vehicle_charge_target": "number.car_goal",
        "grid_import_power": "sensor.grid_in", "grid_export_power": "sensor.grid_out",
        "standalone": False, "no_battery": True,
    }
    blocked = await options.async_configure(form["flow_id"], fields)
    assert blocked["errors"]["base"] == "previous"
    confirm = await options.async_configure(form["flow_id"], {**fields, "standalone": True})
    assert confirm["step_id"] == "confirm"
    done = await options.async_configure(confirm["flow_id"], {})
    assert done["type"] == "create_entry"
    merged = await async_hass_config_yaml(hass)
    dashboard = merged["lovelace"]["dashboards"]["auto-rs485"]
    assert dashboard["mode"] == "yaml" and Path(hass.config.path(dashboard["filename"])).is_file()
    assert merged["automation"][0]["initial_state"] is False
    for domain in ("input_boolean", "input_datetime", "input_number", "input_select",
                   "script", "template", "automation"):
        assert await async_setup_component(hass, domain, merged), domain
    await hass.async_block_till_done()
    assert hass.states.get("automation.auto_ladesteuerung_rs485").state == "off"


async def test_legacy(hass):
    from custom_components.wallbox_rs485 import coordinator
    from custom_components.wallbox_rs485.legacy import YAML_ENTITIES

    registry = er.async_get(hass)
    with patch.object(coordinator, "_open_port", side_effect=AssertionError("second master")) as port:
        ids = [registry.async_get_or_create("sensor", platform, key).entity_id
               for key, platform in YAML_ENTITIES.items()]
        assert await async_setup_component(hass, DOMAIN, {DOMAIN: {}})
        await hass.async_block_till_done()
        entries = hass.config_entries.async_entries(DOMAIN)
        assert len(entries) == 1
        devices = {registry.async_get(entity).device_id for entity in ids}
        assert len(devices) == 1 and None not in devices
        assert await hass.config_entries.async_reload(entries[0].entry_id)
        assert await hass.config_entries.async_unload(entries[0].entry_id)
        assert not port.called


async def run(folder, test):
    hass = core.HomeAssistant(folder)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    try:
        await loader.async_get_custom_components(hass)
        assert await bootstrap.async_load_base_functionality(hass)
        await test(hass)
    finally:
        await hass.async_stop(force=True)


if __name__ == "__main__":
    for check in (test_native, test_legacy):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp)
            shutil.copytree(ROOT / "custom_components", config / "custom_components")
            (config / "configuration.yaml").write_text(
                "homeassistant:\n  packages: !include_dir_named packages\n"
            )
            sys.path.insert(0, temp)
            try:
                asyncio.run(run(temp, check))
            finally:
                sys.path.remove(temp)
                for name in list(sys.modules):
                    if name == "custom_components" or name.startswith("custom_components."):
                        del sys.modules[name]
        print(check.__name__, "OK")
