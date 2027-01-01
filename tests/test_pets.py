"""Tests of the pet library, with a simulated recognition app and made-up photos."""

import asyncio
import base64
import io
import struct
import time
from types import SimpleNamespace

import numpy as np
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from PIL import Image
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)
from roborock.exceptions import RoborockException

from custom_components.roborock_vision import coordinator, pets
from custom_components.roborock_vision.obstacles import find_room
from custom_components.roborock_vision.pets import PetPhoto

from .test_map import ask, block, raw_map, record

URL = "http://pets.test:8101"
ON = {"pets": True, "pets_url": URL}
COLORS = {"cat": (250, 0, 0), "dog": (0, 250, 0), "sock": (0, 0, 250)}


def picture(kind, size=(400, 300)) -> bytes:
    file = io.BytesIO()
    Image.new("RGB", size, COLORS[kind]).save(file, "JPEG")
    return file.getvalue()


def map_image(number=5) -> bytes:
    """Return the image of a map: 40 x 40 squares, one room in a corner."""
    squares = bytearray(1600)
    for line in range(10):
        for column in range(10):
            squares[line * 40 + column] = number << 3 | 7
    header = struct.pack("<HHI", 2, 28, 1600) + bytes(4)
    return header + struct.pack("<iiii", 100, 200, 40, 40) + bytes(squares)


def name_of(number: int) -> bytes:
    return f"photo{number:011d}".encode()


class App:
    """The recognition app: a color is an animal, blue is nothing."""

    def __init__(self, aioclient_mock) -> None:
        self.mock = aioclient_mock
        self.model = "one"
        self.up = True
        self.analyzed = 0
        self.noise = np.random.default_rng(1)
        self.serve(URL)

    def serve(self, url) -> None:
        self.mock.get(f"{url}/health", side_effect=self._health)
        self.mock.post(f"{url}/analyze", side_effect=self._analyze)

    def _answer(self, method, url, status=200, **json):
        return AiohttpClientMockResponse(method, url, status=status, json=json)

    async def _health(self, method, url, data):
        if not self.up:
            raise TimeoutError
        return self._answer(method, url, model=self.model)

    async def _analyze(self, method, url, data):
        if not self.up:
            raise TimeoutError
        self.analyzed += 1
        color = Image.open(io.BytesIO(data)).convert("RGB").getpixel((5, 5))
        best = max(range(3), key=lambda index: color[index])
        animals = []
        if best < 2:
            vector = self.noise.normal(size=384) * 0.02
            vector[best * 10 : best * 10 + 10] += 1
            vector = (vector / np.linalg.norm(vector)).astype("<f2")
            text = base64.b64encode(vector.tobytes()).decode()
            animals = [{"box": [100, 50, 200, 150], "score": 0.9, "embedding": text}]
        return self._answer(method, url, model=self.model, animals=animals)


@pytest.fixture
def app(aioclient_mock):
    return App(aioclient_mock)


@pytest.fixture
def house(monkeypatch, app):
    """What the vacuum sees: photo names and what is on them."""
    seen: dict[str, str] = {}
    failing: set[str] = set()

    async def read(client, name):
        if name in failing:
            raise RoborockException("no")
        return picture(seen[name])

    monkeypatch.setattr(pets, "read_photo", read)

    async def read_map(vacuum):
        records = [record(10500, 5500, 49, name.encode()) for name in seen]
        raw = raw_map(map_image(), block(15, *records, record(1, 1, 2)))
        return SimpleNamespace(raw=raw, rooms={5: "Lounge"})

    monkeypatch.setattr(coordinator.VacuumCoordinator, "async_read_map", read_map)
    count = 0

    def add(*kinds):
        nonlocal count
        for kind in kinds:
            count += 1
            seen[name_of(count).decode()] = kind

    return SimpleNamespace(seen=seen, failing=failing, add=add)


async def collect(hass, env):
    library = env.entry.runtime_data.pets
    await library._async_collect(env.coordinator)
    return library


def group(library, label):
    return [photo for photo in library.photos.values() if photo.label == label]


