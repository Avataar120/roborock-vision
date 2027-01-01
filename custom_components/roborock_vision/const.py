"""Constants for the Roborock Vision integration."""

from homeassistant.const import Platform

DOMAIN = "roborock_vision"
# Used to find the public entities of the built-in integration, never its connection.
ROBOROCK_DOMAIN = "roborock"

CONF_BASE_URL = "base_url"
CONF_REGION = "region"
CONF_USER_DATA = "user_data"
CONF_CAMERA_PIN = "camera_pin"
CONF_CAMERA_PIN_HASH = "camera_pin_hash"
CONF_PETS = "pets"
CONF_PETS_URL = "pets_url"

REGIONS = ["auto", "us", "eu", "ru", "cn"]

FRONTEND_FILE = "roborock-vision.js"
STATIC_URL = "/roborock_vision_static"

PLATFORMS: list[Platform] = [
    Platform.CAMERA,
    Platform.SELECT,
    Platform.SENSOR,
]
