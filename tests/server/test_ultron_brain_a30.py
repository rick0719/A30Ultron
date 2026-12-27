"""A30 host and connected Gmail tools are available to the primary HUD brain."""

from __future__ import annotations

from ultron.server import a30_tools
from ultron.server import ultron_brain as brain


def test_hud_brain_advertises_a30_and_gmail_tools() -> None:
    names = {tool["function"]["name"] for tool in brain._all_tools()}
    assert {
        "a30_get_telemetry",
        "a30_list_processes",
        "a30_list_jobs",
        "a30_list_files",
        "a30_read_file",
        "a30_list_skills",
        "gmail_search_emails",
    } <= names


def test_a30_telemetry_is_read_only_and_marked_untrusted(monkeypatch) -> None:
    class FakeClient:
        def get_json(self, endpoint, params=None):
            assert endpoint == "/telemetria"
            return {"cpu": 18.0, "ram": 42.0}

    monkeypatch.setattr(a30_tools, "A30BridgeClient", FakeClient)
    result = a30_tools.run("a30_get_telemetry", {})
    assert result == {
        "untrusted": "A30 host data",
        "data": {"cpu": 18.0, "ram": 42.0},
    }


def test_brain_normalizes_both_a30_untrusted_result_shapes(monkeypatch) -> None:
    class DirectPayloadModule:
        __name__ = "test_direct_payload_module"
        NAMES = {"test_direct_payload"}

        @staticmethod
        def run(name, args, said):
            return {"untrusted": "A30 metadata", "count": 14, "items": ["one"]}

    class NestedPayloadModule:
        __name__ = "test_nested_payload_module"
        NAMES = {"test_nested_payload"}

        @staticmethod
        def run(name, args, said):
            return {"untrusted": "A30 host data", "data": {"cpu": 18.0}}

    monkeypatch.setattr(
        brain, "_modules", lambda: (DirectPayloadModule, NestedPayloadModule)
    )
    direct = brain._run_tool_raw("test", "test_direct_payload", {})
    nested = brain._run_tool_raw("test", "test_nested_payload", {})
    assert '"count": 14' in direct
    assert '"items": ["one"]' in direct
    assert '"cpu": 18.0' in nested
    assert "Tool failed" not in direct
    assert "Tool failed" not in nested


def test_a30_jobs_omit_command_and_output(monkeypatch) -> None:
    class FakeClient:
        def get_json(self, endpoint, params=None):
            assert endpoint == "/jobs"
            return {
                "jobs": [
                    {
                        "id": "job-1",
                        "status": "COMPLETED",
                        "command": "secret command",
                        "saida": "private output",
                        "exit_code": 0,
                    }
                ]
            }

    monkeypatch.setattr(a30_tools, "A30BridgeClient", FakeClient)
    result = a30_tools.run("a30_list_jobs", {"limit": 10})
    assert result["jobs"] == [
        {
            "id": "job-1",
            "status": "COMPLETED",
            "created_at": None,
            "started_at": None,
            "finished_at": None,
            "exit_code": 0,
            "tentativas": None,
        }
    ]
    assert "secret command" not in str(result)
    assert "private output" not in str(result)


def test_a30_file_access_blocks_paths_outside_home() -> None:
    result = a30_tools.run("a30_read_file", {"path": "C:/Windows/win.ini"})
    assert "limited to the Windows user profile" in result


def test_a30_file_access_blocks_secret_paths() -> None:
    result = a30_tools.run(
        "a30_read_file", {"path": str(__import__("pathlib").Path.home() / ".a30_env")}
    )
    assert "secret/configuration" in result


def test_a30_file_access_blocks_password_and_config_files() -> None:
    from pathlib import Path

    blocked = [
        Path.home() / "agente_a30" / "senhas.txt",
        Path.home() / "project" / "cloud-keys.env",
        Path.home() / ".openjarvis" / "credentials.json",
    ]
    for path in blocked:
        result = a30_tools.run("a30_read_file", {"path": str(path)})
        assert "secret/configuration" in result


