"""Tests of the photo sent in several messages, with the real message classes."""

import gzip
import random
import struct

import pytest
from roborock.exceptions import RoborockException
from roborock.roborock_message import RoborockMessage, RoborockMessageProtocol

from custom_components.roborock_vision.photos import create_decoder, read_photo

if not hasattr(RoborockMessageProtocol, "MAP_RESPONSE_PART"):
    pytest.skip("python-roborock is too old: thumbnails", allow_module_level=True)

CONTENT = bytes(random.Random(1).randbytes(5000))


def messages(content=CONTENT, parts=4):
    body = gzip.compress(content)
    header = b"ROBOROCK" + (77).to_bytes(4, "little") + b"\0" * 4
    header += (24).to_bytes(2, "little") + b"\0\0" + len(body).to_bytes(4, "little")
    data = header + body
    size = len(data) // parts + 1
    chunks = [data[i : i + size] for i in range(0, len(data), size)]
    return [
        RoborockMessage(
            protocol=RoborockMessageProtocol.MAP_RESPONSE
            if index == len(chunks) - 1
            else RoborockMessageProtocol.MAP_RESPONSE_PART,
            payload=chunk,
            seq=100 + index,
            random=5,
            timestamp=9,
        )
        for index, chunk in enumerate(chunks)
    ]


@pytest.mark.parametrize("seed", range(6))
def test_parts_in_any_order(seed):
    decode, parts = create_decoder(), messages()
    random.Random(seed).shuffle(parts)
    results = [decode(part) for part in parts]
    assert results[:-1] == [None] * (len(parts) - 1)
    assert results[-1].request_id == 77
    assert results[-1].data == CONTENT


def test_missing_part_and_damaged_photo():
    decode, parts = create_decoder(), messages()
    assert [decode(part) for part in parts[:1] + parts[2:]] == [None] * 3
    (damaged,) = messages(parts=1)
    damaged.payload = damaged.payload[:24] + b"x" * (len(damaged.payload) - 24)
    with pytest.raises(RoborockException):
        create_decoder()(damaged)


async def test_thumbnail_when_the_full_photo_fails():
    asked = []

    class Client:
        async def read_blob(self, command, params, decoder):
            asked.append(params)
            if params["type"] == 0:
                raise RoborockException("no")
            image = b"\xff\xd8\xffthumbnail"
            return struct.pack("<HHI", 3, 8, len(image)) + image

    assert await read_photo(Client(), "abc") == b"\xff\xd8\xffthumbnail"
    assert [params["type"] for params in asked] == [0, 1]
    assert {params["img_id"] for params in asked} == {"abc"}
