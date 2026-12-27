"""Gmail access shared by the main Ultron chat brain and Data Sources."""

from __future__ import annotations

import pytest

from ultron.connectors import gmail_imap
from ultron.server import ultron_brain as brain


def test_creds_prefers_explicit_runtime_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMAIL_ADDRESS", "runtime@example.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "abcd efgh")

    class MustNotConnect:
        def __init__(self) -> None:
            raise AssertionError(
                "saved connector should not override runtime credentials"
            )

    monkeypatch.setattr(gmail_imap, "GmailIMAPConnector", MustNotConnect)
    assert brain._creds() == ("runtime@example.com", "abcdefgh")


def test_creds_reuses_validated_gmail_imap_connector(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GMAIL_ADDRESS", raising=False)
    monkeypatch.delenv("GMAIL_APP_PASSWORD", raising=False)

    class Connected:
        def is_connected(self) -> bool:
            return True

        def _resolve_credentials(self) -> tuple[str, str]:
            return "saved@example.com", "saved-app-password"

    monkeypatch.setattr(gmail_imap, "GmailIMAPConnector", Connected)
    assert brain._creds() == ("saved@example.com", "saved-app-password")


def test_creds_does_not_use_disconnected_connector(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GMAIL_ADDRESS", raising=False)
    monkeypatch.delenv("GMAIL_APP_PASSWORD", raising=False)

    class Disconnected:
        def is_connected(self) -> bool:
            return False

    monkeypatch.setattr(gmail_imap, "GmailIMAPConnector", Disconnected)
    with pytest.raises(RuntimeError, match="Connect Gmail in Data Sources"):
        brain._creds()


def test_guard_requires_gmail_search_for_mailbox_requests() -> None:
    prompt = brain._guard_prompt()
    assert "MUST call gmail_search_emails before answering" in prompt
    assert "never ask the user to paste an email" in prompt
