# MVT AI And Help Specification For Sibling Applications

Date: 2026-06-17

## Core Rule

All critical business numbers must be produced by deterministic code.

AI may:

- summarize
- explain
- triage
- recommend
- reframe
- draft concise narratives

AI may not be the system of record for:

- financial calculations
- utilization
- exposure totals
- headroom
- breach detection
- approval thresholds
- rankings that should come from deterministic logic

This rule is the most important reusable platform constraint.

## AI Must Appear In Four Ways

Every sibling application should support all four patterns:

1. persistent copilot chat
2. inline AI summaries or review surfaces on major business screens
3. dashboard daily briefing or operational brief
4. named task-specific agents

Do not ship a sibling app with only one generic chatbot.

## Chat Contract

### Endpoint Pattern

Preserve a streaming copilot endpoint equivalent to `/api/chat`.

### Request Payload

Use this request shape:

```json
{
  "message": "user question",
  "screen_context": "current-screen",
  "record_context": "{\"id\":123,\"name\":\"Example\"}",
  "last_action": "navigate:dashboard",
  "session_id": "sticky-session-id",
  "agent_key": "chat_copilot"
}
```

Field expectations:

- `message`
  - required user input
- `screen_context`
  - current active screen key
- `record_context`
  - JSON string or equivalent serialized payload for the current open record
- `last_action`
  - last meaningful action the user took
- `session_id`
  - sticky per-user chat session identifier
- `agent_key`
  - named agent to run, defaulting to `chat_copilot`

### Response Contract

Use SSE with `text/event-stream`.

Emit:

- one or more chunk events
- one final done event

Event pattern:

```text
data: {"chunk":"first text"}

data: {"chunk":"more text"}

data: {"done":true,"actions":[],"help_matches":[]}
```

Frontend behavior must support:

- partial accumulation
- typing/loading state
- graceful completion on `done`
- usable failure message if the stream breaks

## Session Memory

Preserve the session-memory pattern:

- store both user and assistant messages
- scope history by `user_id` and `session_id`
- load recent messages before the next response
- persist `screen_context`, `record_context`, and `last_action` with messages when available

The current product uses a `chat_history` store with:

- `user_id`
- `session_id`
- `role`
- `content`
- `screen_context`
- `record_context`
- `last_action`
- timestamp

Keep an equivalent store in sibling apps.

## Context Assembly

The assistant must be context-aware by default.

### Required Context Inputs

Every sibling build must allow the AI runtime to combine:

- current screen
- current open record
- recent conversation history
- current user role
- user seniority
- desk or business unit
- live deterministic metrics
- recent user action
- optional persistent user AI preferences

### Live Context Builder Pattern

Preserve a server-side context builder equivalent to `ai/context_builder.py`.

It should:

- query live deterministic data relevant to the current screen
- format a compact grounding string
- include system-wide summary state where useful
- never ask the model to derive business-critical calculations on its own

### Screen-Aware Behavior

The copilot drawer must adapt its prompts and suggested actions by screen.

Examples from the current platform:

- Dashboard
  - briefing, urgent issues, top risks
- master-data screen
  - record review, missing information, status concerns
- control/limits screen
  - headroom, expiring lines, recommendation
- decision screen
  - failure explanation, safer alternatives
- monitoring screen
  - concentration, biggest risks, trend explanation
- exception screen
  - triage, escalation, next step
- config screen
  - provider differences, agent behavior, architecture help

Every sibling app needs equivalent screen-specific prompt chips.

## AI Provider Management

Preserve the three-provider pattern:

- Claude
- OpenAI
- local OpenAI-compatible endpoint

### Provider Defaults

Replicate the same posture:

- Claude default model: `claude-sonnet-4-6`
- OpenAI default model: `gpt-4.1`
- local default model: `llama-3.1-8b-instruct`
- default temperature: `0.3`

If model names evolve later, keep the same structural pattern:

- one primary hosted model
- one OpenAI model
- one local model

### Connector Fields

Each provider connector must support:

- `provider`
- `display_name`
- `name`
- `host_url`
- `model`
- `temperature`
- `max_tokens`
- `is_active`
- `is_selected`
- `key_configured`
- `api_key_masked`
- `requires_key`
- `data_egress`
- `last_status`
- `last_error`
- `last_connected_at`
- `source`

### Required Provider Operations

The sibling build must support:

- fetch active provider
- switch active provider
- list connectors
- save connector settings
- test connectivity
- surface last known status in the UI

Provider configurability is non-negotiable.

## AI Agent Contract

Preserve a managed agent registry equivalent to `ai_agent_definitions`.

### Required Agent Fields

Every agent definition must include:

- `agent_key`
- `name`
- `category`
- `description`
- `system_prompt`
- `task_prompt_template`
- `output_instructions`
- `allowed_screens`
- `allowed_roles`
- `temperature`
- `max_tokens`
- `model_override`
- `sort_order`
- `version`

