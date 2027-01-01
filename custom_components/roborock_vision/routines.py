"""History of the routines of the Roborock app.

The vacuum tells that a cleaning was started by a routine, never which one. It is found
from the moment the button was pressed in Home Assistant, or from the schedule of the
routine. What was found is kept, because the vacuum only remembers its latest cleanings.
"""

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from aiohttp import ClientError
from cronsim import CronSim, CronSimError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import TrackStates, async_track_state_change_filtered
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from roborock.data import RRiot, UserData
from roborock.exceptions import RoborockException
from roborock.roborock_typing import RoborockCommand
from roborock.web_api import PreparedRequest

from .client import unwrap
from .const import DOMAIN, ROBOROCK_DOMAIN
from .coordinator import VacuumCoordinator

_LOGGER = logging.getLogger(__name__)
# How the vacuum says that a cleaning comes from a routine.
_ROUTINE = 101
# Seconds: two clocks are never the same, and the vacuum may prepare itself first.
_EARLY, _LATE = 30, 300
# Between two steps the vacuum washes its mop, or charges for a while.
_BETWEEN_STEPS = 1800
_ROUTINES_LIFETIME = 3600
_SAVE_DELAY = 10
_MAX_PRESSES = 100
_MAX_CLEANINGS = 500


@dataclass
class Routine:
    """What is needed from a routine to recognize its cleanings."""

    steps: int = 1
    # Schedules, each with its time zone.
    timers: list[tuple[str, str]] = field(default_factory=list)


def routines_store(hass: HomeAssistant, entry: ConfigEntry) -> Store[dict[str, Any]]:
    """Return where the cleanings of the routines are kept."""
    return Store(hass, 1, f"{DOMAIN}.routines.{entry.entry_id}", private=True)


def routine_of(
    entry: er.RegistryEntry | None, vacuums: Iterable[VacuumCoordinator]
) -> tuple[VacuumCoordinator, str] | None:
    """Return the vacuum and the number of the routine behind a button."""
    if entry is None or entry.platform != ROBOROCK_DOMAIN or entry.domain != "button":
        return None
    for vacuum in vacuums:
        number = entry.unique_id.removesuffix(f"_{vacuum.duid_slug}")
        if number != entry.unique_id and number.isdecimal():
            return vacuum, number
    return None


def read_routines(answer: Any) -> dict[str, Routine]:
    """Read the steps and the schedules of the routines. Skip what is not understood."""
    found = {}
    for item in answer if isinstance(answer, list) else []:
        try:
            content = json.loads(item["param"])
            routine = Routine(max(1, len(content["action"]["items"])))
            for trigger in content.get("triggers") or []:
                timer = json.loads(trigger["param"])
                if trigger["type"] == "TIMER" and timer.get("enabled", True):
                    routine.timers.append((timer["cron"], timer["timeZoneId"]))
            found[str(item["id"])] = routine
        except (KeyError, TypeError, ValueError) as err:
            _LOGGER.debug("Unreadable routine: %s", type(err).__name__)
    return found


def _is_scheduled(routine: Routine, begin: int) -> bool:
    """Return whether a schedule of the routine explains a cleaning."""
    for cron, zone in routine.timers:
        try:
            start = datetime.fromtimestamp(begin, ZoneInfo(zone))
            planned = next(CronSim(cron, start - timedelta(seconds=_LATE)))
        except (CronSimError, StopIteration, KeyError, ValueError) as err:
            _LOGGER.debug("Unreadable schedule: %s", type(err).__name__)
            continue
        if planned <= start + timedelta(seconds=_EARLY):
            return True
    return False


def find_routine(
    begin: int, presses: list[list[Any]], routines: dict[str, Routine]
) -> str | None:
    """Return the routine that started a cleaning, only when there is no doubt."""
    near = [p for p in presses if p[0] - _EARLY <= begin <= p[0] + _LATE]
    if near:
        return max(near)[1]
    planned = [key for key, item in routines.items() if _is_scheduled(item, begin)]
    return planned[0] if len(planned) == 1 else None


