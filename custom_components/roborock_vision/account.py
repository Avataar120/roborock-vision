"""Our own connection to a Roborock account."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from roborock.data import HomeData, UserData
from roborock.devices.transport.local_channel import create_local_session
from roborock.devices.transport.mqtt_channel import create_mqtt_channel
from roborock.exceptions import RoborockException, RoborockInvalidCredentials
from roborock.mqtt.roborock_session import create_lazy_mqtt_session
from roborock.mqtt.session import MqttSession
from roborock.protocol import create_mqtt_params
from roborock.protocols.v1_protocol import create_security_data
from roborock.web_api import RoborockApiClient

from .client import VacuumClient
from .const import CONF_BASE_URL, CONF_USER_DATA, DOMAIN
from .coordinator import VacuumCoordinator
from .pets import PetLibrary, pets_enabled
from .routines import RoutineHistory

_LOGGER = logging.getLogger(__name__)
# The Q7 and Q10 series speak another protocol.
_PROTOCOL = "1.0"
_CATEGORY = ".vacuum."


@dataclass
class Account:
    """The vacuums of an account and the session they share."""

    vacuums: list[VacuumCoordinator]
    session: MqttSession
    routines: RoutineHistory
    pets: PetLibrary | None = None

    async def async_close(self) -> None:
        """Save the pets and the history, and close every connection."""
        if self.pets:
            await self.pets.async_stop()
        await self.routines.async_stop()
        for vacuum in self.vacuums:
            vacuum.client.close()
        await self.session.close()


def home_store(hass: HomeAssistant, entry: ConfigEntry) -> Store[dict[str, Any]]:
    """Return where the devices of the account are kept."""
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True)


async def _async_read_home(
    hass: HomeAssistant, entry: ConfigEntry, api: RoborockApiClient, user: UserData
) -> HomeData:
    """Return the devices of the account, or the last known ones.

    Roborock limits these requests to a few per hour.
    """
    store = home_store(hass, entry)
    try:
        home = await api.get_home_data_v3(user)
    except RoborockInvalidCredentials:
        raise
    except (RoborockException, ClientError, TimeoutError) as err:
        if (stored := await store.async_load()) is None:
            raise
        _LOGGER.debug("Using the stored devices: %s", type(err).__name__)
        return HomeData.from_dict(stored)
    await store.async_save(home.as_dict())
    return home


async def async_open_account(hass: HomeAssistant, entry: ConfigEntry) -> Account:
    """Find the vacuums of the account and connect to those that are on."""
    user = UserData.from_dict(entry.data[CONF_USER_DATA])
    api = RoborockApiClient(
        entry.data[CONF_USERNAME],
        base_url=entry.data[CONF_BASE_URL],
        session=async_get_clientsession(hass),
    )
    home = await _async_read_home(hass, entry, api, user)
    products = {product.id: product for product in home.products}
    rooms = {str(room.id): room.name for room in home.rooms or []}

    params = create_mqtt_params(user.rriot)
    params.unauthorized_hook = lambda: entry.async_start_reauth(hass)
    session = await create_lazy_mqtt_session(params)

    vacuums, online = [], []
    for device in [*home.devices, *home.received_devices]:
        product = products.get(device.product_id)
        if (
            product is None
            or device.pv != _PROTOCOL
            or _CATEGORY not in product.model
            or not device.local_key
        ):
            continue
        client = VacuumClient(
            create_mqtt_channel(user, params, session, device),
            create_security_data(user.rriot),
            create_local_session(device.local_key, device.duid),
        )
        vacuum = VacuumCoordinator(hass, entry, device, product, client, rooms)
        vacuums.append(vacuum)
        if device.online:
            online.append(vacuum)
    _LOGGER.debug("%d vacuums, %d online", len(vacuums), len(online))
    await asyncio.gather(*(vacuum.async_refresh() for vacuum in online))
    routines = RoutineHistory(hass, entry, user, vacuums)
    await routines.async_start()
    library = None
    if pets_enabled(entry):
        library = PetLibrary(hass, entry, vacuums)
        await library.async_start()
    return Account(vacuums, session, routines, library)
