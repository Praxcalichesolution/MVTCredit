# Gemini Prompt: Radiant Credit High-Level Business Diagram

Use this prompt in Gemini to generate a professional, presentation-grade business feature and data flow diagram.

```text
Create a professional, executive-ready, high-level business feature and data flow diagram for an enterprise credit risk platform titled "Radiant Credit".

Important context:
- Radiant Credit is the business-facing credit application.
- Radiant Nexus is the enterprise data foundation module.
- Data from many upstream systems flows first into Radiant Nexus.
- All other business modules, including Radiant Credit, read curated and controlled data from Radiant Nexus.
- The diagram should assume the Credit Notes and Approval Workflow feature is part of the target-state solution and is already built.

Audience:
- Business users
- Credit officers
- Risk managers
- Operations leaders
- Senior stakeholders

Goal:
- Show what Radiant Credit does in business terms.
- Show how Radiant Nexus acts as the central data foundation.
- Show how users interact with the major credit features.
- Show how data is consumed, enriched, approved, and used downstream.
- Keep the diagram high-level, clean, and non-technical.

Style requirements:
- Do NOT use Mermaid.
- Produce a polished infographic-style diagram suitable for PowerPoint or executive packs.
- Use a clean corporate layout with color-coded zones, rounded boxes, subtle shadows, and directional arrows.
- Make it colorful, professional, and easy to read.
- Include a clear legend.
- Use consistent iconography for users, data sources, approvals, documents, alerts, and analytics.
- Avoid clutter and avoid crossing lines wherever possible.
- The final look should feel like a management consulting deliverable.

Diagram title:
Radiant Credit

Subtitle:
Business Feature and Data Flow Overview Powered by Radiant Nexus

Required layout:

1. Top band: External and Internal Source Systems
Show source groups feeding Radiant Nexus, such as:
- ETRM / trading systems
- ERP and finance systems
- Market data providers
- Credit rating agencies
- KYC / compliance sources
- Collateral and treasury systems
- Document repositories
- Manual user uploads / spreadsheets
- CRM / customer master systems

2. Center foundation layer: Radiant Nexus
This must be visually prominent as the shared data foundation.
Show Radiant Nexus responsibilities in business language:
- Data ingestion
- Data standardization and mapping
- Data quality controls
- Golden counterparty and hierarchy views
- Historical storage
- Document and file repository
- Curated credit data services
- Governed distribution to downstream modules

3. Main business capability layer: Radiant Credit
Show the major business features as separate colored capability blocks:
- Counterparty Management
- Credit Limits Management
- Credit Notes and Approval Workflow
- Credit Rating Management
- Exposure Monitoring
- Breach / Excess Management
- Pre-Deal Credit Check
- Document Management
- Manual Trade and Exception Capture
- Market Data Support
- Audit, Controls, and Compliance
- AI / Decision Support

4. User interaction layer
Show the main business users interacting with Radiant Credit:
- Credit Analyst
- Credit Officer
- Head of Credit
- Risk Manager
- Trader / Front Office
- Operations / Middle Office
- Compliance / Audit

5. Outcome / downstream action layer
Show business outcomes produced by Radiant Credit:
- Credit approvals and rejections
- Limit setup and maintenance
- Trade decision support
- Breach escalation and remediation
- Review packs and monitoring actions
- Management reporting and dashboards
- Audit trail and regulatory evidence

Required emphasis for Credit Notes and Approval Workflow:
- Show Credit Notes as a formal decision package used for new limits, renewals, temporary increases, annual reviews, and breach remediation decisions.
- Show that a Credit Note can be linked to a counterparty, a limit request, or a breach event.
- Show that users draft, submit, review, approve, reject, or archive a Credit Note.
- Show that approvals may require dual approval / four-eyes checks and senior escalation.
- Show that the approved Credit Note becomes part of the audit and decision record.
- Show that Credit Notes are a core feature, not a side note.

Legend requirements:
Include a visual legend for:
- Source systems
- Radiant Nexus shared data foundation
- Business feature modules
- User roles
- Approval / workflow steps
- Downstream business outcomes
- Data flow arrows

Content rules:
- Use business-friendly labels, not technical API or table names.
- Avoid code, JSON, SQL, schema notation, or developer jargon.
- Keep it high-level, structured, and readable in one slide.
- Make sure Radiant Nexus is clearly shown as the hub through which enterprise data is curated and shared.
- Make sure Radiant Credit is shown as the business application consuming that governed data.

Output requested:
- A high-resolution diagram
- A version optimized for PowerPoint
- A short caption summarizing the business value of Radiant Credit and Radiant Nexus
```
