"""Tests of the cleaning modes and of the clean action."""

import pytest
from homeassistant.core import Context, State
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import mock_restore_cache
from roborock.roborock_typing import RoborockCommand

from .conftest import REFUSED, FakeVacuum


@pytest.fixture(autouse=True)
def _raw_commands(monkeypatch):
    """Accept commands given by name, like the real library."""
    original = FakeVacuum.handle

    async def handle(self, channel, command, params):
        if isinstance(command, RoborockCommand):
            return await original(self, channel, command, params)
        self.log.append((channel, command, params))
        return ["ok"]

    monkeypatch.setattr(FakeVacuum, "handle", handle)


def select(hass, key):
    registry = er.async_get(hass)
    return registry.async_get_entity_id(
        "select", "roborock_vision", f"secret-duid_{key}"
    )


async def choose(hass, key, option):
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": select(hass, key), "option": option},
        blocking=True,
    )
    return hass.states.get(select(hass, key)).state


async def clean(hass, **data):
    await hass.services.async_call(
        "roborock_vision", "clean", {"entity_id": "vacuum.robot", **data}, blocking=True
    )


SEQUENCE = "app_set_clean_sequence_type"


async def test_vacuum_then_mop(hass, setup):
    env = await setup()
    assert await choose(hass, "app_cleaning_mode", "vac_then_mop") == "vac_then_mop"
    # Max+ is not allowed while mopping; the water flow in use is kept.
    assert env.vacuum.params(SEQUENCE) == [
        {
            "fan_power": 104,
            "mop_mode": 300,
            "mop_power": 1,
            "water_box_mode": 230,
            "repeat": 1,
            "type": 1,
        }
    ]
    await clean(hass)
    assert env.vacuum.params("APP_START") == [[{"clean_mop": 1}]]
    await clean(hass, rooms=[3, 5])
    (rooms,) = env.vacuum.params("APP_SEGMENT_CLEAN")
    assert rooms[0]["segments"] == [3, 5]
    # The mode is sent again before each start.
    assert [p["type"] for p in env.vacuum.params(SEQUENCE)] == [1, 1, 1]


async def test_other_modes(hass, setup):
    env = await setup()
    for option in ("vacuum", "mop", "smart_mode"):
        await choose(hass, "app_cleaning_mode", option)
    sent = [params[0] for params in env.vacuum.params("SET_CLEAN_MOTOR_MODE")]
    assert (sent[0]["fan_power"], sent[0]["water_box_mode"]) == (108, 200)
    assert (sent[1]["fan_power"], sent[1]["water_box_mode"]) == (105, 230)
    assert (sent[2]["fan_power"], sent[2]["water_box_mode"]) == (110, 209)


async def test_mode_changed_in_the_app(hass, setup):
    env = await setup()
    await choose(hass, "app_cleaning_mode", "vac_then_mop")
    env.coordinator.properties_api.status.current_cleaning_mode_name = "mop"
    env.coordinator.async_update_listeners()
    assert hass.states.get(select(hass, "app_cleaning_mode")).state == "mop"


async def test_leaving_smartplan_uses_normal_settings(hass, setup):
    env = await setup()
    status = env.coordinator.properties_api.status
    status.fan_power, status.water_box_mode, status.mop_mode = 110, 209, 306
    await choose(hass, "app_cleaning_mode", "vac_and_mop")
    (params,) = env.vacuum.params(SEQUENCE)
    assert (params["fan_power"], params["water_box_mode"], params["mop_mode"]) == (
        102,
        210,
        300,
    )


async def test_scrub_intensity(hass, setup):
    env = await setup()
    assert await choose(hass, "scrub_intensity", "extreme") == "extreme"
    assert env.vacuum.params(SEQUENCE)[0]["mop_power"] == 4


async def test_refused_mode_is_not_remembered(hass, setup, monkeypatch):
    await setup()

    async def refuse(*args):
        raise REFUSED

    monkeypatch.setattr(FakeVacuum, "handle", refuse)
    with pytest.raises(HomeAssistantError):
        await choose(hass, "app_cleaning_mode", "vac_then_mop")
    assert hass.states.get(select(hass, "app_cleaning_mode")).state == "vac_and_mop"
    with pytest.raises(HomeAssistantError):
        await choose(hass, "scrub_intensity", "soft")
    assert hass.states.get(select(hass, "scrub_intensity")).state == "standard"


async def test_sequence_is_restored(hass, setup):
    mock_restore_cache(hass, [State("select.none_app_cleaning_mode", "vac_then_mop")])
    er.async_get(hass).async_get_or_create(
        "select",
        "roborock_vision",
        "secret-duid_app_cleaning_mode",
        suggested_object_id="none_app_cleaning_mode",
    )
    await setup()
    assert hass.states.get(select(hass, "app_cleaning_mode")).state == "vac_then_mop"


async def test_vacuum_without_sequence(hass, setup):
    env = await setup(sequence=False)
    assert select(hass, "app_cleaning_mode") is None
    await clean(hass)
    assert env.vacuum.params("APP_START") == [[]]
    await clean(hass, rooms=[2])
    assert env.vacuum.params("APP_SEGMENT_CLEAN") == [[{"segments": [2], "repeat": 1}]]
    assert not env.vacuum.params(SEQUENCE)


async def test_clean_checks_the_user_and_the_entity(hass, setup, hass_read_only_user):
    env = await setup()
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            "roborock_vision",
            "clean",
            {"entity_id": "vacuum.robot"},
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )
    with pytest.raises(HomeAssistantError):
        await clean(hass, entity_id="vacuum.other")
    assert not env.vacuum.params("APP_START")
