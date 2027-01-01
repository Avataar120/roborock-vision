"""Config flow for the Roborock Vision integration."""

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from aiohttp import ClientError
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_CODE, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from roborock.data import UserData
from roborock.exceptions import (
    RoborockAccountDoesNotExist,
    RoborockException,
    RoborockInvalidCode,
    RoborockInvalidEmail,
    RoborockInvalidUserAgreement,
    RoborockNoUserAgreement,
    RoborockRateLimit,
    RoborockTooFrequentCodeRequests,
)
from roborock.web_api import RoborockApiClient

from .const import (
    CONF_BASE_URL,
    CONF_CAMERA_PIN,
    CONF_CAMERA_PIN_HASH,
    CONF_PETS,
    CONF_PETS_URL,
    CONF_REGION,
    CONF_USER_DATA,
    DOMAIN,
    REGIONS,
    ROBOROCK_DOMAIN,
)
from .pets import async_check_recognition
from .util import camera_pin_digest, normalize_pattern

_LOGGER = logging.getLogger(__name__)
_ERRORS: tuple[tuple[tuple[type[Exception], ...], str], ...] = (
    ((RoborockAccountDoesNotExist, RoborockInvalidEmail), "invalid_email"),
    ((RoborockInvalidCode,), "invalid_code"),
    ((RoborockTooFrequentCodeRequests, RoborockRateLimit), "too_many_codes"),
    ((RoborockInvalidUserAgreement, RoborockNoUserAgreement), "user_agreement"),
)
_PATTERN_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_CAMERA_PIN): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
    }
)


def _error(err: Exception) -> dict[str, str]:
    """Return the message of an error of the Roborock account."""
    _LOGGER.debug("Login failed: %s", type(err).__name__)
    for kinds, key in _ERRORS:
        if isinstance(err, kinds):
            return {"base": key}
    return {"base": "cannot_connect"}


class RoborockVisionConfigFlow(ConfigFlow, domain=DOMAIN):
    """Log in to a Roborock account."""

    VERSION = 2

    def __init__(self) -> None:
        """Initialize the flow."""
        self._username = ""
        self._client: RoborockApiClient | None = None
        self._login: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the email address and send a code to it."""
        if not self.hass.config_entries.async_entries(ROBOROCK_DOMAIN):
            return self.async_abort(reason="no_roborock")
        errors: dict[str, str] = {}
        if user_input is not None:
            self._username = user_input[CONF_USERNAME].strip()
            region = user_input[CONF_REGION]
            self._client = RoborockApiClient(
                self._username,
                base_url=None
                if region == "auto"
                else f"https://{region}iot.roborock.com",
                session=async_get_clientsession(self.hass),
            )
            try:
                await self._client.request_code_v4()
            except (RoborockException, ClientError, TimeoutError) as err:
                errors = _error(err)
            else:
                return await self.async_step_code()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=self._username): TextSelector(
                        TextSelectorConfig(
                            type=TextSelectorType.EMAIL, autocomplete="username"
                        )
                    ),
                    vol.Required(CONF_REGION, default="auto"): SelectSelector(
                        SelectSelectorConfig(
                            options=REGIONS,
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="region",
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_code(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Log in with the code."""
        errors: dict[str, str] = {}
        if user_input is not None:
            assert self._client is not None
            try:
                user = await self._client.code_login_v4(user_input[CONF_CODE].strip())
                base_url = await self._client.base_url
            except (RoborockException, ClientError, TimeoutError) as err:
                errors = _error(err)
            else:
                return await self._async_logged_in(user, base_url)
        return self.async_show_form(
            step_id="code",
            data_schema=vol.Schema({vol.Required(CONF_CODE): TextSelector()}),
            description_placeholders={"email": self._username},
            errors=errors,
        )

    async def _async_logged_in(self, user: UserData, base_url: str) -> ConfigFlowResult:
        """Store the login, or go on with the video pattern."""
        self._login = {
            CONF_USERNAME: self._username,
            CONF_BASE_URL: base_url,
            CONF_USER_DATA: user.as_dict(),
        }
        await self.async_set_unique_id(user.rruid)
        if self.source != SOURCE_REAUTH:
            self._abort_if_unique_id_configured()
            return await self.async_step_pattern()
        entry = self._get_reauth_entry()
        if entry.unique_id is None:
            # Made by version 0.1, which did not know the account.
            self._abort_if_unique_id_configured()
        else:
            self._abort_if_unique_id_mismatch()
        return self.async_update_reload_and_abort(
            entry, unique_id=user.rruid, data=self._login
        )

    async def async_step_pattern(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the video pattern and store only the robot's digest."""
        errors: dict[str, str] = {}
        if user_input is not None:
            pattern = normalize_pattern(str(user_input.get(CONF_CAMERA_PIN, "")))
            if pattern is None:
                errors["base"] = "invalid_pattern"
            else:
                return self.async_create_entry(
                    title=self._username,
                    data=self._login,
                    options={CONF_CAMERA_PIN_HASH: camera_pin_digest(pattern)}
                    if pattern
                    else {},
                )
        return self.async_show_form(
            step_id="pattern", data_schema=_PATTERN_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Log in again."""
        self._username = entry_data.get(CONF_USERNAME, "")
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Explain before a code is sent."""
        if user_input is None:
            return self.async_show_form(
                step_id="reauth_confirm", data_schema=vol.Schema({})
            )
        return await self.async_step_user()

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Allow replacing the video pattern later."""
        return RoborockVisionOptionsFlow()


_OPTIONS_SCHEMA = _PATTERN_SCHEMA.extend(
    {
        vol.Optional(CONF_PETS, default=False): BooleanSelector(),
        vol.Optional(CONF_PETS_URL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.URL)
        ),
    }
)


class RoborockVisionOptionsFlow(OptionsFlow):
    """Replace the video pattern, and set the pet library."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Store a new digest, or keep the current one when the field is blank."""
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input.get(CONF_PETS_URL, "").strip().rstrip("/")
            pattern = normalize_pattern(str(user_input.get(CONF_CAMERA_PIN, "")))
            if pattern is None:
                errors["base"] = "invalid_pattern"
            elif url and not await async_check_recognition(self.hass, url):
                errors[CONF_PETS_URL] = "recognition_unreachable"
            else:
                options = {
                    **self.config_entry.options,
                    CONF_PETS: user_input[CONF_PETS],
                    CONF_PETS_URL: url,
                }
                if pattern:
                    options[CONF_CAMERA_PIN_HASH] = camera_pin_digest(pattern)
                return self.async_create_entry(data=options)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _OPTIONS_SCHEMA,
                {
                    key: value
                    for key, value in (user_input or self.config_entry.options).items()
                    if key in (CONF_PETS, CONF_PETS_URL)
                },
            ),
            errors=errors,
        )
