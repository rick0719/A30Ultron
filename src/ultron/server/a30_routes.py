"""Read-only API routes exposing the connected A30 host to the Ultron UI."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from ultron.tools.a30_bridge import A30BridgeClient, A30BridgeError

router = APIRouter(prefix="/v1/a30", tags=["a30"])


async def _read_a30(endpoint: str, params: dict[str, Any] | None = None) -> Any:
    try:
        client = A30BridgeClient()
        return await asyncio.to_thread(client.get_json, endpoint, params=params)
    except A30BridgeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/telemetry")
async def get_a30_telemetry() -> Any:
    """Return live CPU/RAM/GPU/temperature data from A30."""
    return await _read_a30("/telemetria")


@router.get("/processes")
async def get_a30_processes(limit: int = Query(default=80, ge=1, le=200)) -> Any:
    """Return a bounded, read-only process list from A30."""
    return await _read_a30("/processos", {"limite": limit})


@router.get("/jobs")
async def get_a30_jobs(limit: int = Query(default=20, ge=1, le=50)) -> Any:
    """Return recent A30 job metadata without command text or output."""
    data = await _read_a30("/jobs", {"limite": limit})
    jobs = [
        {
            key: job.get(key)
            for key in (
                "id",
                "status",
                "created_at",
                "started_at",
                "finished_at",
                "exit_code",
                "tentativas",
            )
        }
        for job in data.get("jobs", [])
    ]
    return {"count": len(jobs), "jobs": jobs}


@router.get("/skills")
async def get_a30_skills() -> Any:
    """Return the A30 skill catalog and risk labels; never execute a skill."""
    from ultron.server.a30_tools import _list_skills

    return _list_skills()


@router.get("/integrations")
async def get_a30_integration_status() -> Any:
    """Return live A30 bridge and channel status without credentials."""
    from ultron.server.a30_tools import awareness_context

    return await asyncio.to_thread(awareness_context)


@router.get("/context")
async def get_a30_full_context() -> Any:
    """Return a consolidated, read-only A30/Ultron operational snapshot."""
    from ultron.server.a30_tools import _full_context

    return await asyncio.to_thread(_full_context)


def _start_a30_watchers() -> None:
    from ultron.server.a30_tools import start_watchers

    start_watchers()


def _stop_a30_watchers() -> None:
    from ultron.server.a30_tools import stop_watchers

    stop_watchers()


router.add_event_handler("startup", _start_a30_watchers)
router.add_event_handler("shutdown", _stop_a30_watchers)


__all__ = ["router"]