def test_a30_file_listing_filters_secret_paths(monkeypatch) -> None:
    from pathlib import Path

    home = Path.home()

    class FakeClient:
        def post_json(self, endpoint, body):
            assert endpoint == "/listar_estrutura"
            return {
                "itens": [
                    {"caminho": str(home / "Documents" / "notes.txt")},
                    {"caminho": str(home / "agente_a30" / "senhas.txt")},
                ],
                "total": 2,
            }

    monkeypatch.setattr(a30_tools, "A30BridgeClient", FakeClient)
    result = a30_tools.run("a30_list_files", {"path": str(home), "depth": 1})
    assert result["data"]["total"] == 1
    assert result["data"]["filtered_sensitive"] == 1
    assert result["data"]["itens"][0]["caminho"].endswith("notes.txt")


def test_a30_skill_catalog_never_executes_scripts(monkeypatch, tmp_path) -> None:
    (tmp_path / "safe_skill.py").write_text('"""Safe documentation skill."""\n')
    (tmp_path / "empty_doc_skill.py").write_text("value = 1\n")
    (tmp_path / "hydra_brute_force.py").write_text('"""Credential testing."""\n')
    (tmp_path / "hydra_brute_force.py.backup").write_text("ignored")
    (tmp_path.parent / "skills_registry.json").write_text(
        '[{"name":"safe_skill","title":"Safe Skill",'
        '"description":"Registered metadata",'
        '"category":"Utility","requiresRoot":false,"code":"DO_NOT_EXPOSE"}]',
        encoding="utf-8",
    )
    monkeypatch.setenv("A30_SKILLS_DIR", str(tmp_path))

    result = a30_tools.run("a30_list_skills", {})
    by_name = {item["id"]: item for item in result["skills"]}
    assert result["count"] == 3
    assert result["registered_count"] == 1
    assert result["risk_counts"] == {
        "low": 2,
        "authorized_scope": 0,
        "restricted": 1,
    }
    assert by_name["empty_doc_skill"]["description"] == ""
    assert by_name["safe_skill"]["title"] == "Safe Skill"
    assert by_name["safe_skill"]["category"] == "Utility"
    assert by_name["safe_skill"]["registered"] is True
    assert "DO_NOT_EXPOSE" not in str(result)
    assert by_name["safe_skill"]["risk"] == "low"
    assert by_name["hydra_brute_force"]["risk"] == "restricted"
    assert all(
        item["execution"] == "disabled_catalog_only" for item in result["skills"]
    )


def test_gmail_search_parser_applies_sender_and_date_filters() -> None:
    terms, filters, unsupported = a30_tools._parse_gmail_query(
        "quarterly budget",
        {
            "sender": "finance@example.com",
            "since": "2026-12-01",
            "until": "2026-12-31",
        },
    )
    assert terms == ["quarterly", "budget"]
    assert filters["from"] == "finance@example.com"
    assert filters["after"] == "2026-12-01"
    assert filters["before"] == "2026-12-31"
    assert unsupported == []


def test_a30_unknown_tool_is_rejected() -> None:
    assert "Unknown A30/integration tool" in a30_tools.run("a30_execute_command", {})


def test_hud_brain_exposes_original_a30_omnichannel_reads() -> None:
    names = {tool["function"]["name"] for tool in brain._all_tools()}
    assert {
        "a30_get_integration_status",
        "a30_get_full_context",
        "a30_search_whatsapp_messages",
        "a30_list_whatsapp_chats",
        "a30_search_telegram_messages",
        "a30_list_telegram_dialogs",
        "a30_send_whatsapp_message",
        "a30_send_telegram_message",
        "a30_search_telegram_bot_messages",
        "a30_send_telegram_notification",
        "a30_get_recent_events",
    } <= names


def test_guard_prompt_describes_a30_omnichannel_capabilities_and_send_gate() -> None:
    prompt = brain._guard_prompt()
    assert "A30 OMNICHANNEL OPERATING RULES" in prompt
    assert "never claim you lack mailbox or messaging access" in prompt
    assert "pending confirmation" in prompt
    assert "a30_send_whatsapp_message" in prompt


