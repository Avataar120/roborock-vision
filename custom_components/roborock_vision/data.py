"""Finds our vacuums, and the public entities that go with them."""

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, ROBOROCK_DOMAIN
from .coordinator import VacuumCoordinator


def all_vacuums(hass: HomeAssistant) -> list[VacuumCoordinator]:
    """Return the vacuums of every account set up here."""
    return [
        vacuum
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        for vacuum in entry.runtime_data.vacuums
    ]


def entities_of(hass: HomeAssistant, vacuum: VacuumCoordinator) -> dict[str, str]:
    """Return the entity ids of a vacuum by role, whatever their names."""
    found: dict[str, str] = {}
    slug = vacuum.duid_slug
    for entry in er.async_get(hass).entities.values():
        if entry.disabled_by is not None:
            continue
        if entry.platform == ROBOROCK_DOMAIN:
            if entry.unique_id == slug and entry.domain == "vacuum":
                found["vacuum"] = entry.entity_id
            elif entry.unique_id.endswith(f"_{slug}"):
                role = entry.translation_key or entry.unique_id.removesuffix(f"_{slug}")
                found[role] = entry.entity_id
        elif entry.platform == DOMAIN and entry.unique_id.startswith(f"{vacuum.duid}_"):
            found[entry.translation_key or ""] = entry.entity_id
    return found


def find_vacuum(hass: HomeAssistant, entity_id: str) -> VacuumCoordinator:
    """Return the vacuum behind a vacuum entity."""
    entry = er.async_get(hass).async_get(entity_id)
    if entry is not None and entry.platform == ROBOROCK_DOMAIN:
        for vacuum in all_vacuums(hass):
            if entry.unique_id == vacuum.duid_slug:
                return vacuum
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="vacuum_not_found",
        translation_placeholders={"entity_id": entity_id},
    )
