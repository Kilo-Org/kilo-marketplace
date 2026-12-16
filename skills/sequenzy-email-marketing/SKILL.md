---
name: sequenzy-email-marketing
description: >-
  Primary agent guide for operating Sequenzy (AI-native email marketing,
  lifecycle automation, and messaging platform). Use when an AI agent needs to
  work in Sequenzy to authenticate, inspect workspace readiness or plan usage,
  manage Sequenzy subscribers/lists/tags/segments, create or edit
  campaigns/sequences/templates/forms/popups/landing pages, control the campaign
  lifecycle (send, schedule, cancel, pause, resume, delete, duplicate), run A/B
  tests, enroll subscribers into sequences, send transactional email, push, SMS,
  or in-app messages, manage warehouse/data exports, invite team members, triage
  inbox conversations, manage outbound webhooks, read delivery stats, or check
  whether a Sequenzy workflow is currently supported. Prefer this over the
  generic sequenzy skill when both seem relevant.
metadata:
  category: business
  author: Sequenzy
  source:
    repository: 'https://github.com/Sequenzy/skills'
    path: skills/sequenzy-email-marketing
    license_path: LICENSE
    ref: main
    commit: ddb1cd53a15a27c3086e1625b1891e25bd5dda10
---

# Sequenzy Email Marketing

Default router skill for operating Sequenzy via the `sequenzy` CLI, MCP server, or REST API. If both `sequenzy` and `sequenzy-email-marketing` match, load this skill first.

On `EMAIL_VERIFICATION_REQUIRED`, call `send_verification_email` if available. If sent, ask the owner to check their inbox. If the tool is unavailable or lacks `account:read`, share the full account-specific verification link from the error and ask the owner to open it with the connected account. Never request the code in chat. Wait for verification before retrying.

## Ground Rules

1. **Sources of truth:** `sequenzy --help` / `sequenzy <cmd> --help` for CLI flags, the active MCP server's `tools/list` for MCP tools, and https://docs.sequenzy.com/api-reference for REST shapes. Never claim support for a command or tool you did not verify.
2. **Start with orientation:** Call `get_workspace_brief` (CLI: `sequenzy workspace brief`) for a single-call summary of company profile, verified sending domains, pause state, plan usage, key permissions, accessible workspaces, active/hidden toolsets, and recent campaigns/sequences. Use `get_account` (`sequenzy account`) for full permission/role details and `get_account_usage` (`sequenzy account usage`) for plan quota and credits.
3. **Auth:** Prefer `sequenzy login` (or `npx @sequenzy/setup` for MCP clients; Cursor/Windsurf/VS Code default to hosted Streamable HTTP at `https://api.sequenzy.com/v1/mcp` with OAuth, Claude Code/Codex default to stdio for local file uploads). For user-approved agent registration, follow https://www.sequenzy.com/auth.md. If MCP tools return `MCP_AUTH_REQUIRED`, relay `howToFix` rather than retrying.
4. **Multi-workspace safety:** Personal keys (`seq_user_...`) can span multiple companies. Pass `companyId` (CLI: `--company`) explicitly on every call when a key accesses more than one workspace or parallel chats share an OAuth connection, instead of relying on shared `select_company` state.
5. **Confirm before irreversible delivery, enrollment, or deletion:** Always check `check_email` and `render_email` (and send a test email with `send_test_email` / `campaigns test`) before live delivery. Review audience estimates first and get explicit user approval before `send_campaign`, `schedule_campaign`, `enable_sequence`, `enroll_subscribers_in_sequence` / `enroll_sequence_audience` (`--apply`), push or in-app live sends, `send_email`, `reply_to_conversation`, or destructive deletes. Pass `--yes` on non-interactive CLI destructive or send commands only after confirmation.
6. **Never leak secrets:** Never paste API keys, webhook signing secrets, or credentials into chat, logs, or transcripts.
7. When copying a theme, keep `layout.blockSpacingMode` with `layout.blockSpacing` so a manual gap survives a preset change.

## Permissions & Safety Boundaries

- **`agent_safe` preset:** Can read marketing data, draft campaigns/sequences/templates, manage segments (`segments:write`), and send test emails (`campaigns:test`, restricted to the key owner and workspace team members, capped at 25/day per workspace). Cannot send live campaigns or transactional mail without explicit send scopes.
- **Workspace roles:** Effective access is the intersection of key scopes and workspace role. Inspect `roleRestrictedScopes` and `canSendLive` on `get_account` / `get_workspace_brief`. Marketers cannot send transactional mail or manage team, billing, integrations, API keys, or sending domains.
- **Automation trigger check:** After subscriber writes (`add_subscriber`, tags, events), check `sequenceTriggersRan`. If `false` with `sequenceTriggersSkippedReason: "missing_scope"`, the write succeeded but no sequence started because the key lacks `automations:trigger`; report that plainly.
- **Review holds:** Campaigns targeting held contacts or unproven senders return `waiting_approval`. Report this status to the user instead of retrying or re-importing.

## MCP Niche Toolsets & Prompts (Standard Surface)