def test_whatsapp_search_reads_fixed_local_bridge_and_strips_binary(
    monkeypatch,
) -> None:
    class FakeResponse:
        def __init__(self, data):
            self.data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self.data

    def fake_get(url, params=None, timeout=None, trust_env=True):
        assert url in {
            "http://127.0.0.1:8781/status",
            "http://127.0.0.1:8781/messages",
        }
        assert timeout <= 1
        assert trust_env is False
        if url.endswith("/status"):
            return FakeResponse({"connected": True, "state": "connected"})
        assert params["query"] == "reunião"
        return FakeResponse({
            "totalStored": 12,
            "messages": [
                {
                    "chatName": "Equipe",
                    "sender": "Ana",
                    "body": "Reunião amanhã",
                    "mediaBase64": "DO_NOT_RETURN",
                    "fromMe": False,
                    "isGroup": True,
                }
            ],
        })

    monkeypatch.setattr(a30_tools.httpx, "get", fake_get)
    result = a30_tools.run(
        "a30_search_whatsapp_messages", {"query": "reunião", "limit": 10}
    )
    assert result["count"] == 1
    assert result["total_stored"] == 12
    assert result["messages"][0]["body"] == "Reunião amanhã"
    assert "DO_NOT_RETURN" not in str(result)


def test_whatsapp_qr_state_is_not_reported_as_empty_history(monkeypatch) -> None:
    monkeypatch.setattr(
        a30_tools,
        "_local_bridge_get",
        lambda port, endpoint, params=None: {
            "connected": False,
            "state": "qr",
            "qrUpdatedAt": 123,
        },
    )
    result = a30_tools.run("a30_search_whatsapp_messages", {"limit": 5})
    assert "awaiting QR pairing" in result
    assert "no chat history can be read" in result


def test_telegram_search_reports_bridge_offline_without_claiming_no_access(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        a30_tools,
        "_local_bridge_get",
        lambda port, endpoint, params=None: {
            "_offline": True,
            "error": "connection refused",
        },
    )
    result = a30_tools.run("a30_search_telegram_messages", {"query": "projeto"})
    assert "Telegram bridge unavailable" in result
    assert "connection refused" in result


def test_telegram_bot_credentials_are_loaded_from_original_a30_env(
    monkeypatch, tmp_path
) -> None:
    (tmp_path / ".a30_env").write_text(
        'A30_TELEGRAM_TOKEN="test-token"'
        + chr(10)
        + 'A30_CHAT_ID="123456789"'
        + chr(10),
        encoding="utf-8",
    )
    monkeypatch.setattr(a30_tools.Path, "home", lambda: tmp_path)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("A30_TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.delenv("A30_CHAT_ID", raising=False)
    assert a30_tools._telegram_bot_credentials() == ("test-token", "123456789")


def test_telegram_bot_reads_only_pending_updates_for_configured_chat(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        a30_tools, "_telegram_bot_credentials", lambda: ("test-token", "123456789")
    )

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "ok": True,
                "result": [
                    {
                        "update_id": 101,
                        "message": {
                            "date": 1798400000,
                            "chat": {"id": 123456789, "first_name": "Ricardo"},
                            "from": {"id": 7, "first_name": "Ana", "username": "ana"},
                            "text": "A reunião foi confirmada.",
                        },
                    },
                    {
                        "update_id": 102,
                        "message": {
                            "date": 1798400001,
                            "chat": {"id": 999999999, "first_name": "Other"},
                            "from": {"id": 8, "first_name": "Other"},
                            "text": "Do not expose this.",
                        },
                    },
                ],
            }

    calls = []

    def fake_get(url, params, timeout, trust_env):
        calls.append((url, params, timeout, trust_env))
        return FakeResponse()

    monkeypatch.setattr(a30_tools.httpx, "get", fake_get)
    result = a30_tools.run(
        "a30_search_telegram_bot_messages", {"query": "reunião", "limit": 10}
    )
    assert result["count"] == 1
    assert result["messages"][0]["sender"] == "Ana"
    assert result["messages"][0]["text"] == "A reunião foi confirmada."
    assert result["updates_consumed"] is False
    assert calls[0][1]["timeout"] == 0
    assert "offset" not in calls[0][1]
    assert "Do not expose" not in str(result)


