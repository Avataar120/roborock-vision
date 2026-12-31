"""Tests of the rooms, the detected objects and their photos, with a made-up map."""

import struct
from types import SimpleNamespace

import pytest
from roborock.exceptions import RoborockException
from vacuum_map_parser_base.map_data import ImageDimensions, Room

from custom_components.roborock_vision import websocket
from custom_components.roborock_vision.obstacles import read_obstacles
from custom_components.roborock_vision.photos import read_photo

PHOTO = b"1234567890abcdef"


def record(x, y, kind, photo=PHOTO, length=36) -> bytes:
    data = struct.pack("<HHHHHH", x, y, kind, 500, 100, 0) + photo.ljust(16, b"\0")
    return data.ljust(length, b"\1")[:length]


def block(kind, *records) -> bytes:
    body = b"".join(records)
    header = struct.pack("<HHIHH", kind, 12, len(body), len(records), 0)
    return header + body


def raw_map(*blocks) -> bytes:
    return struct.pack("<HH", 0x7272, 20).ljust(20, b"\0") + b"".join(blocks)


def test_records_of_any_length():
    raw = raw_map(
        block(1, b"\0" * 40),
        block(15, record(100, 200, 49), record(300, 400, 2, b"")),
        block(16, record(5, 6, 0, length=28)),
    )
    found = read_obstacles(raw)
    assert [(o["x"], o["type"], o["photo"], o["ignored"]) for o in found] == [
        (100, 49, PHOTO.decode(), False),
        (300, 2, None, False),
        (5, 0, PHOTO.decode(), True),
    ]
    assert found[0]["confidence"] == 50


@pytest.mark.parametrize("cut", range(0, 110, 3))
def test_damaged_map_never_fails(cut):
    raw = raw_map(block(15, record(1, 2, 3), record(4, 5, 6)))
    read_obstacles(raw[:cut])


@pytest.fixture
def with_map(monkeypatch):
    def add(env):
        size = ImageDimensions(0, 0, 100, 200, 1, 0, lambda p: p)
        content = SimpleNamespace(
            map_data=SimpleNamespace(
                image=SimpleNamespace(dimensions=size),
                rooms={
                    2: Room(0, 0, 100, 20, 2),
                    7: Room(100, 50, 200, 100, 7),
                },
            ),
            raw_api_response=raw_map(block(15, record(50, 50, 49))),
        )
        info = SimpleNamespace(
            name="Home", rooms=[SimpleNamespace(segment_id=2, name="Kitchen")]
        )
        api = env.coordinator.properties_api
        api.home = SimpleNamespace(
            home_map_info={0: info}, home_map_content={0: content}
        )
        api.obstacle_photos = object()

    return add


async def ask(ws, kind, **data):
    await ws.send_json_auto_id(
        {"type": f"roborock_vision/{kind}", "entity_id": "vacuum.robot", **data}
    )
    return await ws.receive_json()


async def test_map(hass, setup, with_map, hass_ws_client):
    env = await setup()
    ws = await hass_ws_client(hass)
    answer = await ask(ws, "map")
    assert answer["error"]["translation_key"] == "map_not_ready"
    with_map(env)
    result = (await ask(ws, "map"))["result"]
    assert result["image"] == "image.robot"
    assert [(r["id"], r["name"]) for r in result["rooms"]] == [(2, "Kitchen"), (7, "7")]
    assert all(0 <= r["left"] <= 100 and 0 <= r["top"] <= 100 for r in result["rooms"])
    assert result["objects"][0]["type"] == 49


async def test_photo(hass, setup, with_map, hass_ws_client, monkeypatch):
    env = await setup()
    with_map(env)
    calls = []

    async def read(trait, name):
        calls.append(name)
        if len(calls) == 1:
            raise RoborockException("no")
        return b"\xff\xd8image"

    monkeypatch.setattr(websocket, "read_photo", read)
    ws = await hass_ws_client(hass)
    name = PHOTO.decode()
    answer = await ask(ws, "photo", photo=name)
    assert answer["error"]["translation_key"] == "photo_unavailable"
    for _ in range(2):
        answer = await ask(ws, "photo", photo=name)
        assert answer["result"]["image"].startswith("data:image/jpeg;base64,")
    assert len(calls) == 2
    answer = await ask(ws, "photo", photo="../../secrets")
    assert answer["error"]["translation_key"] == "object_gone"
    assert len(calls) == 2


async def test_thumbnail_when_the_full_photo_fails():
    class Trait:
        """Without the internal channel that the full photo needs."""

        async def get_photo(self, name):
            return SimpleNamespace(image_content=b"thumbnail " + name.encode())

    assert await read_photo(Trait(), "abc") == b"thumbnail abc"


async def test_other_vacuum(hass, setup, hass_ws_client):
    await setup()
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {"type": "roborock_vision/map", "entity_id": "vacuum.other"}
    )
    answer = await ws.receive_json()
    assert answer["error"]["translation_key"] == "vacuum_not_found"
