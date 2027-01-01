"""History of the routines: which cleaning belongs to which routine."""

import json
from datetime import UTC, datetime

import pytest
from homeassistant.helpers import entity_registry as er
from roborock.exceptions import RoborockException
from roborock.roborock_typing import RoborockCommand

from custom_components.roborock_vision import routines as module
from custom_components.roborock_vision.routines import read_routines

from .conftest import DUID, SLUG


def scene(number, steps=1, cron=None, enabled=True):
    timer = {"cron": cron, "enabled": enabled, "timeZoneId": "Europe/Paris"}
    return {
        "id": number,
        "name": "Test",
        "param": json.dumps(
            {
                "triggers": [{"type": "TIMER", "param": json.dumps(timer)}]
                if cron
                else [],
                "action": {"items": [{"type": "CMD"}] * steps},
            }
        ),
    }


def record(begin, kind=101, **more):
    return {
        "begin": begin,
        "end": begin + 300,
        "duration": 300,
        "area": 3_080_000,
        "complete": 1,
        "start_type": kind,
        **more,
    }


@pytest.fixture
def house(monkeypatch, cloud):
    """The routines of the account and the cleanings of the vacuum."""

    class House:
        def __init__(self):
            self.scenes = []
            self.records = {}
            self.requests = 0
            self.error = None

        def add(self, *items):
            self.records = {item["begin"]: item for item in items}
            # Not in order, as on a real vacuum.
            cloud.vacuum.replies[RoborockCommand.GET_CLEAN_SUMMARY] = {
                "records": sorted(self.records)[1:] + sorted(self.records)[:1]
            }

    fake = House()

    class Request:
        def __init__(self, base, session, headers):
            assert headers["Authorization"].startswith('Hawk id="secret-u"')

        async def request(self, method, path):
            fake.requests += 1
            assert path == f"/user/scene/device/{DUID}"
            if fake.error:
                raise fake.error
            return {"success": True, "result": fake.scenes}

    monkeypatch.setattr(module, "PreparedRequest", Request)
    normal = cloud.vacuum.handle

    async def handle(channel, command, params):
        if command is RoborockCommand.GET_CLEAN_RECORD:
            cloud.vacuum.log.append((channel, command.name, params))
            return [fake.records[params[0]]]
        return await normal(channel, command, params)

    cloud.vacuum.handle = handle
    return fake


@pytest.fixture
def ask(hass, setup, house, roborock_entry, hass_ws_client):
    """Set up, with one button by routine, and return how to ask for a history."""

    async def _ask(*routines):
        env = await setup()
        for number in routines:
            er.async_get(hass).async_get_or_create(
                "button",
                "roborock",
                f"{number}_{SLUG}",
                suggested_object_id=f"r{number}",
                config_entry=roborock_entry,
                device_id=env.device.id,
            )
        ws = await hass_ws_client(hass)

        async def history(number):
            await hass.async_block_till_done()
            await ws.send_json_auto_id(
                {"type": "roborock_vision/routine", "entity_id": f"button.r{number}"}
            )
            return await ws.receive_json()

        history.env = env
        return history

    return _ask


def press(hass, number, when):
    hass.states.async_set(
        f"button.r{number}", datetime.fromtimestamp(when, UTC).isoformat()
    )


NOON = 1_798_800_000


async def test_pressed_button(hass, ask, house):
    """Only the cleaning that follows the press, and only from a routine."""
    house.scenes = [scene(1), scene(2)]
    house.add(record(NOON - 5000), record(NOON + 1), record(NOON + 9000, kind=2))
    history = await ask(1, 2)
    press(hass, 1, NOON)
    answer = (await history(1))["result"]
    assert answer == {
        "fresh": True,
        "runs": [{"begin": NOON + 1, "duration": 300, "area": 3.08, "complete": True}],
    }
    assert (await history(2))["result"]["runs"] == []


async def test_same_moment_as_a_manual_cleaning(hass, ask, house):
    """A cleaning that no routine started is never shown."""
    house.scenes = [scene(1)]
    house.add(record(NOON + 1, kind=2))
    history = await ask(1)
    press(hass, 1, NOON)
    assert (await history(1))["result"]["runs"] == []


async def test_schedule(ask, house):
    """Friday 1 January 2027, 2:00 in Paris."""
    two = int(datetime(2027, 1, 1, 1, 0, 1, tzinfo=UTC).timestamp())
    house.scenes = [
        scene(1, cron="0 2 * * 2,4,5"),
        scene(2, cron="0 2 * * 0,1,3,6"),
        scene(3, cron="0 2 * * 5", enabled=False),
    ]
    house.add(record(two), record(two + 86400), record(two + 40000))
    history = await ask(1, 2, 3)
    assert [r["begin"] for r in (await history(1))["result"]["runs"]] == [two]
    assert [r["begin"] for r in (await history(2))["result"]["runs"]] == [two + 86400]
    assert (await history(3))["result"]["runs"] == []


