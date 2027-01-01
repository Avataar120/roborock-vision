"""Library of the pets that the vacuums photograph. Off until the user turns it on.

Photos are collected from the map, because the vacuum forgets them at the next cleaning.
They are described by the optional recognition app, sorted without asking when they
clearly show a known pet, and otherwise wait for the user.

Files: one folder in .storage with the photos, one JSON file with the names and labels.
"""

import asyncio
import base64
import io
import logging
import shutil
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.hassio import is_hassio
from homeassistant.helpers.storage import STORAGE_DIR, Store
from homeassistant.util import dt as dt_util
from PIL import Image
from roborock.exceptions import RoborockException

from .const import CONF_PETS, CONF_PETS_URL, DOMAIN
from .coordinator import VacuumCoordinator
from .obstacles import find_room, read_obstacles
from .photos import read_photo
from .recognizer import MIN_PHOTOS, Recognizer, measure

_LOGGER = logging.getLogger(__name__)

NOT_A_PET = "not_a_pet"
PET_TYPES = (49, 50)
SMALL, FULL = "small", "full"

# While cleaning, a photo can be replaced by another one on the map.
_COLLECT_EVERY = 180
_PHOTO_TIMEOUT = 60
_ANALYZE_TIMEOUT = 30
_SAVE_DELAY = 10
_SMALL_SIDE = 320
_MAX_PER_PET = 200
_MAX_WAITING = 300
_MAX_FORGOTTEN = 500
_FEATURES = 384
_SEARCH_TIMEOUT = 5
# Where the Supervisor puts the app: its name follows the address of this repository
# (the first 8 digits of its SHA-1), or is "local" when it was copied by hand.
_APP_ADDRESSES = (
    "http://817be257-roborock-vision-pets:8101",
    "http://local-roborock-vision-pets:8101",
)


def _error(key: str, **placeholders: str) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key=key,
        translation_placeholders=placeholders or None,
    )


@dataclass
class PetPhoto:
    """A photo and what is known about it."""

    id: str
    vacuum: str
    name: str
    seen: float
    room: str | None
    # Pet, NOT_A_PET, or nothing while it waits for the user.
    label: str | None = None
    # Whether the user chose the label.
    manual: bool = False
    guess: str | None = None
    probability: float | None = None
    # Version of the app that described the photo, with or without an animal on it.
    model: str | None = None
    box: list[int] | None = None
    embedding: str | None = None


def pets_store(hass: HomeAssistant, entry: ConfigEntry) -> Store[dict[str, Any]]:
    """Return where names and labels are kept."""
    return Store(hass, 1, f"{DOMAIN}.pets.{entry.entry_id}", private=True)


def pets_folder(hass: HomeAssistant, entry: ConfigEntry) -> Path:
    """Return where photos are kept: never served by Home Assistant."""
    return Path(hass.config.path(STORAGE_DIR, f"{DOMAIN}.pet_photos.{entry.entry_id}"))


