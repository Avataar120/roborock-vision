"""Cleaning modes of the Roborock app, including "vacuum, then mop".

The cleaning mode of the built-in integration cannot tell "vacuum and mop" from
"vacuum, then mop". The app sends these commands:
  - app_set_clean_sequence_type: type 0 = at the same time, type 1 = one then the other
  - set_clean_motor_mode: vacuum only, mop only, SmartPlan
Only used for vacuums that report is_clean_then_mop_mode_supported.

These commands carry every setting at once. Only the choice of the user is changed: the
other values are the ones the vacuum reports, or reported before it entered a mode that
replaces them. When one of them is unknown, nothing is sent.
"""

from typing import Any

from homeassistant.exceptions import HomeAssistantError
from roborock.device_features import DeviceFeatures
from roborock.exceptions import RoborockException
from roborock.roborock_typing import RoborockCommand

from .const import DOMAIN

VAC_AND_MOP = "vac_and_mop"
VAC_THEN_MOP = "vac_then_mop"
VACUUM = "vacuum"
MOP = "mop"
SMART = "smart_mode"
_SEQUENCES = {VAC_AND_MOP: 0, VAC_THEN_MOP: 1}

# Not in the command list of python-roborock.
_SET_SEQUENCE = "app_set_clean_sequence_type"

SCRUB = {"soft": 2, "standard": 1, "strong": 3, "extreme": 4}

FAN = "fan_power"
WATER = "water_box_mode"
ROUTE = "mop_mode"
SETTINGS = (FAN, WATER, ROUTE)

# Codes that are a mode, not a level chosen by the user.
_FAN_MOP_ONLY = (105, 109)
_FAN_CUSTOM, _WATER_CUSTOM, _ROUTE_CUSTOM = 106, 204, 302
_FAN_SMART, _WATER_SMART, _ROUTE_SMART = 110, 209, 306
_WATER_OFF = 200
_NOT_LEVELS = {
    FAN: (_FAN_CUSTOM, _FAN_SMART),
    WATER: (_WATER_OFF, _WATER_CUSTOM, _WATER_SMART),
    ROUTE: (_ROUTE_CUSTOM, _ROUTE_SMART),
}
# The vacuum does not accept Max+ while mopping.
_FAN_VACUUM_ONLY = 108


def _error(key: str, **placeholders: str) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key=key,
        translation_placeholders=placeholders or None,
    )


def supports_sequence(features: DeviceFeatures | None) -> bool:
    """Return whether this vacuum can vacuum everything, then mop."""
    return getattr(features, "is_clean_then_mop_mode_supported", None) is True


