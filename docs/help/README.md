Help Center content is stored in this folder so product guidance can be maintained in source without editing Python code.

Current structure:
- `catalog.json`: authoritative Help Center article catalog consumed by the backend loader in `ai/help_catalog.py`

Update flow:
1. Edit `catalog.json`
2. Reload the app or call the help endpoints again
3. The Help Center UI and copilot help responses will reflect the updated content

Build/replication guide:
- Screen and interaction blueprint: [docs/implementation/HELP_CENTER_BLUEPRINT.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/HELP_CENTER_BLUEPRINT.md)

Each article should keep these fields:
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