async def async_remove_pets(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete the library with the integration."""
    await pets_store(hass, entry).async_remove()
    await hass.async_add_executor_job(
        lambda: shutil.rmtree(pets_folder(hass, entry), ignore_errors=True)
    )


async def async_check_recognition(hass: HomeAssistant, url: str) -> str | None:
    """Return the model of the app that answers at this address."""
    try:
        async with (
            asyncio.timeout(_SEARCH_TIMEOUT),
            async_get_clientsession(hass).get(f"{url}/health") as answer,
        ):
            if answer.status == 200:
                return str((await answer.json())["model"])
    except (ClientError, TimeoutError, ValueError, TypeError, KeyError) as err:
        _LOGGER.debug("No pet recognition at %s: %s", url, type(err).__name__)
    return None


class PetLibrary:
    """Photos, names and what was learned, for one Roborock account."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        vacuums: list[VacuumCoordinator],
    ) -> None:
        """Initialize an empty library."""
        self._hass = hass
        self._entry = entry
        self._vacuums = vacuums
        self._store = pets_store(hass, entry)
        self._folder = pets_folder(hass, entry)
        self.pets: dict[str, str] = {}
        self.photos: dict[str, PetPhoto] = {}
        # Names of deleted photos, which may still be on the map.
        self._forgotten: list[str] = []
        self.accuracy: dict[str, float] | None = None
        self.recognition = "off"
        self.closed = False
        # Where the app answers, and how it describes photos.
        self._address: str | None = None
        self._model: str | None = None
        self._recognizer: Recognizer | None = None
        self._listeners: list[Callable[[], None]] = []
        # Collecting takes minutes: the user does not wait for it.
        self._collecting = asyncio.Lock()
        self._lock = asyncio.Lock()
        self._collected: dict[str, float] = {}
        self._active: dict[str, bool] = {}

    async def async_start(self) -> None:
        """Load the library and follow the vacuums."""
        if stored := await self._store.async_load():
            self.pets = stored["pets"]
            self.photos = {item["id"]: PetPhoto(**item) for item in stored["photos"]}
            self._forgotten = stored["forgotten"]
            self._model = stored["model"]
        await self._hass.async_add_executor_job(self._tidy_folder)
        await self._async_learn()
        for vacuum in self._vacuums:
            follow = self._follower(vacuum)
            self._entry.async_on_unload(vacuum.async_add_listener(follow))
            follow()

    def _tidy_folder(self) -> None:
        """Create the folder, and delete files that no photo uses."""
        self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        for file in self._folder.glob("*.jpg"):
            if file.stem.split(".")[0] not in self.photos:
                file.unlink(missing_ok=True)

    async def async_stop(self) -> None:
        """Write what is not saved yet."""
        async with self._lock:
            await self._store.async_save(self._content())
        self.closed = True
        for listener in list(self._listeners):
            listener()

    def _content(self) -> dict[str, Any]:
        return {
            "pets": self.pets,
            "photos": [asdict(photo) for photo in self.photos.values()],
            "forgotten": self._forgotten,
            "model": self._model,
        }

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call back after every change."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _changed(self) -> None:
        self._store.async_delay_save(self._content, _SAVE_DELAY)
        for listener in list(self._listeners):
            listener()

    # Collecting

    def _follower(self, vacuum: VacuumCoordinator) -> Callable[[], None]:
        """Return what to do after each status of a vacuum."""

        @callback
        def follow() -> None:
            if not vacuum.last_update_success or vacuum.data is None:
                return
            active = bool(vacuum.data.get("in_cleaning"))
            was_active = self._active.get(vacuum.duid)
            self._active[vacuum.duid] = active
            age = time.monotonic() - self._collected.get(vacuum.duid, float("-inf"))
            if (
                was_active is None
                or was_active != active
                or (active and age >= _COLLECT_EVERY)
            ):
                self._collected[vacuum.duid] = time.monotonic()
                self._entry.async_create_background_task(
                    self._hass, self._async_collect(vacuum), "roborock_vision_pets"
                )

        return follow

    async def _async_collect(self, vacuum: VacuumCoordinator) -> None:
        """Keep the new photos of pets that are on the map."""
        async with self._collecting:
            try:
                current = await vacuum.async_read_map()
            except RoborockException as err:
                _LOGGER.debug("No map to look for pets: %s", type(err).__name__)
                return
            await self._async_connect()
            known = {photo.name for photo in self.photos.values()}
            known.update(self._forgotten)
            added = []
            for item in read_obstacles(current.raw):
                name = item["photo"]
                if item["type"] not in PET_TYPES or not name or name in known:
                    continue
                known.add(name)
                number = find_room(current.raw, item["x"], item["y"])
                room = current.rooms.get(number) if number else None
                if photo := await self._async_fetch(vacuum, name, room):
                    added.append(photo)
            await self._async_update(added)

    async def _async_fetch(
        self, vacuum: VacuumCoordinator, name: str, room: str | None
    ) -> PetPhoto | None:
        """Ask the vacuum for a photo and write it."""
        try:
            async with asyncio.timeout(_PHOTO_TIMEOUT):
                image = await read_photo(vacuum.client, name)
        except (RoborockException, TimeoutError) as err:
            # Still on the map next time.
            _LOGGER.debug("Pet photo unavailable: %s", type(err).__name__)
            return None
        photo = PetPhoto(
            id=uuid.uuid4().hex,
            vacuum=vacuum.duid,
            name=name,
            seen=time.time(),
            room=room,
        )
        await self._async_describe(photo, image)
        try:
            await self._hass.async_add_executor_job(self._write, photo, image)
        except (OSError, ValueError) as err:
            _LOGGER.warning("Unable to keep a pet photo: %s", type(err).__name__)
            return None
        return photo

    async def async_refresh(self) -> None:
        """Look for the app, and describe the photos that are not yet."""
        async with self._collecting:
            await self._async_connect()
            await self._async_update([])

    async def _async_update(self, added: list[PetPhoto]) -> None:
        described = await self._async_describe_missing()
        async with self._lock:
            self.photos.update({photo.id: photo for photo in added})
            if added or described:
                # Photos sorted by hand before may now have a description.
                await self._async_learn()
                await self._async_sort()
                await self._async_limit()
            self._changed()

    def _write(self, photo: PetPhoto, image: bytes) -> None:
        """Write the photo, and a small one around the animal."""
        picture = Image.open(io.BytesIO(image))
        small = picture.convert("RGB")
        if photo.box:
            left, top, right, bottom = photo.box
            # Some room around the animal shows where it is.
            side = round(max(right - left, bottom - top, 64) * 1.5)
            side = min(side, small.width, small.height)
            x = min(max(0, (left + right - side) // 2), small.width - side)
            y = min(max(0, (top + bottom - side) // 2), small.height - side)
            small = small.crop((x, y, x + side, y + side))
        small.thumbnail((_SMALL_SIDE, _SMALL_SIDE))
        self._file(photo.id, FULL).write_bytes(image)
        small.save(self._file(photo.id, SMALL), "JPEG", quality=85)

    def _file(self, photo_id: str, size: str) -> Path:
        return self._folder / f"{photo_id}.{size}.jpg"

    async def async_read(self, photo_id: str, size: str) -> bytes:
        """Return a photo."""
        if photo_id not in self.photos:
            raise _error("pet_photo_gone")
        try:
            return await self._hass.async_add_executor_job(
                self._file(photo_id, size).read_bytes
            )
        except OSError as err:
            raise _error("pet_photo_gone") from err

    # Recognizing

    async def _async_connect(self) -> None:
        """Find the app: at the address of the settings, or where it is installed."""
        chosen = self._entry.options.get(CONF_PETS_URL)
        if chosen:
            addresses = [chosen]
        else:
            addresses = list(_APP_ADDRESSES) if is_hassio(self._hass) else []
        for address in addresses:
            if model := await async_check_recognition(self._hass, address):
                self._address, self._model = address, model
                self.recognition = "on"
                return
        self._address = None
        # Without an address, an app that was never seen is just not installed.
        missing = bool(chosen) or (bool(addresses) and self.recognition != "off")
        self.recognition = "unreachable" if missing else "off"

    async def _async_describe(self, photo: PetPhoto, image: bytes) -> bool:
        """Ask the app for the animal on a photo. Return whether it answered."""
        if not (url := self._address):
            return False
        try:
            async with (
                asyncio.timeout(_ANALYZE_TIMEOUT),
                async_get_clientsession(self._hass).post(
                    f"{url}/analyze", data=image
                ) as answer,
            ):
                if answer.status == 400:
                    # This photo will never be readable.
                    photo.model = "unreadable"
                    return True
                answer.raise_for_status()
                result = await answer.json()
            model, animals = str(result["model"]), result["animals"]
            photo.box = photo.embedding = None
            if animals:
                box = [int(value) for value in animals[0]["box"]]
                embedding = str(animals[0]["embedding"])
                if len(box) != 4 or len(_decode(embedding)) != _FEATURES:
                    raise ValueError("Unexpected description")
                photo.box, photo.embedding = box, embedding
            photo.model = model
        except (ClientError, TimeoutError, KeyError, TypeError, ValueError) as err:
            _LOGGER.warning("Pet recognition unavailable: %s", type(err).__name__)
            self._address, self.recognition = None, "unreachable"
            return False
        return True

    async def _async_describe_missing(self) -> bool:
        """Describe the photos taken without the app, or with another version of it."""
        done = False
        for photo in list(self.photos.values()):
            if photo.model in (self._model, "unreadable"):
                continue
            if not self._address:
                break
            try:
                image = await self._hass.async_add_executor_job(
                    self._file(photo.id, FULL).read_bytes
                )
                if not await self._async_describe(photo, image):
                    break
                await self._hass.async_add_executor_job(self._write, photo, image)
            except (OSError, ValueError) as err:
                _LOGGER.debug("Unreadable photo: %s", type(err).__name__)
                photo.model = "unreadable"
            done = True
        return done

    def _described(self) -> list[PetPhoto]:
        """Return the photos with an animal, described in the same way."""
        return [
            photo
            for photo in self.photos.values()
            if photo.embedding and photo.model == self._model
        ]

    def _taught(self) -> list[PetPhoto]:
        return [photo for photo in self._described() if photo.manual and photo.label]

    async def _async_learn(self) -> None:
        """Learn again from the photos sorted by hand."""
        taught = self._taught()
        labels = [photo.label or "" for photo in taught]
        if len(set(labels)) < 2:
            self._recognizer, self.accuracy = None, None
            return
        days = [
            dt_util.as_local(dt_util.utc_from_timestamp(photo.seen)).date().isoformat()
            for photo in taught
        ]

        def learn() -> tuple[Recognizer, dict[str, float] | None]:
            features = _features(taught)
            return Recognizer(features, labels), measure(features, labels, days)

        self._recognizer, self.accuracy = await self._hass.async_add_executor_job(learn)

    async def _async_sort(self) -> None:
        """Sort the photos that the user did not sort."""
        for photo in self.photos.values():
            if not photo.manual:
                photo.label = photo.guess = photo.probability = None
                if photo.model and not photo.embedding:
                    # No animal was found, but only the user can tell.
                    photo.guess = NOT_A_PET
        others = [photo for photo in self._described() if not photo.manual]
        recognizer = self._recognizer
        if recognizer is None or not others:
            return
        guesses = await self._hass.async_add_executor_job(
            lambda: recognizer.guess(_features(others))
        )
        for photo, guess in zip(others, guesses, strict=True):
            photo.guess, photo.probability = guess.label, guess.probability
            if guess.certain:
                photo.label = guess.label

    async def _async_limit(self) -> None:
        """Delete the oldest photos when there are too many."""
        groups: dict[str | None, list[PetPhoto]] = {}
        for photo in self.photos.values():
            groups.setdefault(photo.label, []).append(photo)
        for label, photos in groups.items():
            allowed = _MAX_WAITING if label is None else _MAX_PER_PET
            # Photos sorted by hand teach more: they go last.
            photos.sort(key=lambda photo: (photo.manual, photo.seen))
            await self._async_forget(photos[: max(0, len(photos) - allowed)])

    async def _async_forget(self, photos: list[PetPhoto]) -> None:
        for photo in photos:
            self.photos.pop(photo.id, None)
            self._forgotten.append(photo.name)
        self._forgotten = self._forgotten[-_MAX_FORGOTTEN:]
        files = [self._file(p.id, size) for p in photos for size in (SMALL, FULL)]
        await self._hass.async_add_executor_job(
            lambda: [file.unlink(missing_ok=True) for file in files]
        )

    # Choices of the user

    async def async_label(
        self, photo_ids: list[str], pet: str | None, name: str | None
    ) -> None:
        """Sort photos by hand: a known pet, a new one, not a pet, or back to waiting."""
        async with self._lock:
            photos = self._find(photo_ids)
            if name is not None:
                pet = self._new_pet(name)
            elif pet is not None and pet != NOT_A_PET and pet not in self.pets:
                raise _error("pet_gone")
            for photo in photos:
                photo.label, photo.manual = pet, pet is not None
            await self._async_relearn()

    async def async_rename(self, pet: str, name: str) -> None:
        """Give another name to a pet."""
        async with self._lock:
            if pet not in self.pets:
                raise _error("pet_gone")
            self.pets[pet] = self._check_name(name, pet)
            self._changed()

    async def async_remove_pet(self, pet: str) -> None:
        """Remove a pet. Its photos wait to be sorted again."""
        async with self._lock:
            if self.pets.pop(pet, None) is None:
                raise _error("pet_gone")
            for photo in self.photos.values():
                if photo.label == pet:
                    photo.label, photo.manual = None, False
            await self._async_relearn()

    async def async_delete(self, photo_ids: list[str]) -> None:
        """Delete photos."""
        async with self._lock:
            await self._async_forget(self._find(photo_ids))
            await self._async_relearn()

    async def _async_relearn(self) -> None:
        await self._async_learn()
        await self._async_sort()
        self._changed()

    def _find(self, photo_ids: list[str]) -> list[PetPhoto]:
        if any(photo_id not in self.photos for photo_id in photo_ids):
            raise _error("pet_photo_gone")
        return [self.photos[photo_id] for photo_id in photo_ids]

    def _check_name(self, name: str, pet: str | None = None) -> str:
        name = " ".join(name.split())
        if not name:
            raise _error("pet_name_missing")
        for other, known in self.pets.items():
            if other != pet and known.casefold() == name.casefold():
                raise _error("pet_name_used", name=known)
        return name

    def _new_pet(self, name: str) -> str:
        name = self._check_name(name)
        pet = uuid.uuid4().hex
        self.pets[pet] = name
        return pet

    # Showing

    def waiting(self, duid: str | None = None) -> int:
        """Return how many photos wait for the user."""
        return sum(
            photo.label is None and duid in (None, photo.vacuum)
            for photo in self.photos.values()
        )

    def names(self) -> dict[str, str]:
        """Return the pet on each photo of the map, when it is known."""
        return {
            photo.name: self.pets[photo.label]
            for photo in self.photos.values()
            if photo.label in self.pets
        }

    def as_dict(self) -> dict[str, Any]:
        """Return what the card shows."""
        taught: dict[str, int] = {}
        for photo in self._taught():
            taught[photo.label or ""] = taught.get(photo.label or "", 0) + 1
        return {
            "recognition": self.recognition,
            "needed": MIN_PHOTOS,
            "accuracy": self.accuracy,
            "pets": [
                {"id": pet, "name": name, "taught": taught.get(pet, 0)}
                for pet, name in sorted(
                    self.pets.items(), key=lambda item: item[1].casefold()
                )
            ],
            "photos": [
                {
                    "id": photo.id,
                    "seen": photo.seen,
                    "room": photo.room,
                    "label": photo.label,
                    "manual": photo.manual,
                    "guess": photo.guess,
                    "probability": photo.probability,
                }
                for photo in sorted(
                    self.photos.values(), key=lambda photo: photo.seen, reverse=True
                )
            ],
        }


def _decode(embedding: str) -> np.ndarray:
    return np.frombuffer(base64.b64decode(embedding), "<f2").astype(np.float64)


def _features(photos: list[PetPhoto]) -> np.ndarray:
    features = np.stack([_decode(photo.embedding or "") for photo in photos])
    return features / np.linalg.norm(features, axis=1, keepdims=True)


def pets_enabled(entry: ConfigEntry) -> bool:
    """Return whether the user turned the library on."""
    return bool(entry.options.get(CONF_PETS))
