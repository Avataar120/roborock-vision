"""Number of pet photos that wait to be sorted, to be told about them."""

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .account import Account
from .coordinator import VacuumCoordinator, async_when_known
from .pets import PetLibrary

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry[Account],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add a sensor for each vacuum with a camera, when the pet library is on."""
    library = config_entry.runtime_data.pets
    if library is None:
        return

    @callback
    def add(vacuum: VacuumCoordinator) -> None:
        if getattr(vacuum.features, "is_video_monitor_supported", None) is True:
            async_add_entities([PetPhotosSensor(vacuum, library)])

    async_when_known(config_entry, config_entry.runtime_data.vacuums, add)


class PetPhotosSensor(SensorEntity):
    """Pet photos to sort. Also available while the vacuum is off."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "pet_photos_to_sort"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, vacuum: VacuumCoordinator, library: PetLibrary) -> None:
        """Initialize the sensor."""
        self._vacuum = vacuum
        self._library = library
        self._attr_device_info = vacuum.device_info
        self._attr_unique_id = f"{vacuum.duid}_{self._attr_translation_key}"

    @property
    def native_value(self) -> int:
        """Return the number of photos."""
        return self._library.waiting(self._vacuum.duid)

    async def async_added_to_hass(self) -> None:
        """Follow the library."""
        self.async_on_remove(
            self._library.async_add_listener(self.async_write_ha_state)
        )