def read_cleaning(answer: Any) -> dict[str, Any] | None:
    """Read a cleaning, which some vacuums send in several parts."""
    parts = answer if isinstance(answer, list) else [answer]
    if not parts or not all(isinstance(p, dict) and p.get("begin") for p in parts):
        return None
    return {
        "begin": parts[0]["begin"],
        "end": parts[-1].get("end") or parts[-1]["begin"],
        "duration": sum(p.get("duration") or 0 for p in parts),
        "area": sum(p.get("area") or 0 for p in parts),
        "complete": bool(parts[-1].get("complete")),
        "by_routine": parts[0].get("start_type") == _ROUTINE,
    }


def _authorization(rriot: RRiot, path: str) -> str:
    """Sign a request to the Roborock account."""
    now, nonce = int(time.time()), secrets.token_urlsafe(6)
    digest = hashlib.md5(path.encode(), usedforsecurity=False).hexdigest()
    signed = f"{rriot.u}:{rriot.s}:{nonce}:{now}:{digest}::"
    mac = hmac.new(rriot.h.encode(), signed.encode(), hashlib.sha256).digest()
    return (
        f'Hawk id="{rriot.u}",s="{rriot.s}",ts="{now}",nonce="{nonce}",'
        f'mac="{base64.b64encode(mac).decode()}"'
    )


