"""Finds the vacuums of the built-in Roborock integration."""

from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN, ROBOROCK_DOMAIN
from .modes import CleaningModes, supports_sequence

_MODES: HassKey[dict[str, CleaningModes]] = HassKey(f"{DOMAIN}_modes")


def coordinators(entry: ConfigEntry) -> list[Any]:
    """Return the vacuums of an account that this integration can handle."""
    return list(getattr(entry.runtime_data, "v1", []))


def all_coordinators(hass: HomeAssistant) -> list[Any]:
    """Return the vacuums of every account set up here."""
    return [
        coordinator
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        for coordinator in coordinators(entry)
    ]


def modes_of(hass: HomeAssistant, coordinator: Any) -> CleaningModes:
    """Return the modes of a vacuum, shared by its entities and the service."""
    known = hass.data.setdefault(_MODES, {})
    modes = known.get(coordinator.duid)
    if modes is None or modes.coordinator is not coordinator:
        # Roborock was reloaded: keep what the vacuum does not report.
        new = CleaningModes(coordinator)
        if modes is not None:
            new.sequence, new.scrub = modes.sequence, modes.scrub
        modes = known[coordinator.duid] = new
    return modes


def optional_modes(hass: HomeAssistant, coordinator: Any) -> CleaningModes | None:
    """Return the modes of a vacuum that supports them."""
    return modes_of(hass, coordinator) if supports_sequence(coordinator) else None


def entities_of(hass: HomeAssistant, coordinator: Any) -> dict[str, str]:
    """Return the entity ids of a vacuum by role, whatever their names."""
    found: dict[str, str] = {}
    slug = coordinator.duid_slug
    for entry in er.async_get(hass).entities.values():
        if entry.disabled_by is not None:
            continue
        if entry.platform == ROBOROCK_DOMAIN:
            if entry.unique_id == slug and entry.domain == "vacuum":
                found["vacuum"] = entry.entity_id
            elif entry.unique_id.endswith(f"_{slug}"):
                role = entry.translation_key or entry.unique_id.removesuffix(f"_{slug}")
                found[role] = entry.entity_id
        elif entry.platform == DOMAIN and entry.unique_id.startswith(
            f"{coordinator.duid}_"
        ):
            found[entry.translation_key or ""] = entry.entity_id
    return found


def find_coordinator(hass: HomeAssistant, entity_id: str) -> Any:
    """Return the vacuum behind a vacuum entity."""
    entry = er.async_get(hass).async_get(entity_id)
    if entry is not None and entry.platform == ROBOROCK_DOMAIN:
        for coordinator in all_coordinators(hass):
            if entry.unique_id == coordinator.duid_slug:
                return coordinator
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="vacuum_not_found",
        translation_placeholders={"entity_id": entity_id},
    )
