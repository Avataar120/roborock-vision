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
from .data import all_coordinators, entities_of, find_coordinator
from .obstacles import read_obstacles
from .photos import read_photo

_LOGGER = logging.getLogger(__name__)
_MAX_PHOTOS = 60
_PHOTO_TIMEOUT = 40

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
    for command in (ws_vacuums, ws_map, ws_photo, ws_drive):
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
    for coordinator in all_coordinators(hass):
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


def _current_map(coordinator: Any) -> tuple[int, Any, Any]:
    """Return the number, the description and the content of the current map."""
    home = getattr(coordinator.properties_api, "home", None)
    flag = getattr(coordinator.properties_api.status, "current_map", None)
    infos = (home and home.home_map_info) or {}
    contents = (home and home.home_map_content) or {}
    if flag not in contents and len(contents) == 1:
        flag = next(iter(contents))
    if flag not in contents or getattr(contents[flag], "map_data", None) is None:
        raise _error("map_not_ready")
    return flag, infos.get(flag), contents[flag]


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
    coordinator = find_coordinator(hass, msg["entity_id"])
    flag, info, content = _current_map(coordinator)
    name = getattr(info, "name", None) or f"Map {flag}"
    image = er.async_get(hass).async_get_entity_id(
        "image", ROBOROCK_DOMAIN, f"{coordinator.duid_slug}_map_{name}"
    )
    if image is None or content.map_data.image is None:
        raise _error("map_not_ready")
    size = content.map_data.image.dimensions
    width, height = int(size.width * size.scale), int(size.height * size.scale)
    if size.rotation % 180:
        width, height = height, width

    def place(x: float, y: float) -> dict[str, float]:
        point = Point(x, y).to_img(size).rotated(size)
        return {
            "left": round(100 * point.x / width, 2),
            "top": round(100 * point.y / height, 2),
        }

    names = {room.segment_id: room.name for room in getattr(info, "rooms", None) or ()}
    rooms = [
        {
            "id": number,
            "name": names.get(number) or str(number),
            **place((room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2),
        }
        for number, room in (content.map_data.rooms or {}).items()
    ]
    objects = [
        {**item, **place(item.pop("x"), item.pop("y"))}
        for item in read_obstacles(content.raw_api_response or b"")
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
    coordinator = find_coordinator(hass, msg["entity_id"])
    _, _, content = _current_map(coordinator)
    name = msg["photo"]
    if name not in {
        item["photo"] for item in read_obstacles(content.raw_api_response or b"")
    }:
        raise _error("object_gone")
    trait = getattr(coordinator.properties_api, "obstacle_photos", None)
    if trait is None:
        raise _error("photo_unavailable")
    photos, key = hass.data[_PHOTOS], (coordinator.duid, name)
    # One request at a time to the vacuum.
    async with photos.lock:
        if key not in photos.known:
            try:
                async with asyncio.timeout(_PHOTO_TIMEOUT):
                    image = await read_photo(trait, name)
            except (RoborockException, TimeoutError) as err:
                _LOGGER.debug("Photo unavailable: %s", type(err).__name__)
                raise _error("photo_unavailable") from err
            kind = "png" if image.startswith(b"\x89PNG") else "jpeg"
            encoded = base64.b64encode(image).decode()
            photos.known[key] = f"data:image/{kind};base64,{encoded}"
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
