"""Cleaning mode of the Roborock app, for vacuums that can mop after vacuuming."""

from typing import Any, ClassVar

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_ROBOROCK_ENTRY_ID
from .data import coordinators, modes_of
from .modes import SCRUB, VAC_AND_MOP, VAC_THEN_MOP, CleaningModes, supports_sequence


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the selectors once a vacuum reports that it supports them."""
    known: set[str] = set()

    @callback
    def async_add(coordinator: Any) -> None:
        if not hasattr(coordinator, "properties_api"):
            return

        @callback
        def async_check() -> None:
            if coordinator.duid in known or not supports_sequence(coordinator):
                return
            known.add(coordinator.duid)
            modes = modes_of(hass, coordinator)
            async_add_entities([ModeSelect(modes), ScrubSelect(modes)])

        async_check()
        if coordinator.duid not in known:
            config_entry.async_on_unload(coordinator.async_add_listener(async_check))

    for coordinator in coordinators(config_entry):
        async_add(coordinator)
    config_entry.async_on_unload(
        async_dispatcher_connect(
            hass,
            f"roborock_coordinator_added_{config_entry.data[CONF_ROBOROCK_ENTRY_ID]}",
            async_add,
        )
    )


class _Select(CoordinatorEntity, SelectEntity, RestoreEntity):
    """Common parts of both selectors."""

    _attr_has_entity_name = True

    def __init__(self, modes: CleaningModes) -> None:
        """Initialize the selector."""
        super().__init__(modes.coordinator)
        self._modes = modes
        self._attr_device_info = modes.coordinator.device_info
        self._attr_unique_id = f"{modes.coordinator.duid}_{self._attr_translation_key}"

    async def async_added_to_hass(self) -> None:
        """Restore what the vacuum does not report."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self._restore(last.state)
        self._modes.listeners.add(self.async_write_ha_state)
        self.async_on_remove(
            lambda: self._modes.listeners.discard(self.async_write_ha_state)
        )

    def _restore(self, state: str) -> None:
        raise NotImplementedError


class ModeSelect(_Select):
    """Vacuum and mop, vacuum then mop, vacuum, mop or SmartPlan."""

    _attr_translation_key = "app_cleaning_mode"

    @property
    def options(self) -> list[str]:
        """Return the modes of this vacuum."""
        return self._modes.options

    @property
    def current_option(self) -> str | None:
        """Return the current mode."""
        return self._modes.current

    async def async_select_option(self, option: str) -> None:
        """Send the mode to the vacuum, without starting it."""
        await self._modes.async_apply(option)

    def _restore(self, state: str) -> None:
        if state in (VAC_AND_MOP, VAC_THEN_MOP):
            self._modes.sequence = state


class ScrubSelect(_Select):
    """How hard the mop scrubs."""

    _attr_translation_key = "scrub_intensity"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options: ClassVar[list[str]] = list(SCRUB)

    @property
    def current_option(self) -> str:
        """Return the last value chosen here: the vacuum does not report it."""
        return self._modes.scrub

    async def async_select_option(self, option: str) -> None:
        """Keep the value and send it along with the current mode."""
        previous, self._modes.scrub = self._modes.scrub, option
        mode = self._modes.current
        if mode not in (None, "vacuum", "smart_mode"):
            try:
                await self._modes.async_apply(mode)
            except Exception:
                self._modes.scrub = previous
                raise
        self.async_write_ha_state()

    def _restore(self, state: str) -> None:
        if state in SCRUB:
            self._modes.scrub = state
