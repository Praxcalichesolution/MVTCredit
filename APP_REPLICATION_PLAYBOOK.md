# MVT Application Replication Playbook

This playbook defines how to build another application that matches the current MVT Credit product in theme, dashboard feel, chat behavior, AI usage, AI configuration, and overall interaction model.

Use this as the source of truth when building a sibling app. The goal is not "similar." The goal is "same product family."

## 1. Product Standard

The new application must preserve these platform rules:

1. Same shell: top bar, left nav, main work area, AI bottom bar, slide-in copilot.
2. Same design language: dark-first enterprise dashboard with cyan-led accents, muted slate surfaces, sharp status colors, and compact information density.
3. Same AI posture: AI explains, summarizes, triages, recommends, and briefs, but does not invent numbers or perform critical calculations.
4. Same context model: the chatbot must know the current screen, current open record, recent user action, session history, and role.
5. Same operator experience: desktop-first, fast navigation, compact cards, concise labels, low-friction actions, and always-visible system status.
6. Same configurability: provider choice, model settings, thresholds, prompts, and workflow controls must be editable.

## 2. Core Experience Principles

These principles already exist in the current application and must remain true in the next one:

- AI is part of the interface, not a separate utility.
- Every important screen should have at least one AI affordance.
- The dashboard must feel like a command center, not a report page.
- All risk or operational colors must carry meaning.
- Important numbers come from backend logic, never from LLM calculation.
- The UI should guide the user toward action, not just display data.
- Context should reduce typing. The user should not need to restate what screen or record they are viewing.

## 3. Visual System

### 3.1 Primary theme tokens

Use these exact tokens as the default theme baseline:

```css
:root {
  --bg-primary: #0f172a;
  --bg-secondary: #1e293b;
  --bg-card: #1e293b;
  --bg-elevated: #334155;
  --border: #334155;
  --border-light: #475569;
  --text-primary: #f1f5f9;
  --text-secondary: #94a3b8;
  --text-muted: #64748b;
  --accent: #06b6d4;
  --accent-hover: #0891b2;
  --accent-2: #a78bfa;
  --accent-3: #f97316;
  --risk-safe: #22c55e;
  --risk-warn: #f59e0b;
  --risk-breach: #ef4444;
  --risk-critical: #7c3aed;
  --risk-watchlist: #3b82f6;
  --chart-1: #06b6d4;
  --chart-2: #a78bfa;
  --chart-3: #f97316;
  --chart-4: #10b981;
  --chart-5: #f43f5e;
  --chart-6: #fbbf24;
  --nav-width: 220px;
  --topbar-h: 56px;
  --bottombar-h: 64px;
  --radius: 8px;
  --radius-sm: 4px;
  --radius-lg: 12px;
  --shadow-card: 0 4px 24px rgba(0,0,0,0.35);
  --shadow-modal: 0 16px 64px rgba(0,0,0,0.6);
}
```

### 3.2 Light theme support

The platform already supports a light theme variant. Keep parity in the new app, but dark mode remains the primary design target.

### 3.3 Color usage rules

- Use `--accent` for active selection, AI highlights, selected nav state, and primary interactions.
- Use `--risk-safe` only for healthy or resolved states.
- Use `--risk-warn` for nearing thresholds or pending review.
- Use `--risk-breach` for open issues, hard failures, rejected states, or overdue items.
- Use `--risk-critical` only for highest severity or escalated conditions.
- Use `--risk-watchlist` for monitored-but-not-breached items.
- Never introduce random new semantic colors unless they become platform-wide tokens.

## 4. Typography

### 4.1 Font family

Default font stack:

```css
-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif
```

If the new app upgrades typography, do it platform-wide across both products, not app-by-app.

### 4.2 Type scale

Use this scale consistently:

- App base text: `14px`
- Secondary helper text: `12px` to `13px`
- Micro labels and KPI captions: `10px` to `11px`
- Standard nav label: `13px`
- Standard button label: `14px`
- Top bar logo: `16px`
- Copilot title: `15px`
- Metric value cards: `20px+`
- Page H1: `28px` to `32px` depending on screen density

### 4.3 Text behavior

- Keep labels compact and enterprise-like.
- Use uppercase with tracking for section labels and small KPI headers.
- Avoid large paragraph blocks in operational screens.
- AI output should be concise by default.

## 5. Spacing, Radius, and Density

