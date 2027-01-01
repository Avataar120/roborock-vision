"""Cleaning mode of the Roborock app, for vacuums that can mop after vacuuming."""

from typing import Any, ClassVar

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .account import Account
from .coordinator import VacuumCoordinator, async_when_known
from .modes import SCRUB, SETTINGS, supports_sequence

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry[Account],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the selectors of the vacuums that support them."""

    @callback
    def add(vacuum: VacuumCoordinator) -> None:
        if supports_sequence(vacuum.features):
            async_add_entities([ModeSelect(vacuum), ScrubSelect(vacuum)])

    async_when_known(config_entry, config_entry.runtime_data.vacuums, add)


class _Select(CoordinatorEntity[VacuumCoordinator], SelectEntity, RestoreEntity):
    """Common parts of both selectors."""

    _attr_has_entity_name = True

    def __init__(self, vacuum: VacuumCoordinator) -> None:
        """Initialize the selector."""
        super().__init__(vacuum)
        self._modes = vacuum.modes
        self._attr_device_info = vacuum.device_info
        self._attr_unique_id = f"{vacuum.duid}_{self._attr_translation_key}"


class _Levels(ExtraStoredData):
    """Last levels reported by the vacuum, to keep them over a restart."""

    def __init__(self, levels: dict[str, int]) -> None:
        self._levels = levels

    def as_dict(self) -> dict[str, Any]:
        """Return what to store."""
        return dict(self._levels)


class ModeSelect(_Select):
    """Vacuum and mop, vacuum then mop, vacuum, mop or SmartPlan."""

    _attr_translation_key = "app_cleaning_mode"

    @property
    def options(self) -> list[str]:
        """Return the modes of this vacuum."""
        return self._modes.options

    @property
    def current_option(self) -> str | None:
        """Return the mode the vacuum reports."""
        return self._modes.current(self.coordinator.data)

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Return the levels to store."""
        return _Levels(self._modes.levels)

    async def async_added_to_hass(self) -> None:
        """Restore the levels that the vacuum has not reported yet."""
        await super().async_added_to_hass()
        if (stored := await self.async_get_last_extra_data()) is not None:
            for setting, value in stored.as_dict().items():
                if setting in SETTINGS and isinstance(value, int):
                    self._modes.levels.setdefault(setting, value)

    async def async_select_option(self, option: str) -> None:
        """Send the mode to the vacuum, without starting it."""
        await self._modes.async_choose(option)


class ScrubSelect(_Select):
    """How hard the mop scrubs. Unknown until it is chosen here."""

    _attr_translation_key = "scrub_intensity"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options: ClassVar[list[str]] = list(SCRUB)
    _attr_current_option: str | None = None

    async def async_added_to_hass(self) -> None:
        """Show the last choice again: the vacuum does not report it."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) and last.state in SCRUB:
            self._attr_current_option = last.state

    async def async_select_option(self, option: str) -> None:
        """Send the choice to the vacuum."""
        await self._modes.async_choose_scrub(option)
        self._attr_current_option = option
        self.async_write_ha_state()