### Minimum Default Agent Set

Every sibling app must include at least:

- `chat_copilot`
- `daily_briefing`
- one record-analysis agent
- one exception or controls agent
- one monitoring or risk-scan agent

The current product ships this default family:

- `chat_copilot`
- `daily_briefing`
- `counterparty_analyst`
- `breach_resolution`
- `exposure_narrative`
- `limit_recommendation`
- `risk_scan`

For a sibling product, rename the domain-specific agents but keep the catalog pattern.

### Agent Categories

Use categories equivalent to:

- `desk_copilot`
- `briefing`
- `analysis`
- `controls`
- `structuring`
- `monitoring`
- `specialist`

## Persistent User AI Context

Preserve a user-context profile store analogous to `ai_user_context_profiles`.

Recommended fields:

- `role_profile`
- `industries_covered`
- `commodities_covered`
- `regions_covered`
- `preferred_answer_style`
- `risk_appetite`
- `default_focus_areas`
- `analyst_preferences`
- `context_notes`

These allow the same agent system to adapt without hardcoding behavior per user.

## Observability And Governance

AI runs must be auditable.

### Execution Log Contract

Preserve an execution log store with fields equivalent to:

- `agent_key`
- `feature_key`
- `entrypoint`
- `screen_context`
- `record_context`
- `user_id`
- `provider`
- `model`
- `execution_mode`
- `is_live_ai`
- `success`
- `latency_ms`
- `prompt_version`
- `input_excerpt`
- `output_excerpt`
- `error_message`
- timestamp

### Required Observability Views

The sibling app must include:

- agent registry or equivalent AI inventory
- AI execution view with filtering
- compliance/governance view

### Required Runtime Status

Always surface:

- current provider
- connector health
- whether AI is available
- last failure summary if something is broken

If AI fails, core workflows must stay usable.

## Help-Center Pattern

Preserve the current help pattern exactly unless there is a very strong product reason to change it.

### Source Model

Help content should come from local source-controlled JSON, not from business tables.

Primary source:

- `docs/help/catalog.json`

Optional split sources:

- `docs/help/articles/*.json`

### Why This Matters

This gives:

- zero runtime dependency on transactional data for documentation
- easy environment portability
- good version control
- one knowledge source for users and AI

### Help Article Contract

Use this article shape:

- `id`
- `title`
- `screen`
- `category`
- `summary`
- `why_it_matters`
- `steps`
- `features`
- `quick_questions`
- `automation_examples`

### Example

```json
{
  "id": "dashboard",
  "title": "Dashboard",
  "screen": "dashboard",
  "category": "Core Operations",
  "summary": "Operational overview with KPIs, exceptions, and briefing.",
  "why_it_matters": "Use this first to understand what needs action today.",
  "steps": [
    "Review the KPI strip.",
    "Open the highest-priority widgets.",
    "Use the copilot for a briefing."
  ],
  "features": [
    "Briefing",
    "KPIs",
    "Drill-down actions"
  ],
  "quick_questions": [
    "What is most urgent right now?",
    "Give me a morning brief."
  ],
  "automation_examples": [
    "Open the dashboard and summarize the biggest risks."
  ]
}
```

## Help-Center UI Pattern

Required UI behavior:

- in-app screen, not a separate website
- search toolbar
- two-panel layout
- left grouped navigation tree
- right detail panel
- local in-memory search
- independent scrolling in the nav and detail panes
- top actions like `Open Screen`, `Ask Agent`, and `Page Help`

### Search Behavior

Search should score and filter locally using fields like:

- id
- title
- screen
- category
- summary
- why-it-matters text
- steps
- features
- quick questions
- automation examples

### Shared Knowledge Source

The assistant must read the same help catalog as the UI.

Preserve a loader equivalent to `ai/help_catalog.py` so that:

- the Help Center UI
- contextual page help
- chat-based workflow help

all rely on the same content source.

## Inline AI And Help Affordances

Every major screen should expose:

- one page-help button
- one or more context-aware AI prompt chips or actions
- optional inline summary panel where the screen is record-heavy

The current product also injects a `Page Help` action into screen headers. Preserve this idea.

## AI Failure Behavior

If AI is unavailable:

- keep business screens usable
- show a short failure message
- keep provider/status visibility
- do not block core actions
- keep help-center content available because it is file-backed

## Acceptance Checklist

The sibling AI/help implementation is correct only if:

- chat is screen-aware, record-aware, and session-aware
- AI never owns critical calculations
- providers can be switched at runtime
- connectors can be tested and monitored
- agent definitions are editable and versioned
- AI executions are logged
- Help Center content lives in local JSON
- the assistant and Help Center share the same knowledge source
- every major workspace has visible AI and help affordances
