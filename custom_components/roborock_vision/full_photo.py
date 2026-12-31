"""Full resolution photo of a detected object.

python-roborock 7.26 only asks for the thumbnail and cannot join an answer sent in
several messages, which the full image needs. This follows the idea of
https://github.com/Python-roborock/python-roborock/pull/1110 for our requests only,
and can go away once Home Assistant ships that change.
"""

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from roborock.devices.rpc.v1_channel import BlobRpcChannel, RpcChannel
from roborock.devices.traits.v1.obstacle_photos import parse_photo_data
from roborock.exceptions import RoborockException
from roborock.protocol import Utils
from roborock.protocols.v1_protocol import BlobResponse, decode_rpc_response
from roborock.roborock_message import RoborockMessage, RoborockMessageProtocol
from roborock.roborock_typing import RoborockCommand

_MAGIC = b"ROBOROCK"
_MAX_BYTES = 4 * 1024 * 1024
_MAX_PARTS = 64
_FULL_SIZE = 0
_PARTS = (
    RoborockMessageProtocol.MAP_RESPONSE_PART,
    RoborockMessageProtocol.MAP_RESPONSE,
)


def create_decoder() -> Callable[[RoborockMessage], Any]:
    """Return a decoder for ONE request, which joins the parts of the answer."""
    pending: dict[tuple[int, int], dict[int, bytes]] = {}

    def decode(message: RoborockMessage) -> Any:
        if message.protocol == RoborockMessageProtocol.RPC_RESPONSE:
            # "ok" only acknowledges the request; an error ends it.
            response = decode_rpc_response(message)
            return response if response.api_error else None
        if message.protocol not in _PARTS or not message.payload:
            return None
        key = (message.random, message.timestamp)
        parts = pending.setdefault(key, {})
        parts[message.seq] = message.payload
        # Maps use the same channel: limit what is kept while waiting.
        while len(pending) > 1 and (
            sum(map(len, pending.values())) > _MAX_PARTS
            or sum(len(part) for group in pending.values() for part in group.values())
            > _MAX_BYTES
        ):
            other = next(
                (k for k, g in pending.items() if k != key and _first(g) is None),
                None,
            ) or next(k for k in pending if k != key)
            del pending[other]
        if (sequence := _first(parts)) is None:
            return None
        data = b""
        while sequence in parts:
            data += parts[sequence]
            sequence += 1
        header = int.from_bytes(data[16:18], "little")
        end = header + int.from_bytes(data[20:24], "little")
        if header < 24 or end > _MAX_BYTES:
            del pending[key]
            raise RoborockException("Invalid photo answer")
        if len(data) < end:
            return None
        del pending[key]
        try:
            content = Utils.decompress(data[header:end])
        except Exception as err:
            raise RoborockException("Unreadable photo") from err
        return BlobResponse(
            request_id=int.from_bytes(data[8:12], "little"), data=content
        )

    return decode


def _first(parts: dict[int, bytes]) -> int | None:
    """Return the number of the part that holds the header, once received."""
    return next(
        (n for n, part in parts.items() if part.startswith(_MAGIC) and len(part) >= 24),
        None,
    )


async def read_full_photo(trait: Any, name: str) -> bytes:
    """Ask for the full image, with a decoder that joins its parts."""
    channel = trait.rpc_channel
    blob = channel._raw_blob_rpc_channel
    full = BlobRpcChannel(
        channel._rpc_channel,
        RpcChannel(
            lambda: [
                replace(strategy, decoder=create_decoder())
                for strategy in blob._rpc_strategies_cb()
            ],
            blob._logger,
        ),
        channel._security_data,
    )
    return parse_photo_data(
        await full.send_command(
            RoborockCommand.GET_PHOTO, params={"img_id": name, "type": _FULL_SIZE}
        )
    )
