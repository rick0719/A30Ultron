"""Tests for the A30 read-only bridge (stdlib unittest only)."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from ultron.tools.a30_bridge import (
    A30BridgeClient,
    A30BridgeError,
    A30ListProcessesTool,
)


class A30BridgeTests(unittest.TestCase):
    def test_client_requires_token(self):
        with (
            TemporaryDirectory() as temp_dir,
            patch.object(Path, "home", return_value=Path(temp_dir)),
            patch.dict(os.environ, {}, clear=True),
        ):
            with self.assertRaisesRegex(A30BridgeError, "not configured"):
                A30BridgeClient(base_url="http://127.0.0.1:8010")

    def test_client_reads_token_from_private_env_file(self):
        with TemporaryDirectory() as temp_dir:
            home = Path(temp_dir)
            (home / ".a30_env").write_text(
                'A30_AUTH_TOKEN="unit-test-token"\n', encoding="utf-8"
            )
            with (
                patch.object(Path, "home", return_value=home),
                patch.dict(os.environ, {}, clear=True),
            ):
                client = A30BridgeClient()
            self.assertEqual(client.token, "unit-test-token")
            self.assertEqual(client.base_url, "http://127.0.0.1:8010")

    def test_client_rejects_remote_plain_http(self):
        with self.assertRaisesRegex(A30BridgeError, "require HTTPS"):
            A30BridgeClient(base_url="http://192.168.1.10:8000", token="test")

    def test_client_sends_bearer_and_returns_json(self):
        captured = {}

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {"status": "sucesso", "telemetria": {"ram_usada_pct": 42}}

        def fake_get(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return Response()

        with patch.object(httpx, "get", side_effect=fake_get):
            result = A30BridgeClient(
                base_url="http://127.0.0.1:8000", token="secret"
            ).get_json("/telemetria")
        self.assertEqual(result["telemetria"]["ram_usada_pct"], 42)
        self.assertEqual(captured["headers"]["Authorization"], "Bearer secret")
        self.assertFalse(captured["follow_redirects"])

    def test_a30_tools_register_with_ultron(self):
        import ultron.tools.a30_bridge as a30_bridge
        from ultron.core.registry import ToolRegistry

        # The autouse fixture clears registries, while Python keeps modules cached.
        # Re-apply the decorators without reloading classes used by other tests.
        ToolRegistry.register("a30_get_telemetry")(a30_bridge.A30TelemetryTool)
        ToolRegistry.register("a30_list_processes")(a30_bridge.A30ListProcessesTool)
        self.assertTrue(ToolRegistry.contains("a30_get_telemetry"))
        self.assertTrue(ToolRegistry.contains("a30_list_processes"))

    def test_post_json_allows_only_read_only_endpoints(self):
        captured = {}

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {"status": "sucesso", "conteudo": "safe"}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return Response()

        client = A30BridgeClient(base_url="http://127.0.0.1:8010", token="secret")
        with patch.object(httpx, "post", side_effect=fake_post):
            result = client.post_json("/ler_arquivo", {"caminho": "C:/safe.txt"})
        self.assertEqual(result["conteudo"], "safe")
        self.assertEqual(captured["json"], {"caminho": "C:/safe.txt"})
        self.assertEqual(captured["headers"]["Authorization"], "Bearer secret")

        with self.assertRaisesRegex(A30BridgeError, "not approved"):
            client.post_json("/escrever_arquivo", {"caminho": "C:/safe.txt"})

    def test_process_limit_is_validated_before_network(self):
        with patch.dict(os.environ, {"A30_AUTH_TOKEN": "secret"}):
            result = A30ListProcessesTool().execute(limit=201)
        self.assertFalse(result.success)
        self.assertIn("between 1 and 200", result.content)


if __name__ == "__main__":
    unittest.main()
