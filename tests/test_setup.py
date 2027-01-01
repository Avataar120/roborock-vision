"""Tests of the config flow, the card and the diagnostics."""

import json
import re
from pathlib import Path
from typing import ClassVar

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from roborock.data import UserData
from roborock.exceptions import (
    RoborockAccountDoesNotExist,
    RoborockException,
    RoborockInvalidCode,
    RoborockInvalidCredentials,
    RoborockNoUserAgreement,
    RoborockRateLimit,
    RoborockTooFrequentCodeRequests,
)

from custom_components.roborock_vision import account, config_flow
from custom_components.roborock_vision.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import DIGEST, EMAIL, LOGIN, USER

ROOT = Path(__file__).parents[1] / "custom_components" / "roborock_vision"


class FakeApi:
    """The login of the Roborock cloud."""

    errors: ClassVar[list[Exception | None]] = []
    created: ClassVar[list[tuple]] = []
    rruid = USER["rruid"]

    def __init__(self, username, base_url=None, session=None) -> None:
        self.created.append((username, base_url))

    async def _answer(self):
        if self.errors and (error := self.errors.pop(0)):
            raise error

    async def request_code_v4(self):
        await self._answer()

    async def code_login_v4(self, code):
        await self._answer()
        return UserData.from_dict({**USER, "rruid": self.rruid})

    @property
    async def base_url(self):
        return LOGIN["base_url"]


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(config_flow, "RoborockApiClient", FakeApi)
    monkeypatch.setattr(FakeApi, "errors", [])
    monkeypatch.setattr(FakeApi, "created", [])
    return FakeApi


ACCOUNT = {"username": f" {EMAIL} ", "region": "auto"}


async def test_config_flow(hass, roborock_entry, cloud, api):
    flow = hass.config_entries.flow
    result = await flow.async_init("roborock_vision", context={"source": "user"})
    assert result["step_id"] == "user"
    for error, key in (
        (RoborockAccountDoesNotExist("x"), "invalid_email"),
        (RoborockTooFrequentCodeRequests("x"), "too_many_codes"),
        (RoborockNoUserAgreement("x"), "user_agreement"),
        (RoborockException("x"), "cannot_connect"),
        (TimeoutError(), "cannot_connect"),
    ):
        api.errors.append(error)
        result = await flow.async_configure(result["flow_id"], ACCOUNT)
        assert result["errors"] == {"base": key}
    result = await flow.async_configure(result["flow_id"], {**ACCOUNT, "region": "us"})
    assert api.created[0] == (EMAIL, None)
    assert api.created[-1] == (EMAIL, "https://usiot.roborock.com")
    assert result["step_id"] == "code"
    api.errors.append(RoborockInvalidCode("x"))
    result = await flow.async_configure(result["flow_id"], {"code": "1"})
    assert result["errors"] == {"base": "invalid_code"}
    result = await flow.async_configure(result["flow_id"], {"code": " 123456 "})
    assert result["step_id"] == "pattern"
    result = await flow.async_configure(result["flow_id"], {"camera_pin": "12"})
    assert result["errors"] == {"base": "invalid_pattern"}
    result = await flow.async_configure(result["flow_id"], {"camera_pin": "14789"})
    assert result["type"] == "create_entry"
    assert "14789" not in str(result["options"])
    assert result["data"] == {
        "username": EMAIL,
        "base_url": LOGIN["base_url"],
        "user_data": UserData.from_dict(USER).as_dict(),
    }
    await hass.async_block_till_done()
    assert result["result"].state is ConfigEntryState.LOADED

    result = await flow.async_init("roborock_vision", context={"source": "user"})
    result = await flow.async_configure(result["flow_id"], ACCOUNT)
    result = await flow.async_configure(result["flow_id"], {"code": "123456"})
    assert result["reason"] == "already_configured"


async def test_pattern_is_optional(hass, roborock_entry, cloud, api):
    flow = hass.config_entries.flow
    result = await flow.async_init("roborock_vision", context={"source": "user"})
    result = await flow.async_configure(result["flow_id"], ACCOUNT)
    result = await flow.async_configure(result["flow_id"], {"code": "123456"})
    result = await flow.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry" and result["options"] == {}
    await hass.async_block_till_done()


async def test_needs_the_built_in_integration(hass):
    result = await hass.config_entries.flow.async_init(
        "roborock_vision", context={"source": "user"}
    )
    assert result["reason"] == "no_roborock"


