"""Fixtures: a simulated vacuum behind the real Roborock coordinator class."""

import asyncio
import json
import logging
from base64 import b64encode
from types import SimpleNamespace

import pytest
from homeassistant.components.camera.const import DATA_COMPONENT
from homeassistant.components.roborock.coordinator import RoborockDataUpdateCoordinator
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockModule,
    mock_integration,
)
from roborock.exceptions import RoborockException
from roborock.roborock_typing import RoborockCommand

from custom_components.roborock_vision import camera as camera_module

TIMEOUT = RoborockException("Command timed out after 10s")
REFUSED = RoborockException({"code": -10000, "message": "password error"})
DIGEST = "secret-digest"


def encoded(value) -> str:
    """Encode a payload like the vacuum does."""
    return b64encode(json.dumps(value).encode()).decode()


class FakeVacuum:
    """Answers commands and remembers them."""

    def __init__(self) -> None:
        self.log = []
        self.replies = {}
        self.cloud_works = True
        self.cloud_hangs = False
        self._sdp_polls = 0

    def channels(self, name: str) -> list[str]:
        """Return the channels a command was sent on."""
        return [channel for channel, command, _ in self.log if command == name]

    def params(self, name: str) -> list:
        """Return the parameters a command was sent with."""
        return [params for _, command, params in self.log if command == name]

    async def handle(self, channel, command, params):
        """Answer one command."""
        self.log.append((channel, command.name, params))
        if channel == "cloud" and self.cloud_hangs:
            await asyncio.sleep(99)
        if channel == "cloud" and not self.cloud_works:
            raise TIMEOUT
        reply = self.replies.get(command)
        if callable(reply):
            reply = reply()
        if isinstance(reply, Exception):
            raise reply
        if reply is not None:
            return reply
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
            driving = self.channels("APP_RC_START")
            return [{"state": 7 if driving else 8, "in_cleaning": 0}]
        return ["ok"]


class FakeCoordinator(RoborockDataUpdateCoordinator):
    """The real class, so that isinstance checks are tested, without a device."""

    duid = "secret-duid"
    duid_slug = "secret_duid"

    def __init__(self, hass, vacuum: FakeVacuum, video: bool, sequence: bool) -> None:
        DataUpdateCoordinator.__init__(
            self, hass, logging.getLogger(__name__), name="fake", config_entry=None
        )
        self.refreshes = 0
        self.device_info = {
            "identifiers": {("roborock", self.duid)},
            "name": "Robot",
            "model": "roborock.vacuum.test",
            "sw_version": "1.2.3",
        }
        self.properties_api = SimpleNamespace(
            device_features=SimpleNamespace(
                is_video_monitor_supported=video,
                is_clean_then_mop_mode_supported=sequence,
                is_pure_clean_mop_supported=True,
                is_smart_clean_mode_set_supported=True,
                is_water_slide_mode_supported=True,
            ),
            status=SimpleNamespace(
                fan_power=108,
                water_box_mode=230,
                mop_mode=300,
                current_map=0,
                current_cleaning_mode_name="vac_and_mop",
            ),
            home=SimpleNamespace(home_map_info=None, home_map_content=None),
            obstacle_photos=None,
            command=SimpleNamespace(
                send=lambda command, params=None: vacuum.handle(
                    "local", command, params
                )
            ),
            _mqtt_rpc_channel=SimpleNamespace(
                send_command=lambda command, params=None: vacuum.handle(
                    "cloud", command, params
                )
            ),
        )

    async def async_refresh(self) -> None:
        """Count the refreshes instead of asking a vacuum."""
        self.refreshes += 1
        self.async_update_listeners()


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
    """Return a loaded entry of the built-in integration, without devices."""
    mock_integration(hass, MockModule("roborock"))
    entry = MockConfigEntry(domain="roborock", entry_id="account")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    entry.runtime_data = SimpleNamespace(v1=[])
    return entry


@pytest.fixture
async def setup(hass, roborock_entry):
    """Set up the integration with one simulated vacuum."""

    async def _setup(video: bool = True, sequence: bool = True, **options):
        vacuum = FakeVacuum()
        coordinator = FakeCoordinator(hass, vacuum, video, sequence)
        roborock_entry.runtime_data = SimpleNamespace(v1=[coordinator])
        entry = MockConfigEntry(
            domain="roborock_vision",
            data={"roborock_entry_id": "account"},
            options={"camera_pin_hash": DIGEST, **options},
        )
        entry.add_to_hass(hass)
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id="account",
            identifiers={("roborock", coordinator.duid)},
            name="Robot",
        )
        registry = er.async_get(hass)
        slug = coordinator.duid_slug
        for domain, unique_id, key in (
            ("vacuum", slug, "roborock"),
            ("sensor", f"battery_{slug}", None),
            ("select", f"cleaning_mode_{slug}", "cleaning_mode"),
            ("image", f"{slug}_map_Home", None),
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
            vacuum=vacuum,
            coordinator=coordinator,
            entry=entry,
            camera=lambda: next(iter(hass.data[DATA_COMPONENT].entities)),
        )

    return _setup
