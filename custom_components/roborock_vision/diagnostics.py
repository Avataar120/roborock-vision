"""Diagnostics for Roborock Vision, without the pattern, login or any identifier."""

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .account import Account
from .const import CONF_CAMERA_PIN_HASH
from .modes import SETTINGS

_FEATURES = (
    "is_video_monitor_supported",
    "is_two_key_real_time_video_supported",
    "is_remote_supported",
    "is_support_remote_control_in_call",
    "is_clean_then_mop_mode_supported",
    "is_pure_clean_mop_supported",
    "is_smart_clean_mode_set_supported",
)
_STATUS = (*SETTINGS, "seq_type", "repeat", "state", "in_cleaning")


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry[Account]
) -> dict[str, Any]:
    """Return what is needed to tell why something is missing."""
    account = getattr(entry, "runtime_data", None)
    pets = account.pets if account else None
    return {
        "pets": {
            "recognition": pets.recognition,
            "photos": len(pets.photos),
            "waiting": pets.waiting(),
            "accuracy": pets.accuracy,
        }
        if pets
        else None,
        "pattern_set": bool(entry.options.get(CONF_CAMERA_PIN_HASH)),
        "vacuums": [
            {
                "model": vacuum.model,
                "firmware": vacuum.firmware,
                "answers": vacuum.data is not None and vacuum.last_update_success,
                "local_connection": vacuum.client.is_local,
                "features": {
                    name: getattr(vacuum.features, name, None) for name in _FEATURES
                },
                "status": {name: (vacuum.data or {}).get(name) for name in _STATUS},
            }
            for vacuum in (account.vacuums if account else [])
        ],
    }
