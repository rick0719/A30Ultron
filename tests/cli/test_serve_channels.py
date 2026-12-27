"""Startup channel discovery tests for the unified multi-channel runtime."""

from __future__ import annotations

from ultron.cli.serve import _build_multi_channel_bridge
from ultron.core.config import UltronConfig
from ultron.core.events import EventBus


class FakeSessionStore:
    pass


def _clear_channel_env(monkeypatch) -> None:
    for key in (
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_ALLOWED_CHAT_IDS",
        "DISCORD_BOT_TOKEN",
        "DISCORD_ALLOWED_USER_IDS",
        "SLACK_BOT_TOKEN",
        "SLACK_APP_TOKEN",
        "SLACK_ALLOWED_USER_IDS",
        "WHATSAPP_ACCESS_TOKEN",
        "WHATSAPP_PHONE_NUMBER_ID",
        "WHATSAPP_BAILEYS_ALLOWED_JIDS",
        "ULTRON_ENABLE_WHATSAPP_BAILEYS",
    ):
        monkeypatch.delenv(key, raising=False)


def test_startup_skips_inbound_channels_without_allowlists(monkeypatch) -> None:
    from ultron.server import session_store

    _clear_channel_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-telegram")
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "test-discord")
    monkeypatch.setenv("SLACK_BOT_TOKEN", "test-slack")
    monkeypatch.setenv("SLACK_APP_TOKEN", "test-app")
    monkeypatch.setenv("WHATSAPP_ACCESS_TOKEN", "test-whatsapp")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "phone-id")
    monkeypatch.setattr(session_store, "SessionStore", FakeSessionStore)

    config = UltronConfig()
    bridge = _build_multi_channel_bridge(config, EventBus())

    assert bridge.list_channels() == ["whatsapp"]


def test_startup_loads_all_allowlisted_channel_adapters(monkeypatch) -> None:
    from ultron.server import session_store

    _clear_channel_env(monkeypatch)
    for key, value in {
        "TELEGRAM_BOT_TOKEN": "test-telegram",
        "TELEGRAM_ALLOWED_CHAT_IDS": "123456",
        "DISCORD_BOT_TOKEN": "test-discord",
        "DISCORD_ALLOWED_USER_IDS": "987654",
        "SLACK_BOT_TOKEN": "test-slack",
        "SLACK_APP_TOKEN": "test-app",
        "SLACK_ALLOWED_USER_IDS": "U123",
        "WHATSAPP_ACCESS_TOKEN": "test-whatsapp",
        "WHATSAPP_PHONE_NUMBER_ID": "phone-id",
        "WHATSAPP_BAILEYS_ALLOWED_JIDS": "5511999999999",
        "ULTRON_ENABLE_WHATSAPP_BAILEYS": "1",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(session_store, "SessionStore", FakeSessionStore)

    config = UltronConfig()
    bridge = _build_multi_channel_bridge(config, EventBus())

    assert set(bridge.list_channels()) == {
        "telegram",
        "discord",
        "slack",
        "whatsapp",
        "whatsapp_baileys",
    }
    assert bridge.channel_statuses() == {
        "discord": "disconnected",
        "slack": "disconnected",
        "telegram": "disconnected",
        "whatsapp": "disconnected",
        "whatsapp_baileys": "disconnected",
    }