def by_kind(library, house, kind):
    return [p.id for p in library.photos.values() if house.seen[p.name] == kind]


def test_find_room():
    raw = raw_map(map_image())
    # The image starts at column 200, line 100, and squares are 50 mm wide.
    assert find_room(raw, 200 * 50 + 10, 100 * 50 + 10) == 5
    assert find_room(raw, 215 * 50, 105 * 50) == 5
    assert find_room(raw, 235 * 50, 135 * 50) is None
    assert find_room(raw_map(block(15, record(1, 2, 3))), 1, 2) is None
    for cut in range(80):
        find_room(raw[:cut], 10000, 5000)


async def test_off_by_default(hass, setup, house, hass_ws_client):
    house.add("cat")
    env = await setup()
    assert env.entry.runtime_data.pets is None
    assert not pets.pets_folder(hass, env.entry).exists()
    assert hass.states.get("sensor.robot_pet_photos_to_sort") is None
    answer = await ask(await hass_ws_client(hass), "pets")
    assert answer["error"]["translation_key"] == "pets_off"


async def test_library(hass, setup, house, app, hass_ws_client):
    house.add(*["cat"] * 6, *["dog"] * 6, "sock")
    env = await setup(options=ON)
    await hass.async_block_till_done(wait_background_tasks=True)
    library = env.entry.runtime_data.pets
    assert len(library.photos) == 13 and library.recognition == "on"
    assert {photo.room for photo in library.photos.values()} == {"Lounge"}
    sensors = [s for s in hass.states.async_all("sensor") if "pet" in s.entity_id]
    assert [s.state for s in sensors] == ["13"]

    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {"type": "roborock_vision/pets", "entity_id": "vacuum.robot"}
    )
    assert (await ws.receive_json())["result"] == {}
    event = (await ws.receive_json())["event"]
    assert len(event["photos"]) == 13 and event["needed"] == 5
    sock = by_kind(library, house, "sock")[0]
    guess = next(p["guess"] for p in event["photos"] if p["id"] == sock)
    assert guess == "not_a_pet"

    # A name given once, then the pet from the list.
    control = await hass_ws_client(hass)
    cats, dogs = by_kind(library, house, "cat"), by_kind(library, house, "dog")
    answer = await ask(control, "sort_pets", photos=cats[:1], name="  Milo ")
    assert answer["success"]
    event = (await ws.receive_json())["event"]
    assert [pet["name"] for pet in event["pets"]] == ["Milo"]
    milo = event["pets"][0]["id"]
    answer = await ask(control, "sort_pets", photos=dogs[:1], name="milo")
    assert answer["error"]["translation_key"] == "pet_name_used"
    assert (await ask(control, "sort_pets", photos=cats[1:5], pet=milo))["success"]
    assert (await ask(control, "sort_pets", photos=dogs[:5], name="Rex"))["success"]
    # Both are known: the sixth photo of each is sorted without asking.
    assert library.photos[cats[5]].label == milo
    assert library.photos[cats[5]].manual is False
    assert library.names()[library.photos[dogs[5]].name] == "Rex"
    assert library.waiting() == 1
    assert (await ask(control, "sort_pets", photos=[sock], pet="not_a_pet"))["success"]
    assert library.waiting() == 0

    for size in ("small", "full"):
        answer = await ask(control, "pet_photo", photo=sock, size=size)
        assert answer["result"]["image"].startswith("data:image/jpeg;base64,")
    answer = await ask(control, "pet_photo", photo="../../secrets")
    assert answer["error"]["translation_key"] == "pet_photo_gone"

    # New photos of another cleaning; those already known are not read again.
    house.add("cat", "dog")
    before = app.analyzed
    await collect(hass, env)
    assert app.analyzed == before + 2 and library.waiting() == 0

    # A deleted photo does not come back while it is still on the map.
    assert (await ask(control, "delete_pet_photos", photos=[sock]))["success"]
    await collect(hass, env)
    assert sock not in library.photos and len(library.photos) == 14
    files = list(pets.pets_folder(hass, env.entry).iterdir())
    assert len(files) == 28

    assert (await ask(control, "rename_pet", pet=milo, name="Milou"))["success"]
    assert library.pets[milo] == "Milou"
    assert (await ask(control, "remove_pet", pet=milo))["success"]
    # Her 7 photos, and the 2 that only recognition had sorted: one pet is not enough.
    assert library.waiting() == 9
    answer = await ask(control, "remove_pet", pet=milo)
    assert answer["error"]["translation_key"] == "pet_gone"


