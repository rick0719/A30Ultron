"""Tests for unified channel runtime and WhatsApp QR pairing routes."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from ultron.server import routes


class FakeChannel:
    def __init__(self, **kwargs):
        self.allowed_jids = kwargs.get("allowed_jids", "")
        self._status = SimpleNamespace(value="disconnected")
        self.qr_code = ""

    def connect(self):
        self._status = SimpleNamespace(value="connecting")
        self.qr_code = "test-qr-payload"

    def disconnect(self):
        self._status = SimpleNamespace(value="disconnected")
        self.qr_code = ""

    def set_allowed_jids(self, value):
        self.allowed_jids = value

    def status(self):
        return self._status


class FakeBridge:
    def __init__(self):
        self.channels = {}

    def get_channel(self, key):
        return self.channels.get(key)

    def add_channel(self, key, channel):
        self.channels[key] = channel

    def channel_statuses(self):
        return {key: channel.status().value for key, channel in self.channels.items()}

    def status(self):
        return SimpleNamespace(value="connected" if self.channels else "disconnected")

    def send(self, destination, content, *, conversation_id="", metadata=None):
        self.sent = {
            "destination": destination,
            "content": content,
            "conversation_id": conversation_id,
            "metadata": metadata,
        }
        return True


def _request(bridge):
    state = SimpleNamespace(channel_bridge=bridge, bus=object())
    return SimpleNamespace(app=SimpleNamespace(state=state))


@pytest.mark.asyncio
async def test_baileys_connect_requires_an_allowlist(monkeypatch):
    from ultron.core import credentials

    monkeypatch.setattr(credentials, "inject_credentials", lambda: None)
    monkeypatch.delenv("WHATSAPP_BAILEYS_ALLOWED_JIDS", raising=False)

    with pytest.raises(HTTPException) as exc:
        await routes.connect_whatsapp_baileys(_request(FakeBridge()))

    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_baileys_connect_registers_channel_and_returns_qr(monkeypatch):
    from ultron.channels import whatsapp_baileys
    from ultron.core import credentials

    monkeypatch.setattr(credentials, "inject_credentials", lambda: None)
    monkeypatch.setenv("WHATSAPP_BAILEYS_ALLOWED_JIDS", "5511999999999")
    monkeypatch.setattr(whatsapp_baileys, "WhatsAppBaileysChannel", FakeChannel)

    bridge = FakeBridge()
    result = await routes.connect_whatsapp_baileys(_request(bridge))

    assert result == {
        "status": "connecting",
        "qr": "test-qr-payload",
        "paired": False,
    }
    assert bridge.channels["whatsapp_baileys"].allowed_jids == "5511999999999"


@pytest.mark.asyncio
async def test_channel_details_reports_runtime_state():
    bridge = FakeBridge()
    bridge.channels["telegram"] = FakeChannel()
    result = await routes.channel_details(_request(bridge))
    assert result == {
        "status": "connected",
        "channels": {"telegram": "disconnected"},
    }


@pytest.mark.asyncio
async def test_channel_send_routes_to_destination_with_adapter_type():
    bridge = FakeBridge()
    request = _request(bridge)
    request.json = AsyncMock(
        return_value={
            "channel": "telegram",
            "conversation_id": "123456789",
            "content": "hello",
        }
    )

    result = await routes.channel_send(request)

    assert result == {
        "status": "sent",
        "channel": "telegram",
        "conversation_id": "123456789",
    }
    assert bridge.sent == {
        "destination": "123456789",
        "content": "hello",
        "conversation_id": "123456789",
        "metadata": {"channel_type": "telegram"},
    }
