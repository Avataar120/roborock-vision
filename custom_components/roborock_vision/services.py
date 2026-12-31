"""Action that cleans rooms with the mode chosen in Home Assistant."""

import voluptuous as vol
from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import Unauthorized, UnknownUser
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .data import find_coordinator, optional_modes
from .modes import async_clean

_SCHEMA = vol.Schema(
    {
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("rooms", default=[]): vol.All(cv.ensure_list, [cv.positive_int]),
    }
)


async def _async_clean(call: ServiceCall) -> None:
    entity_id = call.data["entity_id"]
    if call.context.user_id:
        user = await call.hass.auth.async_get_user(call.context.user_id)
        if user is None:
            raise UnknownUser(context=call.context, entity_id=entity_id)
        if not user.permissions.check_entity(entity_id, POLICY_CONTROL):
            raise Unauthorized(context=call.context, entity_id=entity_id)
    coordinator = find_coordinator(call.hass, entity_id)
    await async_clean(
        coordinator, optional_modes(call.hass, coordinator), call.data["rooms"]
    )


def async_register_services(hass: HomeAssistant) -> None:
    """Register the action."""
    hass.services.async_register(DOMAIN, "clean", _async_clean, schema=_SCHEMA)
