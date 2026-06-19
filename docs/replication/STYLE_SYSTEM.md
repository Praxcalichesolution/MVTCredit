# MVT Style System For Sibling Applications

Date: 2026-06-17

## Goal

Build the next application so it looks and behaves like a sibling of MVT Credit, not a separate design system.

The visual target is:

- compact enterprise density
- strong card segmentation
- fixed operational shell
- semantically meaningful risk colors
- visible AI status and entry points
- desktop-first but responsive

## Fidelity Rule

Use the live token names and component patterns from the current application. Do not rename the core CSS variables unless you are making a platform-wide change across both products.

## Starter CSS Contract

Use this token block as the baseline contract in the next project.

```css
:root {
  --bg-primary: #0f172a;
  --bg-secondary: #1e293b;
  --bg-card: #1e293b;
  --bg-elevated: #334155;
  --border: #334155;
  --border-light: #475569;
  --text-heading-dark: #f8fafc;
  --text-primary-dark: #e2e8f0;
  --text-secondary-dark: #cbd5e1;
  --text-muted-dark: #94a3b8;
  --text-heading-light: #0f172a;
  --text-primary-light: #1e293b;
  --text-secondary-light: #475569;
  --text-muted-light: #64748b;
  --text-heading: var(--text-heading-dark);
  --text-primary: var(--text-primary-dark);
  --text-secondary: var(--text-secondary-dark);
  --text-muted: var(--text-muted-dark);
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
  --font-family-base: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
  --font: var(--font-family-base);
  --font-size-body: 16px;
  --font-size-detail: 15px;
  --font-size-caption: 13px;
  --font-size-label: 12px;
  --font-size-page-title: 30px;
  --font-size-section-title: 22px;
  --font-size-card-title: 18px;
  --font-size-kpi-value: 32px;
  --font-size-kpi-label: 12px;
  --font-size-table: 15px;
  --font-size-modal-title: 22px;
  --line-height-body: 1.6;
  --line-height-detail: 1.55;
  --line-height-tight: 1.3;
  --shadow-card: 0 4px 24px rgba(0, 0, 0, 0.35);
  --shadow-modal: 0 16px 64px rgba(0, 0, 0, 0.6);
  --radius: 8px;
  --radius-sm: 4px;
  --radius-lg: 12px;
}

:root[data-theme="light"] {
  --bg-primary: #f4f7fb;
  --bg-secondary: #e8eef6;
  --bg-card: #ffffff;
  --bg-elevated: #dbe6f2;
  --border: #c9d6e5;
  --border-light: #b7c8db;
  --text-heading: var(--text-heading-light);
  --text-primary: var(--text-primary-light);
  --text-secondary: var(--text-secondary-light);
  --text-muted: var(--text-muted-light);
  --accent: #0f766e;
  --accent-hover: #115e59;
  --accent-2: #2563eb;
  --accent-3: #ea580c;
  --shadow-card: 0 8px 24px rgba(15, 23, 42, 0.08);
  --shadow-modal: 0 20px 48px rgba(15, 23, 42, 0.16);
}
```

## Theme Rules

- Support both dark and light themes.
- Preserve the runtime theme switch and saved user preference.
- For exact parity with the current app, let theme startup resolve from:
  1. local storage key
  2. `ui.theme_mode` runtime config
  3. light-mode fallback
- Use dark tokens as the design baseline for new mockups and new sibling concepts, but keep light mode equally functional.

## Typography

Use the live scale below unless the platform team changes it for all siblings:

| Element | Default |
| --- | --- |
| Body | `16px` |
| Detail text | `15px` |
| Caption | `13px` |
| Label | `12px` |
| Page title | `30px` |
| Section title | `22px` |
| Card title | `18px` |
| KPI value | `32px` |
| KPI label | `12px` |
| Table text | `15px` |
| Modal title | `22px` |

Typography behavior:

- use bold, compact page titles
- use uppercase labels for section headers, KPI labels, and small form labels
- keep operational copy brief
- avoid large marketing-style paragraphs in workspaces

## Density, Spacing, And Shape

Use these values as the default spacing contract:

- shell content padding: `24px`
- top bar horizontal padding: `16px`
- nav item padding: `9px 16px`
- login card padding: `40px 36px`
- bottom AI bar horizontal padding: match current compact shell density
- standard card radius: `8px`
- small radius: `4px`
- elevated modal/login radius: `12px`

Do not convert the UI into a spacious consumer layout. Preserve compact information density.

## Login Screen

Required login treatment:

- full-viewport centered card
- dark or dark-inspired background with radial accent glow
- product logo line above the form
- short tagline under the logo
- visible inline error panel with breach-red tint
- one primary sign-in button
- optional seed/demo credentials hint in a muted panel

