"""WebSocket commands used by the dashboard cards."""

import asyncio
import base64
import logging
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

import voluptuous as vol
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.camera import DOMAIN as CAMERA_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_component import DATA_INSTANCES
from homeassistant.util.hass_dict import HassKey
from roborock.exceptions import RoborockException
from vacuum_map_parser_base.map_data import Point

from .const import DOMAIN, ROBOROCK_DOMAIN
from .coordinator import VacuumCoordinator, VacuumMap
from .data import all_vacuums, entities_of, find_vacuum
from .obstacles import read_obstacles
from .pets import FULL, SMALL, PetLibrary
from .photos import read_photo
from .routines import routine_of

_LOGGER = logging.getLogger(__name__)
_MAX_PHOTOS = 60
_PHOTO_TIMEOUT = 60

# Speed in m/s and rotation in rad/s, where a positive rotation turns left.
DIRECTIONS = {"forward": (0.2, 0.0), "left": (0.0, 0.8), "right": (0.0, -0.8)}


class _Photos:
    """Photos already received. Kept in memory only."""

    def __init__(self) -> None:
        self.known: OrderedDict[tuple[str, str], str] = OrderedDict()
        self.lock = asyncio.Lock()


_PHOTOS: HassKey[_Photos] = HassKey(f"{DOMAIN}_photos")

