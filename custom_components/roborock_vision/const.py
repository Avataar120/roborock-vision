"""Constants for the Roborock Vision integration."""

from homeassistant.const import Platform

DOMAIN = "roborock_vision"
ROBOROCK_DOMAIN = "roborock"

CONF_ROBOROCK_ENTRY_ID = "roborock_entry_id"
CONF_CAMERA_PIN = "camera_pin"
CONF_CAMERA_PIN_HASH = "camera_pin_hash"
CONF_DASHBOARD = "dashboard"
CONF_DASHBOARD_TITLE = "dashboard_title"

FRONTEND_FILE = "roborock-vision.js"
STATIC_URL = "/roborock_vision_static"
DASHBOARD_URL = "roborock-vision"
DEFAULT_DASHBOARD_TITLE = "Roborock"

PLATFORMS: list[Platform] = [Platform.CAMERA, Platform.SELECT]
