"""Tests of remote driving."""

import pytest
from homeassistant.exceptions import HomeAssistantError
from roborock.roborock_typing import RoborockCommand

from .conftest import TIMEOUT
from .test_camera import watch


async def drive(ws, entity_id, direction):
    await ws.send_json_auto_id(
        {
            "type": "roborock_vision/drive",
            "entity_id": entity_id,
            "direction": direction,
        }
    )
    return await ws.receive_json()


async def test_drive(hass, setup, hass_ws_client):
    env = await setup()
    camera, vacuum = env.camera(), env.vacuum
    await watch(camera)
    ws = await hass_ws_client(hass)
    for direction in ("forward", "left", "right"):
        assert (await drive(ws, camera.entity_id, direction))["success"]
    moves = [params[0] for params in vacuum.params("APP_RC_MOVE")]
    assert [move["seqnum"] for move in moves] == [1, 2, 3]
    assert moves[0]["velocity"] > 0
    assert moves[1]["omega"] > 0 > moves[2]["omega"]
    assert all(move["duration"] < 1000 for move in moves)
    assert len(vacuum.channels("APP_RC_START")) == 1

    camera.close_webrtc_session("s1")
    await hass.async_block_till_done()
    assert len(vacuum.channels("APP_RC_END")) == 1
    refused = await drive(ws, camera.entity_id, "forward")
    assert not refused["success"] and "video" in refused["error"]["message"]
    assert len(vacuum.channels("APP_RC_MOVE")) == 3
    assert not (await drive(ws, "camera.other", "forward"))["success"]


async def test_error_can_be_translated(hass, setup, hass_ws_client):
    env = await setup()
    ws = await hass_ws_client(hass)
    error = (await drive(ws, env.camera().entity_id, "forward"))["error"]
    assert error["translation_key"] == "drive_needs_video"
    assert error["translation_domain"] == "roborock_vision"


async def test_read_only_user_cannot_drive(
    hass, setup, hass_ws_client, hass_read_only_access_token
):
    env = await setup()
    await watch(env.camera())
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    answer = await drive(ws, env.camera().entity_id, "forward")
    assert answer["error"]["code"] == "unauthorized"
    assert not env.vacuum.channels("APP_RC_START")


async def test_not_during_a_cleaning(setup):
    env = await setup()
    await watch(env.camera())
    env.vacuum.replies[RoborockCommand.GET_STATUS] = [{"state": 18, "in_cleaning": 3}]
    with pytest.raises(HomeAssistantError) as error:
        await env.camera().async_drive(0.2, 0)
    assert error.value.translation_key == "drive_while_cleaning"
    assert not env.vacuum.channels("APP_RC_START")


async def test_starts_over_after_a_failure(setup):
    env = await setup()
    await watch(env.camera())
    env.vacuum.replies[RoborockCommand.APP_RC_MOVE] = TIMEOUT
    with pytest.raises(HomeAssistantError):
        await env.camera().async_drive(0.2, 0)
    del env.vacuum.replies[RoborockCommand.APP_RC_MOVE]
    await env.camera().async_drive(0.2, 0)
    assert len(env.vacuum.channels("APP_RC_START")) == 2
    assert [p[0]["seqnum"] for p in env.vacuum.params("APP_RC_MOVE")] == [1, 1]


async def test_new_viewer_ends_the_driving_of_the_previous_one(setup):
    env = await setup()
    await watch(env.camera())
    await env.camera().async_drive(0.2, 0)
    await watch(env.camera(), "s2")
    assert len(env.vacuum.channels("APP_RC_END")) == 1