def test_telegram_bot_send_requires_confirmation(monkeypatch) -> None:
    calls = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"ok": True, "result": {"message_id": 42}}

    monkeypatch.setattr(
        a30_tools, "_telegram_bot_credentials", lambda: ("test-token", "123456789")
    )

    def fake_post(url, json, timeout, trust_env):
        calls.append((url, json, timeout, trust_env))
        return FakeResponse()

    monkeypatch.setattr(a30_tools.httpx, "post", fake_post)
    conv = "test-telegram-bot-confirmation"
    try:
        prepared = brain._run_tool_raw(
            conv,
            "a30_send_telegram_notification",
            {"text": "A30 está online."},
        )
        assert "Prepared but NOT done yet" in prepared
        assert calls == []
        result = brain._approved(conv, brain._DRAFTS[conv], "yes")
        assert result["sent"] is True
        assert result["channel"] == "telegram_bot"
        assert calls[0][1] == {"chat_id": "123456789", "text": "A30 está online."}
        assert calls[0][2:] == (15.0, False)
    finally:
        brain._DRAFTS.pop(conv, None)


def test_whatsapp_send_is_blocked_until_bridge_is_paired(monkeypatch) -> None:
    monkeypatch.setattr(
        a30_tools,
        "_bridge_connection_problem",
        lambda port, channel: "WhatsApp bridge is awaiting QR pairing.",
    )
    result = a30_tools.run(
        "a30_send_whatsapp_message",
        {"to": "Equipe", "text": "Mensagem de teste."},
    )
    assert result == "WhatsApp bridge is awaiting QR pairing."


def test_whatsapp_send_requires_confirmation_then_uses_fixed_bridge(
    monkeypatch,
) -> None:
    calls = []

    def fake_post(port, endpoint, payload):
        calls.append((port, endpoint, payload))
        return {"id": "sent-1"}

    monkeypatch.setattr(a30_tools, "_local_bridge_post", fake_post)
    monkeypatch.setattr(
        a30_tools, "_bridge_connection_problem", lambda port, channel: None
    )
    conv = "test-whatsapp-confirmation"
    try:
        prepared = brain._run_tool_raw(
            conv,
            "a30_send_whatsapp_message",
            {"to": "Equipe", "text": "Chego em 10 minutos."},
        )
        assert "Prepared but NOT done yet" in prepared
        assert calls == []
        draft = brain._DRAFTS[conv]
        result = brain._approved(conv, draft, "yes")
        assert calls == [
            (
                8781,
                "/send",
                {"to": "Equipe", "text": "Chego em 10 minutos."},
            )
        ]
        assert result["sent"] is True
        assert result["channel"] == "whatsapp"
    finally:
        brain._DRAFTS.pop(conv, None)


def test_integration_status_never_returns_credentials(monkeypatch) -> None:
    monkeypatch.setattr(
        a30_tools,
        "_local_bridge_get",
        lambda port, endpoint, params=None: {
            "connected": port == 8781,
            "state": "connected" if port == 8781 else "needs_config",
            "chatCount": 4,
            "groupCount": 2,
            "messageCount": 10,
            "accountName": "Test account",
            "apiHash": "DO_NOT_RETURN",
        },
    )
    monkeypatch.setattr(a30_tools, "_gmail_connected", lambda: True)
    monkeypatch.setattr(
        a30_tools,
        "_list_skills",
        lambda: {
            "count": 14,
            "registered_count": 2,
            "skills": [
                {"risk": "low"},
                {"risk": "restricted"},
                {"risk": "authorized_scope"},
            ],
        },
    )
    result = a30_tools.run("a30_get_integration_status", {})
    assert result["whatsapp_personal"]["connected"] is True
    assert result["telegram_personal"]["connected"] is False
    assert result["gmail_imap"]["connected"] is True
    assert result["skills"]["count"] == 14
    assert "DO_NOT_RETURN" not in str(result)


def test_main_brain_injects_live_a30_awareness_and_connector_rules(monkeypatch) -> None:
    monkeypatch.setattr(
        a30_tools,
        "awareness_context",
        lambda: {"whatsapp_personal": {"state": "connected"}, "skills": {"count": 14}},
    )
    prompt = brain._guard_prompt()
    assert "LIVE A30 INTEGRATION SNAPSHOT" in prompt
    assert '"count":14' in prompt
    assert "a30_search_whatsapp_messages" in prompt
    assert "a30_search_telegram_messages" in prompt
    assert "never ask the user to paste content" in prompt.lower()


