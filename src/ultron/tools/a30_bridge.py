"""Read-only bridge from OpenUltron tools to the A30 host API."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from ultron.core.registry import ToolRegistry
from ultron.core.types import ToolResult
from ultron.tools._stubs import BaseTool, ToolSpec


class A30BridgeError(RuntimeError):
    """Raised when the A30 host cannot be reached safely."""


class A30BridgeClient:
    """Small authenticated client for read-only A30 host endpoints."""

    def __init__(self, base_url: str | None = None, token: str | None = None) -> None:
        self.base_url = (
            base_url or os.getenv("A30_HOST_URL", "http://127.0.0.1:8010")
        ).rstrip("/")
        self.token = token if token is not None else os.getenv("A30_AUTH_TOKEN", "")
        if not self.token:
            env_file = Path.home() / ".a30_env"
            if env_file.is_file():
                for line in env_file.read_text(
                    encoding="utf-8", errors="ignore"
                ).splitlines():
                    if line.strip().startswith("A30_AUTH_TOKEN="):
                        self.token = line.split("=", 1)[1].strip().strip('"').strip("'")
                        break
        parsed = urlparse(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise A30BridgeError("A30_HOST_URL must be an absolute HTTP(S) URL.")
        if parsed.scheme == "http" and parsed.hostname not in {
            "127.0.0.1",
            "localhost",
            "::1",
        }:
            raise A30BridgeError(
                "A30 remote connections require HTTPS; HTTP is loopback-only."
            )
        if not self.token:
            raise A30BridgeError(
                "A30_AUTH_TOKEN is not configured; refusing an "
                "unauthenticated connection."
            )

    def _validate_endpoint(self, endpoint: str) -> None:
        if not endpoint.startswith("/") or ".." in endpoint:
            raise A30BridgeError("Invalid A30 API endpoint.")

    def get_json(self, endpoint: str, *, params: dict[str, Any] | None = None) -> Any:
        self._validate_endpoint(endpoint)
        try:
            response = httpx.get(
                f"{self.base_url}{endpoint}",
                headers={"Authorization": f"Bearer {self.token}"},
                params=params,
                timeout=20.0,
                follow_redirects=False,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            raise A30BridgeError(
                f"A30 returned HTTP {exc.response.status_code}."
            ) from exc
        except httpx.HTTPError as exc:
            raise A30BridgeError(
                f"A30 connection failed ({type(exc).__name__})."
            ) from exc
        except ValueError as exc:
            raise A30BridgeError("A30 returned invalid JSON.") from exc

    def post_json(self, endpoint: str, body: dict[str, Any]) -> Any:
        """POST only to fixed, read-only A30 endpoints selected by trusted callers."""
        self._validate_endpoint(endpoint)
        if endpoint not in {"/listar_estrutura", "/ler_arquivo"}:
            raise A30BridgeError(
                "This A30 POST endpoint is not approved for read-only access."
            )
        try:
            response = httpx.post(
                f"{self.base_url}{endpoint}",
                headers={"Authorization": f"Bearer {self.token}"},
                json=body,
                timeout=20.0,
                follow_redirects=False,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            raise A30BridgeError(
                f"A30 returned HTTP {exc.response.status_code}."
            ) from exc
        except httpx.HTTPError as exc:
            raise A30BridgeError(
                f"A30 connection failed ({type(exc).__name__})."
            ) from exc
        except ValueError as exc:
            raise A30BridgeError("A30 returned invalid JSON.") from exc


def _run_read(
    tool_name: str, endpoint: str, params: dict[str, Any] | None = None
) -> ToolResult:
    try:
        data = A30BridgeClient().get_json(endpoint, params=params)
        import json

        return ToolResult(
            tool_name=tool_name,
            content=json.dumps(data, ensure_ascii=False, default=str),
            success=True,
        )
    except A30BridgeError as exc:
        return ToolResult(tool_name=tool_name, content=str(exc), success=False)


@ToolRegistry.register("a30_get_telemetry")
class A30TelemetryTool(BaseTool):
    """Read CPU, RAM, GPU and host telemetry from the A30 engine."""

    tool_id = "a30_get_telemetry"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name=self.tool_id,
            description=(
                "Read current CPU, RAM, GPU and temperature telemetry "
                "from the connected A30 host. Read-only."
            ),
            parameters={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            category="system",
            timeout_seconds=12.0,
        )

    def execute(self, **params: Any) -> ToolResult:
        return _run_read(self.tool_id, "/telemetria")


@ToolRegistry.register("a30_list_processes")
class A30ListProcessesTool(BaseTool):
    """List running host processes through the A30 engine."""

    tool_id = "a30_list_processes"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name=self.tool_id,
            description=(
                "List running processes from A30. Read-only; does not "
                "terminate or modify processes."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 200,
                        "default": 80,
                    }
                },
                "additionalProperties": False,
            },
            category="system",
            timeout_seconds=12.0,
        )

    def execute(self, **params: Any) -> ToolResult:
        try:
            limit = int(params.get("limit", 80))
        except (TypeError, ValueError):
            return ToolResult(
                tool_name=self.tool_id,
                content="limit must be an integer.",
                success=False,
            )
        if not 1 <= limit <= 200:
            return ToolResult(
                tool_name=self.tool_id,
                content="limit must be between 1 and 200.",
                success=False,
            )
        return _run_read(self.tool_id, "/processos", {"limite": limit})


__all__ = [
    "A30BridgeClient",
    "A30BridgeError",
    "A30TelemetryTool",
    "A30ListProcessesTool",
]
