"""Cleaning modes of the Roborock app, including "vacuum, then mop".

The cleaning mode of the built-in integration cannot tell "vacuum and mop" from
"vacuum, then mop". The app sends these commands:
  - app_set_clean_sequence_type: type 0 = at the same time, type 1 = one then the other
  - set_clean_motor_mode: vacuum only, mop only, SmartPlan
Only used for vacuums that report is_clean_then_mop_mode_supported.
"""

from collections.abc import Callable
from typing import Any

from homeassistant.exceptions import HomeAssistantError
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

# Codes that belong to another mode, so they are not kept when leaving it.
_SPECIAL_FAN = (105, 106, 109, 110)
_SPECIAL_WATER = (200, 204, 207, 209)
_SPECIAL_ROUTE = (302, 306)


def supports_sequence(coordinator: Any) -> bool:
    """Return whether this vacuum can vacuum everything, then mop."""
    features = coordinator.properties_api.device_features
    return getattr(features, "is_clean_then_mop_mode_supported", None) is True


class CleaningModes:
    """Remembers what the vacuum does not report, and applies a mode."""

    def __init__(self, coordinator: Any) -> None:
        """Initialize the modes of one vacuum."""
        self.coordinator = coordinator
        self.sequence = VAC_AND_MOP
        self.scrub = "standard"
        self.listeners: set[Callable[[], None]] = set()

    @property
    def options(self) -> list[str]:
        """Return the modes this vacuum supports."""
        features = self.coordinator.properties_api.device_features
        options = [VAC_AND_MOP, VAC_THEN_MOP, VACUUM]
        if getattr(features, "is_pure_clean_mop_supported", False):
            options.append(MOP)
        if getattr(features, "is_smart_clean_mode_set_supported", False):
            options.append(SMART)
        return options

    @property
    def current(self) -> str | None:
        """Return the current mode, which may have been changed in the app."""
        mode = self.coordinator.properties_api.status.current_cleaning_mode_name
        if mode == VAC_AND_MOP:
            return self.sequence
        return mode if mode in self.options else None

    async def async_apply(self, mode: str) -> None:
        """Send a mode, keeping the suction, water flow and route in use."""
        status = self.coordinator.properties_api.status
        features = self.coordinator.properties_api.device_features
        fan, water, route = status.fan_power, status.water_box_mode, status.mop_mode
        if fan is None or fan in _SPECIAL_FAN:
            fan = 102
        if fan == 108 and mode != VACUUM:
            fan = 104  # Max+ is not allowed while mopping.
        if water is None or water in _SPECIAL_WATER:
            slide = getattr(features, "is_water_slide_mode_supported", False)
            water = 210 if slide else 202
        if route is None or route in _SPECIAL_ROUTE:
            route = 300
        settings = {
            "fan_power": fan,
            "mop_mode": route,
            "mop_power": SCRUB[self.scrub],
            "water_box_mode": water,
        }
        if mode in _SEQUENCES:
            command: RoborockCommand | str = _SET_SEQUENCE
            params: Any = {**settings, "repeat": 1, "type": _SEQUENCES[mode]}
        else:
            if mode == VACUUM:
                settings.update(mop_power=0, water_box_mode=200)
            elif mode == MOP:
                settings.update(fan_power=105)
            else:
                settings = {
                    "fan_power": 110,
                    "mop_mode": 306,
                    "mop_power": 7,
                    "water_box_mode": 209,
                }
            command = RoborockCommand.SET_CLEAN_MOTOR_MODE
            params = [settings]
        await async_send(self.coordinator, command, params)
        if mode in _SEQUENCES:
            self.sequence = mode
        await self.coordinator.async_refresh()
        for listener in self.listeners:
            listener()


async def async_send(
    coordinator: Any, command: RoborockCommand | str, params: Any
) -> None:
    """Send a command, with an error that can be shown to the user."""
    try:
        await coordinator.properties_api.command.send(command, params=params)
    except RoborockException as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="command_failed",
            translation_placeholders={
                "command": str(getattr(command, "value", command))
            },
        ) from err


async def async_clean(
    coordinator: Any, modes: CleaningModes | None, rooms: list[int]
) -> None:
    """Clean some rooms, or everywhere, with the chosen mode."""
    mode = modes.current if modes else None
    if modes and mode:
        # Sent again because the vacuum does not tell which sequence it will use.
        await modes.async_apply(mode)
    if rooms:
        params: dict[str, Any] = {"segments": rooms, "repeat": 1}
        if modes:
            params.update(clean_order_mode=0, clean_mop=0)
        await async_send(coordinator, RoborockCommand.APP_SEGMENT_CLEAN, [params])
    else:
        then_mop = [{"clean_mop": 1}] if mode == VAC_THEN_MOP else []
        await async_send(coordinator, RoborockCommand.APP_START, then_mop)
    await coordinator.async_refresh()
