"""Tests of our own client, with the real messages of python-roborock."""

import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from roborock.data import RRiot
from roborock.devices.transport.local_channel import LocalChannel, LocalProtocolVersion
from roborock.exceptions import RoborockException
from roborock.protocols.v1_protocol import create_security_data, decode_rpc_response
from roborock.roborock_message import RoborockMessage, RoborockMessageProtocol
from roborock.roborock_typing import RoborockCommand

from custom_components.roborock_vision import client as client_module
from custom_components.roborock_vision.client import (
    CLOUD,
    VacuumClient,
    VacuumRefused,
    VacuumUnreachable,
)

from .conftest import USER

ROOT = Path(__file__).parents[1] / "custom_components" / "roborock_vision"


class FakeChannel:
    """Receives the encoded requests and sends back encoded answers."""

    protocol_version = LocalProtocolVersion.V1

    def __init__(self, answer=None) -> None:
        self.answer = answer
        self.connected = self.is_connected = False
        self.callbacks = []
        self.sent = []
        self.health_manager = SimpleNamespace(
            on_success=AsyncMock(), on_timeout=AsyncMock()
        )

    async def connect(self):
        self.is_connected = True

    def close(self):
        self.is_connected = False

    async def subscribe(self, callback):
        self.callbacks.append(callback)
        return lambda: self.callbacks.remove(callback)

    async def publish(self, message):
        request = json.loads(json.loads(message.payload)["dps"]["101"])
        self.sent.append(request)
        if self.answer is None:
            return
        for content in (
            {"id": request["id"] + 1, "result": ["for another request"]},
            {"id": request["id"], **self.answer(request)},
        ):
            payload = json.dumps({"t": 1, "dps": {"102": json.dumps(content)}})
            for callback in list(self.callbacks):
                callback(
                    RoborockMessage(
                        protocol=RoborockMessageProtocol.RPC_RESPONSE,
                        payload=payload.encode(),
                    )
                )


def result(value):
    return lambda request: {"result": value}


@pytest.fixture(autouse=True)
def _fast(monkeypatch):
    monkeypatch.setattr(client_module, "_CONNECT_TIMEOUT", 0.1)


async def connect(cloud, local):
    client = VacuumClient(
        cloud, create_security_data(RRiot.from_dict(USER["rriot"])), lambda host: local
    )
    await client.async_connect_local()
    return client


async def test_local_first_then_cloud():
    cloud = FakeChannel(result([{"ip": "192.0.2.1"}]))
    local = FakeChannel(result(["ok"]))
    client = await connect(cloud, local)
    assert client.is_local
    assert await client.send(RoborockCommand.GET_STATUS) == ["ok"]
    assert [r["method"] for r in cloud.sent] == ["get_network_info"]
    local.answer = None
    cloud.answer = result(["cloud"])
    for _ in range(3):
        answer = await client.send(RoborockCommand.GET_STATUS, timeout=0.02)
        assert answer == ["cloud"]
    # A connection that no longer answers is closed, and not asked a third time.
    assert not client.is_local and not local.is_connected
    assert len(local.sent) == 3
    assert not cloud.callbacks and not local.callbacks


async def test_a_refusal_is_not_sent_again():
    cloud = FakeChannel(result([{"ip": "192.0.2.1"}]))
    local = FakeChannel(lambda request: {"error": {"code": -1, "message": "no"}})
    client = await connect(cloud, local)
    with pytest.raises(VacuumRefused):
        await client.send(RoborockCommand.APP_START)
    assert len(cloud.sent) == 1


async def test_silent_cloud():
    cloud = FakeChannel(result([{"ip": "192.0.2.1"}]))
    client = await connect(cloud, FakeChannel(result(["ok"])))
    cloud.answer = None
    with pytest.raises(VacuumUnreachable):
        await client.send(RoborockCommand.GET_STATUS, order=(CLOUD,), timeout=0.02)
    cloud.health_manager.on_timeout.assert_awaited_once()


async def test_local_connection_is_not_retried_at_once():
    cloud = FakeChannel(result([{"ip": "192.0.2.1"}]))
    local = FakeChannel()
    local.connect = AsyncMock(side_effect=RoborockException("no"))
    client = await connect(cloud, local)
    await client.async_connect_local()
    assert not client.is_local
    local.connect.assert_awaited_once()


async def test_signed_request_for_a_photo():
    cloud = FakeChannel(result([{"ip": "192.0.2.1"}]))
    client = await connect(cloud, FakeChannel(result([{"pub_key": "key"}])))
    cloud.answer = result(["photo"])
    answer = await client.read_blob(
        RoborockCommand.GET_PHOTO, {"img_id": "a", "type": 1}, decode_rpc_response
    )
    assert answer == ["photo"]
    params = cloud.sent[-1]["params"]
    assert params["data_filter"] == {"img_id": "a", "type": 1}
    assert params["security"]["pub_key"] == "key"
    assert params["endpoint"] and params["nonce"]


def test_library_still_has_what_the_client_uses():
    for name in ("connect", "close", "publish", "subscribe", "is_connected"):
        assert hasattr(LocalChannel, name)


def test_nothing_private_is_used():
    for file in ROOT.glob("*.py"):
        source = file.read_text("utf-8")
        assert "homeassistant.components.roborock" not in source, file.name
        assert "LOVELACE" not in source, file.name
        for line in re.findall(r"from roborock\S* import \(?([^)\n]*)", source):
            assert not re.search(r"\b_\w", line), file.name
        assert "_rpc_channel" not in source, file.name
