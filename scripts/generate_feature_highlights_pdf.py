from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs" / "implementation"
OUTPUT_PDF = DOCS_DIR / "RADIANT_CREDIT_FEATURE_HIGHLIGHTS_2026-06-16.pdf"
FEATURE_IMAGE = DOCS_DIR / "credit_application_business_feature_diagram.png"


def build_styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="TitleAccent",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=26,
            leading=30,
            textColor=colors.HexColor("#0F3D56"),
            alignment=TA_CENTER,
            spaceAfter=14,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SubTitleAccent",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=11,
            leading=15,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#4A5D6A"),
            spaceAfter=18,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionAccent",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=20,
            textColor=colors.HexColor("#124E78"),
            spaceBefore=10,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SubSectionAccent",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=colors.HexColor("#1D6F8C"),
            spaceBefore=6,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodyAccent",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#243746"),
            spaceAfter=6,
        )
    )
    return styles


def bullet_html(items):
    rows = "".join(f"<li>{item}</li>" for item in items)
    return f"<ul>{rows}</ul>"


def feature_table(styles):
    data = [
        ["Feature", "Business Purpose", "Why It Matters"],
        ["Counterparty Management", "Maintain the master relationship record.", "Improves data quality and relationship control."],
        ["Credit Limit Management", "Manage approved credit capacity.", "Shows headroom, utilization, and structural controls."],
        ["Credit Notes", "Record formal business recommendations.", "Creates a reusable decision pack instead of offline notes."],
        ["Approval Workflow", "Control review and sign-off.", "Supports authority rules, escalation, and auditability."],
        ["Pre-Deal Credit Check", "Validate deals before commitment.", "Reduces unapproved risk before exposure is created."],
        ["Exposure Monitoring", "Track live risk build-up.", "Improves visibility into pressure and concentration."],
        ["Breach Management", "Resolve exceptions in a controlled way.", "Strengthens response to policy or limit breaks."],
        ["AI Decision Support", "Accelerate analysis and communication.", "Helps teams move faster without weakening governance."],
    ]

    table = Table(data, colWidths=[1.55 * inch, 2.05 * inch, 2.7 * inch], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#124E78")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("LEADING", (0, 0), (-1, -1), 11),
                ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F6FAFD"), colors.HexColor("#EAF3F8")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#AFC8D6")),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#7AA6C2")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def build_story():
    styles = build_styles()
    story = []

    story.append(Spacer(1, 0.25 * inch))
    story.append(Paragraph("Radiant Credit", styles["TitleAccent"]))
    story.append(
        Paragraph(
            "Business Feature Highlights<br/>AI-Enabled Credit Decisioning, Governance, and Oversight",
            styles["SubTitleAccent"],
        )
    )
    story.append(HRFlowable(width="90%", thickness=1.1, color=colors.HexColor("#7AA6C2")))
    story.append(Spacer(1, 0.18 * inch))
    story.append(
        Paragraph(
            "Radiant Credit is the business-facing credit risk application built on top of Radiant Nexus, the shared enterprise data foundation. "
            "It gives business users one place to manage counterparties, limits, exposures, approvals, and AI-assisted credit decisions.",
            styles["BodyAccent"],
        )
    )

    if FEATURE_IMAGE.exists():
        story.append(Spacer(1, 0.1 * inch))
        story.append(Image(str(FEATURE_IMAGE), width=7.0 * inch, height=3.6 * inch))

    story.append(Spacer(1, 0.18 * inch))
    story.append(Paragraph("Executive Summary", styles["SectionAccent"]))
    story.append(
        Paragraph(
            bullet_html(
                [
                    "Manage counterparties, limits, supporting documents, and live credit controls in one place.",
                    "Use formal Credit Notes and Approval Workflow to govern key decisions such as new limits, renewals, temporary increases, and breach remediation.",
                    "Use AI to speed up summaries, drafting, triage, and portfolio insight while keeping final decisions with business users.",
                    "Create stronger transparency through structured workflows, visible approval trails, and audit-ready evidence.",
                ]
            ),
            styles["BodyAccent"],
        )
    )

    story.append(Paragraph("Core Feature Overview", styles["SectionAccent"]))
    story.append(feature_table(styles))

    story.append(Spacer(1, 0.16 * inch))
    story.append(Paragraph("Priority Business Capabilities", styles["SectionAccent"]))

    sections = [
        (
            "Counterparty And Limit Control",
            [
                "Maintain accurate counterparty records and review cycles.",
                "Store approved limit structures, utilization, tenor rules, and headroom.",
                "Support uploads and operational maintenance so the platform remains usable in real business conditions.",
            ],
        ),
        (
            "Credit Notes And Approvals",
            [
                "Create a formal decision package linked to a counterparty, limit request, or breach event.",
                "Capture business summary, rationale, requested amount, tenor, and conditions.",
                "Route the note through submit, approve, reject, escalate, and archive states.",
                "Support delegated authority and four-eyes approval controls.",
            ],
        ),
        (
            "Pre-Deal, Exposure, And Breach Oversight",
            [
                "Check proposed business activity before commitment.",
                "Monitor live exposure, utilization pressure, and concentration.",
                "Capture and resolve breaches through a controlled exception workflow.",
            ],
        ),
        (
            "AI Decision Support",
            [
                "Generate counterparty summaries and review narratives.",
                "Assist with Credit Note drafting and breach triage.",
                "Help users prioritize urgent issues and summarize portfolio conditions for management.",
                "Accelerate analysis without replacing business approval authority.",
            ],
        ),
    ]

    for title, items in sections:
        story.append(Paragraph(title, styles["SubSectionAccent"]))
        story.append(Paragraph(bullet_html(items), styles["BodyAccent"]))

    story.append(PageBreak())
    story.append(Paragraph("How The Business Flow Works", styles["SectionAccent"]))
    story.append(
        Paragraph(
            bullet_html(
                [
                    "Source data is gathered from multiple systems and standardized in Radiant Nexus.",
                    "Radiant Credit consumes governed data from Radiant Nexus for business use.",
                    "Users manage counterparties, limits, reviews, documents, and exceptions.",
                    "New transactions are checked against approved credit capacity before commitment.",
                    "Exposure and utilization are monitored continuously.",
                    "When a formal credit decision is needed, a Credit Note is drafted and submitted.",
                    "Approvers review the request using delegated authority and escalation rules.",
                    "The final outcome is recorded as part of the permanent business and audit trail.",
                ]
            ),
            styles["BodyAccent"],
        )
    )

    story.append(Paragraph("Business Benefits", styles["SectionAccent"]))
    story.append(
        Paragraph(
            bullet_html(
                [
                    "Faster and more structured credit decisions",
                    "Better visibility into exposure, utilization, and exceptions",
                    "Stronger governance through formal approvals",
                    "Better use of AI to reduce manual drafting and triage effort",
                    "Improved management reporting and audit readiness",
                ]
            ),
            styles["BodyAccent"],
        )
    )

    story.append(Paragraph("Key Message For Stakeholders", styles["SectionAccent"]))
    story.append(
        Paragraph(
            "Radiant Credit is not just a register of limits and names. It is a business control platform that combines governed data, "
            "workflow, approvals, oversight, and AI-enabled decision support into one operating model.",
            styles["BodyAccent"],
        )
    )

    return story


def add_page_frame(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(colors.HexColor("#124E78"))
    canvas.rect(0, A4[1] - 24, A4[0], 24, fill=1, stroke=0)
    canvas.setFillColor(colors.HexColor("#4A5D6A"))
    canvas.setFont("Helvetica", 8)
    canvas.drawString(doc.leftMargin, 18, "Radiant Credit Feature Highlights")
    canvas.drawRightString(A4[0] - doc.rightMargin, 18, f"Page {canvas.getPageNumber()}")
    canvas.restoreState()


def main():
    doc = SimpleDocTemplate(
        str(OUTPUT_PDF),
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=42,
        bottomMargin=32,
        title="Radiant Credit Feature Highlights",
        author="OpenAI Codex",
    )
    doc.build(build_story(), onFirstPage=add_page_frame, onLaterPages=add_page_frame)
    print(f"Created {OUTPUT_PDF}")


if __name__ == "__main__":
    main()