type _Connection = websocket_api.ActiveConnection
type _Handler = Callable[[HomeAssistant, _Connection, dict[str, Any]], Awaitable[Any]]


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands."""
    hass.data[_PHOTOS] = _Photos()
    for command in (
        ws_vacuums,
        ws_map,
        ws_photo,
        ws_drive,
        ws_routine,
        ws_pets,
        ws_pet_photo,
        ws_sort_pets,
        ws_rename_pet,
        ws_remove_pet,
        ws_delete_pet_photos,
    ):
        websocket_api.async_register_command(hass, command)


def _error(key: str, **placeholders: str) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key=key,
        translation_placeholders=placeholders or None,
    )


def _command(policy: str) -> Callable[[_Handler], Any]:
    """Check the rights on the entity and send errors that can be translated."""

    def decorate(handler: _Handler) -> Any:
        @websocket_api.async_response
        @wraps(handler)
        async def run(
            hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
        ) -> None:
            if not connection.user.permissions.check_entity(msg["entity_id"], policy):
                raise Unauthorized(entity_id=msg["entity_id"])
            try:
                result = await handler(hass, connection, msg)
            except HomeAssistantError as err:
                connection.send_error(
                    msg["id"],
                    websocket_api.ERR_HOME_ASSISTANT_ERROR,
                    str(err),
                    translation_key=err.translation_key,
                    translation_domain=err.translation_domain,
                    translation_placeholders=err.translation_placeholders,
                )
            else:
                connection.send_result(msg["id"], result)

        return run

    return decorate


@websocket_api.websocket_command({vol.Required("type"): "roborock_vision/vacuums"})
@callback
def ws_vacuums(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> None:
    """List the vacuums with their entities by role."""
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    vacuums = []
    for coordinator in all_vacuums(hass):
        entities = entities_of(hass, coordinator)
        vacuum = entities.get("vacuum")
        if vacuum and connection.user.permissions.check_entity(vacuum, POLICY_READ):
            entry = entity_registry.async_get(vacuum)
            device = (
                device_registry.async_get(entry.device_id)
                if entry and entry.device_id
                else None
            )
            name = (device.name_by_user or device.name) if device else None
            vacuums.append({"name": name or vacuum, "entities": entities})
    connection.send_result(msg["id"], {"vacuums": vacuums})


def _as_url(image: bytes) -> str:
    """Return a photo as the browser wants it."""
    kind = "png" if image.startswith(b"\x89PNG") else "jpeg"
    return f"data:image/{kind};base64,{base64.b64encode(image).decode()}"


async def _current_map(vacuum: VacuumCoordinator) -> VacuumMap:
    """Return the current map, or an error that can be shown."""
    try:
        return await vacuum.async_read_map()
    except RoborockException as err:
        _LOGGER.debug("Map unavailable: %s", type(err).__name__)
        raise _error("map_not_ready") from err


def _map_image(hass: HomeAssistant, vacuum: VacuumCoordinator, name: str) -> str | None:
    """Return the image entity of a map, or the only one if the name is unknown."""
    registry = er.async_get(hass)
    prefix = f"{vacuum.duid_slug}_map_"
    if found := registry.async_get_entity_id(
        "image", ROBOROCK_DOMAIN, f"{prefix}{name}"
    ):
        return found
    images = [
        entry.entity_id
        for entry in registry.entities.values()
        if entry.platform == ROBOROCK_DOMAIN
        and entry.domain == "image"
        and entry.unique_id.startswith(prefix)
    ]
    return images[0] if len(images) == 1 else None


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/map",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@_command(POLICY_READ)
async def ws_map(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> dict[str, Any]:
    """Return the rooms and objects of the current map, placed in % of its image."""
    vacuum = find_vacuum(hass, msg["entity_id"])
    current = await _current_map(vacuum)
    data = current.parsed.map_data
    image = _map_image(hass, vacuum, current.name)
    if image is None or data.image is None:
        raise _error("map_not_ready")
    size = data.image.dimensions
    width, height = int(size.width * size.scale), int(size.height * size.scale)
    if size.rotation % 180:
        width, height = height, width

    def place(x: float, y: float) -> dict[str, float]:
        point = Point(x, y).to_img(size).rotated(size)
        return {
            "left": round(100 * point.x / width, 2),
            "top": round(100 * point.y / height, 2),
        }

    rooms = [
        {
            "id": number,
            "name": current.rooms.get(number) or str(number),
            **place((room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2),
        }
        for number, room in (data.rooms or {}).items()
    ]
    library = vacuum.config_entry.runtime_data.pets
    names = library.names() if library else {}
    objects = [
        {
            **item,
            "name": names.get(item["photo"]),
            **place(item.pop("x"), item.pop("y")),
        }
        for item in read_obstacles(current.raw)
    ]
    return {"image": image, "rooms": rooms, "objects": objects}


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/photo",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("photo"): vol.All(str, vol.Length(max=32)),
    }
)
@_command(POLICY_READ)
async def ws_photo(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> dict[str, str]:
    """Return the photo of an object that is on the current map."""
    vacuum = find_vacuum(hass, msg["entity_id"])
    current = await _current_map(vacuum)
    name = msg["photo"]
    if name not in {item["photo"] for item in read_obstacles(current.raw)}:
        raise _error("object_gone")
    photos, key = hass.data[_PHOTOS], (vacuum.duid, name)
    # One request at a time to the vacuum.
    async with photos.lock:
        if key not in photos.known:
            try:
                async with asyncio.timeout(_PHOTO_TIMEOUT):
                    image = await read_photo(vacuum.client, name)
            except (RoborockException, TimeoutError) as err:
                _LOGGER.debug("Photo unavailable: %s", type(err).__name__)
                raise _error("photo_unavailable") from err
            photos.known[key] = _as_url(image)
            while len(photos.known) > _MAX_PHOTOS:
                photos.known.popitem(last=False)
        return {"image": photos.known[key]}


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/drive",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("direction"): vol.In([*DIRECTIONS, "end"]),
    }
)
@_command(POLICY_CONTROL)
async def ws_drive(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> None:
    """Move the vacuum for a short moment, or leave the remote control mode."""
    component = hass.data.get(DATA_INSTANCES, {}).get(CAMERA_DOMAIN)
    camera = component.get_entity(msg["entity_id"]) if component else None
    if not hasattr(camera, "async_drive"):
        raise _error("vacuum_not_found", entity_id=msg["entity_id"])
    if msg["direction"] == "end":
        await camera.async_end_drive()
    else:
        await camera.async_drive(*DIRECTIONS[msg["direction"]])


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/routine",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@_command(POLICY_READ)
async def ws_routine(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> dict[str, Any]:
    """Return the cleanings started by the button of a routine."""
    entry = er.async_get(hass).async_get(msg["entity_id"])
    if (found := routine_of(entry, all_vacuums(hass))) is None:
        raise _error("routine_not_found")
    vacuum, routine = found
    history = vacuum.config_entry.runtime_data.routines
    # Without an answer of the vacuum, what is already known is still shown.
    fresh = await history.async_refresh(vacuum)
    return {"runs": history.runs(vacuum, routine), "fresh": fresh}


def _find_library(hass: HomeAssistant, entity_id: str) -> PetLibrary:
    """Return the pet library of the account of a vacuum."""
    library = find_vacuum(hass, entity_id).config_entry.runtime_data.pets
    if library is None:
        raise _error("pets_off")
    return library


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/pets",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@_command(POLICY_READ)
async def ws_pets(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> dict[str, Any]:
    """Return the pet library, then send it again after every change."""
    library = _find_library(hass, msg["entity_id"])
    vacuum = find_vacuum(hass, msg["entity_id"])

    @callback
    def send() -> None:
        # After a reload of the integration, the card has to ask for the new library.
        content = {"closed": True} if library.closed else library.as_dict()
        connection.send_message(websocket_api.event_message(msg["id"], content))

    connection.subscriptions[msg["id"]] = library.async_add_listener(send)
    # The browser wants the answer before the first event.
    hass.loop.call_soon(send)
    if library.recognition != "on":
        # The app may have been installed or started since.
        vacuum.config_entry.async_create_background_task(
            hass, library.async_refresh(), "roborock_vision_pets"
        )
    return {}


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/pet_photo",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("photo"): vol.All(str, vol.Length(max=32)),
        vol.Optional("size", default=SMALL): vol.In([SMALL, FULL]),
    }
)
@_command(POLICY_READ)
async def ws_pet_photo(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> dict[str, str]:
    """Return a photo of the library."""
    library = _find_library(hass, msg["entity_id"])
    return {"image": _as_url(await library.async_read(msg["photo"], msg["size"]))}


_PHOTOS_OF_PETS = vol.All([str], vol.Length(min=1, max=500))
_NAME = vol.All(str, vol.Length(max=40))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/sort_pets",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("photos"): _PHOTOS_OF_PETS,
        vol.Exclusive("pet", "who"): vol.Any(None, str),
        vol.Exclusive("name", "who"): _NAME,
    }
)
@_command(POLICY_CONTROL)
async def ws_sort_pets(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> None:
    """Sort photos: a pet, a new name, not a pet, or nothing to sort them later."""
    library = _find_library(hass, msg["entity_id"])
    await library.async_label(msg["photos"], msg.get("pet"), msg.get("name"))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/rename_pet",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("pet"): str,
        vol.Required("name"): _NAME,
    }
)
@_command(POLICY_CONTROL)
async def ws_rename_pet(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> None:
    """Give another name to a pet."""
    library = _find_library(hass, msg["entity_id"])
    await library.async_rename(msg["pet"], msg["name"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/remove_pet",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("pet"): str,
    }
)
@_command(POLICY_CONTROL)
async def ws_remove_pet(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> None:
    """Remove a pet and keep its photos."""
    await _find_library(hass, msg["entity_id"]).async_remove_pet(msg["pet"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): "roborock_vision/delete_pet_photos",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("photos"): _PHOTOS_OF_PETS,
    }
)
@_command(POLICY_CONTROL)
async def ws_delete_pet_photos(
    hass: HomeAssistant, connection: _Connection, msg: dict[str, Any]
) -> None:
    """Delete photos of the library."""
    await _find_library(hass, msg["entity_id"]).async_delete(msg["photos"])
