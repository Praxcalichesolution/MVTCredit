# Help Center Blueprint

This document explains how the Help Center in MVT-Credit was built so the same pattern can be reused in another application.

It covers:
- screen design
- panel design
- control sizing
- interaction behavior
- data storage
- AI integration points
- implementation sequence

## 1. Goal

The Help Center was designed to be:

- embedded inside the application, not a separate site
- fast to load from local source files
- easy to maintain without editing backend logic
- useful both for human reading and AI assistant grounding
- action-oriented, so users can jump to the right screen or ask the copilot to perform a related task

## 2. Core Design Pattern

The Help Center uses a two-panel workspace inside the app shell:

- left panel: documentation tree grouped by business area
- right panel: selected topic details

The most important UX rule is:

- the left tree and right detail area scroll independently
- the full page should not grow vertically when the tree is long

This makes the Help Center behave like a product workspace, not like a long article page.

## 3. Source Files

These are the main files that implement the feature:

- UI loader and interactions: [help.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/help.js)
- UI styling: [main.css](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/css/main.css)
- static app shell include: [index.html](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/index.html)
- local help content: [catalog.json](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/help/catalog.json)
- chatbot/shared help loader: [help_catalog.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/ai/help_catalog.py)
- static mount for browser loading: [main.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/main.py)

## 4. Screen Anatomy

The Help Center screen has 3 stacked zones:

1. Page header
2. Search toolbar card
3. Main split-view shell

### 4.1 Page header

The page header contains:

- title: `Help Center`
- short description
- right-side AI action button: `Ask Agent`

Purpose:

- tells users this is product documentation
- gives immediate access to AI help

### 4.2 Search toolbar

The search card sits directly under the header.

It contains:

- text input
- `Search` button
- `Show All` button
- one-line source note showing the docs are loaded from local files

Purpose:

- filter content quickly
- reinforce that this screen is local-file-backed and not dependent on database calls

### 4.3 Main split-view shell

The main content area is a two-column shell:

- left navigation column
- right detail column

This shell is inside a card and fills the remaining workspace height.

## 5. Exact Panel Design And Sizes

### 5.1 Main split shell

In CSS:

- `.docs-shell`
- `grid-template-columns: 320px minmax(0, 1fr)`

Meaning:

- left help tree panel is fixed at `320px`
- right panel takes the rest

This is the base desktop layout.

### 5.2 Shell height behavior

The shell must use the available height inside `#main-content`.

Implementation:

- `syncHelpLayoutHeight()` computes the height from the current app viewport
- the card height is set dynamically
- minimum height is clamped to `420px`

Why this matters:

- avoids page-level scrolling caused by long trees
- keeps left and right panels independently scrollable

### 5.3 Left panel design

The left panel is:

- `.docs-nav-panel`
- grid with header + scrollable tree
- `grid-template-rows: auto minmax(0, 1fr)`

Structure:

- top area: label, title, description, result pills
- bottom area: scrollable grouped topic list

The scrollable region is:

- `.docs-nav-tree`
- `overflow: auto`

### 5.4 Right panel design

The right panel is:

- `.docs-detail-panel`
- `overflow: auto`

It contains:

- hero/title row
- action buttons
- “Why this page matters”
- “How to use it”
- “Available features”
- “Good agent prompts”
- optional “Agent-enabled actions”

### 5.5 Search control sizing

The search input uses:

- `.docs-search-input`
- `flex: 1 1 560px`
- `min-width: 360px`
- `max-width: 760px`

Meaning:

- preferred width is about `560px`
- it will not shrink below `360px` on desktop
- it will not become excessively wide above `760px`

The search buttons remain fixed-size beside it:

- `.docs-search-row .btn { flex: 0 0 auto; }`

### 5.6 Detail grid sizing

The main detail content uses:

- `.docs-detail-grid`
- `grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr)`

Meaning:

- left detail section is slightly wider
- right side column has a minimum useful width of `320px`

## 6. Topic Card Design In The Left Tree

Each topic in the left tree is a button:

- `.docs-topic`

Each topic shows:

- title
- slug or screen id
- optional `Agent` badge if automation examples exist

Card behavior:

- normal: muted card background
- hover: slight lift and brighter border
- active: accent border/glow with left inset highlight

Why button cards instead of plain links:

- larger click target
- easier keyboard accessibility
- stronger “workspace selector” feeling

## 7. Interaction Design

### 7.1 Initial load

When the Help screen opens:

- it renders the shell
- loads `/help-docs/catalog.json`
- stores all help items in memory
- picks the first available article if no explicit article is requested
- renders the tree and detail pane

### 7.2 Search behavior

Search is local and in-memory.

It does not call the backend for filtering.

Matching is based on:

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

Search behavior:

- exact screen/id matches score higher
- partial term matches also contribute to score
- results are re-sorted by score

### 7.3 Topic selection behavior

When a topic is clicked:

- selected article id is updated
- left tree rerenders to show the active state
- right detail rerenders
- right detail panel scroll position resets to top

This reset is important because users should start at the top of the new article every time.

### 7.4 Scroll behavior

Required behavior:

- `#main-content` remains the app workspace container
- the Help shell card fills the available height
- left tree scrolls internally
- right detail scrolls internally

Do not allow:

- long tree content to push the page downward
- selected article changes to preserve old scroll position

### 7.5 Keyboard behavior

Current implementation:

- pressing `Enter` in the search box runs search

Recommended future additions for other apps:

- arrow key movement in the tree
- `Esc` to clear search
- focus return to tree after article open

## 8. Right Panel Content Model

Each article detail page is built from the JSON data.

The rendering order is:

