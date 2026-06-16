"""
MVT Credit System — default AppConfig seed.
run_config_seed(db) inserts all default keys if they do not already exist.
Idempotent — safe to run on every startup.
"""
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


# (key, value, description)
DEFAULT_CONFIG: list[tuple[str, str, str]] = [
    # ---- Core credit settings ------------------------------------------------
    ("credit.base_currency",        "USD",          "Base currency for all credit limits and exposure calculations"),
    ("credit.default_limit_type",   "MAR",          "Default limit type when creating new limits (MAR/DeliveryVolume/PFE)"),
    ("credit.default_limit_kind",   "Hard",         "Default limit kind (Hard/Soft/Reserve/Ratchet)"),
    ("credit.default_tenor_buy",    "365",          "Default maximum buy tenor in days"),
    ("credit.default_tenor_sell",   "365",          "Default maximum sell tenor in days"),
    ("credit.breach_alert_email",   "credit@company.com", "Email address for breach/excess notifications"),
    ("credit.review_warning_days",  "14",           "Warn N days before next review date"),
    ("credit.reservation_ttl_hours","48",           "Default limit reservation expiry in hours"),

    # ---- UI risk colour thresholds -------------------------------------------
    ("ui.risk_colour_green_max",    "70",           "Utilisation % below which limit bar is shown in green"),
    ("ui.risk_colour_amber_max",    "90",           "Utilisation % below which limit bar is shown in amber (above green threshold)"),
    ("ui.risk_colour_red_min",      "90",           "Utilisation % at or above which limit bar is shown in red"),
    ("ui.risk_colour_closed",       "#6B7280",      "Hex colour for Closed/Inactive limits"),
    ("ui.risk_colour_watchlist",    "#F59E0B",      "Hex colour for Watchlist status"),
    ("ui.dashboard_refresh_sec",    "30",           "Dashboard auto-refresh interval in seconds"),
    ("ui.theme_mode",               "light",        "Default application theme (light/dark)"),
    ("ui.font_family",              '"Segoe UI", "Helvetica Neue", Arial, sans-serif', "Primary font family for the application shell, forms, tables, modals, and help center"),
    ("ui.font_size_body",           "16",           "Base body text size in pixels for all standard screen copy"),
    ("ui.font_size_detail",         "15",           "Detail and secondary paragraph text size in pixels"),
    ("ui.font_size_caption",        "13",           "Caption and supporting metadata text size in pixels"),
    ("ui.font_size_label",          "12",           "Form labels, table headers, and eyebrow label text size in pixels"),
    ("ui.font_size_page_title",     "30",           "Primary page heading size in pixels"),
    ("ui.font_size_section_title",  "22",           "Section and sub-heading size in pixels"),
    ("ui.font_size_card_title",     "18",           "Card and panel title size in pixels"),
    ("ui.font_size_kpi_value",      "32",           "KPI metric value size in pixels"),
    ("ui.font_size_kpi_label",      "12",           "KPI label size in pixels"),
    ("ui.font_size_table",          "15",           "Table body text size in pixels"),
    ("ui.font_size_modal_title",    "22",           "Modal title text size in pixels"),
    ("ui.line_height_body",         "1.6",          "Default line height for body copy"),
    ("ui.line_height_detail",       "1.55",         "Line height for detailed explanatory text"),
    ("ui.line_height_tight",        "1.3",          "Line height for headings and dense labels"),
    ("ui.text_color_heading_light",   "#0f172a",    "Heading text colour for light mode"),
    ("ui.text_color_primary_light",   "#1e293b",    "Primary body text colour for light mode"),
    ("ui.text_color_secondary_light", "#475569",    "Secondary supporting text colour for light mode"),
    ("ui.text_color_muted_light",     "#64748b",    "Muted helper text colour for light mode"),
    ("ui.text_color_heading_dark",    "#f8fafc",    "Heading text colour for dark mode"),
    ("ui.text_color_primary_dark",    "#e2e8f0",    "Primary body text colour for dark mode"),
    ("ui.text_color_secondary_dark",  "#cbd5e1",    "Secondary supporting text colour for dark mode"),
    ("ui.text_color_muted_dark",      "#94a3b8",    "Muted helper text colour for dark mode"),

    # ---- Delegation / approval authority matrix ------------------------------
    ("delegation.analyst.max_limit",        "0",          "Max credit limit an analyst may approve (USD)"),
    ("delegation.officer.max_limit",        "5000000",    "Max credit limit a credit officer may approve (USD)"),
    ("delegation.senior.max_limit",         "25000000",   "Max credit limit a senior officer may approve (USD)"),
    ("delegation.head.max_limit",           "100000000",  "Max credit limit a head credit officer may approve (USD)"),
    ("delegation.require_dual_approval",    "true",       "Require two approvers for limits above delegation.dual_approval_threshold"),
    ("delegation.dual_approval_threshold",  "50000000",   "Threshold above which dual approval is required (USD)"),

    # ---- AI / LLM settings ---------------------------------------------------
    ("ai.provider",                 "claude",       "AI provider for credit analysis (claude/openai/local)"),
    ("ai.model",                    "claude-opus-4-5", "AI model identifier"),
    ("ai.host_url",                 "",             "Host URL for local AI model (leave blank for cloud)"),
    ("ai.api_key_env",              "ANTHROPIC_API_KEY", "Environment variable containing the AI API key"),
    ("ai.credit_brief_enabled",     "true",         "Enable AI-generated credit brief narratives"),
    ("ai.triage_enabled",           "true",         "Enable AI auto-triage for excess events"),
    ("ai.health_score_enabled",     "true",         "Enable AI-computed credit health scoring"),
    ("ai.rating_impact_enabled",    "true",         "Enable AI narrative on rating changes"),
    ("ai.limit_recommend_enabled",  "true",         "Enable AI limit size recommendations"),
    ("ai.max_context_tokens",       "8000",         "Max token budget for AI context window per call"),
    ("ai.response_timeout_sec",     "30",           "AI call timeout in seconds"),

    # ---- Exposure simulation / ETRM feed ------------------------------------
    ("etrm.source",                 "ETRM-Simulator", "ETRM system feeding exposure data"),
    ("etrm.exposure_refresh_min",   "15",           "Exposure data refresh interval in minutes"),
    ("etrm.netting_enabled",        "true",         "Apply ISDA netting to net exposure calculations"),

    # ---- Rating agency mappings (Moody's equivalent scale) ------------------
    ("ratings.scale.Aaa",  "1",   "Moody's Aaa — equivalent ordinal rank"),
    ("ratings.scale.Aa1",  "2",   "Moody's Aa1"),
    ("ratings.scale.Aa2",  "3",   "Moody's Aa2"),
    ("ratings.scale.Aa3",  "4",   "Moody's Aa3"),
    ("ratings.scale.A1",   "5",   "Moody's A1"),
    ("ratings.scale.A2",   "6",   "Moody's A2"),
    ("ratings.scale.A3",   "7",   "Moody's A3"),
    ("ratings.scale.Baa1", "8",   "Moody's Baa1"),
    ("ratings.scale.Baa2", "9",   "Moody's Baa2"),
    ("ratings.scale.Baa3", "10",  "Moody's Baa3"),
    ("ratings.scale.Ba1",  "11",  "Moody's Ba1"),
    ("ratings.scale.Ba2",  "12",  "Moody's Ba2"),
    ("ratings.scale.Ba3",  "13",  "Moody's Ba3"),
    ("ratings.scale.B1",   "14",  "Moody's B1"),
    ("ratings.scale.B2",   "15",  "Moody's B2"),
    ("ratings.scale.B3",   "16",  "Moody's B3"),

    # ---- Regulatory / compliance defaults ------------------------------------
    ("compliance.max_unsecured_days",   "30",   "Maximum days unsecured credit may remain outstanding"),
    ("compliance.isda_required_above",  "10000000", "USD threshold above which ISDA must be signed"),
    ("compliance.netting_required_above","5000000",  "USD threshold above which netting agreement required"),

    # ---- Platform / feature flags --------------------------------------------
    ("feature.excess_workflow",     "true",     "Enable excess approval workflow"),
    ("feature.limit_reservation",   "true",     "Enable real-time limit reservation for traders"),
    ("feature.limit_reallocation",  "true",     "Enable limit reallocation between entities"),
    ("feature.document_upload",     "true",     "Enable counterparty document upload and AI extraction"),
    ("feature.audit_log",           "true",     "Enable comprehensive audit logging"),
    ("platform.version",            "1.0.0",    "MVT Credit System version"),
    ("platform.timezone",           "UTC",      "Platform default timezone"),
    ("platform.date_format",        "YYYY-MM-DD", "Display date format"),
]


def run_config_seed(db):
    """
    Insert all default AppConfig rows that do not already exist.
    Idempotent — will not overwrite existing values.
    """
    from database.models import AppConfig

    inserted = 0
    skipped = 0

    for key, value, description in DEFAULT_CONFIG:
        existing = db.query(AppConfig).filter(AppConfig.key == key).first()
        if existing is None:
            db.add(AppConfig(key=key, value=value, description=description))
            inserted += 1
        else:
            skipped += 1

    if inserted:
        db.commit()

    logger.info(
        "Config seed: %d inserted, %d already existed (total %d keys).",
        inserted, skipped, len(DEFAULT_CONFIG),
    )
    return inserted


if __name__ == "__main__":
    import sys, os
    logging.basicConfig(level=logging.INFO)
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from database.db import SessionLocal, init_db
    init_db()
    db = SessionLocal()
    try:
        run_config_seed(db)
    finally:
        db.close()
