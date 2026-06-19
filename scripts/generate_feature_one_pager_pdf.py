from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs" / "implementation"
OUTPUT_PDF = DOCS_DIR / "RADIANT_CREDIT_ONE_PAGER_2026-06-16.pdf"
DIAGRAM_PATH = DOCS_DIR / "credit_application_business_feature_diagram.png"


PAGE_WIDTH, PAGE_HEIGHT = landscape(A4)
MARGIN = 28


FEATURES = [
    ("Counterparty Management", "Maintains the core business record for each counterparty."),
    ("Credit Limit Management", "Stores approved capacity, utilization, tenor structure, and headroom."),
    ("Credit Notes", "Creates the formal decision package for major credit actions."),
    ("Approval Workflow", "Supports review, approval, rejection, escalation, and four-eyes control."),
    ("Pre-Deal Credit Check", "Checks proposed transactions before commitment."),
    ("Exposure Monitoring", "Shows where exposure is building across names and the portfolio."),
    ("Breach Management", "Captures and manages exceptions when rules are exceeded."),
    ("Rating Management", "Tracks rating views that inform credit appetite and escalation."),
    ("Document Management", "Keeps supporting evidence close to the business record."),
    ("AI Decision Support", "Speeds up summaries, drafting, triage, and prioritization."),
]

STANDOUTS = [
    "Governed credit decisions in one platform",
    "AI-assisted analysis with human approval control",
    "Formal Credit Notes and approvals linked to live exposure and limits",
]

AI_ACTIONS = [
    "Drafts counterparty and portfolio summaries",
    "Helps prepare Credit Notes and review commentary",
    "Triages breaches and highlights priority actions",
    "Speeds up first-pass analysis for credit teams",
]

OUTCOMES = [
    "Faster decisions",
    "Better control",
    "Stronger governance",
    "Better audit readiness",
]


def draw_header(c: canvas.Canvas):
    c.setFillColor(colors.HexColor("#0F3D56"))
    c.rect(0, PAGE_HEIGHT - 44, PAGE_WIDTH, 44, fill=1, stroke=0)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 24)
    c.drawString(MARGIN, PAGE_HEIGHT - 30, "Radiant Credit")

    c.setFont("Helvetica", 11)
    c.drawRightString(
        PAGE_WIDTH - MARGIN,
        PAGE_HEIGHT - 28,
        "Business Feature Highlights",
    )


