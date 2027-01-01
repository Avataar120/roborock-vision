"""Fixtures: a simulated vacuum behind the real account, client and coordinator."""

import asyncio
import json
from base64 import b64encode
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.components.camera.const import DATA_COMPONENT
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockModule,
    mock_integration,
)
from roborock.data import HomeData
from roborock.exceptions import RoborockException
from roborock.roborock_typing import RoborockCommand

from custom_components.roborock_vision import account as account_module
from custom_components.roborock_vision import camera as camera_module
from custom_components.roborock_vision.client import VacuumClient, VacuumRefused
from custom_components.roborock_vision.coordinator import VacuumCoordinator

NO_ANSWER = TimeoutError()
REFUSED = VacuumRefused("password error")
DIGEST = "secret-digest"
DUID = "secret-duid"
SLUG = "secret_duid"
EMAIL = "someone@example.com"
SEQUENCE = "app_set_clean_sequence_type"

USER = {
    "uid": 1,
    "token": "secret-token",
    "rruid": "secret-rruid",
    "region": "eu",
    "countrycode": "33",
    "country": "FR",
    "nickname": "someone",
    "rriot": {
        "u": "secret-u",
        "s": "secret-s",
        "h": "secret-h",
        "k": "secret-k",
        "r": {
            "r": "EU",
            "a": "https://api.example.com",
            "m": "ssl://mqtt.example.com:8883",
            "l": "https://wood.example.com",
        },
    },
}
LOGIN = {
    "username": EMAIL,
    "base_url": "https://euiot.roborock.com",
    "user_data": USER,
}


def home_data(online: bool = True) -> HomeData:
    """Return an account with a vacuum, and two devices that must be left out."""

    def device(duid, product, version):
        return {
            "duid": duid,
            "name": "Robot",
            "localKey": "0123456789abcdef",
            "productId": product,
            "fv": "1.2.3",
            "pv": version,
            "online": online,
            "activeTime": 0,
            "timeZoneId": "Europe/Paris",
        }

    def product(number, model, category):
        return {
            "id": number,
            "name": model,
            "model": model,
            "category": category,
            "capability": 0,
            "schema": [],
        }

    return HomeData.from_dict(
        {
            "id": 1,
            "name": "Home",
            "products": [
                product("p1", "roborock.vacuum.test", "robot.vacuum.cleaner"),
                product("p2", "roborock.vacuum.sc01", "robot.vacuum.cleaner"),
                product("p3", "roborock.wm.test", "roborock.wm"),
            ],
            "devices": [
                device(DUID, "p1", "1.0"),
                device("q7", "p2", "B01"),
                device("washer", "p3", "A01"),
            ],
            "receivedDevices": [],
            "rooms": [{"id": 900, "name": "Kitchen"}],
        }
    )


def encoded(value) -> str:
    """Encode a payload like the vacuum does."""
    return b64encode(json.dumps(value).encode()).decode()


class FakeVacuum:
    """Answers commands, remembers them, and applies the ones that change a mode."""

    def __init__(self) -> None:
        self.log = []
        self.replies = {}
        self.cloud_works = True
        self.cloud_hangs = False
        self._sdp_polls = 0
        self.status = {
            "state": 8,
            "in_cleaning": 0,
            "fan_power": 104,
            "water_box_mode": 230,
            "mop_mode": 300,
            "seq_type": 0,
            "repeat": 2,
            "map_status": 0,
        }

    def channels(self, name: str) -> list[str]:
        """Return the channels a command was sent on."""
        return [channel for channel, command, _ in self.log if command == name]

    def params(self, name: str) -> list:
        """Return the parameters a command was sent with."""
        return [params for _, command, params in self.log if command == name]

    async def handle(self, channel, command, params):
        """Answer one command."""
        self.log.append((channel, getattr(command, "name", command), params))
        if channel == "cloud" and self.cloud_hangs:
            await asyncio.sleep(99)
        if channel == "cloud" and not self.cloud_works:
            raise NO_ANSWER
        reply = self.replies.get(command)
        if callable(reply):
            reply = reply()
        if isinstance(reply, Exception):
            raise reply
        if reply is not None:
            return reply
        if command == SEQUENCE:
            self.status.update(params, seq_type=params["type"])
        if command is RoborockCommand.SET_CLEAN_MOTOR_MODE:
            self.status.update(params[0])
        if command is RoborockCommand.APP_RC_START:
            self.status["state"] = 7
        if command is RoborockCommand.GET_DEVICE_SDP:
            self._sdp_polls += 1
            if self._sdp_polls < 3:
                return [{"dev_sdp": "retry"}]
            return [{"dev_sdp": encoded({"type": "answer", "sdp": "ANSWER"})}]
        if command is RoborockCommand.GET_DEVICE_ICE:
            candidate = {"candidate": "vacuum", "sdpMid": "0", "sdpMLineIndex": 0}
            return [{"dev_ice": [encoded(candidate)]}]
        if command is RoborockCommand.GET_TURN_SERVER:
            return [{"url": "turn:example:1", "user": "u", "pwd": "p"}]
        if command is RoborockCommand.GET_STATUS:
            # The vacuum does not report the scrub intensity.
            return [{k: v for k, v in self.status.items() if k != "mop_power"}]
        if command is RoborockCommand.GET_ROOM_MAPPING:
            return [[2, "900", 1], [7, "901", 1]]
        if command is RoborockCommand.GET_MULTI_MAPS_LIST:
            return [{"map_info": [{"mapFlag": 0, "name": "Home"}]}]
        return ["ok"]