class RoutineHistory:
    """Cleanings of the routines, for the vacuums of one account."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        user: UserData,
        vacuums: list[VacuumCoordinator],
    ) -> None:
        """Initialize an empty history."""
        self._hass = hass
        self._entry = entry
        self._rriot = user.rriot
        self._vacuums = vacuums
        self._store = routines_store(hass, entry)
        # By vacuum: [time, routine] for each press, and the cleanings by start time.
        self._presses: dict[str, list[list[Any]]] = {}
        self._cleanings: dict[str, dict[str, dict[str, Any]]] = {}
        # Cleanings already read on the vacuum.
        self._read: dict[str, dict[int, dict[str, Any] | None]] = {}
        self._routines: dict[str, tuple[float, dict[str, Routine]]] = {}
        self._active: dict[str, bool] = {}
        self._lock = asyncio.Lock()

    async def async_start(self) -> None:
        """Load the history, then follow the buttons and the vacuums."""
        if stored := await self._store.async_load():
            self._presses = stored["presses"]
            self._cleanings = stored["cleanings"]
        for state in self._hass.states.async_all("button"):
            self._remember_press(state.entity_id, state.state)
        buttons = async_track_state_change_filtered(
            self._hass, TrackStates(False, set(), {"button"}), self._pressed
        )
        self._entry.async_on_unload(buttons.async_remove)
        for vacuum in self._vacuums:
            self._follow(vacuum)

    async def async_stop(self) -> None:
        """Save what is not saved yet."""
        await self._store.async_save(self._content())

    def _content(self) -> dict[str, Any]:
        return {"presses": self._presses, "cleanings": self._cleanings}

    @callback
    def _pressed(self, event: Event[EventStateChangedData]) -> None:
        if state := event.data["new_state"]:
            self._remember_press(state.entity_id, state.state)

    @callback
    def _remember_press(self, entity_id: str, state: str) -> None:
        """Remember a press. The state of a button is the time of the last one."""
        if (pressed := dt_util.parse_datetime(state)) is None:
            return
        found = routine_of(er.async_get(self._hass).async_get(entity_id), self._vacuums)
        if found is None:
            return
        press = [int(pressed.timestamp()), found[1]]
        presses = self._presses.setdefault(found[0].duid, [])
        if press not in presses:
            presses.append(press)
            del presses[:-_MAX_PRESSES]
            self._store.async_delay_save(self._content, _SAVE_DELAY)

    def _follow(self, vacuum: VacuumCoordinator) -> None:
        """Read the history at the end of each cleaning, before it is forgotten."""

        @callback
        def check() -> None:
            if not vacuum.last_update_success or not vacuum.data:
                return
            active = bool(vacuum.data.get("in_cleaning"))
            # Also once after a start: a cleaning may have ended in the meantime.
            if self._active.get(vacuum.duid, True) and not active:
                self._entry.async_create_background_task(
                    self._hass, self.async_refresh(vacuum), "roborock_vision_routines"
                )
            self._active[vacuum.duid] = active

        self._entry.async_on_unload(vacuum.async_add_listener(check))
        check()

    async def async_refresh(self, vacuum: VacuumCoordinator) -> bool:
        """Read the new cleanings. Return whether the vacuum answered."""
        async with self._lock:
            try:
                cleanings = await self._read_cleanings(vacuum)
            except RoborockException as err:
                _LOGGER.debug("History unavailable: %s", type(err).__name__)
                return False
            known = self._cleanings.setdefault(vacuum.duid, {})
            if any(str(item["begin"]) not in known for item in cleanings):
                self._sort(vacuum, cleanings, await self._read_routines(vacuum))
            return True

    def _sort(
        self,
        vacuum: VacuumCoordinator,
        cleanings: list[dict[str, Any]],
        routines: dict[str, Routine],
    ) -> None:
        """Find the routine of each cleaning, oldest first."""
        known = self._cleanings[vacuum.duid]
        presses = self._presses.get(vacuum.duid, [])
        before = len(known)
        # The run that may go on: its routine, its start, its steps and its end.
        run: tuple[str, int, int, int] | None = None
        for item in cleanings:
            begin = item["begin"]
            if old := known.get(str(begin)):
                key, start = old["routine"], old["run"]
            elif key := find_routine(begin, presses, routines):
                start = begin
            elif (
                run
                and run[2] < routines.get(run[0], Routine()).steps
                and begin - run[3] <= _BETWEEN_STEPS
            ):
                key, start = run[0], run[1]
            else:
                run = None
                continue
            steps = run[2] + 1 if run and run[1] == start else 1
            run = (key, start, steps, item["end"])
            known[str(begin)] = {
                **{k: v for k, v in item.items() if k != "by_routine"},
                "routine": key,
                "run": start,
            }
        for key in sorted(known, key=int)[:-_MAX_CLEANINGS]:
            del known[key]
        if len(known) != before:
            self._store.async_delay_save(self._content, _SAVE_DELAY)

    async def _read_cleanings(self, vacuum: VacuumCoordinator) -> list[dict[str, Any]]:
        """Return the cleanings that the vacuum remembers and that routines started."""
        summary = await vacuum.client.send(RoborockCommand.GET_CLEAN_SUMMARY)
        if isinstance(unwrap(summary), dict):
            numbers = unwrap(summary).get("records")
        else:
            numbers = summary[3] if isinstance(summary, list) and summary[3:] else None
        if not isinstance(numbers, list):
            return []
        before, read = self._read.get(vacuum.duid, {}), {}
        self._read[vacuum.duid] = read
        for number in numbers:
            read[number] = (
                before[number]
                if number in before
                else read_cleaning(
                    await vacuum.client.send(RoborockCommand.GET_CLEAN_RECORD, [number])
                )
            )
        found = [item for item in read.values() if item and item["by_routine"]]
        return sorted(found, key=lambda item: item["begin"])

    async def _read_routines(self, vacuum: VacuumCoordinator) -> dict[str, Routine]:
        """Return the routines of the account, or the last known ones."""
        read_at, routines = self._routines.get(vacuum.duid, (0.0, {}))
        if routines and time.monotonic() - read_at < _ROUTINES_LIFETIME:
            return routines
        path = f"/user/scene/device/{vacuum.duid}"
        request = PreparedRequest(
            self._rriot.r.a,
            async_get_clientsession(self._hass),
            {"Authorization": _authorization(self._rriot, path)},
        )
        try:
            answer = await request.request("get", path)
        except (RoborockException, ClientError, TimeoutError, ValueError) as err:
            _LOGGER.debug("Routines unavailable: %s", type(err).__name__)
            return routines
        routines = read_routines(answer.get("result"))
        self._routines[vacuum.duid] = (time.monotonic(), routines)
        return routines

    def runs(self, vacuum: VacuumCoordinator, routine: str) -> list[dict[str, Any]]:
        """Return the runs of a routine, latest first. Its steps make a single run."""
        runs: dict[int, dict[str, Any]] = {}
        cleanings = self._cleanings.get(vacuum.duid, {}).values()
        for item in sorted(cleanings, key=lambda item: item["begin"]):
            if item["routine"] != routine:
                continue
            run = runs.setdefault(
                item["run"], {"begin": item["begin"], "duration": 0, "area": 0}
            )
            run["duration"] += item["duration"]
            # The vacuum counts in square millimeters.
            run["area"] = round(run["area"] + item["area"] / 1_000_000, 2)
            run["complete"] = item["complete"] and run.get("complete", True)
        return list(runs.values())[::-1]