- Cards: `8px` radius by default.
- Modals and login containers: `12px` radius.
- Inputs and buttons: `6px` to `10px` radius depending on component group.
- Main page padding: `24px`.
- Top bar horizontal padding: `16px`.
- Bottom AI bar horizontal padding: `18px`.
- Navigation item padding: `9px 16px`.
- Shell density should stay compact, not consumer-app spacious.

## 6. Application Shell

Every sibling application should ship with the same 5-part shell:

1. Login screen
2. Fixed top bar
3. Fixed left navigation
4. Scrollable main content area
5. Persistent AI assistant layer

### 6.1 Login screen

Style rules:

- Centered login panel on dark background.
- Use subtle radial accent glow in the background.
- Logo line in `26px`, bold.
- Tagline in `12px`.
- Inputs at `14px`.
- Error messages in red with a tinted background panel.

### 6.2 Top bar

Structure:

- Left: nav toggle plus product logo
- Middle: compact KPI chips
- Right: AI provider/status badge plus user avatar/profile

Top bar rules:

- Fixed height: `56px`
- Background: `--bg-secondary`
- Border-bottom: `1px solid --border`
- KPI chip label: `10px`
- KPI chip value: `14px`
- AI status badge should always be visible and clickable

### 6.3 Left nav

Structure:

- Width: `220px`
- Grouped by section headers
- Active item gets tinted accent background and accent border-left
- Keep icons small and consistent

Current platform nav structure:

#### Credit

- Dashboard
- Counterparties
- Limits
- Pre-Deal Check

#### Risk

- Exposures
- Breaches
- Ratings

#### Tools

- Config
- AI Ops
- Compliance
- Admin

Guideline for the next app:

- Preserve the same grouping model.
- Rename menu items only where the business domain changes.
- Keep no more than 4 to 5 items per group where possible.
- Use badge counts for high-attention screens only.

### 6.4 Main content area

Rules:

- Fixed between top bar and bottom AI bar.
- Scroll only inside the content area.
- Background remains `--bg-primary`.
- Primary page content should live in cards or clearly segmented panels.

### 6.5 Bottom AI bar

The bottom bar is a signature pattern and must remain.

Purpose:

- Keeps AI visible without forcing the drawer open.
- Shows a short context-aware prompt.
- Exposes 1 to 3 quick actions.
- Gives the user a one-click path into full AI chat.

Required actions:

- One primary button like `Ask AI`
- One context shortcut like `Morning brief`
- Optional third action per app domain

## 7. Dashboard Standard

The dashboard must feel operational, not decorative.

### 7.1 Dashboard layout pattern

Required structure:

1. Ambient visual layer
2. Page header with title, subtitle, and actions
3. Hero card with summary narrative and signal pills
4. KPI strip
5. Widget board

### 7.2 Widget behavior

- Widgets must be card-based.
- Users must be able to reorder widgets.
- Layout must persist locally or per user.
- Widgets should support a 12-column grid model.

Current dashboard widget set:

- Morning Brief
- Watchlist
- Open Breaches
- Utilisation Heatmap
- Breach Trend
- Top Limit Utilisation
- Credit Health Mix

For the next app:

- Keep the first widget as an AI-produced daily or operational brief.
- Keep at least one widget for exceptions.
- Keep at least one widget for trend/time-series.
- Keep at least one widget for concentration or heatmap risk.
- Keep at least one widget for quality/health mix.

### 7.3 Hero treatment

The hero card should include:

- One-line operational summary
- Three signal pills
- Three quick callout metrics
- A scrolling tape or compact trend strip if useful

This is part of the product identity and should remain.

## 8. Card and Component Standards

### 8.1 Cards

- Use `--bg-card`
- Border: `1px solid --border`
- Shadow: `--shadow-card`
- Radius: `--radius`

### 8.2 Forms

- Label size: `11px`
- Labels uppercase with spacing
- Input text size: `14px`
- Input background: `--bg-primary`
- Input border: `1px solid --border`
- Focus state: accent border

### 8.3 Buttons

Keep a standard button system:

- Primary: accent fill, white text
- Secondary: subdued surface, border visible
- Ghost: transparent, low emphasis
- Small button text: `12px` to `13px`
- Standard button text: `14px`
- Large CTA text: `15px`

### 8.4 Tables