class CleaningModes:
    """Reads and changes the mode of one vacuum."""

    def __init__(self, vacuum: Any) -> None:
        """Initialize the modes, for the coordinator of a vacuum."""
        self._vacuum = vacuum
        # Last levels the vacuum reported, for the modes that replace them.
        self.levels: dict[str, int] = {}

    def _has(self, feature: str) -> bool:
        return getattr(self._vacuum.features, feature, False) is True

    def _level(self, status: dict[str, Any], setting: str) -> int | None:
        """Return a level reported by the vacuum, or nothing if it is a mode."""
        value = status.get(setting)
        if not isinstance(value, int) or value in _NOT_LEVELS[setting]:
            return None
        if (
            setting == FAN
            and value in _FAN_MOP_ONLY
            and self._has("is_pure_clean_mop_supported")
        ):
            return None
        return value

    def remember(self, status: dict[str, Any]) -> None:
        """Note the levels of a status."""
        for setting in SETTINGS:
            value = self._level(status, setting)
            if value is not None and value != _FAN_VACUUM_ONLY:
                self.levels[setting] = value

    @property
    def options(self) -> list[str]:
        """Return the modes this vacuum supports."""
        options = [VAC_AND_MOP, VAC_THEN_MOP, VACUUM]
        if self._has("is_pure_clean_mop_supported"):
            options.append(MOP)
        if self._has("is_smart_clean_mode_set_supported"):
            options.append(SMART)
        return options

    def current(self, status: dict[str, Any] | None) -> str | None:
        """Return the mode the vacuum reports, or nothing if it cannot be told."""
        if not status:
            return None
        fan, water, route = (status.get(setting) for setting in SETTINGS)
        if fan is None or water is None:
            return None
        if fan == _FAN_SMART or water == _WATER_SMART or route == _ROUTE_SMART:
            return SMART
        if fan == _FAN_CUSTOM or water == _WATER_CUSTOM or route == _ROUTE_CUSTOM:
            return None
        if water == _WATER_OFF:
            return VACUUM
        if fan in _FAN_MOP_ONLY and self._has("is_pure_clean_mop_supported"):
            return MOP
        return next(
            (m for m, kind in _SEQUENCES.items() if status.get("seq_type") == kind),
            None,
        )

    async def async_choose(self, mode: str, scrub: str | None = None) -> None:
        """Send a mode, with the levels in use."""
        status = await self._read()
        if mode == SMART:
            settings = {FAN: _FAN_SMART, ROUTE: _ROUTE_SMART, WATER: _WATER_SMART}
        else:
            settings = self._settings(mode, status)
        if scrub is not None:
            settings["mop_power"] = SCRUB[scrub]
        if mode in _SEQUENCES:
            params: Any = {**settings, "type": _SEQUENCES[mode]}
            if isinstance(status.get("repeat"), int):
                params["repeat"] = status["repeat"]
            await self._send(_SET_SEQUENCE, params)
        else:
            await self._send(RoborockCommand.SET_CLEAN_MOTOR_MODE, [settings])
        await self._vacuum.async_refresh()

    def _settings(self, mode: str, status: dict[str, Any]) -> dict[str, int]:
        levels = {
            setting: self._level(status, setting) or self.levels.get(setting)
            for setting in SETTINGS
        }
        if mode == VACUUM:
            levels[WATER] = _WATER_OFF
        elif mode == MOP:
            levels[FAN] = _FAN_MOP_ONLY[0]
        elif levels[FAN] == _FAN_VACUUM_ONLY:
            levels[FAN] = self.levels.get(FAN)
        if missing := [setting for setting, value in levels.items() if value is None]:
            raise _error("settings_unknown", settings=", ".join(missing))
        return {setting: value for setting, value in levels.items() if value}

    async def async_choose_scrub(self, scrub: str) -> None:
        """Send how hard to scrub. The mode and the levels stay the same."""
        mode = self.current(await self._read())
        if mode not in (VAC_AND_MOP, VAC_THEN_MOP, MOP):
            raise _error("scrub_needs_mopping")
        await self.async_choose(mode, scrub)

    async def async_clean(self, rooms: list[int]) -> None:
        """Clean some rooms, or everywhere, with the settings of the vacuum."""
        status = await self._read()
        if rooms:
            passes = status.get("repeat")
            params: list[Any] = [
                {
                    "segments": rooms,
                    "repeat": passes if isinstance(passes, int) and passes else 1,
                }
            ]
            await self._send(RoborockCommand.APP_SEGMENT_CLEAN, params)
        else:
            # Repeats what the vacuum reports: this changes no setting.
            then_mop = self.current(status) == VAC_THEN_MOP
            params = [{"clean_mop": 1}] if then_mop else []
            await self._send(RoborockCommand.APP_START, params)
        await self._vacuum.async_refresh()

    async def _read(self) -> dict[str, Any]:
        try:
            return await self._vacuum.async_read_status()
        except RoborockException as err:
            raise _error("command_failed", command="get_status") from err

    async def _send(self, command: RoborockCommand | str, params: Any) -> None:
        try:
            await self._vacuum.client.send(command, params)
        except RoborockException as err:
            name = str(getattr(command, "value", command))
            raise _error("command_failed", command=name) from err
