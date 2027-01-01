"""Tests of the cleaning modes and of the clean action."""

import pytest
from homeassistant.core import Context, State
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    mock_restore_cache_with_extra_data,
)

from .conftest import REFUSED, SEQUENCE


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


async def test_vacuum_then_mop(hass, setup):
    env = await setup()
    assert await choose(hass, "app_cleaning_mode", "vac_then_mop") == "vac_then_mop"
    # Only the order changes: the rest is what the vacuum reports.
    assert env.vacuum.params(SEQUENCE) == [
        {
            "fan_power": 104,
            "mop_mode": 300,
            "water_box_mode": 230,
            "repeat": 2,
            "type": 1,
        }
    ]
    await clean(hass)
    assert env.vacuum.params("APP_START") == [[{"clean_mop": 1}]]
    await clean(hass, rooms=[3, 5])
    assert env.vacuum.params("APP_SEGMENT_CLEAN") == [
        [{"segments": [3, 5], "repeat": 2}]
    ]
    # Starting a cleaning sends no setting.
    assert len(env.vacuum.params(SEQUENCE)) == 1


async def test_other_modes_and_back(hass, setup):
    env = await setup()
    for option in ("vacuum", "mop", "smart_mode"):
        assert await choose(hass, "app_cleaning_mode", option) == option
    sent = [params[0] for params in env.vacuum.params("SET_CLEAN_MOTOR_MODE")]
    assert sent == [
        {"fan_power": 104, "water_box_mode": 200, "mop_mode": 300},
        {"fan_power": 105, "water_box_mode": 230, "mop_mode": 300},
        {"fan_power": 110, "water_box_mode": 209, "mop_mode": 306},
    ]
    # The levels in use before those modes come back.
    await choose(hass, "app_cleaning_mode", "vac_and_mop")
    (params,) = env.vacuum.params(SEQUENCE)
    assert (params["fan_power"], params["water_box_mode"]) == (104, 230)
    assert params["mop_mode"] == 300


async def test_mode_changed_in_the_app(hass, setup):
    env = await setup()
    env.vacuum.status["seq_type"] = 1
    await env.coordinator.async_refresh()
    assert hass.states.get(select(hass, "app_cleaning_mode")).state == "vac_then_mop"
    env.vacuum.status["fan_power"] = 106
    await env.coordinator.async_refresh()
    assert hass.states.get(select(hass, "app_cleaning_mode")).state == "unknown"


@pytest.mark.parametrize(
    "status",
    [
        {"fan_power": 110, "water_box_mode": 209, "mop_mode": 306},
        {"water_box_mode": 200},
        {"fan_power": 108},
        {"mop_mode": None},
    ],
)
async def test_unknown_level_sends_nothing(hass, setup, status):
    env = await setup(**status)
    with pytest.raises(HomeAssistantError) as error:
        await choose(hass, "app_cleaning_mode", "vac_then_mop")
    assert error.value.translation_key == "settings_unknown"
    assert not env.vacuum.params(SEQUENCE)
    assert not env.vacuum.params("SET_CLEAN_MOTOR_MODE")


async def test_levels_are_kept_over_a_restart(hass, setup):
    er.async_get(hass).async_get_or_create(
        "select",
        "roborock_vision",
        "secret-duid_app_cleaning_mode",
        suggested_object_id="mode",
    )
    levels = {"fan_power": 102, "water_box_mode": 210, "mop_mode": 303}
    mock_restore_cache_with_extra_data(
        hass, [(State("select.mode", "smart_mode"), levels)]
    )
    env = await setup(fan_power=110, water_box_mode=209, mop_mode=306)
    await choose(hass, "app_cleaning_mode", "vac_and_mop")
    (params,) = env.vacuum.params(SEQUENCE)
    assert levels.items() <= params.items()


async def test_scrub_intensity(hass, setup):
    env = await setup()
    assert hass.states.get(select(hass, "scrub_intensity")).state == "unknown"
    assert await choose(hass, "scrub_intensity", "extreme") == "extreme"
    (params,) = env.vacuum.params(SEQUENCE)
    assert (params["mop_power"], params["type"]) == (4, 0)
    # Not repeated with a later choice: the vacuum does not report it.
    await choose(hass, "app_cleaning_mode", "vac_then_mop")
    assert "mop_power" not in env.vacuum.params(SEQUENCE)[1]
    await choose(hass, "app_cleaning_mode", "vacuum")
    with pytest.raises(HomeAssistantError) as error:
        await choose(hass, "scrub_intensity", "soft")
    assert error.value.translation_key == "scrub_needs_mopping"


async def test_refused_mode(hass, setup):
    env = await setup()
    env.vacuum.replies[SEQUENCE] = REFUSED
    with pytest.raises(HomeAssistantError):
        await choose(hass, "app_cleaning_mode", "vac_then_mop")
    assert hass.states.get(select(hass, "app_cleaning_mode")).state == "vac_and_mop"
    with pytest.raises(HomeAssistantError):
        await choose(hass, "scrub_intensity", "soft")
    assert hass.states.get(select(hass, "scrub_intensity")).state == "unknown"
    assert len(env.vacuum.params(SEQUENCE)) == 2


async def test_vacuum_without_sequence(hass, setup):
    env = await setup(sequence=False, seq_type=None, repeat=None)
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