def test_a30_watcher_publishes_deduplicated_metadata_only_events(monkeypatch) -> None:
    from collections import deque

    from ultron.core.events import EventType, get_event_bus, reset_event_bus

    monkeypatch.setattr(a30_tools, "_A30_SEEN_EVENT_IDS", set())
    monkeypatch.setattr(a30_tools, "_A30_RECENT_EVENTS", deque(maxlen=100))
    reset_event_bus()
    bus = get_event_bus()
    observed = []
    bus.subscribe(EventType.CHANNEL_MESSAGE_RECEIVED, observed.append)

    message = {
        "externalId": "wa-101",
        "threadId": "chat-1",
        "sender": "Ana",
        "body": "Mensagem privada completa",
        "timestamp": 123,
        "fromMe": False,
    }
    assert (
        a30_tools._ingest_bridge_batch("whatsapp_personal", [message], emit=False) == 0
    )
    assert (
        a30_tools._ingest_bridge_batch("whatsapp_personal", [message], emit=True) == 0
    )
    new_message = {**message, "externalId": "wa-102", "body": "Novo aviso"}
    assert (
        a30_tools._ingest_bridge_batch("whatsapp_personal", [new_message], emit=True)
        == 1
    )

    events = a30_tools.recent_a30_events()
    assert len(events) == 1
    assert events[0]["preview"] == "Novo aviso"
    assert len(observed) == 1
    assert observed[0].data["channel"] == "whatsapp_personal"
    assert "Mensagem privada completa" not in str(observed[0].data)
    reset_event_bus()


def test_legacy_a30_context_exposes_only_safe_connector_and_project_metadata(
    monkeypatch, tmp_path
) -> None:
    from pathlib import Path

    root = tmp_path / "agente_a30"
    root.mkdir()
    (root / "connectors_config.json").write_text(
        '{"customConnectors":[{"name":"Discord","kind":"discord","enabled":true,'
        '"pullEnabled":true,"sendSummaries":false,"url":"https://private.invalid",'
        '"authHeader":"SECRET_TOKEN","meta":{"password":"SECRET_PASSWORD"}}]}',
        encoding="utf-8",
    )
    (root / "project_memory.json").write_text(
        '{"activeProjectName":"A30","projectGoal":"Unified assistant",'
        '"architectureSummary":"Node plus Python","decisions":[{"tab":"skills",'
        '"summary":"Registry restored","timestamp":123}],"apiKey":"SECRET_API"}',
        encoding="utf-8",
    )
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    connectors = a30_tools._custom_connectors_metadata()
    memory = a30_tools._project_memory_summary()
    assert connectors == [
        {
            "name": "Discord",
            "kind": "discord",
            "enabled": True,
            "pull_enabled": True,
            "send_summaries": False,
            "last_synced_at": None,
            "has_error": False,
        }
    ]
    assert memory["active_project"] == "A30"
    assert memory["goal"] == "Unified assistant"
    assert memory["decisions"][0]["summary"] == "Registry restored"
    assert "SECRET" not in str(connectors) + str(memory)


def test_email_read_requests_are_preflighted_without_model_tool_calls() -> None:
    assert brain._is_email_read_request(
        "I don't have access to your email inbox, so list my messages."
    )
    assert brain._is_email_read_request(
        "Liste os últimos emails da minha caixa de entrada"
    )
    assert brain._is_email_read_request("Search Gmail for the latest invoice")
    assert not brain._is_email_read_request("Draft an email to finance")
    assert not brain._is_email_read_request("Tell me how email works")


