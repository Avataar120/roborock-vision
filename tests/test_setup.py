"""Tests of the config flow, the card and the diagnostics."""

import json
import re
from pathlib import Path

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.roborock_vision.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import DIGEST

ROOT = Path(__file__).parents[1] / "custom_components" / "roborock_vision"


async def test_config_flow(hass, roborock_entry):
    flow = hass.config_entries.flow
    result = await flow.async_init("roborock_vision", context={"source": "user"})
    assert result["step_id"] == "pattern"
    result = await flow.async_configure(result["flow_id"], {"camera_pin": "12"})
    assert result["errors"] == {"base": "invalid_pattern"}
    assert "roborock-vision" not in hass.data["frontend_panels"]
    result = await flow.async_configure(result["flow_id"], {"camera_pin": "14789"})
    assert result["type"] == "create_entry"
    assert "14789" not in str(result["options"])
    await hass.async_block_till_done()
    assert "roborock-vision" in hass.data["frontend_panels"]

    result = await flow.async_init("roborock_vision", context={"source": "user"})
    result = await flow.async_configure(result["flow_id"], {"camera_pin": "14789"})
    assert result["reason"] == "already_configured"


async def test_card_is_served(hass, setup, hass_client):
    await setup()
    client = await hass_client()
    response = await client.get("/roborock_vision_static/roborock-vision.js")
    assert response.status == 200
    text = await response.text()
    assert '"roborock_vision/drive"' in text and '"return_to_base"' in text


async def test_diagnostics_has_no_secret(hass, setup):
    env = await setup()
    text = json.dumps(await async_get_config_entry_diagnostics(hass, env.entry))
    assert "roborock.vacuum.test" in text and "1.2.3" in text
    assert DIGEST not in text and "secret-duid" not in text


async def test_pattern_is_optional(hass, roborock_entry):
    flow = hass.config_entries.flow
    result = await flow.async_init("roborock_vision", context={"source": "user"})
    result = await flow.async_configure(result["flow_id"], {"dashboard": False})
    assert result["type"] == "create_entry"
    assert result["options"] == {"dashboard": False, "dashboard_title": "Roborock"}
    await hass.async_block_till_done()
    assert "roborock-vision" not in hass.data["frontend_panels"]


async def test_options_keep_pattern_and_toggle_dashboard(hass, setup):
    env = await setup()
    options = hass.config_entries.options
    for shown in (False, True):
        result = await options.async_init(env.entry.entry_id)
        result = await options.async_configure(result["flow_id"], {"dashboard": shown})
        assert result["type"] == "create_entry"
        await hass.async_block_till_done()
        assert ("roborock-vision" in hass.data["frontend_panels"]) is shown
        assert env.entry.options["camera_pin_hash"] == DIGEST


async def test_dashboard_name(hass, setup):
    env = await setup()
    options = hass.config_entries.options
    for given, shown in (("Upstairs", "Upstairs"), (" ", "Roborock")):
        result = await options.async_init(env.entry.entry_id)
        await options.async_configure(
            result["flow_id"], {"dashboard": True, "dashboard_title": given}
        )
        await hass.async_block_till_done()
        assert hass.data["frontend_panels"]["roborock-vision"].sidebar_title == shown


async def test_dashboard(hass, setup, hass_ws_client):
    env = await setup()
    ws = await hass_ws_client(hass)
    request = {"type": "lovelace/config", "url_path": "roborock-vision"}
    await ws.send_json_auto_id(request)
    answer = await ws.receive_json()
    assert answer["result"] == {"strategy": {"type": "custom:roborock-vision"}}
    await ws.send_json_auto_id({"type": "roborock_vision/vacuums"})
    (vacuum,) = (await ws.receive_json())["result"]["vacuums"]
    assert vacuum["name"] == "Robot"
    entities = vacuum["entities"]
    assert entities["vacuum"] == "vacuum.robot"
    assert entities["battery"] == "sensor.robot"
    assert entities["camera"].startswith("camera.")
    assert {"cleaning_mode", "app_cleaning_mode", "scrub_intensity"} <= set(entities)
    # The name given by the user in Home Assistant wins over the Roborock name.
    device_id = er.async_get(hass).async_get(entities["vacuum"]).device_id
    dr.async_get(hass).async_update_device(device_id, name_by_user="Upstairs")
    await ws.send_json_auto_id({"type": "roborock_vision/vacuums"})
    assert (await ws.receive_json())["result"]["vacuums"][0]["name"] == "Upstairs"
    assert await hass.config_entries.async_unload(env.entry.entry_id)
    assert "roborock-vision" not in hass.data["frontend_panels"]


def test_translations_have_the_same_keys():
    def keys(value, path=""):
        if not isinstance(value, dict):
            return {path}
        return {k for name, v in value.items() for k in keys(v, f"{path}.{name}")}

    reference = keys(json.loads((ROOT / "strings.json").read_text("utf-8")))
    for file in (ROOT / "translations").glob("*.json"):
        assert keys(json.loads(file.read_text("utf-8"))) == reference, file.name


def test_card_texts_have_the_same_keys():
    source = (ROOT / "frontend" / "roborock-vision.js").read_text("utf-8")
    block = source.split("const TEXTS = {", 1)[1].split("\n};", 1)[0]
    english, french = block.split("\n  fr: {")
    # Remove the texts themselves, then list the names before each colon.
    names = [
        set(re.findall(r"(\w+):", re.sub(r'"[^"]*"', "", part.replace("en: {", ""))))
        for part in (english, french)
    ]
    assert len(names[0]) > 40 and names[0] == names[1]
    used = set(re.findall(r'text\([\w.]+, "(\w+)"\)', source))
    assert used <= names[0]
