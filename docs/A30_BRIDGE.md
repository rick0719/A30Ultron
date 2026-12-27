# A30 bridge (initial integration)

OpenUltron exposes two A30 host tools through its existing ToolRegistry/MCP path:

- a30_get_telemetry — reads /telemetria.
- a30_list_processes — reads /processos (limit 1–200).

Both are read-only. No command execution, file mutation, process termination, browser action, or job-control endpoint is exposed by this initial adapter.

## Configuration

Set these variables in the environment of the OpenUltron server process:

- A30_HOST_URL: A30 API base URL. Defaults to http://127.0.0.1:8010.
- A30_AUTH_TOKEN: value configured as A30_AUTH_TOKEN in the A30 host process. If not exported in the OpenUltron process, the bridge reads only this key from the user's .a30_env file.

Loopback HTTP is accepted. Remote A30 endpoints must use HTTPS. The bridge refuses to connect when the token is absent; it never silently falls back to unauthenticated requests.

Restart OpenUltron after changing environment variables. The A30 host must also be restarted after changing its own token.

## Current integration boundary

The A30 frontend and host remain independent. OpenUltron remains the primary UI/orchestrator. This adapter is the first vertical slice proving tool discovery, authentication, HTTP transport, and read-only telemetry/process visibility. Mutating A30 APIs are intentionally not wired until the request/approval/audit flow has been mapped and tested end to end.
