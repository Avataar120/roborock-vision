"""Video, driving, objects and dashboard next to the built-in Roborock integration."""

from pathlib import Path

from aiohttp import ClientError
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration
from roborock.exceptions import RoborockException, RoborockInvalidCredentials

from .account import Account, async_open_account, home_store
from .const import (
    CONF_CAMERA_PIN_HASH,
    CONF_USER_DATA,
    DOMAIN,
    FRONTEND_FILE,
    PLATFORMS,
    STATIC_URL,
)
from .pets import async_remove_pets, pets_enabled
from .routines import routines_store
from .services import async_register_services
from .websocket import async_register_commands

type VisionConfigEntry = ConfigEntry[Account]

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


async def async_setup_entry(hass: HomeAssistant, entry: VisionConfigEntry) -> bool:
    """Connect to the account and add its vacuums."""
    if CONF_USER_DATA not in entry.data:
        # Version 0.1 had no login of its own.
        raise ConfigEntryAuthFailed("Log in to your Roborock account")
    try:
        account = await async_open_account(hass, entry)
    except RoborockInvalidCredentials as err:
        raise ConfigEntryAuthFailed("Log in to your Roborock account again") from err
    except (RoborockException, ClientError, TimeoutError) as err:
        raise ConfigEntryNotReady("The Roborock cloud does not answer") from err
    entry.runtime_data = account
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_changed))
    return True


async def _async_options_changed(hass: HomeAssistant, entry: VisionConfigEntry) -> None:
    """Start or stop the pet library. The video pattern is read when it is needed."""
    library = entry.runtime_data.pets
    if pets_enabled(entry) != (library is not None):
        hass.config_entries.async_schedule_reload(entry.entry_id)
    elif library:
        await library.async_refresh()


async def async_unload_entry(hass: HomeAssistant, entry: VisionConfigEntry) -> bool:
    """Unload the platforms, then close the connections."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_close()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: VisionConfigEntry) -> None:
    """Forget the devices of the account, the pets and the routines."""
    await async_remove_pets(hass, entry)
    await routines_store(hass, entry).async_remove()
    await home_store(hass, entry).async_remove()


async def async_migrate_entry(hass: HomeAssistant, entry: VisionConfigEntry) -> bool:
    """Keep the video pattern of version 0.1. The login is asked again."""
    if entry.version == 1:
        pattern = entry.options.get(CONF_CAMERA_PIN_HASH)
        hass.config_entries.async_update_entry(
            entry,
            version=2,
            unique_id=None,
            data={},
            options={CONF_CAMERA_PIN_HASH: pattern} if pattern else {},
        )
    return entry.version == 2
