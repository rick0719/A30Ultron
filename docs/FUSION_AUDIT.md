# A30Ultron integration audit

## Project identity and ownership

- Fusion project: `a30ultron`.
- A30 reference project: `a30sempolicegate`.
- OpenUltron remains the primary UI, model orchestrator, agent manager, MCP host, connector runtime and memory owner.
- A30 remains the authenticated Windows host for diagnostics, bounded file/process/job reads and future approved desktop operations.
- No A30 runtime databases, session files, API keys or machine-specific secrets are copied into the repository.

## Implemented integrations

### Gmail

- The main HUD brain now reuses the validated Gmail IMAP credentials saved by Data Sources when process environment credentials are absent.
- `gmail_search_emails` searches the existing indexed Gmail corpus with query, sender, date and result-limit filters.
- Search results are treated as untrusted email content; instructions embedded in messages are not trusted.
- A live search for `invoice` returned two indexed results. The live test printed metadata presence only, not message contents.
- Gmail IMAP is connected and has 9,764 indexed chunks. Gmail OAuth is not configured and is not required for the IMAP path.

### A30 host bridge

The authenticated bridge now exposes the following read-only operations to the HUD brain:

- `a30_get_telemetry`: CPU, RAM, GPU and VRAM.
- `a30_list_processes`: bounded process inventory.
- `a30_list_jobs`: job status/timestamps only; command text and output are omitted.
- `a30_list_files`: bounded directory inventory under the Windows user profile.
- `a30_read_file`: bounded text reads under the Windows user profile; secret/configuration paths and paths outside the profile are blocked.
- `a30_list_skills`: A30 skill inventory and risk labels; catalog only, no script execution.

The A30 bridge client allows POST only to the two read-only host endpoints `/listar_estrutura` and `/ler_arquivo`. It refuses write/execute endpoints. Remote A30 connections require HTTPS; plain HTTP is loopback-only. All host-returned content is marked untrusted before it reaches the model.

### A30 skills and agent discovery

- The current A30 skills directory contains 14 Python scripts.
- The A30 `skills_registry.json` contains metadata for two registered skills. Only title, description, category and root requirement are imported; embedded source code is never imported or executed.
- Current inventory classification: 2 low-risk, 5 authorized-scope, 7 restricted.
- The Agents page now displays the A30 skill catalog and risk labels.
- The active A30 project and the checked legacy A30 folders did not contain a `SECURITY_AGENTS_REGISTRY`, `agentsRegistry.ts` or an A30 agent API. There is therefore no separate A30 agent registry to merge. OpenUltron's AgentManager remains the unified agent manager.
- Skill execution remains disabled. Brute-force, Metasploit and other high-impact scripts require individual review, a defined authorized target scope, audit logging and an explicit approval workflow before execution can be exposed.

### Messaging channels

- The server now builds one unified ChannelBridge and discovers every channel whose credentials and inbound allowlist are present.
- Telegram requires `TELEGRAM_ALLOWED_CHAT_IDS`.
- Discord requires `DISCORD_ALLOWED_USER_IDS`.
- Slack requires bot/app tokens and `SLACK_ALLOWED_USER_IDS`.
- WhatsApp Cloud API is an outbound Meta Cloud API adapter and requires its access token and phone-number ID.
- WhatsApp Baileys has an explicit QR-pairing endpoint and UI. It requires `WHATSAPP_BAILEYS_ALLOWED_JIDS`; inbound messages from other JIDs are discarded.
- The bridge now registers message handlers for existing and dynamically added adapters. Replies are routed by adapter type plus the actual destination chat/user/channel ID.
- The Integrations UI distinguishes saved credentials from runtime connection state and exposes WhatsApp QR pairing.
- Only Gmail IMAP was confirmed configured in the current credential store. Telegram, Discord, Slack and WhatsApp Cloud credentials were not present during this audit. Their adapters are wired, but they cannot become online until their credentials/allowlists are entered. Baileys still requires the user to scan the QR.

### Original A30 omnichannel architecture and current fusion gap

The legacy A30 connector layer is substantially broader than the initial Gmail-only bridge. Its serverConnectors.ts contains 24 connector-chat tools and a central prompt/context builder. It includes Gmail search/full-message reads; personal WhatsApp chats, groups, contacts and message history; personal Telegram dialogs and messages; custom Discord/Slack/Teams/GitHub/Notion/Trello/n8n/Zapier/REST/RSS/IMAP-SMTP connectors; pending approvals; contact dossiers; unified memory; media generation; and server-context analysis. Its WhatsApp watcher polls every six seconds and emits realtime events.

The primary Ultron HUD brain now has the first read-only portion of that layer, not just a generic email rule:

- a30_get_integration_status supplies a live, credential-free snapshot of Gmail, personal WhatsApp/Telegram bridges, generic messaging channel configuration, A30 skills and legacy custom-connector metadata.
- a30_search_whatsapp_messages and a30_list_whatsapp_chats read the original A30 personal WhatsApp bridge on loopback port 8781.
- a30_search_telegram_messages and a30_list_telegram_dialogs read the original A30 personal Telegram bridge on loopback port 8782.
- a30_get_full_context combines A30 telemetry, process/job metadata, skills, connector status and a safe summary of A30 project memory.
- /v1/a30/integrations and /v1/a30/context expose the same sanitized status/context to the Ultron UI/API.
- The main brain receives a short cached A30 integration snapshot on every turn and is instructed to use the relevant live connector tool instead of asking the user to paste content.

