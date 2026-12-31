"""Diagnostics for Roborock Vision, without the pattern or any identifier."""

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_CAMERA_PIN_HASH


def _read(info: Any, key: str) -> Any:
    """Read device info, a plain dict before Home Assistant 2026.12."""
    value = info.get(key) if type(info) is dict else getattr(info, key, None)
    return value if isinstance(value, str) else None


_FEATURES = (
    "is_video_monitor_supported",
    "is_two_key_real_time_video_supported",
    "is_remote_supported",
    "is_support_remote_control_in_call",
)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return what is needed to tell why a vacuum shows no video."""
    vacuums = []
    for coordinator in getattr(entry.runtime_data, "v1", []):
        info = coordinator.device_info
        features = coordinator.properties_api.device_features
        vacuums.append(
            {
                "model": _read(info, "model_id") or _read(info, "model"),
                "firmware": _read(info, "sw_version"),
                "features": {name: getattr(features, name, None) for name in _FEATURES},
            }
        )
    return {
        "pattern_set": bool(entry.options.get(CONF_CAMERA_PIN_HASH)),
        "vacuums": vacuums,
    }