class FakeClient(VacuumClient):
    """The real client, with the simulated vacuum instead of the two connections."""

    def __init__(self, vacuum: FakeVacuum) -> None:
        cloud = SimpleNamespace(
            health_manager=SimpleNamespace(
                on_success=AsyncMock(), on_timeout=AsyncMock()
            )
        )
        super().__init__(cloud, None, None)
        self._vacuum = vacuum
        self.raw_map = None

    async def async_connect_local(self) -> None:
        self._local = SimpleNamespace(is_connected=True, close=lambda: None)

    async def _exchange(self, way, command, params, decoder):
        return await self._vacuum.handle(way, command, params)

    async def read_map(self) -> bytes:
        if self.raw_map is None:
            raise RoborockException("no map")
        return self.raw_map


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def _short_delays(monkeypatch):
    monkeypatch.setattr(camera_module, "_RESTART_DELAY", 0.01)
    monkeypatch.setattr(camera_module, "_CLOUD_TIMEOUT", 0.05)
    monkeypatch.setattr(camera_module, "_SDP_TIMEOUT", 0.6)
    monkeypatch.setattr(camera_module, "_ICE_TIMEOUT", 0.4)
    monkeypatch.setattr(camera_module, "_DRIVE_READY_TIMEOUT", 0.5)


@pytest.fixture
def roborock_entry(hass):
    """Return a loaded entry of the built-in integration, without runtime data."""
    mock_integration(hass, MockModule("roborock"))
    entry = MockConfigEntry(domain="roborock", entry_id="account")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    return entry


@pytest.fixture
def cloud(monkeypatch):
    """Replace the Roborock cloud."""
    fake = SimpleNamespace(
        home=AsyncMock(return_value=home_data()),
        session=SimpleNamespace(close=AsyncMock()),
        params=None,
        vacuum=FakeVacuum(),
    )

    async def create_session(params):
        fake.params = params
        return fake.session

    monkeypatch.setattr(
        account_module,
        "RoborockApiClient",
        lambda *args, **kwargs: SimpleNamespace(get_home_data_v3=fake.home),
    )
    monkeypatch.setattr(account_module, "create_lazy_mqtt_session", create_session)
    monkeypatch.setattr(
        account_module, "VacuumClient", lambda *args: FakeClient(fake.vacuum)
    )
    return fake


@pytest.fixture
async def setup(hass, roborock_entry, cloud, monkeypatch):
    """Set up the integration with one simulated vacuum."""

    async def _setup(
        video: bool = True,
        sequence: bool = True,
        options: dict | None = None,
        **status,
    ):
        cloud.vacuum.status.update(status)
        features = SimpleNamespace(
            is_video_monitor_supported=video,
            is_clean_then_mop_mode_supported=sequence,
            is_pure_clean_mop_supported=True,
            is_smart_clean_mode_set_supported=True,
        )
        monkeypatch.setattr(
            VacuumCoordinator, "_read_features", AsyncMock(return_value=features)
        )
        entry = MockConfigEntry(
            domain="roborock_vision",
            version=2,
            unique_id=USER["rruid"],
            data=LOGIN,
            options={"camera_pin_hash": DIGEST, **(options or {})},
        )
        entry.add_to_hass(hass)
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id="account", identifiers={("roborock", DUID)}, name="Robot"
        )
        registry = er.async_get(hass)
        for domain, unique_id, key in (
            ("vacuum", SLUG, "roborock"),
            ("sensor", f"battery_{SLUG}", None),
            ("select", f"cleaning_mode_{SLUG}", "cleaning_mode"),
            ("image", f"{SLUG}_map_Home", None),
        ):
            registry.async_get_or_create(
                domain,
                "roborock",
                unique_id,
                suggested_object_id="robot",
                translation_key=key,
                config_entry=roborock_entry,
                device_id=device.id,
            )
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        return SimpleNamespace(
            vacuum=cloud.vacuum,
            coordinator=entry.runtime_data.vacuums[0],
            entry=entry,
            device=device,
            camera=lambda: next(iter(hass.data[DATA_COMPONENT].entities)),
        )

    return _setup