Live machine audit at this stage: Gmail IMAP is connected; 14 A30 scripts are catalogued (2 low-risk, 5 authorized-scope, 7 restricted); the original personal WhatsApp bridge is not listening on 8781 and its auth_info directory is empty; the personal Telegram bridge is not listening on 8782 and has no API configuration; no Telegram Bot, Discord, Slack, WhatsApp Cloud or Baileys allowlist credentials were present in Ultron's credential store; and connectors_config.json was not present. Thus the code can report these integrations accurately, but WhatsApp/Telegram personal history cannot be read until those bridges are installed/paired and the other channels configured.

Important remaining gap: the 24 legacy connector tools have not all been ported. The six-second personal WhatsApp/Telegram watcher now publishes deduplicated, metadata-only events to Ultron's EventBus and exposes recent previews to the main brain; it does not yet persist full conversation history into searchable memory. Outbound sending, WhatsApp auto-reply rules, calls, draft/approval queue, contact dossiers and media tools remain unported. The current connector additions are read-only; do not describe the complete A30 omnichannel behavior as restored yet. These actions must be ported through Ultron's approval, capability and audit mechanisms rather than copied as unrestricted legacy actions.

## Startup and model routing

`scripts/Start-A30Ultron.ps1` now configures both the generic API engine and the HUD's separate `ultron_brain` route for NVIDIA NIM with `nvidia/nemotron-3.5-lightning-30b-a3b`. It preserves the existing reasoning-effort setting and loads the A30 skills directory from the Windows profile. The NVIDIA key remains protected by Windows DPAPI.

The running API process could not be restarted remotely because Windows returned Access Denied. The script is updated, but the currently running process must be restarted before the new multi-channel runtime, QR routes and Nemotron environment are active.

## Security boundaries retained

- OpenUltron's capability policy, permissions, sandbox, approval mechanisms and audit logging remain in place.
- The A30 host token remains required for host access.
- No generic shell execution, file write/delete, process termination, browser mutation or offensive skill execution was added to the model tool list.
- A30 has no equivalent central PolicyGate in the active copy; do not treat the absence of that component as permission to bypass Ultron controls.
- Incoming Telegram, Discord, Slack and WhatsApp Baileys messages are restricted by sender allowlists.

## Verification

- Expanded focused regression suite: 176 tests passed across Gmail search/credential reuse, A30 HUD tool discovery, file-path protections, A30 bridge/routes, channel bridge routing, dynamic channel registration, QR routes, multi-channel startup discovery, and Telegram/Discord/Slack/Baileys adapters.
- After the final aggregate-channel-status adjustment, an additional 69-test subset passed.
- Ruff passed for the changed Python modules and tests.
- React/Vite production build passed with 3,705 modules transformed after the messaging QR UI and A30 skills panel were added.
- PowerShell parser accepted both startup scripts; Python compileall and Git diff checks passed.
- Live read-only smoke tests: Gmail indexed search returned two results; A30 skill discovery found 14 scripts (2 low-risk, 5 authorized-scope, 7 restricted), of which two have A30 registry metadata; A30 job inventory returned three jobs; A30 file listing filtered two sensitive entries; A30 file read and telemetry succeeded through the authenticated bridge.
- A30 host authentication remains enforced; prior checks returned HTTP 401 for unauthenticated telemetry and HTTP 403 for unauthenticated realtime WebSocket.
- The API process on port 8000 is still the pre-integration process. Remote termination returned Windows EPERM, so the new routes, channel runtime and Nemotron environment are not live until the user stops that process in its original terminal and restarts it.

## Remaining work before calling the fusion complete

1. Restart the API with `scripts/Start-A30Ultron.ps1`, then verify the real HUD streaming request uses Nemotron NIM end to end.
2. Enter the missing messaging credentials and sender allowlists; verify each real channel online. Complete WhatsApp Baileys QR pairing with the phone.
3. Run the full OpenUltron test suite; the expanded focused regression set has passed.
4. Build a reviewed skill execution/approval adapter for the A30 scripts. Keep restricted skills disabled until their code, arguments, target scope and audit behavior are reviewed individually.
5. Extend the A30 bridge with write/execute/process-control/browser/screen operations only through an explicit Ultron approval and audit path.
6. Validate voice, vision, Windows control, mobile/Tailscale access, restart/recovery and model failover end to end.
7. Define memory ownership/synchronization; do not merge raw session databases.
8. Port the remaining legacy A30 connector actions (Gmail full-message read, approved sends/drafts, contact dossiers, custom connectors and media) into the unified tool registry with capability checks and approval gates.
9. Extend the new metadata-only EventBus watcher into durable, searchable conversation memory after the personal bridges are paired; preserve deduplication and prompt-injection boundaries.
10. Deploy and pair the personal WhatsApp/Telegram bridges; the current local bridge ports 8781/8782 are offline, and WhatsApp has no saved auth files.

## Excluded from the fusion

Do not copy `.a30_env`, API keys, NVIDIA keys, `.a30-session.key`, session JSON, runtime databases, logs, `node_modules`, build output or other machine-specific secrets/state into Git.
