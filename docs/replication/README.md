# MVT Replication Handoff Pack

Date: 2026-06-17

## Purpose

This bundle is the build specification for creating a new module or sibling application that belongs to the same product family as MVT Credit.

The target is not a loose inspiration. The target is full-product fidelity across:

- login and authenticated shell flow
- compact enterprise dashboard feel
- screen-loader SPA behavior
- persistent AI bottom bar and slide-in copilot
- runtime AI configuration and governed provider switching
- in-app help center backed by local source files
- deterministic backend calculations with AI used only for narrative, triage, and recommendation

This pack is intentionally forward-looking. Another engineer or AI session should be able to use it as direct build input without reading the rest of the repository first.

## What To Read

- [STYLE_SYSTEM.md](./STYLE_SYSTEM.md)
  - Copyable visual rules, tokens, component states, and starter CSS contract.
- [APPLICATION_STRUCTURE.md](./APPLICATION_STRUCTURE.md)
  - How the current product is assembled across backend, frontend, routing, auth, state, jobs, and data.
- [AI_AND_HELP_SPEC.md](./AI_AND_HELP_SPEC.md)
  - Exact AI contracts, provider model, chat payloads, agent registry, observability, and help-center reuse pattern.
- [SESSION_HANDOFF_BRIEF.md](./SESSION_HANDOFF_BRIEF.md)
  - Short build brief optimized for handing to another AI session or engineer.

## Non-Negotiables

The sibling build must preserve these platform rules:

1. Keep the same experience chain:
   `login -> fixed app shell -> screen navigation -> bottom AI bar -> slide-in copilot -> contextual help`
2. Keep the same product posture:
   deterministic code computes business-critical values; AI explains, summarizes, triages, and recommends.
3. Keep the same information architecture:
   grouped left navigation, command-center dashboard, operational workspaces, configuration/admin surfaces, AI observability, and help.
4. Keep the same context model:
   AI must know the current screen, current record, last user action, user profile, and recent session history.
5. Keep the same configurability:
   UI settings, AI providers, connectors, prompts, agents, and thresholds must be editable at runtime.
6. Keep the same governance stance:
   AI runs must remain observable, attributable, and non-blocking for core operational workflows.

## What May Change

These parts can change to fit the new domain:

- product name
- business nouns and labels
- module names inside the nav
- domain entities and deterministic calculators
- dashboard widget subject matter
- help article content
- agent descriptions and task prompts

These parts should stay platform-consistent:

- shell layout
- token names and visual language
- screen-loader architecture
- auth pattern
- AI request and session context contract
- provider-management pattern
- help-center source model
- observability and governance surfaces

## Source Of Truth Resolution

Older documents in this repository sometimes describe target-state behavior from earlier phases. This bundle resolves conflicts in favor of the current implementation shape found in:

- `frontend/index.html`
- `frontend/static/css/main.css`
- `frontend/static/js/app.js`
- `api/auth.py`
- `api/chat.py`
- `api/ai_settings.py`
- `api/ai_studio.py`
- `ai/context_builder.py`
- `ai/agent_runtime.py`
- `docs/help/catalog.json`

When in doubt, replicate the live code contracts captured in this bundle.

## Delivery Standard For A Sibling Build

Treat a sibling build as complete only when all of the following are true:

- users can authenticate and land in the same shell pattern
- every major screen has an AI affordance
- dashboard behavior matches the same command-center model
- AI is screen-aware, record-aware, and session-aware
- help content is local-file-backed and shared with the assistant
- providers, agents, and UI behavior are runtime-configurable
- AI observability and compliance surfaces remain visible

## Recommended Use

If you are handing this to another session, pass the brief in [SESSION_HANDOFF_BRIEF.md](./SESSION_HANDOFF_BRIEF.md) first, and keep the other three documents as supporting specifications.
