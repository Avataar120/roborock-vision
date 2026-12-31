"""Adds a dashboard to the sidebar.

Its content is a strategy: the browser builds the cards from the vacuums and entities
that exist, in the language of the user. Nothing is written to disk and no dashboard of
the user is touched.
"""

import logging
from typing import Any

from homeassistant.components import frontend
from homeassistant.components.lovelace.const import LOVELACE_DATA, MODE_YAML
from homeassistant.components.lovelace.dashboard import LovelaceConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.json import json_bytes, json_fragment

from .const import DASHBOARD_URL

_LOGGER = logging.getLogger(__name__)
_CONFIG = {"strategy": {"type": "custom:roborock-vision"}}


class VisionDashboard(LovelaceConfig):
    """A dashboard that is provided by code and cannot be edited."""

    def __init__(self, hass: HomeAssistant, title: str) -> None:
        """Initialize the dashboard."""
        super().__init__(hass, DASHBOARD_URL, {"title": title})
        self.title = title

    @property
    def mode(self) -> str:
        """Tell the frontend that it cannot save this dashboard."""
        return MODE_YAML

    async def async_get_info(self) -> dict[str, Any]:
        """Return the dashboard info."""
        return {"mode": self.mode, "views": 0}

    async def async_load(self, force: bool) -> dict[str, Any]:
        """Return the configuration."""
        return _CONFIG

    async def async_json(self, force: bool) -> json_fragment:
        """Return the configuration as JSON."""
        return json_fragment(json_bytes(_CONFIG))


@callback
def async_add_dashboard(hass: HomeAssistant, title: str) -> None:
    """Show the dashboard, unless the address is already used."""
    dashboards = hass.data[LOVELACE_DATA].dashboards
    current = dashboards.get(DASHBOARD_URL)
    if isinstance(current, VisionDashboard):
        if current.title == title:
            return
        async_remove_dashboard(hass)
    if DASHBOARD_URL in dashboards or DASHBOARD_URL in hass.data.get(
        frontend.DATA_PANELS, {}
    ):
        _LOGGER.warning("The address /%s is already used", DASHBOARD_URL)
        return
    dashboards[DASHBOARD_URL] = VisionDashboard(hass, title)
    frontend.async_register_built_in_panel(
        hass,
        "lovelace",
        sidebar_title=title,
        sidebar_icon="mdi:robot-vacuum",
        frontend_url_path=DASHBOARD_URL,
        config={"mode": MODE_YAML},
    )


@callback
def async_remove_dashboard(hass: HomeAssistant) -> None:
    """Remove the dashboard, if it is ours."""
    dashboards = hass.data[LOVELACE_DATA].dashboards
    if isinstance(dashboards.get(DASHBOARD_URL), VisionDashboard):
        del dashboards[DASHBOARD_URL]
        frontend.async_remove_panel(hass, DASHBOARD_URL)