async def test_kept_after_a_reload(hass, setup, house, app, hass_ws_client):
    house.add(*["cat"] * 6, *["dog"] * 6)
    env = await setup(options=ON)
    await hass.async_block_till_done(wait_background_tasks=True)
    library = env.entry.runtime_data.pets
    await library.async_label(by_kind(library, house, "cat")[:5], None, "Milo")
    await library.async_label(by_kind(library, house, "dog")[:5], None, "Rex")
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {"type": "roborock_vision/pets", "entity_id": "vacuum.robot"}
    )
    await ws.receive_json()
    await ws.receive_json()
    analyzed = app.analyzed
    assert await hass.config_entries.async_reload(env.entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (await ws.receive_json())["event"] == {"closed": True}
    again = env.entry.runtime_data.pets
    assert again is not library
    assert again.pets == library.pets and len(again.photos) == 12
    assert app.analyzed == analyzed and again.waiting() == 0

    # Turned off: photos are kept. Removed: they are deleted.
    hass.config_entries.async_update_entry(
        env.entry, options={**env.entry.options, "pets": False}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert env.entry.state is ConfigEntryState.LOADED
    assert env.entry.runtime_data.pets is None
    folder = pets.pets_folder(hass, env.entry)
    assert len(list(folder.iterdir())) == 24
    await hass.config_entries.async_remove(env.entry.entry_id)
    await hass.async_block_till_done()
    assert not folder.exists()
    assert await pets.pets_store(hass, env.entry).async_load() is None


async def test_app_missing_then_back(hass, setup, house, app):
    app.up = False
    house.add("cat", "dog")
    env = await setup(options=ON)
    await hass.async_block_till_done(wait_background_tasks=True)
    library = env.entry.runtime_data.pets
    assert library.recognition == "unreachable"
    assert len(library.photos) == 2 and library.waiting() == 2
    # Sorting by hand works without it, and teaches as soon as it is back.
    await library.async_label(by_kind(library, house, "cat"), None, "Milo")
    app.up = True
    await library.async_refresh()
    assert library.recognition == "on"
    assert all(photo.embedding for photo in library.photos.values())
    assert library.as_dict()["pets"][0]["taught"] == 1


async def test_another_version_of_the_app(hass, setup, house, app):
    house.add("cat", "dog", "sock")
    env = await setup(options=ON)
    await hass.async_block_till_done(wait_background_tasks=True)
    app.model = "two"
    library = env.entry.runtime_data.pets
    await library.async_refresh()
    assert {photo.model for photo in library.photos.values()} == {"two"}
    assert app.analyzed == 6


@pytest.mark.parametrize("address", pets._APP_ADDRESSES)
async def test_app_found_by_itself(hass, setup, house, app, monkeypatch, address):
    monkeypatch.setattr(pets, "is_hassio", lambda hass: True)
    for other in pets._APP_ADDRESSES:
        app.mock.get(f"{other}/health", exc=TimeoutError())
    house.add("cat")
    env = await setup(options={"pets": True})
    await hass.async_block_till_done(wait_background_tasks=True)
    library = env.entry.runtime_data.pets
    assert library.recognition == "off" and len(library.photos) == 1
    app.mock.clear_requests()
    for other in pets._APP_ADDRESSES:
        if other != address:
            app.mock.get(f"{other}/health", exc=TimeoutError())
    app.serve(address)
    await library.async_refresh()
    assert library.recognition == "on" and app.analyzed == 1
    app.up = False
    await library.async_refresh()
    assert library.recognition == "unreachable"


async def test_photo_unavailable_is_asked_again(hass, setup, house, app):
    house.add("cat", "dog")
    missing = next(iter(house.seen))
    house.failing.add(missing)
    env = await setup(options=ON)
    await hass.async_block_till_done(wait_background_tasks=True)
    library = env.entry.runtime_data.pets
    assert len(library.photos) == 1
    house.failing.clear()
    await collect(hass, env)
    assert len(library.photos) == 2


async def test_sorting_does_not_wait_for_downloads(hass, setup, house, monkeypatch):
    house.add("cat")
    env = await setup(options=ON)
    await hass.async_block_till_done(wait_background_tasks=True)
    library = env.entry.runtime_data.pets
    stuck = asyncio.Event()

    async def read(client, name):
        await stuck.wait()
        return picture("dog")

    monkeypatch.setattr(pets, "read_photo", read)
    house.add("dog")
    task = hass.async_create_task(collect(hass, env))
    await asyncio.sleep(0.05)
    async with asyncio.timeout(2):
        await library.async_label(list(library.photos), None, "Milo")
    stuck.set()
    await task
    assert len(library.photos) == 2 and len(group(library, None)) == 1


async def test_oldest_photos_go_first(hass, setup, house, monkeypatch):
    monkeypatch.setattr(pets, "_MAX_WAITING", 3)
    monkeypatch.setattr(pets, "_MAX_PER_PET", 2)
    house.add(*["cat"] * 5)
    env = await setup(options=ON)
    await hass.async_block_till_done(wait_background_tasks=True)
    library = env.entry.runtime_data.pets
    assert len(library.photos) == 3
    assert {p.name for p in library.photos.values()} == set(list(house.seen)[2:])


async def test_photos_during_a_cleaning(hass, setup, house, monkeypatch):
    env = await setup(options=ON)
    await hass.async_block_till_done(wait_background_tasks=True)
    library = env.entry.runtime_data.pets
    house.add("cat")
    env.coordinator.async_set_updated_data({"in_cleaning": 1})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(library.photos) == 1
    house.add("dog")
    env.coordinator.async_set_updated_data({"in_cleaning": 1})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(library.photos) == 1, "not at each status"
    env.coordinator.async_set_updated_data({"in_cleaning": 0})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(library.photos) == 2


async def test_rights(hass, setup, house, hass_ws_client, hass_admin_user):
    house.add("cat")
    env = await setup(options=ON)
    await hass.async_block_till_done(wait_background_tasks=True)
    photo = next(iter(env.entry.runtime_data.pets.photos))
    hass_admin_user.groups = []
    ws = await hass_ws_client(hass)
    for kind, data in (
        ("pets", {}),
        ("pet_photo", {"photo": photo}),
        ("sort_pets", {"photos": [photo], "name": "Milo"}),
        ("rename_pet", {"pet": "a", "name": "b"}),
        ("remove_pet", {"pet": "a"}),
        ("delete_pet_photos", {"photos": [photo]}),
    ):
        answer = await ask(ws, kind, **data)
        assert answer["error"]["code"] == "unauthorized", kind


async def test_options(hass, setup, app):
    env = await setup()
    options = hass.config_entries.options
    result = await options.async_init(env.entry.entry_id)
    bad = {"pets": True, "pets_url": "http://nobody.test:1"}
    app.mock.get("http://nobody.test:1/health", exc=TimeoutError())
    result = await options.async_configure(result["flow_id"], bad)
    assert result["errors"] == {"pets_url": "recognition_unreachable"}
    good = {"pets": True, "pets_url": f"{URL}/"}
    result = await options.async_configure(result["flow_id"], good)
    assert result["type"] == "create_entry"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert env.entry.options["pets_url"] == URL
    assert env.entry.options["camera_pin_hash"]
    assert env.entry.runtime_data.pets is not None
    registry = er.async_get(hass)
    found = er.async_entries_for_config_entry(registry, env.entry.entry_id)
    assert any(item.domain == "sensor" for item in found)
    assert dr.async_get(hass).async_get(env.device.id)


def test_photo_record_is_complete():
    photo = PetPhoto("a", "b", "c", time.time(), None)
    assert photo.label is None and photo.manual is False