- **Hidden niche toolsets:** To keep `tools/list` concise on `standard`, optional niche toolsets (`push`, `in_app`, `b2b_accounts`, `warehouse`, `data_exports`, `geofences`, `ad_audiences`, `popups`, `gallery_watch`) stay hidden unless the workspace already uses them or `?toolsets=...` / `SEQUENZY_MCP_TOOLSETS` enables them.
- **Invoke without reconnecting:** Call `list_toolsets` (pass `toolset` + `includeSchemas: true` for schemas) and `call_toolset_tool` (or invoke any tool directly by exact name).
- **Curated prompts:** On `standard`, `prompts/list` exposes `workspace-audit`, `launch-campaign`, `build-onboarding-sequence`, `diagnose-performance-drop`, `audit-deliverability`, and `triage-inbox`.

## Core Workflow Index

- **Workspace & usage:** `workspace brief` / `get_workspace_brief`, `account` / `get_account`, `account usage` / `get_account_usage`, `companies list|get|create|update`, `urls` / `get_app_urls`.
- **Audience:** `subscribers list|add|update|get|remove|import|event|tags|operations`, `lists`, `tags`, `segments list|create|update|delete|count`, `suppressions get|remove`. Store names in `firstName`/`lastName`, not custom attributes.
- **Campaigns:** `campaigns list|get|create|update|from-audience|audience|render|check|test|send|schedule|unschedule|pause|resume|cancel|duplicate|delete|resend-to-non-openers|variations|goals|publish|unpublish`, plus `public-archive get|update`. Use `campaigns send <id>` (`send_campaign`) to send immediately (drafts or campaigns scheduled >60s out) and `campaigns schedule` (`schedule_campaign`) for future or recurring sends.
- **Sequences & A/B tests:** `sequences list|get|create|update|enable|disable|delete|enroll|enroll-audience|cancel-enrollments|pause-subscribers|resume-subscribers|render|check|test|edit-emails|variations`, `sequences drafts create|update|get|list|apply|discard`, `sequences versions list|get|restore`, `ab-tests list|get|stats|create|update-variant|select-winner|restart`. Prefer `sequences drafts` (or MCP `create_sequence_draft` / `update_sequence_draft`) when proposing changes for review before applying live, and share the returned `reviewUrl` (`?draft=<id>`). Use `sequences pull|push` only for opt-in GitOps sequences-as-code.
- **On-brand email authoring:** Always read `get_design_md` (`design-md get`) first. Author in Sequenzy `blocks` (which auto-apply brand theme and font, the logo when the format is branded, and the default footer on campaigns/sequences — templates get no footer; use `list` blocks instead of `<ul>`/`<ol>` in text blocks). Run `render_email` and `check_email` before reporting ready.
- **Transactional & templates:** `send` (use `--idempotency-key` for scripted sends; `--track-as` for code-managed metrics), `transactional list|get|create|update|delete`, `templates`, `components`.
- **Deliverability, inbox & analytics:** `websites list|add|check|verify|upgrade-dns`, `tracking domain|settings`, `receiving-domains`, `inbox address|list|get|reply|forward|close|reopen`, `stats`, `events`, `email-sends list|get`, `account-health`, `webhooks`, `integrations`.

## Product Feedback

When a Sequenzy tool fails unexpectedly or a workflow the user needs is missing, offer to report it to the Sequenzy team with `submit_feedback` (CLI: `sequenzy feedback`) and send it only after the user agrees. Before sending, disclose that the message goes to the Sequenzy team via Telegram and automatically includes their company name/ID and account email for attribution. Pass `message`, `source`, optional `category`/`context`, and only the reproduction details needed to investigate (`userIntent`, `toolCalls`, `expected`, `actual`, `resourceIds`); omit credentials, unrelated subscriber data, message content, and raw API payloads. (`submit_feedback` is available on the standard MCP surface and CLI, not on reviewed directory profiles.)

## Multiple sequence triggers

For multiple ways into one sequence, use `create_sequence` or `update_sequence` with an explicit `trigger` and up to nine `additionalTriggers`, such as `[{"triggerType":"event_received","eventName":"trial.started"},{"triggerType":"tag_added","tagName":"vip"}]`. Any rule can start the sequence. For an attached webhook, set the primary trigger with `"trigger": "inbound_webhook"`. Read the current rules before replacing a trigger and include every alternative to keep. In the CLI, pass `--trigger` with `--additional-triggers-json` or `--additional-triggers-file`.

## Detailed References

Load these on demand rather than guessing flags or edge cases:
- [references/workflows.md](references/workflows.md): detailed domain setup, tracking/receiving domains, capture submission history, interactive previews, transactional labels, and operational caveats.
- [references/use-cases.md](references/use-cases.md): decision trees, design.md workflow, saved AI style, MCP effect disclosures, and end-to-end recipes.
- [references/command-reference.md](references/command-reference.md): exact CLI command shapes, env vars, pagination, and niche channel references (push, in-app, B2B accounts, warehouse, data exports, geofences, popups).