Implementation cues from the current app:

- login card width: about `400px`
- card surface: `--bg-secondary`
- error panel: tinted `--risk-breach` background and border
- tagline and hint text use caption sizing

## Fixed Shell

Every sibling app should preserve the same shell geometry:

- fixed top bar at `56px`
- fixed left nav at `220px`
- fixed bottom AI bar at `64px`
- scrollable main content inside the shell
- hidden-until-needed slide-in copilot panel
- modal overlay and toast container above shell layers

### Top Bar

Keep this structure:

- left: product logo plus nav toggle
- center: KPI strip
- right: theme toggle, AI status badge, user avatar and role

Visual rules:

- background `--bg-secondary`
- bottom border `1px solid var(--border)`
- KPI chips use `--bg-primary` cards
- AI status badge must remain visible and clickable

### Left Navigation

Visual rules:

- grouped sections with uppercase section labels
- active item gets tinted accent background and accent left border
- icon lane is narrow and consistent
- footer row includes app version and sign-out

Navigation should feel like a workspace switcher, not a website menu.

### Main Workspace

Rules:

- background stays `--bg-primary`
- primary content sits in cards, boards, tables, and panels
- only the content area scrolls
- loading states use compact spinner-plus-copy patterns

### Bottom AI Bar

This is a signature pattern. Preserve it.

Required content:

- AI icon
- short label and contextual sentence
- at least one quick action
- one primary `Ask AI` action

### Copilot Drawer

Keep the same interaction model:

- slide in from the right
- separate backdrop layer
- context banner and context label near the top
- message stream with user and AI bubbles
- suggestion chips or quick prompts
- textarea plus send action

## Core Component Rules

### Cards

- surface: `--bg-card`
- border: `1px solid var(--border)`
- shadow: `--shadow-card`
- default radius: `--radius`

### Forms

- labels small and uppercase-oriented
- input background should contrast subtly with the containing card
- focus state uses accent border treatment
- maintain keyboard usability and readable hit areas

### Buttons

Required families:

- primary: accent fill, high emphasis
- secondary: subdued surface, visible border
- ghost: low emphasis, transparent or nearly transparent

Keep button labels short and operational.

### Tables

- dense row height
- primary cell text readable at table size
- secondary values and timestamps use caption size
- long text truncates instead of breaking layout
- risk or status should be visible without opening detail rows

### Modals

- use elevated surface and larger radius
- preserve dark/light parity
- keep scroll inside the modal content area for long forms

### Toasts

- fixed bottom-right stack
- concise message copy
- non-blocking and auto-dismissed

## Semantic State Rules

Use semantic color meanings consistently across all sibling apps:

- `--risk-safe`: healthy, resolved, approved, normal
- `--risk-warn`: nearing threshold, due soon, needs review
- `--risk-breach`: open issue, failed check, rejected, overdue
- `--risk-critical`: highest-severity escalation
- `--risk-watchlist`: monitored but not breached

Do not add one-off semantic colors unless they are promoted into the shared token set.

## Required Status Treatments

Preserve clear visual states for:

- pills
- badges
- KPI deltas
- table statuses
- utilization bars
- alert markers
- loading skeletons
- AI online/offline state

If a sibling app needs a new business status, map it onto the existing semantic families first.

## Dashboard Styling Expectations

The dashboard must read as an operational command center.

Required visual ingredients:

- strong page header
- hero or narrative summary surface
- KPI strip
- widget grid
- draggable or configurable board feel
- charts using shared chart tokens
- drill-down actions from widgets into operational screens

Preserve card-based widgets, compact summaries, and exception visibility.

## Responsive Rules

Desktop is the primary target, but the shell must degrade cleanly.

At narrower widths:

- stack multi-column detail sections
- allow nav collapse
- keep buttons readable
- reduce overflow pain in tables and panels
- preserve internal scrolling on split-pane screens like Help Center

Do not remove the shell pattern just because the viewport is smaller.

## Runtime UI Configuration

The current app allows typography and theme behavior to be controlled by runtime config keys under `ui.*`.

Preserve the pattern for:

- theme mode
- font family
- type scale
- line heights
- light/dark text colors

Do not hardcode sibling UI behavior if it is currently configurable in MVT Credit.

## Build Checklist

Before calling the style implementation complete, verify:

- token names match the shared contract
- light and dark themes both work
- login card matches the same family look
- top bar, nav, main content, bottom AI bar, and copilot drawer all exist
- cards, tables, forms, modals, and toasts use the same component language
- semantic risk colors are applied consistently
- dashboard feels dense and operational rather than decorative