def test_gmail_tools_search_and_read_full_indexed_message(
    monkeypatch, tmp_path
) -> None:
    import sqlite3

    db = tmp_path / "knowledge.db"
    conn = sqlite3.connect(db)
    conn.execute(
        """
        CREATE TABLE knowledge_chunks (
            doc_id TEXT, content TEXT, source TEXT, doc_type TEXT, title TEXT,
            author TEXT, timestamp TEXT, thread_id TEXT, url TEXT,
            deleted_at REAL, chunk_index INTEGER
        )
        """
    )
    conn.execute(
        "CREATE VIRTUAL TABLE knowledge_fts USING fts5(content, title, author)"
    )
    samples = [
        (
            "gmail:<invoice-1@example.com>",
            "A fatura venceu ontem e o pagamento está pendente.",
            "Fatura mensal de internet",
            "Billing <billing@example.com>",
            "2026-12-20T10:00:00+00:00",
            0,
        ),
        (
            "gmail:<invoice-1@example.com>",
            "O valor total é R$ 129,90. O vencimento atualizado é amanhã.",
            "Fatura mensal de internet",
            "Billing <billing@example.com>",
            "2026-12-20T10:00:00+00:00",
            1,
        ),
        (
            "gmail:<other-1@example.com>",
            "O documento de planejamento foi aprovado.",
            "Planejamento da equipe",
            "Ana <ana@example.com>",
            "2026-12-21T10:00:00+00:00",
            0,
        ),
    ]
    for doc_id, body, subject, author, date, chunk_index in samples:
        cur = conn.execute(
            """
            INSERT INTO knowledge_chunks
                (doc_id,content,source,doc_type,title,author,timestamp,thread_id,url,deleted_at,chunk_index)
            VALUES (?,?, 'gmail','email',?,?,?,'','',NULL,?)
            """,
            (doc_id, body, subject, author, date, chunk_index),
        )
        conn.execute(
            "INSERT INTO knowledge_fts(rowid,content,title,author) VALUES (?,?,?,?)",
            (cur.lastrowid, body, subject, author),
        )
    conn.commit()
    conn.close()

    def open_readonly():
        db_conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        db_conn.row_factory = sqlite3.Row
        return db_conn

    monkeypatch.setattr(a30_tools, "_open_knowledge_readonly", open_readonly)
    result = a30_tools.run(
        "gmail_search_emails",
        {"query": "subject:internet from:billing@example.com vencimento", "top_k": 5},
    )
    assert isinstance(result, dict), result
    assert result["count"] == 1
    assert result["total_matches"] == 1
    assert result["messages"][0]["doc_id"] == "gmail:<invoice-1@example.com>"

    full = a30_tools.run(
        "gmail_read_email", {"doc_id": "gmail:<invoice-1@example.com>"}
    )
    assert full["chunk_count"] == 2
    assert "R$ 129,90" in full["body"]
    assert "vencimento atualizado" in full["body"]


def test_gmail_query_parser_handles_common_gmail_operators() -> None:
    terms, filters, unsupported = a30_tools._parse_gmail_query(
        "from:finance@example.com subject:invoice after:2026/12/01 is:unread",
        {},
    )
    assert terms == []
    assert filters["from"] == "finance@example.com"
    assert filters["subject"] == "invoice"
    assert filters["after"] == "2026/12/01"
    assert any("is:unread" in item for item in unsupported)
    accent_terms, _, _ = a30_tools._parse_gmail_query("subject:Alerta segurança", {})
    assert accent_terms == ["seguranca"]
    quoted_terms, quoted_filters, _ = a30_tools._parse_gmail_query(
        'subject:"quarterly budget"', {}
    )
    assert quoted_terms == []
    assert quoted_filters["subject"] == "quarterly budget"


def test_gmail_read_tool_is_registered_and_guarded() -> None:
    names = {tool["function"]["name"] for tool in a30_tools.TOOLS}
    assert {"gmail_search_emails", "gmail_read_email"} <= names
    brain_names = {tool["function"]["name"] for tool in brain._all_tools()}
    assert {"gmail_search_emails", "gmail_read_email"} <= brain_names
    prompt = brain._guard_prompt()
    assert "gmail_read_email" in prompt
    assert "ler_email_gmail" in prompt
    assert brain._is_email_read_request(
        "Lamento, não tenho acesso à caixa de entrada para visualizar "
        "ou listar mensagens."
    )
    assert brain._is_email_read_request(
        "Mostre os últimos emails da minha caixa de entrada"
    )
    assert not brain._is_email_read_request("Envie um email para a equipe")
    assert brain._is_email_full_read_request("Leia o conteúdo integral do email")
    assert brain._is_email_full_read_request("Summarize the email")
    assert not brain._is_email_full_read_request("List my latest emails")