- Dense row height
- Primary text in `13px` to `14px`
- Secondary or timestamps in `11px` to `12px`
- Truncate long text instead of letting the table break
- Use inline AI summary rows beneath records where relevant

## 9. AI Product Rules

This is the most important part of the replication.

### 9.1 AI must be present in four ways

The new app must support all four patterns:

1. Persistent copilot chat
2. Inline AI summaries inside domain screens
3. Daily or morning briefing on the dashboard
4. Task-specific AI agents for domain actions

### 9.2 AI must not calculate core numbers

Hard rule:

- Backend code computes all metrics, limits, scores, totals, utilization, breaches, rankings, and exposure math.
- AI only consumes already-computed values and turns them into narrative, triage, guidance, or recommendations.

### 9.3 AI output style

AI responses should be:

- concise
- operational
- role-aware
- action-oriented
- explicit about uncertainty

Do not let the assistant become essay-heavy or generic.

## 10. Context-Aware Chat Standard

The chatbot in the next app must receive and use the same context contract.

### 10.1 Request payload standard

Every chat request should carry:

```json
{
  "message": "user question",
  "screen_context": "current-screen",
  "record_context": "{...current record json...}",
  "last_action": "last meaningful user action",
  "session_id": "sticky session id",
  "agent_key": "chat_copilot"
}
```

### 10.2 Context sources

The AI runtime should be able to assemble context from:

- current screen
- current open entity or record
- conversation history
- user role
- user seniority
- desk or business unit
- live computed metrics
- recent action taken by the user

### 10.3 Screen-aware concierge behavior

The copilot drawer should adapt its intro text and suggested actions based on the current screen.

Current examples already in platform:

- Dashboard: morning brief, open breaches, top exposures
- Counterparties: top risks, watchlist concerns, review cadence
- Limits: near-full limits, expiring limits, delegation check
- Pre-deal: why it failed, headroom check, safer alternative
- Exposures: exposure summary, concentration, biggest risk today
- Breaches: triage, escalation priorities, approval guidance
- Ratings: rating alerts, watchlist review, impact summary
- Config: AI architecture, theme guidance, provider differences

The new app must create its own equivalent screen-specific prompt chips.

### 10.4 Session memory

Requirements:

- Persist per-user conversation history
- Scope by `session_id`
- Load recent messages before generating the next response
- Save both user and assistant messages

## 11. AI Configuration Standard

The next app must expose runtime AI configuration, not hide it in code.

### 11.1 Supported provider model

Preserve the 3-provider pattern:

- Claude
- OpenAI
- Local LLM via OpenAI-compatible endpoint

### 11.2 Provider fields

Each provider configuration should support:

- provider name
- host URL
- model
- API key
- temperature
- max tokens
- active or selected state
- last connectivity status
- last error
- last connected timestamp
- data egress description

### 11.3 Default model posture

Current defaults:

- Claude default model: `claude-sonnet-4-6`
- OpenAI default model: `gpt-4.1`
- Local default model: `llama-3.1-8b-instruct`
- Default temperature: `0.3`

Preserve this pattern even if model names change later.

### 11.4 AI settings screen

The next app should include:

- active provider status
- connector cards for each provider
- test connection action
- prompt/agent catalog
- context-awareness explanation
- future AI opportunities section

## 12. AI Agent Standard

Do not build one generic assistant only. Build named agents with clear jobs.

Current platform agent pattern:

- `chat_copilot`
- `daily_briefing`
- `counterparty_analyst`
- `breach_resolution`
- `exposure_narrative`
- `limit_recommendation`
- `risk_scan`

Required agent fields:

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

Guideline for the next app:

- Keep the same agent catalog structure.
- Replace domain-specific agents with equivalent domain agents.
- Keep one global chat agent and one daily briefing agent at minimum.

## 13. Daily Briefing Standard

The daily briefing is a platform signature.

Every sibling application needs a briefing widget that:

- sits prominently on the dashboard
- can refresh on demand
- summarizes what matters today
- highlights exceptions and actions
- speaks in the language of the business domain

Recommended output structure:

1. Portfolio Snapshot
2. Key Risks or Key Issues
3. Watchlist or Watch Items
4. Recommended Actions

The briefing should be cached briefly, then refreshable.

## 14. Menus and Screen Inventory Template

When building another app, follow this menu template:

### Group 1: Core Operations

- Dashboard
- Primary master data screen
- Main workflow screen
- Decision or validation screen