async def test_update_from_version_0_1(hass, roborock_entry, cloud, api):
    """The pattern is kept and the login is asked."""
    entry = MockConfigEntry(
        domain="roborock_vision",
        version=1,
        data={"roborock_entry_id": "account"},
        options={"camera_pin_hash": DIGEST, "dashboard": True, "dashboard_title": "X"},
    )
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert (entry.version, entry.options) == (2, {"camera_pin_hash": DIGEST})
    (progress,) = hass.config_entries.flow.async_progress()
    assert progress["step_id"] == "reauth_confirm"
    flow = hass.config_entries.flow
    result = await flow.async_configure(progress["flow_id"], {})
    assert result["step_id"] == "user"
    result = await flow.async_configure(result["flow_id"], ACCOUNT)
    result = await flow.async_configure(result["flow_id"], {"code": "123456"})
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.unique_id == USER["rruid"]
    assert entry.options == {"camera_pin_hash": DIGEST}


async def test_login_again(hass, setup, cloud, api, monkeypatch):
    env = await setup()
    cloud.params.unauthorized_hook()
    await hass.async_block_till_done()
    (progress,) = hass.config_entries.flow.async_progress()
    flow = hass.config_entries.flow
    monkeypatch.setattr(api, "rruid", "another")
    await flow.async_configure(progress["flow_id"], {})
    await flow.async_configure(progress["flow_id"], ACCOUNT)
    result = await flow.async_configure(progress["flow_id"], {"code": "123456"})
    assert result["reason"] == "unique_id_mismatch"
    assert env.entry.data == LOGIN


@pytest.mark.parametrize(
    ("error", "state"),
    [
        (RoborockInvalidCredentials("x"), ConfigEntryState.SETUP_ERROR),
        (RoborockException("x"), ConfigEntryState.SETUP_RETRY),
        (TimeoutError(), ConfigEntryState.SETUP_RETRY),
    ],
)
async def test_cloud_errors(hass, roborock_entry, cloud, error, state):
    cloud.home.side_effect = error
    entry = MockConfigEntry(domain="roborock_vision", version=2, data=LOGIN)
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is state


async def test_account(hass, setup):
    """Only the vacuums that speak the protocol are used, on their own device."""
    env = await setup()
    assert [v.duid for v in env.entry.runtime_data.vacuums] == ["secret-duid"]
    device = dr.async_get(hass).async_get(env.device.id)
    assert device.name == "Robot"
    registry = er.async_get(hass)
    camera = registry.async_get(env.camera().entity_id)
    ours = dr.async_get(hass).async_get(camera.device_id)
    assert (ours.name, ours.model) == ("Robot", "roborock.vacuum.test")
    assert camera.entity_id == "camera.robot_camera"


async def test_stored_devices_when_the_cloud_is_limited(hass, setup, cloud):
    env = await setup()
    cloud.home.side_effect = RoborockRateLimit("x")
    assert await hass.config_entries.async_reload(env.entry.entry_id)
    (vacuum,) = env.entry.runtime_data.vacuums
    assert vacuum.duid == env.coordinator.duid and vacuum.last_update_success
    await hass.config_entries.async_remove(env.entry.entry_id)
    store = account.home_store(hass, env.entry)
    assert await store.async_load() is None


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
    assert DIGEST not in text and "secret" not in text and EMAIL not in text


async def test_options_keep_the_pattern(hass, setup):
    env = await setup()
    options = hass.config_entries.options
    result = await options.async_init(env.entry.entry_id)
    result = await options.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry"
    assert env.entry.options["camera_pin_hash"] == DIGEST
    result = await options.async_init(env.entry.entry_id)
    await options.async_configure(result["flow_id"], {"camera_pin": "14789"})
    assert env.entry.options["camera_pin_hash"] != DIGEST


async def test_dashboard(hass, setup, hass_ws_client):
    await setup()
    ws = await hass_ws_client(hass)
    # The dashboard is never added by the integration itself.
    assert "roborock-vision" not in hass.data["frontend_panels"]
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


async def test_vacuum_offline_at_first_then_reload(hass, setup, cloud):
    data = cloud.home.return_value
    for device in data.devices:
        device.online = False
    env = await setup()
    assert not hass.states.async_entity_ids("camera")
    for _ in range(3):
        await env.coordinator.async_refresh()
        await hass.async_block_till_done()
    assert len(hass.states.async_entity_ids("camera")) == 1
    assert await hass.config_entries.async_reload(env.entry.entry_id)
    assert env.entry.state is ConfigEntryState.LOADED
