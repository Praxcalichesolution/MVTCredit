# Session Handoff Brief For A Sibling MVT-Style Product

Date: 2026-06-17

## Copy-Paste Build Brief

Build this new application as a sibling of MVT Credit, not as a generic standalone product. Keep the same authenticated shell, grouped left navigation, command-center dashboard, persistent bottom AI bar, slide-in copilot, runtime AI configuration, AI observability surfaces, and local-file-backed Help Center. Preserve the rule that deterministic backend code computes all business-critical numbers while AI only explains, summarizes, triages, and recommends. Domain labels may change, but the platform UX, AI posture, context contract, and governance model must stay consistent.

## Required Screens And Shell Pattern

Implement this shell:

- login screen
- fixed top bar
- fixed grouped left nav
- scrollable main content region
- persistent bottom AI bar
- slide-in copilot drawer
- modal and toast layers

Implement this minimum screen family:

- dashboard
- one core master-data workspace
- one control or limits workspace
- one decision/check workspace
- one monitoring workspace
- one exception workspace
- one configuration workspace
- one Help Center
- one agent-registry or AI inventory screen
- one AI execution or observability screen
- one compliance or audit-evidence screen

## Required Interfaces To Preserve

Frontend helpers:

- `api(method, path, body, options)`
- `streamAI(path, body, onChunk, onDone)`
- `getAIContext()`
- `navigateTo(screen, params)`

Chat contract:

- request fields: `message`, `screen_context`, `record_context`, `last_action`, `session_id`, `agent_key`
- SSE responses emit one or more `chunk` payloads and one final `done` payload

Auth contract:

- JWT bearer login
- current-user payload includes `role`, `seniority_level`, `desk`, and `title`

AI provider contract:

- runtime switchable Claude, OpenAI, and local OpenAI-compatible providers
- connectors store host, model, key, status, error, last-connected timestamp, and egress description

AI agent contract:

- editable named agents with prompts, output instructions, allowed screens, allowed roles, versioning, and model settings

Help contract:

- local `catalog.json`
- shared loader for UI help and AI grounding
- article schema with prompts and automation examples

## Do Not Change These Rules

- Do not replace the shell with a different layout model.
- Do not hide AI only inside a settings page.
- Do not let AI calculate business-critical values.
- Do not remove runtime provider configurability.
- Do not move help content into transactional database tables unless there is a new platform-wide authoring requirement.
- Do not ship screens without contextual AI or help affordances.
- Do not turn the dashboard into a decorative BI page. It must remain an operational command center.

## Delivery Order

1. Build the tokens, theme behavior, and fixed shell.
2. Build auth, shared runtime helpers, and screen navigation.
3. Build the dashboard and one core domain workspace.
4. Build deterministic APIs and calculators for the new domain.
5. Build the copilot endpoint, context builder, and session memory.
6. Build AI settings, provider switching, and connector testing.
7. Build named agents and AI Studio-style configuration.
8. Build the Help Center and shared help catalog loader.
9. Build AI execution and compliance screens.
10. Add jobs, caching, refresh flows, and finishing governance details.

## Acceptance Checklist

- login leads into the same shell experience
- left nav is grouped and workspace-oriented
- dashboard has hero, KPIs, widgets, briefing, and drill-downs
- major screens have inline AI affordances
- chat is screen-aware, record-aware, and session-aware
- providers can be changed at runtime
- agent definitions are editable and versioned
- AI runs are observable
- Help Center uses local JSON and shared AI grounding
- deterministic code, not AI, owns the critical numbers

## Supporting Docs

Use these files as the full implementation spec:

- [README.md](./README.md)
- [STYLE_SYSTEM.md](./STYLE_SYSTEM.md)
- [APPLICATION_STRUCTURE.md](./APPLICATION_STRUCTURE.md)
- [AI_AND_HELP_SPEC.md](./AI_AND_HELP_SPEC.md)
