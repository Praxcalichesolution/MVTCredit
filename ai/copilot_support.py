"""
Deterministic help and UI-action planning for the chat copilot.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ai.help_catalog import build_help_context, get_help_article, search_help


@dataclass
class CopilotSupportPlan:
    direct_response: str | None = None
    bypass_ai: bool = False
    help_matches: list[dict] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)
    extra_context: str = ""


SCREEN_ALIASES = {
    "dashboard": ["dashboard", "home", "start page"],
    "executive-dashboard": ["executive dashboard", "cro dashboard", "executive view", "chief risk officer dashboard"],
    "counterparties": ["counterparties", "counterparty", "counterparty master"],
    "limits": ["limits", "credit limits", "limit screen"],
    "pre-deal": ["pre-deal", "predeal", "pre deal"],
    "manual-trades": ["manual trade", "manual trades", "trade desk", "manual trade desk"],
    "exposures": ["exposures", "exposure", "exposure view"],
    "breaches": ["breaches", "breach", "excesses", "excess"],
    "ratings": ["ratings", "rating"],
    "config": ["config", "configuration", "settings", "delegation", "reference data"],
    "market-data": ["market data", "market-data", "fx points", "curve maintenance"],
    "help": ["help", "documentation", "docs", "guide"],
}


TASK_PATTERNS = {
    "manual-trades": {
        "verbs": ["create manual trade", "add manual trade", "book manual trade"],
        "opener": "showManualTradeModal",
        "response_title": "manual trade",
        "required_fields": [
            "counterparty_id",
            "internal_entity",
            "trade_type",
            "product",
            "direction",
            "notional_volume",
            "volume_unit",
            "trade_date",
            "delivery_start",
            "delivery_end",
            "price_type",
        ],
        "field_aliases": {
            "counterparty": "counterparty_id",
            "counterpartyid": "counterparty_id",
            "notional": "notional_volume",
            "mtm": "current_mtm",
            "currency": "trade_currency",
        },
    },
    "market-data": {
        "verbs": ["create market data point", "add market data point", "create market data", "add market data"],
        "opener": "showMarketDataModal",
        "response_title": "market data point",
        "required_fields": [
            "price_type",
            "instrument_key",
            "as_of_datetime",
            "value",
        ],
        "field_aliases": {
            "type": "price_type",
            "instrument": "instrument_key",
            "asof": "as_of_datetime",
            "currency": "quote_currency",
        },
    },
}


def _normalize(value: str) -> str:
    return " ".join(str(value or "").lower().replace("_", " ").replace("-", " ").split())


def _build_help_actions(article: dict) -> list[dict]:
    actions = [
        {
            "type": "navigate",
            "screen": "help",
            "params": {"article": article["id"]},
            "label": f"Open {article['title']} Documentation",
        }
    ]
    if article.get("screen") and article["screen"] != "help":
        actions.append(
            {
                "type": "navigate",
                "screen": article["screen"],
                "label": f"Go To {article['title']}",
            }
        )
    return actions


def _detect_navigation_target(message: str) -> str | None:
    normalized = _normalize(message)
    navigation_words = ("open", "go to", "take me to", "show me", "navigate to")
    if not any(word in normalized for word in navigation_words):
        return None

    for screen, aliases in SCREEN_ALIASES.items():
        if any(alias in normalized for alias in aliases):
            return screen
    return None


def _extract_assignments(message: str) -> dict[str, str]:
    matches = re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(\"[^\"]*\"|'[^']*'|[^,\n;]+)", message)
    result: dict[str, str] = {}
    for key, raw_value in matches:
        value = raw_value.strip().strip('"').strip("'").strip()
        result[_normalize(key).replace(" ", "_")] = value
    return result


def _build_task_plan(screen: str, message: str) -> CopilotSupportPlan | None:
    task = TASK_PATTERNS[screen]
    normalized = _normalize(message)
    if not any(verb in normalized for verb in task["verbs"]):
        return None

    fields = _extract_assignments(message)
    normalized_fields: dict[str, str] = {}
    for key, value in fields.items():
        field_key = task["field_aliases"].get(key, key)
        normalized_fields[field_key] = value

    missing = [field for field in task["required_fields"] if not normalized_fields.get(field)]
    article = get_help_article(screen)
    help_matches = [article] if article else search_help(screen, limit=1)
    if missing:
        example = (article or {}).get("automation_examples", [])
        response = (
            f"I can automate this {task['response_title']} entry, but I still need: "
            f"{', '.join(missing)}.\n\n"
            f"Use `field=value` pairs in one message. Example:\n"
            f"{example[0] if example else 'Create record: field=value, field=value'}"
        )
        return CopilotSupportPlan(
            direct_response=response,
            bypass_ai=True,
            help_matches=help_matches,
            actions=_build_help_actions(article) if article else [],
        )

    response = (
        f"I'll open the {article['title'] if article else screen} workflow, place the values into the form, "
        f"and submit it for you."
    )
    return CopilotSupportPlan(
        direct_response=response,
        bypass_ai=True,
        help_matches=help_matches,
        actions=[
            {
                "type": "workflow",
                "screen": screen,
                "opener": task["opener"],
                "form_selector": "#modal-content form",
                "fields": normalized_fields,
                "submit": True,
                "auto_execute": True,
                "label": f"Create {task['response_title']}",
            }
        ] + (_build_help_actions(article) if article else []),
    )


def plan_copilot_support(message: str, screen_context: str = "") -> CopilotSupportPlan:
    question = str(message or "").strip()
    help_matches = search_help(question, limit=3)
    extra_context = build_help_context(question, screen_context, limit=3)

    for screen in TASK_PATTERNS:
        plan = _build_task_plan(screen, question)
        if plan:
            plan.extra_context = extra_context
            return plan

    nav_target = _detect_navigation_target(question)
    if nav_target:
        article = get_help_article(nav_target)
        return CopilotSupportPlan(
            direct_response=(
                f"I can take you straight to {article['title'] if article else nav_target}. "
                "Use the action below to jump there."
            ),
            bypass_ai=True,
            help_matches=[article] if article else help_matches,
            actions=[
                {
                    "type": "navigate",
                    "screen": nav_target,
                    "label": f"Open {article['title'] if article else nav_target}",
                }
            ] + (_build_help_actions(article) if article else []),
            extra_context=extra_context,
        )

    normalized = _normalize(question)
    help_intents = (
        "how do i",
        "how can i",
        "where do i",
        "what does",
        "help",
        "documentation",
        "docs",
        "guide",
    )
    if help_matches and any(intent in normalized for intent in help_intents):
        article = help_matches[0]
        steps = "\n".join(f"- {step}" for step in article.get("steps", [])[:3])
        response = (
            f"Best match: **{article['title']}**\n"
            f"{article['summary']}\n\n"
            f"How to use it:\n{steps}"
        )
        return CopilotSupportPlan(
            direct_response=response,
            bypass_ai=True,
            help_matches=help_matches,
            actions=_build_help_actions(article),
            extra_context=extra_context,
        )

    return CopilotSupportPlan(
        help_matches=help_matches,
        actions=[],
        extra_context=extra_context,
    )
