"""Live WebRTC camera for Roborock vacuums.

Based on https://github.com/pickeld/roborock-camera (MIT License, Copyright (c)
2026 pickeld).

The browser talks WebRTC directly to the vacuum. Home Assistant forwards the
offer, the answer and ICE candidates over the existing Roborock connection.
"""

import asyncio
import json
import logging
import time
from base64 import b64decode
from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.camera import (
    Camera,
    CameraEntityFeature,
    WebRTCAnswer,
    WebRTCCandidate,
    WebRTCClientConfiguration,
    WebRTCSendMessage,
)
from homeassistant.components.roborock.coordinator import RoborockDataUpdateCoordinator
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from roborock.exceptions import (
    RoborockConnectionException,
    RoborockException,
    RoborockTimeout,
)
from roborock.roborock_typing import RoborockCommand
from webrtc_models import RTCConfiguration, RTCIceCandidateInit, RTCIceServer

from .const import CONF_CAMERA_PIN_HASH, CONF_ROBOROCK_ENTRY_ID, DOMAIN
from .util import json_b64, sdp_offer_payload, shrink_offer

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1

_SDP_TIMEOUT = 30
_SDP_POLL_DELAY = 0.1
_ICE_TIMEOUT = 30
_ICE_POLL_DELAY = 0.25
_CLOUD_TIMEOUT = 5
_CLOUD_PENALTY = 120
_RESTART_DELAY = 3
# Commands that carry the pattern: a refusal must never be sent again.
_PATTERN_COMMANDS = (
    RoborockCommand.CHECK_HOMESEC_PASSWORD,
    RoborockCommand.START_CAMERA_PREVIEW,
)
_TURN_POLL_ATTEMPTS = 8
# Each move ends by itself, so the vacuum stops if the browser disappears.
_MOVE_DURATION_MS = 700
_MOVE_TIMEOUT = 4
_DRIVE_READY_TIMEOUT = 6
_DRIVE_STATES = (4, 7)
_VIDEO_QUALITY = "HD"


class _SessionSuperseded(Exception):
    """The browser left, or a newer viewer replaced this negotiation."""


class _Unreachable(HomeAssistantError):
    """The vacuum did not answer, as opposed to refusing a command."""


def _is_unreachable(err: Exception) -> bool:
    """Return whether a command failed on the way instead of being refused."""
    if isinstance(err, TimeoutError | RoborockTimeout | RoborockConnectionException):
        return True
    if type(err).__name__ == "MqttSessionException":
        return True
    text = str(err).lower()
    return any(
        part in text
        for part in (
            "timed out",
            "not connected",
            "no available connection",
            "failed to connect",
            "failed to publish",
            "failed to send",
        )
    )


def _first(response: Any) -> Any:
    """Return a single RPC result, unwrapping a one-item list."""
    if isinstance(response, list) and len(response) == 1:
        return response[0]
    return response


def _decode_json(payload: str) -> Any:
    """Decode a base64 JSON signaling payload from the robot."""
    return json.loads(b64decode(payload))


def _is_ice_url(url: str) -> bool:
    """Return whether this is a real STUN or TURN address.

    Before a preview starts, the vacuum answers ``retry`` instead of an address.
    Passing that to the browser prevents the player from opening.
    """
    return url.startswith(("turn:", "turns:", "stun:", "stuns:"))


def _supports_live_video(coordinator: RoborockDataUpdateCoordinator) -> bool:
    """Return whether this vacuum reports a remote live-view camera."""
    features = coordinator.properties_api.device_features
    return (
        getattr(features, "is_video_monitor_supported", None) is True
        or getattr(features, "is_two_key_real_time_video_supported", None) is True
    )