async def test_two_schedules_at_the_same_time(ask, house):
    """In doubt, nothing is said."""
    two = int(datetime(2027, 1, 1, 1, 0, 1, tzinfo=UTC).timestamp())
    house.scenes = [scene(1, cron="0 2 * * *"), scene(2, cron="0 2 * * *")]
    house.add(record(two))
    history = await ask(1, 2)
    assert (await history(1))["result"]["runs"] == []
    assert (await history(2))["result"]["runs"] == []


async def test_steps_make_one_run(hass, ask, house):
    """A routine in two steps, then another one started from the app."""
    house.scenes = [scene(1, steps=2)]
    house.add(record(NOON + 1), record(NOON + 900, complete=0), record(NOON + 1500))
    history = await ask(1)
    press(hass, 1, NOON)
    (run,) = (await history(1))["result"]["runs"]
    assert run == {"begin": NOON + 1, "duration": 600, "area": 6.16, "complete": False}


async def test_second_step_read_later(hass, ask, house):
    house.scenes = [scene(1, steps=2)]
    house.add(record(NOON + 1))
    history = await ask(1)
    press(hass, 1, NOON)
    assert (await history(1))["result"]["runs"][0]["duration"] == 300
    house.add(record(NOON + 1), record(NOON + 900), record(NOON + 1500))
    (run,) = (await history(1))["result"]["runs"]
    assert run["duration"] == 600


async def test_kept_after_the_vacuum_forgets(hass, ask, house, cloud):
    house.scenes = [scene(1)]
    house.add(record(NOON + 1))
    history = await ask(1)
    press(hass, 1, NOON)
    assert len((await history(1))["result"]["runs"]) == 1
    house.add(record(NOON + 90000, kind=2))
    assert len((await history(1))["result"]["runs"]) == 1
    # Also after a reload, and when the vacuum does not answer.
    assert await hass.config_entries.async_reload(history.env.entry.entry_id)
    cloud.vacuum.replies[RoborockCommand.GET_CLEAN_SUMMARY] = RoborockException("off")
    answer = (await history(1))["result"]
    assert len(answer["runs"]) == 1
    assert answer["fresh"] is False


async def test_read_when_a_cleaning_ends(hass, ask, house, cloud):
    """The vacuum is asked without waiting for the user."""
    house.scenes = [scene(1)]
    house.add()
    history = await ask(1)
    coordinator = history.env.coordinator
    press(hass, 1, NOON)
    cloud.vacuum.status["in_cleaning"] = 2
    await coordinator.async_refresh()
    house.add(record(NOON + 1))
    cloud.vacuum.status["in_cleaning"] = 0
    await coordinator.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    kept = coordinator.config_entry.runtime_data.routines
    assert len(kept.runs(coordinator, "1")) == 1


async def test_few_requests(hass, ask, house, cloud):
    """A cleaning is read once, and the account is asked once per hour."""
    house.scenes = [scene(1)]
    house.add(record(NOON - 9000), record(NOON + 1))
    history = await ask(1)
    press(hass, 1, NOON)
    for _ in range(3):
        await history(1)
    assert len(cloud.vacuum.params("GET_CLEAN_RECORD")) == 2
    assert house.requests == 1


async def test_account_unavailable(hass, ask, house):
    """The press is enough when the account does not answer."""
    house.error = RoborockException("no")
    house.add(record(NOON + 1))
    history = await ask(1)
    press(hass, 1, NOON)
    assert len((await history(1))["result"]["runs"]) == 1


async def test_another_button(ask, house):
    house.add()
    history = await ask("reset")
    assert (await history("reset"))["error"]["translation_key"] == "routine_not_found"


async def test_removed_with_the_integration(hass, ask, house, hass_storage):
    house.add(record(NOON + 1))
    history = await ask(1)
    press(hass, 1, NOON)
    await history(1)
    entry = history.env.entry
    await hass.config_entries.async_unload(entry.entry_id)
    key = f"roborock_vision.routines.{entry.entry_id}"
    assert key in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    assert key not in hass_storage


def test_unreadable_routines():
    assert read_routines(None) == {}
    assert read_routines([{"id": 1}, {"id": 2, "param": "{"}]) == {}
    assert read_routines([scene(3, steps=2, cron="0 2 * * 1")])["3"].steps == 2