1. Category label
2. Title
3. Summary
4. Action buttons
5. Why this matters card
6. How to use it steps
7. Feature chips
8. Good agent prompts
9. Agent-enabled actions

### 8.1 Action buttons

The right panel uses up to 3 top actions:

- `Open Screen`
- `Ask Agent`
- `Page Help`

Purpose:

- `Open Screen`: take the user directly to the related app screen
- `Ask Agent`: ask the chatbot how to use the selected topic
- `Page Help`: open help for the page context

### 8.2 Step list design

The “How to use it” section uses numbered steps.

Each step is shown as:

- a numbered circle/index box
- explanatory text

Why:

- easier to scan than paragraphs
- reusable for any workflow-oriented application

### 8.3 Good agent prompts

These are prebuilt prompt buttons users can click.

Purpose:

- teaches users how to ask the chatbot
- lowers the barrier to first AI use

### 8.4 Agent-enabled actions

If an article has `automation_examples`, the UI shows executable-looking examples with a `Run with Agent` button.

Purpose:

- documents the action
- shows AI capability
- provides a direct path from reading to doing

## 9. Responsive Behavior

On smaller screens:

- `.docs-shell` becomes one column
- left and right sections stack vertically
- buttons stretch full width
- search input becomes full width
- nav tree height is capped for usability

Important rule:

- desktop uses side-by-side panels
- mobile/tablet falls back to stacked layout

## 10. Data Storage Design

Help content is intentionally stored in source control, not the database.

Location:

- [docs/help/catalog.json](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/help/catalog.json)

Why local file storage was chosen:

- zero dependency on database availability for Help Center rendering
- easier to edit during development
- easier to move between environments
- cleaner version control and review history
- easier to reuse in another app by copying the folder

## 11. Help Article JSON Contract

Each help article keeps these fields:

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

Suggested meaning:

- `id`: stable internal identifier
- `screen`: app screen route or logical screen key
- `category`: top-level grouping in the left tree
- `summary`: one-line overview shown in the detail hero
- `why_it_matters`: business explanation
- `steps`: usage instructions
- `features`: chips/tags
- `quick_questions`: suggested AI prompts
- `automation_examples`: action commands the AI can perform or simulate

## 12. Backend And Static Serving Design

The Help Center uses 2 loading paths from the same source data.

### 12.1 Frontend screen path

The browser loads:

- `/help-docs/catalog.json`

This is served as static content by the FastAPI app.

Implementation pattern:

- mount the local help folder with `StaticFiles`
- keep the Help screen independent from database/API lookup logic

### 12.2 AI/chatbot path

The chatbot loads the same content via:

- [help_catalog.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/ai/help_catalog.py)

This allows the AI assistant to:

- search help topics
- identify relevant screen help
- build grounded help context for answers

This is the key reuse pattern:

- one source of truth for human help and AI help

## 13. AI Integration Pattern

The Help Center was designed to “infuse AI wherever possible”.

That was done in 4 ways:

### 13.1 Global entry point

The screen header has an `Ask Agent` button.

### 13.2 Contextual help prompts

Every article can expose ready-made prompts in `quick_questions`.

### 13.3 Actionable commands

Every article can expose AI-run examples in `automation_examples`.

### 13.4 Shared knowledge source

The chatbot reads the same help catalog, so answers about the application stay aligned with the visible help content.

For another app, this same pattern should be reused.

## 14. Implementation Sequence To Rebuild In Another App

Use this order:

1. Create a local help folder with a `catalog.json`
2. Define a stable article schema
3. Mount the folder as static content
4. Build a dedicated Help screen loader
5. Add the search toolbar
6. Add the two-panel shell
7. Make the left tree and right detail independently scrollable
8. Add article grouping and local search
9. Add top actions: open screen, ask agent, page help
10. Connect the chatbot to the same local help catalog
11. Add action prompts for AI-capable workflows
12. Add cache-busting on JS/CSS includes during active development

## 15. Important Pitfalls We Hit

These are worth carrying into the next build session:

### 15.1 Do not double-bind navigation handlers

If HTML already uses inline `onclick` or `onsubmit`, do not also attach duplicate JS listeners unless you intentionally remove the inline ones.

This previously caused:

- duplicate loads
- screen flipping
- navigation races

### 15.2 Do not rely on page-level scroll for a two-panel help workspace

If the shell height is not constrained, the full page scrolls and the UX feels broken.

Fix:

- explicitly size the Help shell to available viewport height
- set internal overflow on both panels

### 15.3 Do not put Help Center content only in a database

That introduces unnecessary loading risk for a documentation screen.

Local source files are better unless authoring requirements become much more complex.

## 16. Recommended Reuse Template For Another Application

If you want this same feature in another app, keep this exact mental model:

- one local JSON catalog
- one two-panel Help screen
- one shared loader for chatbot grounding
- left side = grouped navigation
- right side = detailed article
- each article contains both human guidance and AI prompts

If the new application has many modules, use these article group types:

- business area
- admin/tools
- operations
- support

## 17. Minimum Acceptance Criteria

For the next build, I would use these acceptance checks:

- Help Center opens from the app navigation
- Search input is visually proportional and usable
- Left tree scrolls independently
- Right detail panel scrolls independently
- Selecting a topic updates the right panel without page jumping
- Selecting a topic resets the detail view to the top
- Articles load from local source files
- Chatbot can answer questions using the same help content
- Help articles can expose AI prompts and action examples
- Mobile layout stacks cleanly

## 18. Short Build Summary

In one sentence:

The Help Center is a local-file-backed, AI-aware, two-panel in-app documentation workspace with grouped navigation on the left, rich contextual guidance on the right, and shared content used by both the UI and the chatbot.
