"""Video, driving, objects and dashboard next to the built-in Roborock integration."""

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import (
    CONF_DASHBOARD,
    CONF_DASHBOARD_TITLE,
    CONF_ROBOROCK_ENTRY_ID,
    DEFAULT_DASHBOARD_TITLE,
    DOMAIN,
    FRONTEND_FILE,
    PLATFORMS,
    ROBOROCK_DOMAIN,
    STATIC_URL,
)
from .dashboard import async_add_dashboard, async_remove_dashboard
from .services import async_register_services
from .websocket import async_register_commands

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the commands, the action and the dashboard cards."""
    async_register_commands(hass)
    async_register_services(hass)
    url = f"{STATIC_URL}/{FRONTEND_FILE}"
    path = Path(__file__).parent / "frontend" / FRONTEND_FILE
    await hass.http.async_register_static_paths(
        [StaticPathConfig(url, str(path), cache_headers=False)]
    )
    version = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{url}?v={version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the vacuums of an existing Roborock account."""
    roborock_entry = hass.config_entries.async_get_entry(
        entry.data[CONF_ROBOROCK_ENTRY_ID]
    )
    if (
        roborock_entry is None
        or roborock_entry.domain != ROBOROCK_DOMAIN
        or roborock_entry.state is not ConfigEntryState.LOADED
        or getattr(roborock_entry, "runtime_data", None) is None
    ):
        raise ConfigEntryNotReady("Roborock is not ready")

    coordinators = entry.runtime_data = roborock_entry.runtime_data

    # async_on_unload returns nothing, so this callback cannot be removed: it checks
    # that it still belongs to the running setup.
    def _reload_when_roborock_unloads() -> None:
        if (
            entry.state is ConfigEntryState.LOADED
            and entry.runtime_data is coordinators
            and not hass.is_stopping
        ):
            hass.config_entries.async_schedule_reload(entry.entry_id)

    roborock_entry.async_on_unload(_reload_when_roborock_unloads)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _update_dashboard(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the platforms, and the dashboard with the last account."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        _update_dashboard(hass, without=entry)
    return unloaded


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Show or hide the dashboard at once. The pattern is read when needed."""
    _update_dashboard(hass)


def _update_dashboard(hass: HomeAssistant, without: ConfigEntry | None = None) -> None:
    """Show the dashboard while at least one account asks for it."""
    active = (ConfigEntryState.LOADED, ConfigEntryState.SETUP_IN_PROGRESS)
    titles = [
        entry.options.get(CONF_DASHBOARD_TITLE, DEFAULT_DASHBOARD_TITLE)
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry is not without
        and entry.state in active
        and entry.options.get(CONF_DASHBOARD, True)
    ]
    if titles:
        async_add_dashboard(hass, titles[0])
    else:
        async_remove_dashboard(hass)
