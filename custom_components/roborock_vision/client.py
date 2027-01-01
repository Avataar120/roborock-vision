"""Talks to one vacuum over the local network or through the Roborock cloud.

This is our own connection: nothing is taken from the built-in Roborock integration.
Only names that python-roborock publishes are used, never the ones that start with an
underscore.
"""

import asyncio
import logging
import time
from collections.abc import Callable
from typing import Any

from roborock.devices.transport.local_channel import LocalSession
from roborock.devices.transport.mqtt_channel import MqttChannel
from roborock.exceptions import RoborockException
from roborock.protocols.v1_protocol import (
    RequestMessage,
    ResponseMessage,
    SecurityData,
    create_map_response_decoder,
    decode_rpc_response,
)
from roborock.roborock_message import RoborockMessage, RoborockMessageProtocol
from roborock.roborock_typing import RoborockCommand

_LOGGER = logging.getLogger(__name__)
_TIMEOUT = 10
_CONNECT_TIMEOUT = 15
_RECONNECT_DELAYS = (60, 120, 300, 600)
_MAX_LOCAL_TIMEOUTS = 2

LOCAL = "local"
CLOUD = "cloud"


class VacuumUnreachable(RoborockException):
    """The vacuum did not answer, so the command can be sent another way."""


class VacuumRefused(RoborockException):
    """The vacuum answered with an error: sending again would not help."""


def unwrap(answer: Any) -> Any:
    """Return a single result, which some vacuums put in a list."""
    if isinstance(answer, list) and len(answer) == 1:
        return answer[0]
    return answer


class VacuumClient:
    """Sends commands to a vacuum and waits for their answers."""

    def __init__(
        self, cloud: MqttChannel, security: SecurityData, create_local: LocalSession
    ) -> None:
        """Initialize the client. Nothing is opened yet."""
        self._cloud = cloud
        self._security = security
        self._create_local = create_local
        self._local: Any = None
        self._connecting = asyncio.Lock()
        self._failures = 0
        self._retry_at = 0.0
        self._local_timeouts = 0

    @property
    def is_local(self) -> bool:
        """Return whether the vacuum is connected over the local network."""
        return self._local is not None and self._local.is_connected

    async def async_connect_local(self) -> None:
        """Open the local connection, unless it is open or failed a moment ago."""
        async with self._connecting:
            if self.is_local or time.monotonic() < self._retry_at:
                return
            channel = None
            try:
                network = unwrap(
                    await self.send(RoborockCommand.GET_NETWORK_INFO, order=(CLOUD,))
                )
                channel = self._create_local(network["ip"])
                async with asyncio.timeout(_CONNECT_TIMEOUT):
                    await channel.connect()
            except (RoborockException, TimeoutError, KeyError, TypeError) as err:
                delay = _RECONNECT_DELAYS[
                    min(self._failures, len(_RECONNECT_DELAYS) - 1)
                ]
                self._failures += 1
                self._retry_at = time.monotonic() + delay
                _LOGGER.debug("No local connection: %s", type(err).__name__)
            else:
                self._failures = 0
                self._local, channel = channel, None
                self._local_timeouts = 0
            finally:
                if channel is not None and channel.is_connected:
                    channel.close()

    def close(self) -> None:
        """Close the local connection."""
        if self.is_local:
            self._local.close()
        self._local = None

    async def send(
        self,
        command: RoborockCommand | str,
        params: Any = None,
        *,
        order: tuple[str, ...] = (LOCAL, CLOUD),
        decoder: Callable[[RoborockMessage], Any] = decode_rpc_response,
        timeout: float = _TIMEOUT,
    ) -> Any:
        """Send a command, trying the next way only if the vacuum did not answer."""
        error = VacuumUnreachable("No connection to the vacuum")
        for way in order:
            if way == LOCAL and not self.is_local:
                continue
            try:
                async with asyncio.timeout(timeout):
                    answer = await self._exchange(way, command, params, decoder)
            except VacuumRefused:
                # An error is an answer too: the connection works.
                if way == LOCAL:
                    self._local_timeouts = 0
                raise
            except TimeoutError:
                error = VacuumUnreachable(f"No answer ({way})")
                if way == LOCAL:
                    self._local_timeouts += 1
                    if self._local_timeouts >= _MAX_LOCAL_TIMEOUTS:
                        # The library keeps a dead connection open for minutes.
                        _LOGGER.debug("The local connection is dead, closing it")
                        self.close()
                # The local connection proves that the vacuum is on: the cloud
                # session itself may be stuck, and the library can restart it.
                if way == CLOUD and self.is_local:
                    await self._cloud.health_manager.on_timeout()
            except RoborockException as err:
                error = VacuumUnreachable(f"{type(err).__name__} ({way})")
            else:
                if way == LOCAL:
                    self._local_timeouts = 0
                else:
                    await self._cloud.health_manager.on_success()
                return answer
        raise error

    async def _exchange(
        self,
        way: str,
        command: RoborockCommand | str,
        params: Any,
        decoder: Callable[[RoborockMessage], Any],
    ) -> Any:
        request = RequestMessage(command, params=params)
        channel: Any
        if way == LOCAL:
            channel = self._local
            message = request.encode_message(
                RoborockMessageProtocol.GENERAL_REQUEST,
                version=channel.protocol_version,
            )
        else:
            channel = self._cloud
            message = request.encode_message(
                RoborockMessageProtocol.RPC_REQUEST, security_data=self._security
            )
        answer: asyncio.Future[Any] = asyncio.get_running_loop().create_future()

        def receive(raw: RoborockMessage) -> None:
            if answer.done():
                return
            try:
                decoded = decoder(raw)
            except RoborockException as err:
                # Possibly the answer to another request.
                _LOGGER.debug("Unreadable message: %s", type(err).__name__)
                return
            if decoded is None or decoded.request_id != request.request_id:
                return
            if isinstance(decoded, ResponseMessage) and decoded.api_error:
                answer.set_exception(VacuumRefused(str(decoded.api_error)))
            else:
                answer.set_result(decoded.data)

        unsubscribe = await channel.subscribe(receive)
        try:
            await channel.publish(message)
            return await answer
        finally:
            unsubscribe()

    async def read_map(self) -> bytes:
        """Return the current map, in the format of the vacuum."""
        return await self.send(
            RoborockCommand.GET_MAP_V1,
            order=(CLOUD,),
            decoder=create_map_response_decoder(security_data=self._security),
            timeout=20,
        )

    async def read_blob(
        self,
        command: RoborockCommand,
        params: Any,
        decoder: Callable[[RoborockMessage], Any],
    ) -> bytes:
        """Return binary content, which the vacuum only sends to a signed request."""
        key = unwrap(await self.send(RoborockCommand.GET_RANDOM_PKEY))
        if not isinstance(key, dict) or "pub_key" not in key:
            raise VacuumRefused("No public key")
        security = self._security.to_dict()["security"]
        return await self.send(
            command,
            {
                "security": {"pub_key": key["pub_key"], "cipher_suite": 0},
                "endpoint": security["endpoint"],
                "nonce": security["nonce"],
                "data_filter": params,
            },
            order=(CLOUD,),
            decoder=decoder,
            timeout=20,
        )
