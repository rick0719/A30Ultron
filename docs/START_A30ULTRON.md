# A30Ultron startup and integrations

## Start

1. Configure the NVIDIA key once, in PowerShell:

   `powershell -ExecutionPolicy Bypass -File .\scripts\Set-NvidiaKey.ps1`

   The key is stored with Windows DPAPI under the current Windows account in the ignored `secrets` folder. It is not written into Git, `.a30_env` or project config.

2. Make sure the A30 host is running on port 8010. The launcher loads its host token from the user's `.a30_env`.

3. From `C:\Users\snop0\a30ultron`, start the fused project:

   `powershell -ExecutionPolicy Bypass -File .\scripts\Start-A30Ultron.ps1`

The startup script launches Vite on port 5173 and the Ultron API on port 8000. Both the generic engine and the HUD's `ultron_brain` route are configured for NVIDIA NIM with `nvidia/nemotron-3.5-lightning-30b-a3b`. The reasoning-effort setting is unchanged. The API binds to loopback; Vite proxies API requests from the Tailscale/mobile browser.

## Gmail

Gmail IMAP connected in Data Sources is reused by the main chat brain. You do not need to paste email excerpts or duplicate the IMAP password in `cloud-keys.env`.

The main chat follows the original A30 two-step workflow: `gmail_search_emails` searches the indexed mailbox by text, sender, subject and date; `gmail_read_email` retrieves the complete indexed message body for a selected result. Mailbox-reading requests are preflighted in the application layer, so they still work when the local fallback model cannot emit tool calls. Both operations are read-only and never send, delete or modify mail.

The sync counter distinguishes source messages from text chunks; chunk count is not the number of emails. The IMAP index covers INBOX and does not retain Gmail read/unread labels, so `is:unread` is reported as an unsupported filter rather than guessed.

## Messaging integrations

Open **Integrações → Mensagens e canais**.

- WhatsApp Cloud: save Meta access token and phone-number ID. This adapter is for outbound Cloud API messages.
- Telegram: save bot token and your authorized Chat ID(s).
- Discord: save bot token and authorized user ID(s).
- Slack: save bot token, app token and authorized user ID(s).
- WhatsApp pessoal: enter the phone numbers/JIDs allowed to message the agent, then choose **Gerar QR Code**. In WhatsApp, open **Aparelhos conectados → Conectar aparelho** and scan the QR shown by Ultron.

Telegram, Discord, Slack and Meta Cloud adapters are initialized on backend startup after credentials are saved. Restart the backend after changing those credentials. Incoming-message allowlists are required; without an allowlist, incoming messages are discarded. WhatsApp Baileys pairing is started from the QR card and does not require a backend restart after saving the allowlist.

The credential store never returns saved secret values to the browser. The UI reports saved credentials separately from the actual runtime state.

## A30 skills and host tools

The Agents page includes the A30 skill catalog and risk classifications. The chat can read live A30 telemetry, process inventory, job metadata, safe files under the Windows user profile and the A30 skill catalog. Secret/configuration paths and all A30 write/execute endpoints remain blocked from these read-only tools.

The 14 discovered Python skills are catalogued, not executed. Restricted security skills remain disabled until their code, target scope and approval/audit path are reviewed.

### Original A30 omnichannel layer

The main Ultron brain also receives a cached A30 integration snapshot on every turn. It can use dedicated read-only tools for personal WhatsApp history/chats (legacy A30 bridge on port 8781), personal Telegram history/dialogs (port 8782), Gmail search, A30 skills, process/job/telemetry and a consolidated A30 context. The API exposes sanitized snapshots at:

- GET /v1/a30/integrations
- GET /v1/a30/context

A six-second background watcher starts with the API. It polls the original A30 WhatsApp/Telegram bridges, baselines existing messages on first connection, deduplicates new incoming messages and publishes metadata-only previews to Ultron's EventBus. Full message bodies are retrieved only on demand through the corresponding read tool.

Important: the WhatsApp Baileys QR card under Ultron messaging is a separate adapter from the legacy A30 personal bridge on port 8781. The A30 bridge is currently offline and has no saved WhatsApp auth files; the Telegram personal bridge on port 8782 is also offline and still needs its API ID/hash and login. Pairing/configuration of these legacy personal bridges is not yet completed. The broader legacy A30 connector actions (auto-replies, sending, contact dossiers, custom connector actions and media) are still being ported through Ultron's approval/audit controls.

## Updating an already running instance

Do not launch a second API on port 8000. Press `Ctrl+C` in the existing API terminal, wait for it to exit, then run the Start command above again. This reloads the new Gmail, A30, channel and Nemotron integrations.

## Stop

Press `Ctrl+C` in the API window and close the UI window.

See `docs/FUSION_AUDIT.md` for the integration inventory, validation status and remaining work.
