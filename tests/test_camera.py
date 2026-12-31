"""Tests of the video negotiation."""

import asyncio

import pytest
from homeassistant.components.camera import WebRTCAnswer, WebRTCCandidate
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from roborock.roborock_typing import RoborockCommand
from webrtc_models import RTCIceCandidateInit

from .conftest import DIGEST, REFUSED

OFFER = (
    "v=0\r\no=- 1 2 IN IP4 127.0.0.1\r\ns=-\r\nt=0 0\r\n"
    "m=video 9 UDP/TLS/RTP/SAVPF 96\r\nc=IN IP4 0.0.0.0\r\na=mid:0\r\n"
    "a=rtpmap:96 H264/90000\r\n"
)


def answers(messages) -> list[str]:
    return [item.answer for item in messages if isinstance(item, WebRTCAnswer)]


async def watch(camera, session="s1"):
    messages = []
    await camera.async_handle_async_webrtc_offer(OFFER, session, messages.append)
    return messages


async def test_video(hass, setup):
    env = await setup()
    camera, vacuum, messages = env.camera(), env.vacuum, []
    task = hass.async_create_task(
        camera.async_handle_async_webrtc_offer(OFFER, "s1", messages.append)
    )
    await asyncio.sleep(0.02)
    await camera.async_on_webrtc_candidate(
        "s1", RTCIceCandidateInit("browser", sdp_mid="0", sdp_m_line_index=0)
    )
    await task
    await asyncio.sleep(0.1)
    assert answers(messages) == ["ANSWER"]
    assert sum(isinstance(item, WebRTCCandidate) for item in messages) == 1
    assert camera.is_streaming
    assert len(vacuum.channels("SEND_ICE_TO_ROBOT")) == 1
    assert not vacuum.channels("STOP_CAMERA_PREVIEW")
    assert {channel for channel, _, _ in vacuum.log} == {"cloud"}
    camera.close_webrtc_session("s1")
    await hass.async_block_till_done()
    assert len(vacuum.channels("STOP_CAMERA_PREVIEW")) == 1
    assert not camera.is_streaming


@pytest.mark.parametrize(
    ("cloud_works", "channel"), [(True, "cloud"), (False, "local")]
)
async def test_refused_pattern_is_sent_once(setup, cloud_works, channel):
    env = await setup()
    env.vacuum.cloud_works = cloud_works
    env.vacuum.replies[RoborockCommand.CHECK_HOMESEC_PASSWORD] = REFUSED
    if not cloud_works:
        env.camera()._cloud_bad_until = float("inf")
    with pytest.raises(HomeAssistantError) as error:
        await watch(env.camera())
    assert error.value.translation_key == "pattern_refused"
    assert env.vacuum.channels("CHECK_HOMESEC_PASSWORD") == [channel]
    assert not env.vacuum.channels("START_CAMERA_PREVIEW")
    assert not env.vacuum.channels("STOP_CAMERA_PREVIEW")


@pytest.mark.parametrize("hangs", [True, False])
async def test_silent_cloud_uses_local(setup, hangs):
    env = await setup()
    env.vacuum.cloud_works = False
    env.vacuum.cloud_hangs = hangs
    assert answers(await watch(env.camera())) == ["ANSWER"]
    assert sum(channel == "cloud" for channel, _, _ in env.vacuum.log) <= 2


async def test_leftover_preview_is_released(setup):
    env = await setup()
    calls = []

    def start():
        calls.append(1)
        return REFUSED if len(calls) == 1 else ["ok"]

    env.vacuum.replies[RoborockCommand.START_CAMERA_PREVIEW] = start
    assert answers(await watch(env.camera())) == ["ANSWER"]
    assert len(calls) == 2
    assert len(env.vacuum.channels("STOP_CAMERA_PREVIEW")) == 1


async def test_preview_always_refused(setup):
    env = await setup()
    env.vacuum.replies[RoborockCommand.START_CAMERA_PREVIEW] = REFUSED
    with pytest.raises(HomeAssistantError):
        await watch(env.camera())
    assert len(env.vacuum.channels("START_CAMERA_PREVIEW")) == 2


async def test_no_answer(setup):
    env = await setup()
    env.vacuum.replies[RoborockCommand.GET_DEVICE_SDP] = [{"dev_sdp": "retry"}]
    with pytest.raises(HomeAssistantError):
        await watch(env.camera())
    assert len(env.vacuum.channels("STOP_CAMERA_PREVIEW")) == 1
    assert not env.camera().is_streaming


async def test_viewer_leaves_early(hass, setup):
    env = await setup()
    env.vacuum.replies[RoborockCommand.GET_DEVICE_SDP] = [{"dev_sdp": "retry"}]
    task = hass.async_create_task(watch(env.camera()))
    await asyncio.sleep(0.15)
    env.camera().close_webrtc_session("s1")
    await task
    await hass.async_block_till_done()
    assert len(env.vacuum.channels("STOP_CAMERA_PREVIEW")) == 1


async def test_second_viewer_replaces_first(hass, setup):
    env = await setup()
    await watch(env.camera(), "s1")
    await watch(env.camera(), "s2")
    assert len(env.vacuum.channels("STOP_CAMERA_PREVIEW")) == 1
    env.camera().close_webrtc_session("s1")
    await hass.async_block_till_done()
    assert env.camera().is_streaming


async def test_features_known_after_startup(hass, setup):
    env = await setup(video=False)
    assert not hass.states.async_all("camera")
    env.coordinator.properties_api.device_features.is_video_monitor_supported = True
    for _ in range(2):
        env.coordinator.async_update_listeners()
        await hass.async_block_till_done()
    assert len(hass.states.async_all("camera")) == 1


async def test_renamed_entity(hass, setup):
    env = await setup()
    er.async_get(hass).async_update_entity(
        env.camera().entity_id, new_entity_id="camera.renamed"
    )
    await hass.async_block_till_done()
    assert env.camera().entity_id == "camera.renamed"
    assert answers(await watch(env.camera())) == ["ANSWER"]


async def test_unload_and_roborock_reload(hass, setup, roborock_entry, caplog):
    env = await setup()
    await watch(env.camera())
    assert await hass.config_entries.async_unload(env.entry.entry_id)
    assert env.vacuum.channels("STOP_CAMERA_PREVIEW")
    for callback in list(roborock_entry._on_unload):
        callback()
    await hass.async_block_till_done()
    assert env.entry.state is ConfigEntryState.NOT_LOADED
    assert await hass.config_entries.async_setup(env.entry.entry_id)
    roborock_entry._on_unload[-1]()
    await hass.async_block_till_done()
    assert env.entry.state is ConfigEntryState.LOADED
    assert "Traceback" not in caplog.text


async def test_log_has_no_secret(setup, caplog):
    caplog.set_level("DEBUG", "custom_components.roborock_vision")
    env = await setup()
    env.vacuum.cloud_works = False
    await watch(env.camera())
    env.vacuum.replies[RoborockCommand.CHECK_HOMESEC_PASSWORD] = REFUSED
    with pytest.raises(HomeAssistantError):
        await watch(env.camera(), "s2")
    ours = [r.getMessage() for r in caplog.records if "roborock_vision" in r.name]
    assert ours
    assert not [text for text in ours if DIGEST in text or "secret-duid" in text]
