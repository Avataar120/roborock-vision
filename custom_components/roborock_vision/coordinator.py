"""Follows one vacuum through our own connection."""

import asyncio
import logging
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import slugify
from roborock.data import AppInitStatus, HomeDataDevice, HomeDataProduct
from roborock.device_features import DeviceFeatures
from roborock.exceptions import RoborockException
from roborock.map.map_parser import MapParser, MapParserConfig, ParsedMapData
from roborock.roborock_typing import RoborockCommand

from .client import VacuumClient, unwrap
from .const import DOMAIN, ROBOROCK_DOMAIN
from .modes import CleaningModes

_LOGGER = logging.getLogger(__name__)
_INTERVAL = timedelta(seconds=30)
_OFFLINE_INTERVAL = timedelta(minutes=5)
_MAP_LIFETIME = 5
_NO_MAP = 63


@dataclass
class VacuumMap:
    """The current map of a vacuum."""

    raw: bytes
    parsed: ParsedMapData
    name: str
    rooms: dict[int, str]
    read_at: float


class VacuumCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Reads the status of a vacuum, and what the cards need on demand."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        device: HomeDataDevice,
        product: HomeDataProduct,
        client: VacuumClient,
        room_names: dict[str, str],
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {product.model}",
            update_interval=_INTERVAL,
        )
        self.client = client
        self.duid = device.duid
        self.duid_slug = slugify(device.duid)
        self.model = product.model
        self.firmware = device.fv
        self.features: DeviceFeatures | None = None
        self.modes = CleaningModes(self)
        # Same identifiers as the built-in integration: this is the same vacuum.
        self.device_info = DeviceInfo(
            identifiers={(ROBOROCK_DOMAIN, device.duid)},
            name=device.name,
            manufacturer="Roborock",
            model=product.model,
            sw_version=device.fv,
        )
        self._product = product
        self._room_names = room_names
        self._failures = 0
        self._map: VacuumMap | None = None
        self._map_lock = asyncio.Lock()

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            await self.client.async_connect_local()
            if self.features is None:
                self.features = await self._read_features()
            status = await self.async_read_status()
        except RoborockException as err:
            self._failures += 1
            if self._failures >= 3:
                self.update_interval = _OFFLINE_INTERVAL
            raise UpdateFailed("The vacuum does not answer") from err
        self._failures = 0
        self.update_interval = _INTERVAL
        return status

    async def async_read_status(self) -> dict[str, Any]:
        """Ask the vacuum for its status, as it is right now."""
        status = unwrap(await self.client.send(RoborockCommand.GET_STATUS))
        if not isinstance(status, dict):
            raise RoborockException("Unexpected status")
        self.modes.remember(status)
        return status

    async def _read_features(self) -> DeviceFeatures:
        answer = unwrap(await self.client.send(RoborockCommand.APP_GET_INIT_STATUS))
        if not isinstance(answer, dict):
            raise RoborockException("Unexpected features")
        status = AppInitStatus.from_dict(answer)
        return DeviceFeatures.from_feature_flags(
            new_feature_info=status.new_feature_info,
            new_feature_info_str=status.new_feature_info_str,
            feature_info=status.feature_info,
            product_nickname=self._product.product_nickname,
        )

    async def async_read_map(self) -> VacuumMap:
        """Return the current map, read again if it is not recent."""
        async with self._map_lock:
            known = self._map
            if known and time.monotonic() - known.read_at < _MAP_LIFETIME:
                return known
            raw, rooms, name = await asyncio.gather(
                self.client.read_map(), self._read_rooms(), self._read_map_name()
            )
            parsed = await self.hass.async_add_executor_job(_parse, raw)
            self._map = VacuumMap(raw, parsed, name, rooms, time.monotonic())
            return self._map

    async def _read_rooms(self) -> dict[int, str]:
        """Return the names of the rooms by number. They are only a comfort."""
        try:
            answer = await self.client.send(RoborockCommand.GET_ROOM_MAPPING)
        except RoborockException:
            return {}
        if not isinstance(answer, list):
            return {}
        if answer and not isinstance(answer[0], list):
            answer = [answer]
        return {
            room[0]: self._room_names[str(room[1])]
            for room in answer
            if len(room) > 1 and str(room[1]) in self._room_names
        }

    async def _read_map_name(self) -> str:
        """Return the name of the current map, to find its image."""
        number = _NO_MAP
        try:
            number = (await self.async_read_status())["map_status"] >> 2
            answer = unwrap(await self.client.send(RoborockCommand.GET_MULTI_MAPS_LIST))
            for item in answer["map_info"]:
                if item["mapFlag"] == number and item.get("name"):
                    return item["name"]
        except (RoborockException, KeyError, TypeError):
            pass
        return f"Map {number}"


def _parse(raw: bytes) -> ParsedMapData:
    """Decode a map. This takes a while: never in the event loop."""
    try:
        parsed = MapParser(MapParserConfig(show_background=False)).parse(raw)
    except RoborockException:
        raise
    except Exception as err:
        # A damaged map can fail anywhere in the parser.
        raise RoborockException("Unreadable map") from err
    if parsed is None or parsed.map_data is None:
        raise RoborockException("Unreadable map")
    return parsed


@callback
def async_when_known(
    entry: ConfigEntry,
    vacuums: Iterable[VacuumCoordinator],
    add: Callable[[VacuumCoordinator], None],
) -> None:
    """Call back once for each vacuum, as soon as its features are known."""

    def follow(vacuum: VacuumCoordinator) -> None:
        added = False

        @callback
        def check() -> None:
            nonlocal added
            if not added and vacuum.features is not None:
                added = True
                add(vacuum)

        check()
        if not added:
            # Kept until the entry is unloaded: a listener can only be removed once.
            entry.async_on_unload(vacuum.async_add_listener(check))

    for vacuum in vacuums:
        follow(vacuum)
