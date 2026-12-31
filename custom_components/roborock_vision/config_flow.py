"""Config flow for the Roborock Vision integration."""

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_CAMERA_PIN,
    CONF_CAMERA_PIN_HASH,
    CONF_DASHBOARD,
    CONF_DASHBOARD_TITLE,
    CONF_ROBOROCK_ENTRY_ID,
    DEFAULT_DASHBOARD_TITLE,
    DOMAIN,
    ROBOROCK_DOMAIN,
)
from .util import camera_pin_digest, normalize_pattern


def _schema(dashboard: bool = True, title: str = DEFAULT_DASHBOARD_TITLE) -> vol.Schema:
    """Return the form shared by the setup and the options."""
    return vol.Schema(
        {
            vol.Optional(CONF_CAMERA_PIN): TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            ),
            vol.Required(CONF_DASHBOARD, default=dashboard): BooleanSelector(),
            vol.Optional(
                CONF_DASHBOARD_TITLE, description={"suggested_value": title}
            ): TextSelector(),
        }
    )


def _dashboard_options(user_input: dict[str, Any]) -> dict[str, Any]:
    """Return the dashboard options. An empty name restores the default one."""
    title = user_input.get(CONF_DASHBOARD_TITLE, "").strip()
    return {
        CONF_DASHBOARD: user_input[CONF_DASHBOARD],
        CONF_DASHBOARD_TITLE: title or DEFAULT_DASHBOARD_TITLE,
    }


def _loaded_roborock_entries(hass) -> list[ConfigEntry]:
    """Return Roborock accounts that are currently running."""
    return [
        entry
        for entry in hass.config_entries.async_entries(ROBOROCK_DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]


class RoborockCameraConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the integration for an existing Roborock account."""

    def __init__(self) -> None:
        """Initialize the flow."""
        self._roborock_entry_id: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose the Roborock account."""
        entries = _loaded_roborock_entries(self.hass)
        if not entries:
            return self.async_abort(reason="no_roborock")

        if user_input is not None:
            self._roborock_entry_id = user_input[CONF_ROBOROCK_ENTRY_ID]
            return await self.async_step_pattern()

        if len(entries) == 1:
            self._roborock_entry_id = entries[0].entry_id
            return await self.async_step_pattern()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ROBOROCK_ENTRY_ID): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                {"label": entry.title, "value": entry.entry_id}
                                for entry in entries
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_pattern(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Ask for the video pattern and store only the robot's digest."""
        errors: dict[str, str] = {}
        if user_input is not None:
            pattern = normalize_pattern(str(user_input.get(CONF_CAMERA_PIN, "")))
            if pattern is None:
                errors["base"] = "invalid_pattern"
            else:
                assert self._roborock_entry_id is not None
                await self.async_set_unique_id(self._roborock_entry_id)
                self._abort_if_unique_id_configured()
                roborock_entry = self.hass.config_entries.async_get_entry(
                    self._roborock_entry_id
                )
                title = roborock_entry.title if roborock_entry else "Roborock"
                return self.async_create_entry(
                    title=title,
                    data={CONF_ROBOROCK_ENTRY_ID: self._roborock_entry_id},
                    options={
                        **_dashboard_options(user_input),
                        **(
                            {CONF_CAMERA_PIN_HASH: camera_pin_digest(pattern)}
                            if pattern
                            else {}
                        ),
                    },
                )

        return self.async_show_form(
            step_id="pattern",
            data_schema=_schema(),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> OptionsFlow:
        """Allow replacing the video pattern later."""
        return RoborockCameraOptionsFlow()


class RoborockCameraOptionsFlow(OptionsFlow):
    """Replace the video pattern, show or hide the dashboard."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Store a new digest, or keep the current one when the field is blank."""
        errors: dict[str, str] = {}
        if user_input is not None:
            pattern = normalize_pattern(str(user_input.get(CONF_CAMERA_PIN, "")))
            if pattern is None:
                errors["base"] = "invalid_pattern"
            else:
                options = {
                    **self.config_entry.options,
                    **_dashboard_options(user_input),
                }
                if pattern:
                    options[CONF_CAMERA_PIN_HASH] = camera_pin_digest(pattern)
                return self.async_create_entry(data=options)

        return self.async_show_form(
            step_id="init",
            data_schema=_schema(
                self.config_entry.options.get(CONF_DASHBOARD, True),
                self.config_entry.options.get(
                    CONF_DASHBOARD_TITLE, DEFAULT_DASHBOARD_TITLE
                ),
            ),
            errors=errors,
        )