### Group 2: Monitoring

- Exposure or inventory view
- Exceptions or incidents
- Ratings, quality, or health view

### Group 3: Platform Tools

- Configuration
- AI Ops or AI Studio
- Compliance or audit
- Admin

If the domain changes, the labels can change. The structure should not.

## 15. Recommended Font Sizes by Element

Use this table when building screens:

| Element | Size |
|---|---|
| Body copy | 14px |
| Nav item | 13px |
| Nav section label | 10px |
| KPI label | 10px to 11px |
| KPI value | 14px |
| Table primary | 13px to 14px |
| Table secondary | 11px to 12px |
| Input text | 14px |
| Form label | 11px |
| Small helper text | 12px |
| Copilot status pill | 11px |
| Copilot title | 15px |
| Top bar logo | 16px |
| Login logo | 26px |
| Widget metric value | 20px or higher |

## 16. API and Backend Guidelines

### 16.1 Keep domain logic out of the LLM

All important numbers and statuses must be computed in:

- calculators
- services
- SQL queries
- deterministic Python code

### 16.2 Frontend integration pattern

Preserve these frontend runtime helpers:

- `api(method, path, body)`
- `streamAI(path, body, onChunk, onDone)`
- `getAIContext()`
- `navigateTo(screen, params)`

### 16.3 Streaming behavior

Use SSE for chat and long-form AI generation where possible.

Requirements:

- chunked response handling
- typing state in UI
- graceful final done signal
- partial accumulation before final markdown render

## 17. Data and State Guidelines

The new app should retain these state patterns:

- `currentScreen`
- `currentRecord`
- `lastUserAction`
- sticky theme preference
- sticky dashboard layout
- sticky chat session

This state is what makes the AI feel embedded in the workflow.

## 18. AI UX Patterns to Reuse

### 18.1 Inline summary panels

Use inline AI-generated panels on record-heavy screens. Examples:

- record brief
- incident triage note
- recommendation block
- explanation of failure or anomaly

### 18.2 Quick prompts

Each screen should expose 3 prompt chips or buttons tuned to that screen.

### 18.3 AI status visibility

Always show whether AI is available and which provider is active.

### 18.4 Error handling

If AI fails:

- keep the rest of the screen usable
- show a concise failure message
- never block core workflows

## 19. Build Checklist for the Next Application

Before calling the sibling app complete, verify all of the following:

- Theme tokens match platform tokens
- Shell layout matches topbar/nav/content/bottombar/copilot model
- Menu grouping follows the same information architecture
- Dashboard includes a hero, KPI strip, widget board, and daily brief
- AI chat is screen-aware
- AI chat is record-aware
- AI chat stores session history
- AI provider can be switched at runtime
- AI agents are configurable
- AI outputs do not calculate or invent numbers
- Inline AI helpers exist on major business screens
- User role and seniority influence prompts
- Status colors are semantically consistent
- Typography scale matches platform density

## 20. Delivery Order

Build the next app in this order:

1. Theme tokens and shell
2. Navigation and routing
3. Dashboard hero plus widget board
4. Domain APIs and deterministic calculations
5. Persistent copilot drawer
6. Context builder
7. Streaming chat endpoint
8. Daily briefing agent
9. Inline AI helpers on major screens
10. AI settings and provider management
11. Observability and execution logging

## 21. Non-Negotiables

Do not break these rules:

- Do not replace the compact enterprise dashboard feel with a generic consumer UI.
- Do not move AI into a hidden settings area only.
- Do not let AI compute regulated or business-critical values.
- Do not build screens without contextual AI affordances.
- Do not create a different spacing, type, or color language per app.
- Do not remove provider configurability.

## 22. Recommended Repo Additions for Future Sibling Apps

If we want this to scale across multiple products, standardize these shared modules next:

- shared design tokens
- shared shell layout
- shared copilot drawer
- shared AI provider manager
- shared agent registry
- shared context contract
- shared observability model

That would turn this playbook into a true multi-app platform standard.

## 23. Short Build Brief

If you hand this to a designer or engineer, use this short brief:

"Build the new application as a sibling of MVT Credit. Keep the same dark enterprise dashboard language, same shell, same persistent AI bottom bar and slide-in copilot, same menu grouping pattern, same context-aware chat model, same daily briefing concept, same runtime AI configuration, and the same rule that backend code computes all numbers while AI only explains and recommends."