@dataclass
class _CameraSession:
    """One browser session watching the vacuum camera."""

    send_message: WebRTCSendMessage
    pending_ice: list[RTCIceCandidateInit] = field(default_factory=list)
    ice_task: asyncio.Task[None] | None = None
    closed: bool = False
    ready: bool = False
    preview_started: bool = False


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a camera for each vacuum that supports live video."""
    coordinators = config_entry.runtime_data
    known: set[str] = set()

    @callback
    def async_add_coordinator_entities(
        coordinator: RoborockDataUpdateCoordinator,
    ) -> None:
        """Add a camera, now or as soon as the vacuum reports live video support."""
        if not isinstance(coordinator, RoborockDataUpdateCoordinator):
            return

        @callback
        def async_check() -> None:
            if coordinator.duid in known or not _supports_live_video(coordinator):
                return
            known.add(coordinator.duid)
            async_add_entities([RoborockLiveCamera(coordinator, config_entry)])

        async_check()
        if coordinator.duid not in known:
            config_entry.async_on_unload(coordinator.async_add_listener(async_check))

    for coordinator in getattr(coordinators, "v1", []):
        async_add_coordinator_entities(coordinator)

    roborock_entry_id = config_entry.data[CONF_ROBOROCK_ENTRY_ID]
    config_entry.async_on_unload(
        async_dispatcher_connect(
            hass,
            f"roborock_coordinator_added_{roborock_entry_id}",
            async_add_coordinator_entities,
        )
    )


class RoborockLiveCamera(CoordinatorEntity[RoborockDataUpdateCoordinator], Camera):
    """WebRTC camera for a Roborock vacuum."""

    _attr_has_entity_name = True
    _attr_translation_key = "camera"
    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(
        self,
        coordinator: RoborockDataUpdateCoordinator,
        camera_entry: ConfigEntry,
    ) -> None:
        """Initialize the camera."""
        CoordinatorEntity.__init__(self, coordinator)
        Camera.__init__(self)
        self._attr_unique_id = f"{coordinator.duid}_live_view"
        self._attr_device_info = coordinator.device_info
        self._camera_entry = camera_entry
        self._sessions: dict[str, _CameraSession] = {}
        self._early_closes: set[str] = set()
        self._ice_servers: list[RTCIceServer] = []
        self._negotiate_lock = asyncio.Lock()
        self._removed = False
        self._last_signal = "none"
        self._cloud_bad_until = 0.0
        self._preview_stopped_at = 0.0
        self._drive_lock = asyncio.Lock()
        self._driving = False
        self._drive_seqnum = 0

    async def async_added_to_hass(self) -> None:
        """Fetch TURN credentials so the first viewer can relay media."""
        await super().async_added_to_hass()
        # Renaming the entity removes and adds this same object again.
        self._removed = False
        self._camera_entry.async_create_background_task(
            self.hass, self._async_refresh_turn(), "roborock_vision_turn"
        )

    async def async_will_remove_from_hass(self) -> None:
        """Stop the preview and cancel signaling when the entity is removed."""
        self._removed = True
        had_preview = any(item.preview_started for item in self._sessions.values())
        for session in self._sessions.values():
            session.closed = True
            if session.ice_task is not None:
                session.ice_task.cancel()
        self._sessions.clear()
        await self._end_drive_quietly()
        if had_preview:
            await self._stop_preview()
        self._attr_is_streaming = False
        await super().async_will_remove_from_hass()

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return no snapshot.

        The vacuum camera is a live WebRTC feed and does not provide a still.
        """
        return None

    @callback
    def _async_get_webrtc_client_configuration(self) -> WebRTCClientConfiguration:
        """Return cached TURN servers from the vacuum."""
        return WebRTCClientConfiguration(
            configuration=RTCConfiguration(list(self._ice_servers))
        )

    async def async_handle_async_webrtc_offer(
        self, offer_sdp: str, session_id: str, send_message: WebRTCSendMessage
    ) -> None:
        """Forward the browser offer and return the vacuum's SDP answer."""
        pin_hash = self._camera_entry.options.get(CONF_CAMERA_PIN_HASH)
        if not isinstance(pin_hash, str) or not pin_hash:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="camera_pin_required",
            )

        async with self._negotiate_lock:
            if self._removed or session_id in self._early_closes:
                self._early_closes.discard(session_id)
                return
            await self._retire_other_sessions()
            session = _CameraSession(send_message)
            self._sessions[session_id] = session
            try:
                await self._negotiate(session_id, session, offer_sdp, pin_hash)
            except _SessionSuperseded:
                _LOGGER.debug("The viewer left before the video started")
                if session.preview_started:
                    self._sessions.pop(session_id, None)
                    await self._stop_preview()
                    self._set_streaming(False)
            except HomeAssistantError as err:
                _LOGGER.warning("Live video failed on %s: %s", self.entity_id, err)
                if self._sessions.get(session_id) is session:
                    self._sessions.pop(session_id, None)
                    if session.preview_started:
                        await self._stop_preview()
                    self._set_streaming(False)
                raise

    async def async_on_webrtc_candidate(
        self, session_id: str, candidate: RTCIceCandidateInit
    ) -> None:
        """Forward a browser ICE candidate, or buffer it until the answer exists."""
        session = self._sessions.get(session_id)
        if session is None or session.closed:
            return
        if not session.ready:
            session.pending_ice.append(candidate)
            return
        await self._forward_local_ice(candidate)

    @callback
    def close_webrtc_session(self, session_id: str) -> None:
        """Stop the preview when the browser leaves, including mid-negotiation."""
        session = self._sessions.get(session_id)
        if session is None:
            if self._negotiate_lock.locked():
                self._early_closes.add(session_id)
            return
        session.closed = True
        self.hass.async_create_task(self._drop_session(session_id, session))

    async def _negotiate(
        self,
        session_id: str,
        session: _CameraSession,
        offer_sdp: str,
        pin_hash: str,
    ) -> None:
        """Wake the vacuum, start the preview, and publish the answer."""
        started = time.monotonic()
        try:
            await self._send(RoborockCommand.APP_WAKEUP_ROBOT)
        except HomeAssistantError:
            _LOGGER.debug("Vacuum wake command failed", exc_info=True)
        self._raise_if_inactive(session_id, session)
        await self._send_when_reachable(
            session_id,
            session,
            RoborockCommand.CHECK_HOMESEC_PASSWORD,
            {"password": pin_hash},
        )
        # The vacuum needs a moment between two viewers.
        if (wait := self._preview_stopped_at + _RESTART_DELAY - time.monotonic()) > 0:
            await asyncio.sleep(wait)
        self._raise_if_inactive(session_id, session)
        preview = {
            "client_id": session_id,
            "quality": _VIDEO_QUALITY,
            "password": pin_hash,
        }
        # Set first: a command that timed out may still have started the preview.
        session.preview_started = True
        try:
            await self._send_when_reachable(
                session_id, session, RoborockCommand.START_CAMERA_PREVIEW, preview
            )
        except _Unreachable:
            raise
        except HomeAssistantError:
            # The pattern was accepted just before, so this refusal is a preview
            # left over from another viewer: release it and try once more.
            await self._stop_preview()
            await asyncio.sleep(_RESTART_DELAY)
            self._raise_if_inactive(session_id, session)
            await self._send(RoborockCommand.START_CAMERA_PREVIEW, preview)
        self._raise_if_inactive(session_id, session)
        original_bytes = len(offer_sdp)
        offer_sdp, inline_candidates = shrink_offer(offer_sdp)
        if len(offer_sdp) != original_bytes:
            _LOGGER.debug(
                "Shrunk the browser offer for %s from %d to %d bytes",
                self.entity_id,
                original_bytes,
                len(offer_sdp),
            )
        _LOGGER.info("Forwarding the browser video offer for %s", self.entity_id)
        await self._send(
            RoborockCommand.SEND_SDP_TO_ROBOT,
            sdp_offer_payload(offer_sdp),
        )
        self._raise_if_inactive(session_id, session)
        answer = await self._poll_sdp_answer(session_id, session, offer_sdp)
        self._raise_if_inactive(session_id, session)

        _LOGGER.info(
            "Received a camera answer from %s after %.1fs",
            self.entity_id,
            time.monotonic() - started,
        )
        session.send_message(WebRTCAnswer(answer))
        self._set_streaming(True)
        # Read the vacuum's addresses while sending ours: neither waits for the other.
        session.ice_task = self._camera_entry.async_create_background_task(
            self.hass,
            self._poll_remote_ice(session_id, session),
            "roborock_vision_ice",
        )
        await self._forward_offer_candidates(inline_candidates)
        # New candidates may still arrive while the first ones are being sent.
        while session.pending_ice:
            self._raise_if_inactive(session_id, session)
            await self._forward_local_ice(session.pending_ice.pop(0))
        session.ready = True
        self._camera_entry.async_create_background_task(
            self.hass,
            self._async_refresh_turn(attempts=_TURN_POLL_ATTEMPTS),
            "roborock_vision_turn",
        )

    async def async_drive(self, velocity: float, omega: float) -> None:
        """Move the vacuum for a short moment while its video is being watched."""
        async with self._drive_lock:
            if not self._attr_is_streaming:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="drive_needs_video"
                )
            if not self._driving:
                await self._start_drive()
            self._drive_seqnum += 1
            try:
                await self._send_drive(
                    RoborockCommand.APP_RC_MOVE,
                    [
                        {
                            "omega": omega,
                            "velocity": velocity,
                            "duration": _MOVE_DURATION_MS,
                            "seqnum": self._drive_seqnum,
                        }
                    ],
                )
            except HomeAssistantError:
                # The vacuum wants consecutive numbers: start over next time.
                self._driving = False
                raise

    async def async_end_drive(self) -> None:
        """Leave the remote control mode."""
        async with self._drive_lock:
            if not self._driving:
                return
            self._driving = False
            await self._send_drive(RoborockCommand.APP_RC_END, [])

    async def _end_drive_quietly(self) -> None:
        """Leave the remote control mode when the viewer goes away."""
        try:
            await self.async_end_drive()
        except HomeAssistantError:
            _LOGGER.debug("Unable to leave the remote control mode", exc_info=True)

    async def _start_drive(self) -> None:
        """Enter the remote control mode and wait until the vacuum is ready."""
        status = _first(await self._send_drive(RoborockCommand.GET_STATUS, []))
        if isinstance(status, dict) and status.get("in_cleaning"):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="drive_while_cleaning"
            )
        await self._send_drive(RoborockCommand.APP_RC_START, [])
        self._driving = True
        self._drive_seqnum = 0
        deadline = time.monotonic() + _DRIVE_READY_TIMEOUT
        state = None
        while time.monotonic() < deadline:
            try:
                status = _first(await self._send_drive(RoborockCommand.GET_STATUS, []))
            except HomeAssistantError:
                status = None
            state = status.get("state") if isinstance(status, dict) else None
            if state in _DRIVE_STATES:
                break
            await asyncio.sleep(0.3)
        _LOGGER.debug("Remote control started, vacuum state %s", state)

    async def _send_drive(self, command: RoborockCommand, params: list[Any]) -> Any:
        """Send a driving command on the fastest channel, never twice."""
        try:
            result = await asyncio.wait_for(
                self.coordinator.properties_api.command.send(command, params=params),
                _MOVE_TIMEOUT,
            )
        except (RoborockException, TimeoutError) as err:
            _LOGGER.warning("%s failed: %s", command.name, err or type(err).__name__)
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"command": command.name},
            ) from err
        if command is not RoborockCommand.GET_STATUS:
            _LOGGER.debug("%s %s: %s", command.name, params, result)
        return result

    async def _send_when_reachable(
        self,
        session_id: str,
        session: _CameraSession,
        command: RoborockCommand,
        params: dict[str, Any],
    ) -> None:
        """Send a command again if the vacuum did not answer, never if it refused."""
        for attempt in range(2):
            self._raise_if_inactive(session_id, session)
            try:
                await self._send(command, params)
                return
            except _Unreachable:
                if attempt:
                    raise
                await asyncio.sleep(1)

    def _raise_if_inactive(self, session_id: str, session: _CameraSession) -> None:
        """Abort when this negotiation no longer owns the camera."""
        if (
            self._removed
            or session.closed
            or self._sessions.get(session_id) is not session
        ):
            raise _SessionSuperseded

    async def _retire_other_sessions(self) -> None:
        """Stop any preview already running before a replacement offer."""
        had_preview = False
        for session_id, session in list(self._sessions.items()):
            session.closed = True
            had_preview = had_preview or session.preview_started
            if session.ice_task is not None:
                session.ice_task.cancel()
            del self._sessions[session_id]
        if had_preview:
            self._set_streaming(False)
            await self._end_drive_quietly()
            await self._stop_preview()

    async def _drop_session(self, session_id: str, session: _CameraSession) -> None:
        """Forget a browser session and power the camera down."""
        async with self._negotiate_lock:
            if self._sessions.get(session_id) is not session:
                return
            self._sessions.pop(session_id, None)
            if session.ice_task is not None:
                session.ice_task.cancel()
            if session.preview_started and not any(
                item.preview_started for item in self._sessions.values()
            ):
                self._set_streaming(False)
                await self._end_drive_quietly()
                await self._stop_preview()

    async def _send(
        self,
        command: RoborockCommand | str,
        params: dict[str, Any] | list[Any] | int | None = None,
    ) -> Any:
        """Send a camera command, using the cloud channel and then local.

        The Roborock app exchanges live-view signaling over MQTT. A long-lived
        local session can acknowledge the same commands while the camera stays
        on ``retry``, so the cloud channel is tried first. If that channel is
        down, the local session is used instead of failing the stream.
        """
        api = self.coordinator.properties_api
        senders: list[tuple[bool, Any]] = [(False, api.command.send)]
        if (cloud := getattr(api, "_mqtt_rpc_channel", None)) is not None:
            position = 1 if time.monotonic() < self._cloud_bad_until else 0
            senders.insert(position, (True, cloud.send_command))
        name = command.name if isinstance(command, RoborockCommand) else command
        last_error: Exception | None = None
        for is_cloud, sender in senders:
            channel = "cloud" if is_cloud else "local"
            begin = time.monotonic()
            try:
                result = await asyncio.wait_for(
                    sender(command, params=params), _CLOUD_TIMEOUT if is_cloud else None
                )
            except (RoborockException, TimeoutError) as err:
                last_error = err
                unreachable = _is_unreachable(err)
                _LOGGER.debug(
                    "%s failed (%s, %.1fs): %s",
                    name,
                    channel,
                    time.monotonic() - begin,
                    type(err).__name__ if unreachable else err,
                )
                if is_cloud and unreachable:
                    self._cloud_bad_until = time.monotonic() + _CLOUD_PENALTY
                if not unreachable and command in _PATTERN_COMMANDS:
                    break
            else:
                if is_cloud:
                    self._cloud_bad_until = 0.0
                _LOGGER.debug(
                    "%s answered (%s, %.1fs)", name, channel, time.monotonic() - begin
                )
                return result
        assert last_error is not None
        unreachable = _is_unreachable(last_error)
        refused = not unreachable and command is RoborockCommand.CHECK_HOMESEC_PASSWORD
        raise (_Unreachable if unreachable else HomeAssistantError)(
            translation_domain=DOMAIN,
            translation_key="pattern_refused" if refused else "command_failed",
            translation_placeholders={"command": name},
        ) from last_error

    async def _async_refresh_turn(self, attempts: int = 1) -> None:
        """Cache ephemeral TURN credentials advertised by the vacuum."""
        for attempt in range(attempts):
            try:
                payload = _first(await self._send(RoborockCommand.GET_TURN_SERVER))
            except HomeAssistantError:
                _LOGGER.debug("Vacuum did not provide TURN credentials", exc_info=True)
                return
            url = payload.get("url") if isinstance(payload, dict) else None
            if isinstance(url, str) and _is_ice_url(url):
                username = payload.get("user")
                credential = payload.get("pwd")
                self._ice_servers = [
                    RTCIceServer(
                        url,
                        username if isinstance(username, str) else None,
                        credential if isinstance(credential, str) else None,
                    )
                ]
                return
            if attempt + 1 < attempts:
                await asyncio.sleep(_SDP_POLL_DELAY)
        _LOGGER.debug("Vacuum TURN server is not ready")

    async def _poll_sdp_answer(
        self, session_id: str, session: _CameraSession, offer_sdp: str
    ) -> str:
        """Poll until the vacuum returns its SDP answer."""
        deadline = time.monotonic() + _SDP_TIMEOUT
        while time.monotonic() < deadline:
            self._raise_if_inactive(session_id, session)
            try:
                payload = _first(await self._send(RoborockCommand.GET_DEVICE_SDP))
            except _Unreachable:
                payload = None
            self._raise_if_inactive(session_id, session)
            answer = self._answer_from_payload(payload)
            if answer is not None:
                return answer
            await asyncio.sleep(_SDP_POLL_DELAY)
        _LOGGER.warning(
            "No camera answer from %s after %.0fs (offer %d bytes, %d video sections, last reply %s)",
            self.entity_id,
            _SDP_TIMEOUT,
            len(offer_sdp),
            offer_sdp.count("m=video"),
            self._last_signal,
        )
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="camera_answer_timeout",
        )

    def _answer_from_payload(self, payload: Any) -> str | None:
        """Return an SDP answer, and remember a secret-free description of the reply."""
        dev_sdp = payload.get("dev_sdp") if isinstance(payload, dict) else None
        if not isinstance(dev_sdp, str) or dev_sdp == "retry":
            self._last_signal = (
                "retry" if dev_sdp == "retry" else type(payload).__name__
            )
            return None
        try:
            decoded = _decode_json(dev_sdp)
        except (ValueError, json.JSONDecodeError):
            self._last_signal = "undecodable"
            return None
        if isinstance(decoded, dict) and isinstance(decoded.get("sdp"), str):
            self._last_signal = "answer"
            return decoded["sdp"]
        self._last_signal = "unexpected"
        return None

    async def _poll_remote_ice(self, session_id: str, session: _CameraSession) -> None:
        """Forward ICE candidates produced by the vacuum."""
        seen: set[str] = set()
        deadline = time.monotonic() + _ICE_TIMEOUT
        try:
            while time.monotonic() < deadline:
                if session.closed or self._sessions.get(session_id) is not session:
                    return
                try:
                    payload = _first(await self._send(RoborockCommand.GET_DEVICE_ICE))
                except _Unreachable:
                    payload = None
                encoded_candidates = (
                    payload.get("dev_ice") if isinstance(payload, dict) else None
                )
                if isinstance(encoded_candidates, list):
                    for encoded in encoded_candidates:
                        if not isinstance(encoded, str) or encoded in seen:
                            continue
                        seen.add(encoded)
                        self._forward_remote_candidate(session, encoded)
                await asyncio.sleep(_ICE_POLL_DELAY)
        except asyncio.CancelledError:
            raise
        except HomeAssistantError:
            _LOGGER.debug("Stopped reading vacuum ICE candidates", exc_info=True)

    def _forward_remote_candidate(self, session: _CameraSession, encoded: str) -> None:
        """Send one vacuum ICE candidate to the browser."""
        try:
            ice = _decode_json(encoded)
        except (ValueError, json.JSONDecodeError):
            return
        if not isinstance(ice, dict):
            return
        candidate = ice.get("candidate")
        if not isinstance(candidate, str):
            return
        sdp_m_line_index = ice.get("sdpMLineIndex")
        init_kwargs: dict[str, Any] = {
            "sdp_m_line_index": (
                sdp_m_line_index if isinstance(sdp_m_line_index, int) else 0
            )
        }
        if isinstance(sdp_mid := ice.get("sdpMid"), str):
            init_kwargs["sdp_mid"] = sdp_mid
        session.send_message(
            WebRTCCandidate(RTCIceCandidateInit(candidate, **init_kwargs))
        )

    async def _forward_offer_candidates(self, candidates: list[dict[str, Any]]) -> None:
        """Send addresses that were removed from an oversized browser offer."""
        for candidate in candidates[:12]:
            try:
                await self._send(
                    RoborockCommand.SEND_ICE_TO_ROBOT,
                    {"app_ice": json_b64(candidate)},
                )
            except HomeAssistantError:
                _LOGGER.debug("Vacuum rejected an offer candidate", exc_info=True)

    async def _forward_local_ice(self, candidate: RTCIceCandidateInit) -> None:
        """Send one browser ICE candidate to the vacuum."""
        if not candidate.candidate:
            return
        try:
            await self._send(
                RoborockCommand.SEND_ICE_TO_ROBOT,
                {
                    "app_ice": json_b64(
                        {
                            "candidate": candidate.candidate,
                            "sdpMid": candidate.sdp_mid,
                            "sdpMLineIndex": candidate.sdp_m_line_index,
                        }
                    )
                },
            )
        except HomeAssistantError:
            _LOGGER.debug("Vacuum rejected a browser candidate", exc_info=True)

    async def _stop_preview(self) -> None:
        """Release the vacuum's single camera session."""
        try:
            await self._send(RoborockCommand.STOP_CAMERA_PREVIEW, [])
        except HomeAssistantError:
            _LOGGER.debug("Unable to stop the vacuum camera preview", exc_info=True)
        self._preview_stopped_at = time.monotonic()

    def _set_streaming(self, streaming: bool) -> None:
        """Update the streaming flag once the entity is registered."""
        self._attr_is_streaming = streaming
        if self.hass is not None:
            self.async_write_ha_state()