def draw_subheader(c: canvas.Canvas, top_y: float):
    box_y = top_y - 56
    box_h = 44
    box_w = (PAGE_WIDTH - (2 * MARGIN) - 20) / 3
    boxes = [
        ("Radiant Nexus", "Shared data foundation and governed business data source."),
        ("Radiant Credit", "Business-facing credit decisioning and control platform."),
        ("Embedded AI", "Speeds up analysis and drafting without replacing approvals."),
    ]

    x = MARGIN
    for title, body in boxes:
        c.setFillColor(colors.HexColor("#EAF4F8"))
        c.setStrokeColor(colors.HexColor("#9FC2D3"))
        c.roundRect(x, box_y, box_w, box_h, 8, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#124E78"))
        c.setFont("Helvetica-Bold", 10.5)
        c.drawString(x + 10, box_y + 28, title)
        c.setFillColor(colors.HexColor("#304654"))
        c.setFont("Helvetica", 8.5)
        c.drawString(x + 10, box_y + 13, body)
        x += box_w + 10
    return box_y - 14


def draw_highlight_row(c: canvas.Canvas, top_y: float):
    row_h = 74
    gap = 10
    box_w = (PAGE_WIDTH - (2 * MARGIN) - (2 * gap)) / 3
    items = [
        ("Why It Stands Out", STANDOUTS, colors.HexColor("#F2F7FB")),
        ("AI In Action", AI_ACTIONS, colors.HexColor("#EEF8F4")),
        ("Business Outcomes", OUTCOMES, colors.HexColor("#F5F6FB")),
    ]

    x = MARGIN
    y = top_y - row_h
    for title, rows, fill in items:
        c.setFillColor(fill)
        c.setStrokeColor(colors.HexColor("#C7D9E3"))
        c.roundRect(x, y, box_w, row_h, 8, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#124E78"))
        c.setFont("Helvetica-Bold", 10.5)
        c.drawString(x + 10, y + row_h - 16, title)
        c.setFillColor(colors.HexColor("#425866"))
        c.setFont("Helvetica", 8.0)
        line_y = y + row_h - 30
        for row in rows:
            c.drawString(x + 12, line_y, f"- {row}")
            line_y -= 11
        x += box_w + gap
    return y - 12


def draw_feature_panel(c: canvas.Canvas, x: float, y_top: float, width: float, height: float):
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor("#C7D9E3"))
    c.roundRect(x, y_top - height, width, height, 10, fill=1, stroke=1)

    c.setFillColor(colors.HexColor("#124E78"))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(x + 12, y_top - 22, "Feature Descriptions")

    c.setFillColor(colors.HexColor("#4F6472"))
    c.setFont("Helvetica", 8.8)
    c.drawString(x + 12, y_top - 36, "Short business descriptions for stakeholder communication.")

    current_y = y_top - 54
    bullet_color = colors.HexColor("#0F766E")
    name_color = colors.HexColor("#16394D")
    body_color = colors.HexColor("#425866")

    for name, desc in FEATURES:
        if current_y < (y_top - height + 18):
            break
        c.setFillColor(bullet_color)
        c.circle(x + 9, current_y + 3, 2.2, fill=1, stroke=0)

        c.setFillColor(name_color)
        c.setFont("Helvetica-Bold", 8.9)
        c.drawString(x + 16, current_y, name)

        c.setFillColor(body_color)
        c.setFont("Helvetica", 8.2)
        c.drawString(x + 16, current_y - 11, desc)
        current_y -= 24

def draw_diagram_panel(c: canvas.Canvas, x: float, y_top: float, width: float, height: float):
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor("#C7D9E3"))
    c.roundRect(x, y_top - height, width, height, 10, fill=1, stroke=1)

    c.setFillColor(colors.HexColor("#124E78"))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(x + 12, y_top - 22, "Business Feature Diagram")

    c.setFillColor(colors.HexColor("#4F6472"))
    c.setFont("Helvetica", 8.8)
    c.drawString(x + 12, y_top - 36, "High-level capability view for business audiences.")

    image_top = y_top - 48
    image_bottom = y_top - height + 12
    image_height = image_top - image_bottom
    image_width = width - 24

    if DIAGRAM_PATH.exists():
        image = ImageReader(str(DIAGRAM_PATH))
        iw, ih = image.getSize()
        scale = min(image_width / iw, image_height / ih)
        draw_w = iw * scale
        draw_h = ih * scale
        draw_x = x + (width - draw_w) / 2
        draw_y = image_bottom + (image_height - draw_h) / 2
        c.drawImage(image, draw_x, draw_y, draw_w, draw_h, preserveAspectRatio=True, mask="auto")
    else:
        c.setFillColor(colors.HexColor("#B94A48"))
        c.setFont("Helvetica", 10)
        c.drawString(x + 12, image_top - 20, "Diagram image not found.")


def create_pdf():
    c = canvas.Canvas(str(OUTPUT_PDF), pagesize=landscape(A4))
    draw_header(c)
    content_top = PAGE_HEIGHT - 58
    after_subheader = draw_subheader(c, content_top)
    panel_top = draw_highlight_row(c, after_subheader)

    left_x = MARGIN
    gap = 14
    left_w = 334
    right_x = left_x + left_w + gap
    right_w = PAGE_WIDTH - right_x - MARGIN
    panel_h = PAGE_HEIGHT - 236

    draw_feature_panel(c, left_x, panel_top, left_w, panel_h)
    draw_diagram_panel(c, right_x, panel_top, right_w, panel_h)

    c.setFillColor(colors.HexColor("#506371"))
    c.setFont("Helvetica", 8)
    c.drawString(MARGIN, 14, "Radiant Credit one-pager generated for stakeholder sharing.")
    c.drawRightString(PAGE_WIDTH - MARGIN, 14, "Date: 2026-06-16")

    c.showPage()
    c.save()
    print(f"Created {OUTPUT_PDF}")


if __name__ == "__main__":
    create_pdf()
