"""Photo of a detected object, as large as possible.

The full image does not fit in one message on recent vacuums. python-roborock only asks
for the thumbnail for now, so the parts are joined here. This follows the idea of
https://github.com/Python-roborock/python-roborock/pull/1110.
"""

import logging
from collections.abc import Callable
from typing import Any

from roborock.devices.traits.v1.obstacle_photos import parse_photo_data
from roborock.exceptions import RoborockException
from roborock.protocol import Utils
from roborock.protocols.v1_protocol import BlobResponse, decode_rpc_response
from roborock.roborock_message import RoborockMessage, RoborockMessageProtocol
from roborock.roborock_typing import RoborockCommand

from .client import VacuumClient

_LOGGER = logging.getLogger(__name__)
_MAGIC = b"ROBOROCK"
_MAX_BYTES = 4 * 1024 * 1024
_MAX_PARTS = 64
_FULL_SIZE = 0
_THUMBNAIL = 1
# Older versions of python-roborock do not know the messages that carry a part.
_PART = getattr(RoborockMessageProtocol, "MAP_RESPONSE_PART", None)
_PARTS = (_PART, RoborockMessageProtocol.MAP_RESPONSE)


async def read_photo(client: VacuumClient, name: str) -> bytes:
    """Return the full image when possible, otherwise the thumbnail."""
    if _PART is not None:
        try:
            return await _read(client, name, _FULL_SIZE)
        except RoborockException as err:
            _LOGGER.debug("No full photo (%s), trying a small one", type(err).__name__)
    return await _read(client, name, _THUMBNAIL)


async def _read(client: VacuumClient, name: str, size: int) -> bytes:
    return parse_photo_data(
        await client.read_blob(
            RoborockCommand.GET_PHOTO,
            {"img_id": name, "type": size},
            create_decoder(),
        )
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
