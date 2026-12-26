# EquipSales360 AI - Enterprise AI Adoption & Solutions Intelligence Platform

An advisory platform that helps an organisation decide **whether, where and how** to adopt AI - and keeps people accountable
for every decision. It grew out of your EquipSales360 industrial sales app; **all of your original data and the original app are preserved**.

## Quick start
```
pip install -r requirements.txt
python -m streamlit run app.py
```
Open the address Streamlit prints (usually http://localhost:8501).

* **My workspace** is your own database (`equipsales360.db`). On first start the app upgrades it in place and first writes an
  automatic backup to `data/backups/`. Your original customers, leads, territories, projects, etc. are untouched.
* **ABC Manufacturing - demonstration** is a separate, generated database (`data/abc_demo.db`) with a fictional company.
  Everything in it is fictional or simulated and is labelled so on every page. Reset it any time in Settings (Administrator role).
* The previous 12-module app still runs: `python -m streamlit run legacy_app.py`. Its data is also viewable (read-only) under **Legacy Data**.

## The 16 AI modules (19 navigation entries)
| # | Module | Page |
|---|---|---|
| 1 | Enterprise AI Transformation Dashboard | Dashboard |
| 2 | Business Problem Discovery | Business Discovery |
| 3 | AI Opportunity Assessment (10 criteria, 5 classes, explained) | Opportunity Assessment |
| 4 | AI Solution & Vendor Marketplace (verification statuses) | Solution Marketplace |
| 5 | AI Solution Matching (explainable weights) | Solution Matching |
| 6 | Solution Evaluation & Comparison (no auto-winner) | Solution Evaluation |
| 7 | AI Business Case & ROI (3 scenarios, 3-year TCO, payback) | Business Case & ROI |
| 8 | AI Readiness (12 categories) | AI Readiness |
| 9 | AI Project & Opportunity Management (12 stages with gates) | Project Management |
| 10 | Customer Adoption & Success | Adoption & Success |
| 11 | Stakeholder Engagement | Stakeholder Engagement |
| 12 | AI Transformation Reports (11 reports, CSV + PDF) | Reports |
| 13 | AI Adoption & Implementation Planner (30/60/90 days) | Adoption Planner |
| 14 | AI Performance & Reliability Monitor | Performance Monitor |
| 15 | Human Decision & AI Governance Centre (audit trail) | Human Decision Centre |
| 16 | **AI-Powered Market & Territory Intelligence** (new) | Territory Intelligence |
| - | AI Assistant, Legacy Data, Settings | supporting pages |

## Industrial Equipment Suite (your original 12 modules, now inside app.py)
The sidebar has two sections: **AI Adoption Platform** and **Industrial Equipment Suite**. A pre-sales engineer can serve one client on both sides in the same session.

| Equipment Suite page | Original module |
|---|---|
| Equipment Dashboard | Dashboard |
| Territory Overview | Territory Intelligence (original) |
| Customers & Leads | Customers & Leads (add / update stage) |
| Site Assessment | Site Assessment (form + records) |
| Equipment Library | Equipment Library |
| Equipment Recommendation | Equipment Recommendation (suitability scoring) |
| Equipment Comparison | Equipment Comparison |
| Productivity & ROI | Productivity & ROI calculator |
| Sales Pipeline | Sales Management |
| After-Sales (AMC) | After-Sales |
| Field Activities | Field Activities Management |
| Equipment Reports | Reports |

* The pages are generated from the blocks of `legacy_app.py`; a test proves each ported page body is *identical* code. They still call `database.py`, `sales_targets.py`, `after_sales_db.py`, `field_activities_db.py` and `field_activities_page.py`. Those files and `legacy_app.py` are unchanged; `python -m streamlit run legacy_app.py` still works on its own.
* **My workspace only.** These modules are wired to your own `equipsales360.db`. In the demonstration workspace the suite explains this and shows nothing, so demo banners are never mixed with your real records and the demo cannot change them.
* **Viewer role is read-only** here too: every Save button is disabled. Analyst, Approver and Administrator can save.
* **Not in the AI audit trail:** equipment-suite saves use the original functions and, as before, are not written to the governance audit log. No migration or existing table was changed.
* The two sections share one selection: choosing a page in one section clears the other.
* The pages are 12 files named `pages/equip_*.py`. Their entry point is `render_page(ctx)` (not `render`) because the original code uses `ui_theme.render`.

## Market & Territory Intelligence (module 16)
Connects territory data with customer discovery, solution demand and a consultative sales brief. Four tabs:
1. **Territory Opportunity Overview** - KPIs (total addressable demand, average score, high-priority territories), a comparison chart and table, and an Add / Update form.
2. **Customer & Market Discovery** - filter by region and industry; see account density, demand per account, AI readiness and operational bottlenecks. It also shows your *original* territory, customer, lead and target records read-only (nothing is changed).
3. **AI Solution Demand Matrix** - ranks the solutions in *your* Solution Marketplace catalogue (plus matching models from your legacy equipment library, if any) against the territory's pain points, with a per-customer ROI / payback **estimate**. The estimate uses editable illustrative assumptions (shown on the page) and is labelled as an estimate.
4. **AI Sales Strategy & Playbook** - choose a territory and buyer persona to get a value proposition, three discovery questions, an outreach message (email / LinkedIn) and a recommended next action, with copy and download.

* **Opportunity Index (0-100)** = 50% addressable demand (full at INR 50 crore) + 20% active-account density (full at 100 accounts) + 30% AI readiness (0-100). It is computed by the app, never typed in, and is a ranking aid, not a forecast.
* **Works offline.** Without an API key the brief is produced by a deterministic rule-based template (clearly labelled). With `AI_PROVIDER` and a key (see above) a live model is used; if its call fails or its answer is unusable, the app falls back to the template and says so. Live calls remain untested here (see TEST_REPORT.md).
* **Data:** one new table, `territory_intelligence` (migration 4, `CREATE TABLE IF NOT EXISTS`, so older databases upgrade without data loss). The five illustrative territories (Kakinada & Visakhapatnam, Hyderabad, Ahmedabad, Jamshedpur & Odisha, Pune) are seeded **only into the demonstration workspace** and are labelled illustrative, not market research. Your own workspace is never seeded.
* The Executive Summary report gains a "Market & territory intelligence" section when territories exist.

## Principles built into the code (not only the screens)
* **Humans decide.** Approve / reject / request evidence / modify require the Approver or Administrator role and a written reason.
  The AI assistant has no role that can decide. A project cannot reach *Approved* without an approver approving its business case,
  and cannot start implementation without an approved plan. Editing an approved plan invalidates the approval.
* **Honest classification.** The assessment ignores whether the requester *wants* AI. It will say "Traditional Automation", "Process
  Improvement" or "Not Currently Suitable" when that is the better answer, and lists missing information.
* **No invented facts.** The marketplace starts empty (plus four generic, clearly labelled *category* descriptions with **no vendors and no prices**).
  Entries marked Verified need a source. Matching excludes criteria it cannot assess instead of guessing.
* **Honest monitoring.** Rates are not presented as conclusions below 30 labelled cases; confidence intervals are shown; few real failures trigger a warning.
* **Labelled data.** Every adoption, stakeholder and performance record carries Actual / Estimated / Demonstration (simulated). Reports tag every section Fact / Assumption / Estimate / Simulated.
* **Audit trail.** Append-only (database triggers block edits/deletes) and hash-chained, so tampering is detectable (Settings and Decision Centre verify the chain).

## AI assistant and providers
Default is **Demo mode**: fixed rule-based templates, clearly labelled, no network, no key. To use a live model set environment variables
before starting (see `.env.example`):
```
# Windows PowerShell                          # macOS / Linux
$env:AI_PROVIDER="anthropic"                  export AI_PROVIDER=anthropic
$env:ANTHROPIC_API_KEY="your-key"             export ANTHROPIC_API_KEY=your-key
python -m streamlit run app.py                python -m streamlit run app.py
```
`AI_PROVIDER=openai` with `OPENAI_API_KEY` works the same way. If the key is missing or a call fails, the app says so and shows demo output instead.
Prompts sent to a live provider contain the selected problem's text from your database - do not enable it for confidential data without approval.
**Limitation:** the live OpenAI/Anthropic calls could not be run during development (no keys or internet in the build environment). Request building and response parsing are unit-tested against simulated HTTP responses only.

## Roles are a demonstration control
The sidebar role selector (Viewer / Analyst / Approver / Administrator) is **not authentication**. Anyone can switch roles; it shows how permissions
and the audit trail work. Add real sign-in before multi-user use.

## Project layout
```
app.py            new shell (navigation + workspace + role)      legacy_app.py   the previous 12-module app (unchanged logic)
pages/            one module per file (equip_*.py = ported equipment suite)                            services/       business rules (no UI code), fully tested
db/               connection + versioned migrations               ai/             provider adapter (OpenAI, Anthropic, Demo) + assistant
reports/          report builders + CSV/PDF export                components/     shared UI helpers
config/           paths, logging                                  tests/          pytest suite (see TEST_REPORT.md)
ui_theme.py       design system (extended)                        backups/        verified copy of your original DB + original ZIP
database.py, after_sales_db.py, field_activities_db.py, sales_targets.py, field_activities_page.py   original modules, untouched
```
Database changes: only **new tables** were added (migrations 1-3). No legacy table was altered, dropped or rewritten.

## Running the tests
```
python -m pytest tests -q
python tests/make_test_report.py      # rewrites TEST_REPORT.md
```

## Known limitations
See TEST_REPORT.md ("Not tested / limitations"). In short: single-user SQLite; no real authentication; live AI providers untested; PDF uses
standard fonts (rupee shown as "INR"); the Inter web font needs internet (a system font is used offline); data in the marketplace is only as good as what you enter.
