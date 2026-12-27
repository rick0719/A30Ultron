"""HTTP contract tests for the A30 bridge routes."""

import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from ultron.server.a30_routes import router


class A30RouteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = FastAPI()
        self.app.include_router(router)
        self.client = AsyncClient(
            transport=ASGITransport(app=self.app),
            base_url="http://test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_all_api_routes_include_a30_router(self):
        from ultron.server.api_routes import include_all_routes

        app = FastAPI()
        include_all_routes(app)
        paths = {route.path for route in app.routes if hasattr(route, "path")}
        self.assertIn("/v1/a30/telemetry", paths)
        self.assertIn("/v1/a30/processes", paths)
        self.assertIn("/v1/a30/integrations", paths)
        self.assertIn("/v1/a30/context", paths)

    async def test_telemetry_route_returns_a30_payload(self):
        payload = {"status": "sucesso", "telemetria": {"cpu_uso_pct": 12.5}}
        with patch(
            "ultron.server.a30_routes._read_a30", new=AsyncMock(return_value=payload)
        ):
            response = await self.client.get("/v1/a30/telemetry")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["telemetria"]["cpu_uso_pct"], 12.5)

    async def test_process_limit_is_bounded(self):
        response = await self.client.get("/v1/a30/processes?limit=201")
        self.assertEqual(response.status_code, 422)

    async def test_process_route_forwards_limit(self):
        payload = {"processos": [{"pid": 1}]}
        with patch(
            "ultron.server.a30_routes._read_a30", new=AsyncMock(return_value=payload)
        ) as read:
            response = await self.client.get("/v1/a30/processes?limit=12")
        self.assertEqual(response.status_code, 200)
        read.assert_awaited_once_with("/processos", {"limite": 12})

    async def test_integrations_route_returns_sanitized_status(self):
        payload = {"gmail_imap": {"connected": True}, "skills": {"count": 14}}
        with patch("ultron.server.a30_tools.awareness_context", return_value=payload):
            response = await self.client.get("/v1/a30/integrations")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), payload)

    async def test_context_route_returns_consolidated_snapshot(self):
        payload = {"integrations": {}, "telemetry": {}, "skills": {"count": 14}}
        with patch("ultron.server.a30_tools._full_context", return_value=payload):
            response = await self.client.get("/v1/a30/context")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), payload)


if __name__ == "__main__":
    unittest.main()
