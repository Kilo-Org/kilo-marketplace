---
name: sequenzy-email-marketing
description: >-
  Primary agent guide for operating Sequenzy as an AI-native email marketing
  tool. Use when an AI agent needs to authenticate, inspect identity or
  workspace readiness, manage subscribers, create or edit
  campaigns/sequences/templates, control the campaign lifecycle (send, schedule,
  cancel, pause, resume, delete, duplicate), run campaign A/B tests, mutate
  lists/tags/segments, enroll subscribers into sequences, invite team members,
  triage and reply to inbox conversations, manage outbound webhooks, generate
  draft email content, send transactional email, read delivery stats or plan
  usage, or decide whether a requested Sequenzy email-marketing workflow is
  currently supported. Prefer this over the generic sequenzy skill when both
  seem relevant.
metadata:
  category: business
  author: Sequenzy
  source:
    repository: 'https://github.com/Sequenzy/skills'
    path: skills/sequenzy-email-marketing
    ref: main
    license_path: LICENSE
    commit: ce864e568579db0f5169c4de70431c61fcfac75a
---

# Sequenzy Email Marketing

Default router skill for operating Sequenzy via the `sequenzy` CLI, MCP server, or REST API. If both `sequenzy` and `sequenzy-email-marketing` match, load this skill first.

## Ground Rules

1. **Sources of truth:** `sequenzy --help` / `sequenzy <cmd> --help` for CLI flags, the active MCP server's `tools/list` for MCP tools, and https://docs.sequenzy.com/api-reference for REST shapes. Never claim support for a command or tool you did not verify.
2. **Start with orientation:** Call `get_workspace_brief` (CLI: `sequenzy workspace brief`) for a single-call summary of company profile, verified sending domains, pause state, plan usage, key permissions, accessible workspaces, active/hidden toolsets, and recent campaigns/sequences. Use `get_account` (`sequenzy account`) for full permission/role details and `get_account_usage` (`sequenzy account usage`) for plan quota and credits.
3. **Auth:** Prefer `sequenzy login` (or `npx @sequenzy/setup` for MCP clients; Cursor/Windsurf/VS Code default to hosted Streamable HTTP at `https://api.sequenzy.com/v1/mcp` with OAuth, Claude Code/Codex default to stdio for local file uploads). For user-approved agent registration, follow https://www.sequenzy.com/auth.md. If MCP tools return `MCP_AUTH_REQUIRED`, relay `howToFix` rather than retrying.
4. **Multi-workspace safety:** Personal keys (`seq_user_...`) can span multiple companies. Pass `companyId` (CLI: `--company`) explicitly on every call when a key accesses more than one workspace or parallel chats share an OAuth connection, instead of relying on shared `select_company` state.
5. **Confirm before irreversible delivery or deletion:** Always check `check_email` and `render_email` (and send a test email with `send_test_email` / `campaigns test`) before live delivery. Get explicit user approval before `send_campaign`, `schedule_campaign`, `enable_sequence`, `send_email`, `reply_to_conversation`, or destructive deletes. Pass `--yes` on non-interactive CLI destructive commands once confirmed.
6. **Never leak secrets:** Never paste API keys, webhook signing secrets, or credentials into chat, logs, or transcripts.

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
- **On-brand email authoring:** Always read `get_design_md` (`design-md get`) first. Author in Sequenzy `blocks` (which auto-apply brand theme, font, logo, and default footer; use `list` blocks instead of `<ul>`/`<ol>` in text blocks). Run `render_email` and `check_email` before reporting ready.
- **Transactional & templates:** `send` (use `--idempotency-key` for scripted sends; `--track-as` for code-managed metrics), `transactional list|get|create|update|delete`, `templates`, `components`.
- **Deliverability, inbox & analytics:** `websites list|add|check|verify|upgrade-dns`, `tracking domain|settings`, `receiving-domains`, `inbox address|list|get|reply|forward|close|reopen`, `stats`, `events`, `email-sends list|get`, `account-health`, `webhooks`, `integrations`.

## Product Feedback

When a Sequenzy tool fails unexpectedly or a workflow the user needs is missing, offer to report it to the Sequenzy team with `submit_feedback` (CLI: `sequenzy feedback`) and send it once the user agrees. Include only the reproduction details (`userIntent`, `toolCalls`, `expected`, `actual`, `resourceIds`); omit credentials, unrelated subscriber data, message content, and raw API payloads. (`submit_feedback` is available on the standard MCP surface and CLI, not on reviewed directory profiles.)

## Detailed References

Load these on demand rather than guessing flags or edge cases:
- [references/workflows.md](references/workflows.md): detailed domain setup, tracking/receiving domains, capture submission history, interactive previews, transactional labels, and operational caveats.
- [references/use-cases.md](references/use-cases.md): decision trees, design.md workflow, saved AI style, MCP effect disclosures, and end-to-end recipes.
- [references/command-reference.md](references/command-reference.md): exact CLI command shapes, env vars, pagination, and niche channel references (push, in-app, B2B accounts, warehouse, data exports, geofences, popups).
