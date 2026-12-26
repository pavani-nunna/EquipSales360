import streamlit as st
from datetime import datetime, date, timedelta

from after_sales_db import (
    initialize_after_sales_table,
    get_customer_options,
    add_after_sales_activity,
    get_after_sales_activities,
)
from sales_targets import (
    render_sales_target_tracking,
    get_territory_monthly_target,
    get_monthly_sales_target,
    get_annual_sales_targets
)

from field_activities_page import render_field_activities_page
from field_activities_db import (
    initialize_field_activities_table,
    get_field_activities,
)
from ui_theme import (
    apply_dashboard_theme, render_dashboard_header, render_module_header,
    render_sidebar_brand, render_sidebar_footer,
    section_header, subhead, form_section, note, empty_state, kpi, kpi_grid,
    record_card, record_card_html, plural, text_blocks_html, fields_html, table, table_html, cell_with_sub, pill, Raw, esc,
    bars_html, columns_chart_html, donut_html, progress_html, stage_strip_html,
    panel, checklist, steps, feed_html, csv_bytes, money, render, icon_svg,
    STAGE_COLORS, CHART_COLORS,
)

from database import (
    initialize_database,
    add_customer,
    get_customers,
    add_lead,
    get_leads,
    update_lead_stage,
    add_territory,
    get_territories,
    add_project,
    get_projects,
    add_site_assessment,
    get_site_assessments,
    add_equipment,
    get_equipment
)

st.set_page_config(
    page_title="EquipSales360",
    page_icon="🏗️",
    layout="wide"
)

# Shared presentation layer applies consistently to all 12 modules.
apply_dashboard_theme()

initialize_database()

render_sidebar_brand()

page = st.sidebar.radio(
    "MAIN MENU",
    [
        "Dashboard",
        "Territory Intelligence",
        "Customers & Leads",
        "Site Assessment",
        "Equipment Library",
        "Equipment Recommendation",
        "Equipment Comparison",
        "Productivity & ROI",
        "Sales Management",
        "After-Sales",
        "Field Activities Management",
        "Reports"
    ]
)
render_sidebar_footer()


# DASHBOARD
if page == "Dashboard":

    # Dashboard-specific hero header; shared styling is already active.
    render_dashboard_header()

    # Read the existing records. This section does not create, delete or alter
    # customer, lead, territory, project or activity records.
    # SQLite query helpers may return sqlite3.Row objects. Convert those
    # records to ordinary dictionaries so this dashboard can safely use
    # both ["column"] and .get("column") access.
    def _dashboard_records(rows):
        return [
            dict(row) if hasattr(row, "keys") else row
            for row in (rows or [])
        ]

    customers = _dashboard_records(get_customers())
    leads = _dashboard_records(get_leads())
    territories = _dashboard_records(get_territories())
    projects = _dashboard_records(get_projects())
    assessments = _dashboard_records(get_site_assessments())
    equipment_records = _dashboard_records(get_equipment())

    initialize_after_sales_table()
    after_sales_activities = get_after_sales_activities()
    initialize_field_activities_table()
    field_activities = _dashboard_records(get_field_activities())

    note(
        "Independent academic project inspired by Construction & Mining Machinery "
        "Sales Engineering. This is not an official L&T application. Figures are "
        "based only on records entered in this project; planning estimates are not "
        "company-approved forecasts or engineering guarantees.",
        "brand"
    )

    today = date.today()
    stages = ["New", "Contacted", "Qualified", "Proposal", "Negotiation", "Won", "Lost"]
    stage_probability = {
        "New": 0.10,
        "Contacted": 0.20,
        "Qualified": 0.40,
        "Proposal": 0.60,
        "Negotiation": 0.80,
        "Won": 1.00,
        "Lost": 0.00,
    }

    stage_counts = {
        stage: sum(1 for item in leads if item.get("stage") == stage)
        for stage in stages
    }
    open_leads = [item for item in leads if item.get("stage") not in ("Won", "Lost")]
    open_pipeline = sum(float(item.get("estimated_value") or 0) for item in open_leads)
    weighted_pipeline = sum(
        float(item.get("estimated_value") or 0) * stage_probability.get(item.get("stage"), 0)
        for item in open_leads
    )
    won_value = sum(
        float(item.get("estimated_value") or 0)
        for item in leads if item.get("stage") == "Won"
    )

    # ---- 1. Executive KPIs -------------------------------------------------
    section_header("Business overview", "Customers, leads and pipeline at a glance", 1)
    kpi_grid([
        kpi("Customers", len(customers), "users"),
        kpi("Total leads", len(leads), "layers", "info"),
        kpi("Open opportunities", len(open_leads), "target", "navy"),
        kpi("Won leads", stage_counts["Won"], "check", "success"),
        kpi("Open pipeline", f"₹{open_pipeline:,.0f}", "rupee"),
        kpi("Weighted pipeline", f"₹{weighted_pipeline:,.0f}", "trending", "info"),
        kpi("Won opportunity value", f"₹{won_value:,.0f}", "rupee", "success"),
        kpi("Lost leads", stage_counts["Lost"], "alert", "danger"),
    ], cols=4)

    st.caption(
        "Weighted pipeline is an illustrative planning estimate using stage probabilities "
        "of 10%, 20%, 40%, 60% and 80%. It is not an official sales forecast."
    )

    # ---- 2. Sales performance ---------------------------------------------
    section_header("Monthly sales target", "Target tracker and year-to-date performance", 2)
    target_record = get_monthly_sales_target(today.year, today.month)
    if target_record and hasattr(target_record, "keys"):
        target_record = dict(target_record)

    perf_left, perf_right = st.columns([2, 3], gap="large")
    with perf_left:
        if target_record:
            monthly_target = float(target_record.get("target_amount") or 0)
            achieved_amount = float(target_record.get("achieved_amount") or 0)
            remaining_amount = max(monthly_target - achieved_amount, 0.0)
            achievement_pct = (achieved_amount / monthly_target * 100.0) if monthly_target > 0 else 0.0

            kpi_grid([
                kpi("Month", today.strftime("%B %Y"), "calendar", "navy"),
                kpi("Target", f"₹{monthly_target:,.0f}", "target"),
                kpi("Achieved", f"₹{achieved_amount:,.0f}", "check", "success"),
                kpi("Achievement", f"{achievement_pct:.1f}%", "trending", "info"),
            ], cols=2)
            if monthly_target > 0:
                panel(
                    progress_html(
                        min(max(achievement_pct, 0.0), 100.0),
                        "Progress to monthly target",
                        f"{achievement_pct:.1f}%",
                    )
                    + f'<div class="eq-card-sub" style="margin:10px 0 0">Remaining to target: ₹{remaining_amount:,.0f}</div>'
                )
            else:
                st.caption("A monthly target has not been entered yet.")
        else:
            empty_state(
                f"No sales target saved for {today.strftime('%B %Y')}",
                "Enter the target and manually confirmed achieved amount in Sales Management.",
                "target",
            )

    with perf_right:
        month_labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        annual_records = get_annual_sales_targets(today.year)
        if annual_records:
            by_month = {int(r["target_month"]): r for r in annual_records}
            target_series = [float(by_month[m]["target_amount"] or 0) if m in by_month else 0.0 for m in range(1, 13)]
            achieved_series = [float(by_month[m]["achieved_amount"] or 0) if m in by_month else 0.0 for m in range(1, 13)]
            panel(
                columns_chart_html(month_labels, [target_series, achieved_series],
                                   colors=["#1F3A5F", "#F28C28"], legend=["Target", "Achieved"]),
                f"Target vs achieved — {today.year}",
                "Monthly figures saved in the sales target tracker",
            )
        else:
            empty_state(
                f"No monthly targets saved for {today.year}",
                "Save monthly targets in Sales Management to see the year-to-date trend here.",
                "chart",
            )

    st.caption(
        "Achieved sales are taken only from the manually entered target tracker. "
        "They are not inferred from Won leads because an order booking or invoice "
        "amount and date have not been verified here."
    )

    # ---- 3. Pipeline by stage ---------------------------------------------
    section_header("Sales pipeline by stage", "Lead volume and opportunity value in every stage", 3)
    stage_rows = []
    for stage in stages:
        stage_value = sum(
            float(item.get("estimated_value") or 0)
            for item in leads if item.get("stage") == stage
        )
        stage_rows.append({
            "Stage": stage,
            "Lead count": stage_counts[stage],
            "Opportunity value (₹)": stage_value,
        })

    pipe_left, pipe_right = st.columns([3, 2], gap="large")
    with pipe_left:
        panel(
            bars_html([
                (stage, stage_counts[stage], f"{stage_counts[stage]}", STAGE_COLORS[stage])
                for stage in stages
            ]),
            "Leads by stage",
            "Number of leads currently recorded in each sales stage",
        )
    with pipe_right:
        table(
            ["Stage", "Leads", "Opportunity value"],
            [[pill(r["Stage"]), r["Lead count"], money(r["Opportunity value (₹)"])] for r in stage_rows],
            num_cols=(1, 2), strong_cols=(),
        )

    # ---- 4. Follow-up control ---------------------------------------------
    section_header("Follow-up control", "Overdue and upcoming customer actions", 4)
    follow_up_rows = []

    def _dashboard_date(value):
        if not value:
            return None
        if isinstance(value, date):
            return value
        try:
            return date.fromisoformat(str(value)[:10])
        except (TypeError, ValueError):
            return None

    def _add_follow_up(record_type, record_id, customer_name, due_value, details):
        due_date = _dashboard_date(due_value)
        if due_date is None:
            return
        if due_date < today:
            status = "Overdue"
        elif due_date == today:
            status = "Due today"
        elif due_date <= today + timedelta(days=7):
            status = "Due in next 7 days"
        else:
            return
        follow_up_rows.append({
            "Record type": record_type,
            "Record ID": record_id,
            "Customer": customer_name or "Not linked",
            "Due date": due_date.isoformat(),
            "Status": status,
            "Details": details or "",
        })

    for lead in leads:
        if lead.get("stage") not in ("Won", "Lost"):
            _add_follow_up(
                "Lead", lead.get("id"), lead.get("company_name"),
                lead.get("next_follow_up"), lead.get("requirement")
            )

    # after_sales_db returns tuples in this order:
    # id, customer, equipment, serial, activity type, activity date,
    # follow-up date, satisfaction, concern, future requirement, notes.
    for activity in after_sales_activities:
        if len(activity) > 6:
            _add_follow_up(
                "After-sales", activity[0], activity[1], activity[6],
                activity[4]
            )

    for activity in field_activities:
        _add_follow_up(
            "Field activity", activity.get("id"), activity.get("customer_name"),
            activity.get("next_follow_up_date"), activity.get("activity_type")
        )

    overdue_count = sum(1 for item in follow_up_rows if item["Status"] == "Overdue")
    today_count = sum(1 for item in follow_up_rows if item["Status"] == "Due today")
    upcoming_count = sum(1 for item in follow_up_rows if item["Status"] == "Due in next 7 days")
    kpi_grid([
        kpi("Overdue follow-ups", overdue_count, "alert", "danger"),
        kpi("Due today", today_count, "clock", "warning"),
        kpi("Due in next 7 days", upcoming_count, "calendar", "info"),
    ], cols=3)

    if follow_up_rows:
        follow_up_rows.sort(key=lambda item: item["Due date"])
        table(
            ["Type", "ID", "Customer", "Due date", "Status", "Details"],
            [
                [r["Record type"], r["Record ID"], r["Customer"], r["Due date"],
                 pill(r["Status"]), r["Details"]]
                for r in follow_up_rows
            ],
            strong_cols=(2,),
        )
    else:
        empty_state(
            "No follow-ups due",
            "No overdue, due-today or next-7-day follow-ups are recorded.",
            "check",
        )

    # ---- 5. Territory performance and demand ------------------------------
    section_header("Territory performance and project demand", "Open pipeline, projects and equipment demand by territory", 5)
    if territories:
        territory_rows = []
        for territory in territories:
            territory_id = territory["id"]
            territory_leads = [
                item for item in leads
                if item.get("territory_id") == territory_id
            ]
            territory_open = [
                item for item in territory_leads
                if item.get("stage") not in ("Won", "Lost")
            ]
            territory_projects = [
                item for item in projects
                if item.get("territory_id") == territory_id
            ]
            territory_rows.append({
                "Territory": territory["territory_name"],
                "District": territory["district"],
                "Projects": len(territory_projects),
                "Estimated units": sum(int(item.get("estimated_units") or 0) for item in territory_projects),
                "Leads": len(territory_leads),
                "Open pipeline (₹)": sum(float(item.get("estimated_value") or 0) for item in territory_open),
            })
        terr_left, terr_right = st.columns([3, 2], gap="large")
        with terr_left:
            table(
                ["Territory", "Projects", "Est. units", "Leads", "Open pipeline"],
                [
                    [cell_with_sub(r["Territory"], r["District"]), r["Projects"],
                     r["Estimated units"], r["Leads"], money(r["Open pipeline (₹)"])]
                    for r in territory_rows
                ],
                num_cols=(1, 2, 3, 4),
            )
        with terr_right:
            top_territories = sorted(territory_rows, key=lambda r: r["Open pipeline (₹)"], reverse=True)[:6]
            panel(
                bars_html([
                    (r["Territory"], r["Open pipeline (₹)"], money(r["Open pipeline (₹)"]))
                    for r in top_territories
                ]),
                "Top territories",
                "Ranked by open pipeline value",
            )
        st.caption(
            "Territory figures follow the saved territory IDs. Similarly named territory "
            "records are shown separately; this dashboard does not merge or delete them."
        )
    else:
        empty_state("No sales territories registered", "Register a territory in Territory Intelligence.", "map")

    if projects:
        demand_by_equipment = {}
        for project in projects:
            equipment_name = project.get("equipment_interest") or "Not specified"
            demand_by_equipment[equipment_name] = (
                demand_by_equipment.get(equipment_name, 0)
                + int(project.get("estimated_units") or 0)
            )

        status_counts = {}
        for project in projects:
            project_status = project.get("status") or "Not specified"
            status_counts[project_status] = status_counts.get(project_status, 0) + 1

        dem_left, dem_right = st.columns(2, gap="large")
        with dem_left:
            panel(
                bars_html([(k, v, f"{v} units") for k, v in demand_by_equipment.items()]),
                "Estimated equipment demand",
                "Units by equipment category",
            )
        with dem_right:
            panel(
                donut_html(
                    [(k, v, CHART_COLORS[i % len(CHART_COLORS)]) for i, (k, v) in enumerate(status_counts.items())],
                    len(projects), "projects",
                ),
                "Project count by status",
                "Share of registered projects",
            )
    else:
        empty_state("No projects recorded yet", "Add projects in Territory Intelligence.", "layers")

    # ---- 6. Activity -------------------------------------------------------
    section_header("Site, equipment and customer activity", "Operational activity across the sales team", 6)
    kpi_grid([
        kpi("Site assessments", len(assessments), "clipboard", "navy"),
        kpi("Equipment models", len(equipment_records), "truck"),
        kpi("After-sales activities", len(after_sales_activities), "wrench", "info"),
        kpi("Field activities", len(field_activities), "compass", "success"),
    ], cols=4)

    activity_summary = []
    for activity in field_activities:
        activity_summary.append({
            "Activity": activity.get("activity_type") or "Not specified",
            "Status": activity.get("status") or "Not specified",
        })

    act_left, act_right = st.columns(2, gap="large")
    with act_left:
        if activity_summary:
            field_status_counts = {}
            for item in activity_summary:
                field_status_counts[item["Status"]] = field_status_counts.get(item["Status"], 0) + 1
            panel(
                bars_html([(k, v, str(v)) for k, v in field_status_counts.items()]),
                "Field activity status",
                "Activities by current status",
            )
        else:
            empty_state("No field activities yet", "Record visits and demonstrations in Field Activities Management.", "compass")

    with act_right:
        if assessments:
            panel(
                feed_html([
                    (
                        "clipboard", "navy",
                        f"Assessment #{assessment['id']} · {assessment.get('company_name') or 'Customer not linked'}",
                        assessment.get('site_location') or 'Location not specified',
                        str(assessment.get('assessment_date') or ''),
                    )
                    for assessment in assessments[:5]
                ]),
                "Latest site assessments",
                "Most recent assessments saved",
            )
        else:
            empty_state("No site assessments yet", "Save an assessment in Site Assessment.", "clipboard")

    # Recent activity feed built only from existing records (read-only).
    recent = []
    for item in field_activities:
        recent.append((
            str(item.get("activity_date") or ""), "compass", "info",
            f"{item.get('activity_type') or 'Field activity'} · {item.get('customer_name') or 'No customer linked'}",
            item.get("status") or "",
        ))
    for item in after_sales_activities:
        if len(item) > 5:
            recent.append((
                str(item[5] or ""), "wrench", "",
                f"{item[4] or 'After-sales activity'} · {item[1]}",
                item[7] or "",
            ))
    recent.sort(key=lambda r: r[0], reverse=True)
    if recent:
        panel(
            feed_html([(ico, kind, title, sub, when) for when, ico, kind, title, sub in recent[:8]]),
            "Recent activities",
            "Latest field and after-sales activity",
        )

    # ---- 7. Workflow --------------------------------------------------------
    section_header("Sales engineering workflow", "How an opportunity moves through EquipSales360", 7)
    workflow = [
        "Understand customer requirements and identify the opportunity.",
        "Map the customer and project to the correct sales territory.",
        "Assess site conditions, material and operating constraints.",
        "Review verified equipment specifications and application suitability.",
        "Estimate productivity and operating economics using checked assumptions.",
        "Prepare the customer proposal and manage follow-ups and after-sales actions.",
    ]
    steps(workflow)

    st.caption(
        "Dashboard values are calculated from the current project database. "
        "No records are modified by viewing this page. Confirm all commercial, "
        "technical and customer information before external use."
    )


# TERRITORY INTELLIGENCE
elif page == "Territory Intelligence":

    render_module_header(
        "Territory Intelligence",
        "Manage sales territories, project activity and equipment demand.",
        "01", "🗺️"
    )

    tab1, tab2, tab3 = st.tabs([
        "Add Territory",
        "Add Project",
        "Territory Overview"
    ])

    # ADD TERRITORY
    with tab1:

        section_header("Register New Territory", "Define a sales territory by state and district")

        with st.form("territory_form"):

            form_section("Territory details")
            tc1, tc2, tc3 = st.columns(3)
            with tc1:
                territory_name = st.text_input("Territory Name")
            with tc2:
                state = st.text_input("State")
            with tc3:
                district = st.text_input("District")

            submitted = st.form_submit_button("Save Territory")

            if submitted:

                if territory_name.strip() and state.strip() and district.strip():

                    saved = add_territory(
                        territory_name,
                        state,
                        district
                    )

                    if saved:
                        st.success("Territory saved successfully!")
                        st.rerun()
                    else:
                        st.warning("This territory already exists!")

                else:
                    st.warning("Please fill in all territory fields.")

    # ADD PROJECT
    with tab2:

        section_header("Register Construction or Mining Project", "Link a project and its equipment demand to a territory")

        territories = get_territories()

        if territories:

            territory_options = {
                f"{t['territory_name']} - {t['district']}, {t['state']}": t["id"]
                for t in territories
            }

            with st.form("project_form"):

                form_section("Project")
                selected_territory = st.selectbox(
                    "Select Territory",
                    list(territory_options.keys())
                )

                pc1, pc2 = st.columns(2)
                with pc1:
                    project_name = st.text_input("Project Name")
                with pc2:
                    project_type = st.selectbox(
                        "Project Type",
                        [
                            "Construction",
                            "Mining",
                            "Quarry",
                            "Infrastructure",
                            "Other"
                        ]
                    )

                organization = st.text_input(
                    "Contractor / Organization"
                )

                form_section("Equipment demand")
                pc3, pc4, pc5 = st.columns(3)
                with pc3:
                    equipment_interest = st.selectbox(
                        "Equipment Required",
                        [
                            "Hydraulic Excavator",
                            "Wheel Loader",
                            "Motor Grader",
                            "Dump Truck",
                            "Dozer",
                            "Other"
                        ]
                    )
                with pc4:
                    estimated_units = st.number_input(
                        "Estimated Equipment Units",
                        min_value=0,
                        step=1
                    )
                with pc5:
                    status = st.selectbox(
                        "Project Status",
                        [
                            "Identified",
                            "Planning",
                            "Active",
                            "Completed"
                        ]
                    )

                notes = st.text_area("Project Notes")

                submitted = st.form_submit_button("Save Project")

                if submitted:

                    if project_name.strip():

                        saved = add_project(
                            territory_options[selected_territory],
                            project_name,
                            project_type,
                            organization,
                            equipment_interest,
                            int(estimated_units),
                            status,
                            notes
                        )

                        if saved:
                            st.success("Project saved successfully!")
                            st.rerun()
                        else:
                            st.warning("This project already exists in this territory!")

                    else:
                        st.warning("Please enter a project name.")

        else:
            empty_state(
                "Register a territory first",
                "Please register a territory before adding projects.",
                "map",
            )

    # TERRITORY OVERVIEW
    with tab3:

        territories = get_territories()
        projects = get_projects()

        total_units = sum(
            project["estimated_units"] or 0
            for project in projects
        )
        active_projects = sum(1 for project in projects if project["status"] == "Active")

        kpi_grid([
            kpi("Total Territories", len(territories), "map"),
            kpi("Total Projects", len(projects), "layers", "info"),
            kpi("Active Projects", active_projects, "activity", "success"),
            kpi("Estimated Equipment Demand", total_units, "truck", "navy"),
        ], cols=4)

        if not territories:
            empty_state(
                "No territories registered yet",
                "Add a territory in the Add Territory tab to start tracking projects and demand.",
                "map",
            )
        else:
            section_header("Geographic insights", "Where projects and equipment demand are concentrated")
            projects_by_state = {}
            units_by_state = {}
            state_of_territory = {t["id"]: t["state"] for t in territories}
            for project in projects:
                state_name = state_of_territory.get(project["territory_id"]) or "Not specified"
                projects_by_state[state_name] = projects_by_state.get(state_name, 0) + 1
                units_by_state[state_name] = units_by_state.get(state_name, 0) + int(project["estimated_units"] or 0)
            demand_by_equipment = {}
            for project in projects:
                name = project["equipment_interest"] or "Not specified"
                demand_by_equipment[name] = demand_by_equipment.get(name, 0) + int(project["estimated_units"] or 0)

            gi1, gi2 = st.columns(2, gap="large")
            with gi1:
                if projects_by_state:
                    panel(
                        bars_html([
                            (k, v, f"{v} projects", CHART_COLORS[0]) for k, v in
                            sorted(projects_by_state.items(), key=lambda kv: kv[1], reverse=True)
                        ]),
                        "Projects by state",
                        "Registered projects grouped by territory state",
                    )
                else:
                    empty_state("No projects yet", "Projects will appear here once registered.", "layers")
            with gi2:
                if demand_by_equipment:
                    panel(
                        bars_html([
                            (k, v, f"{v} units", CHART_COLORS[1]) for k, v in
                            sorted(demand_by_equipment.items(), key=lambda kv: kv[1], reverse=True)
                        ]),
                        "Equipment demand",
                        "Estimated units by equipment category",
                    )
                else:
                    empty_state("No demand data yet", "Add projects with estimated units.", "truck")

            section_header("Registered territories", "Filter by state or district to focus the view")
            states = sorted({t["state"] for t in territories if t["state"]})
            fl1, fl2 = st.columns(2)
            with fl1:
                filter_state = st.selectbox(
                    "Filter by State", ["All"] + states, key="territory_filter_state"
                )
            with fl2:
                districts = sorted({
                    t["district"] for t in territories
                    if t["district"] and (filter_state == "All" or t["state"] == filter_state)
                })
                filter_district = st.selectbox(
                    "Filter by District", ["All"] + districts, key="territory_filter_district"
                )

            shown_territories = [
                t for t in territories
                if (filter_state == "All" or t["state"] == filter_state)
                and (filter_district == "All" or t["district"] == filter_district)
            ]
            st.caption(f"Showing {len(shown_territories)} of {len(territories)} territories")

            for territory in shown_territories:

                territory_projects = [
                    project for project in projects
                    if project["territory_id"] == territory["id"]
                ]
                territory_units = sum(int(p["estimated_units"] or 0) for p in territory_projects)

                if territory_projects:
                    project_rows = [
                        [
                            p["project_name"],
                            p["project_type"],
                            p["equipment_interest"],
                            int(p["estimated_units"] or 0),
                            pill(p["status"] or "Not specified"),
                        ]
                        for p in territory_projects
                    ]
                    projects_html = table_html(
                        ["Project", "Type", "Equipment", "Units", "Status"],
                        project_rows, num_cols=(3,),
                    )
                else:
                    projects_html = (
                        '<div class="eq-card-sub" style="margin:14px 0 0">'
                        "No projects registered in this territory.</div>"
                    )

                st.markdown(
                    record_card_html(
                        territory["territory_name"],
                        record_id=f"Territory #{territory['id']}",
                        subtitle=f"{territory['district']}, {territory['state']}",
                        badges=[pill(plural(len(territory_projects), "project"), "brand"),
                                pill(plural(territory_units, "unit"), "navy")],
                        fields=[
                            ("State", territory["state"]),
                            ("District", territory["district"]),
                            ("Projects", len(territory_projects)),
                            ("Estimated units", territory_units),
                        ],
                        extra=projects_html,
                    ),
                    unsafe_allow_html=True,
                )


# CUSTOMERS AND LEADS
elif page == "Customers & Leads":

    render_module_header(
        "Customers & Leads",
        "Build customer relationships and manage every opportunity in one place.",
        "02", "👥"
    )

    _crm_customers = get_customers()
    _crm_leads = get_leads()
    _crm_open = [x for x in _crm_leads if x["stage"] not in ("Won", "Lost")]
    kpi_grid([
        kpi("Total Customers", len(_crm_customers), "users"),
        kpi("Total Leads", len(_crm_leads), "layers", "info"),
        kpi("Open Leads", len(_crm_open), "target", "navy"),
        kpi("Won (Converted)", sum(1 for x in _crm_leads if x["stage"] == "Won"), "check", "success"),
        kpi("Open Pipeline Value", money(sum(float(x["estimated_value"] or 0) for x in _crm_open)), "rupee", "warning"),
    ], cols=5)

    tab1, tab2, tab3, tab4 = st.tabs([
        "Add Customer",
        "Customer Directory",
        "Add Lead",
        "Lead Pipeline"
    ])

    
    # ADD CUSTOMER
    with tab1:

        section_header("Register New Customer", "Create a CRM record and assign a sales territory")

        territories = get_territories()

        territory_options = [
            ("No territory assigned", None)
        ]

        for territory in territories:
            territory_options.append((
                f"{territory['territory_name']} - "
                f"{territory['district']}, {territory['state']}",
                territory["id"]
            ))

        with st.form("customer_form"):

            form_section("Company")
            cc1, cc2 = st.columns(2)
            with cc1:
                name = st.text_input("Customer / Company Name")
            with cc2:
                category = st.selectbox(
                    "Customer Category",
                    [
                        "Construction Contractor",
                        "Mining Operator",
                        "Fleet Owner",
                        "Infrastructure Company",
                        "Other"
                    ]
                )

            cc3, cc4 = st.columns(2)
            with cc3:
                location = st.text_input("Location")
            with cc4:
                selected_territory = st.selectbox(
                    "Assign Sales Territory",
                    territory_options,
                    format_func=lambda item: item[0]
                )

            form_section("Contact")
            cc5, cc6, cc7 = st.columns(3)
            with cc5:
                contact = st.text_input("Contact Person")
            with cc6:
                phone = st.text_input("Phone Number")
            with cc7:
                email = st.text_input("Email Address")

            submitted = st.form_submit_button("Save Customer")

            if submitted:

                if not name.strip():
                    st.error("Please enter a customer name.")

                else:
                    add_customer(
                        name.strip(),
                        category,
                        location.strip(),
                        contact.strip(),
                        phone.strip(),
                        email.strip(),
                        selected_territory[1]
                    )

                    st.success("Customer saved successfully!")

    # CUSTOMER DIRECTORY
    with tab2:

        section_header("Customer Directory", "Search and review every customer record")

        search = st.text_input(
            "Search customer by company or location",
            key="customer_search"
        )

        customers = get_customers(search)

        st.caption(f"Total matching customers: {len(customers)}")

        if customers:

            table(
                ["Customer", "Category", "Location", "Sales Territory", "Contact", "Phone", "Email"],
                [
                    [
                        cell_with_sub(customer["company_name"], f"Customer #{customer['id']}"),
                        pill(customer["category"] or "Not specified", "navy"),
                        customer["location"],
                        customer["territory_name"] or "Not assigned",
                        customer["contact_person"],
                        customer["phone"],
                        customer["email"],
                    ]
                    for customer in customers
                ],
            )

        else:
            empty_state("No customers found", "Try a different search, or add a customer in the Add Customer tab.", "users")

    # ADD LEAD
    with tab3:

        section_header("Register New Sales Lead", "Capture an opportunity and link it to a customer, territory and project")

        customers = get_customers()

        customer_options = [
            ("Not linked to a customer", None)
        ]

        for customer in customers:
            customer_options.append((
                f"{customer['id']} - {customer['company_name']}",
                customer["id"]
            ))

        with st.form("lead_form"):

            form_section("Account and territory")
            lead_col1, lead_col2, lead_col3 = st.columns(3)

            with lead_col1:
                selected_customer = st.selectbox(
                    "Link to Customer",
                    customer_options,
                    format_func=lambda item: item[0]
                )

            territories = get_territories()

            territory_options = [
                ("No territory assigned", None)
            ]

            for territory in territories:
                territory_options.append((
                    f"{territory['territory_name']} - "
                    f"{territory['district']}, {territory['state']}",
                    territory["id"]
                ))

            with lead_col2:
                selected_territory = st.selectbox(
                    "Sales Territory",
                    territory_options,
                    format_func=lambda item: item[0]
                )

            projects = get_projects()

            project_options = [
                ("No project linked", None)
            ]

            for project in projects:
                project_options.append((
                    f"{project['project_name']} - "
                    f"{project['district']}, {project['state']}",
                    project["id"]
                ))

            with lead_col3:
                selected_project = st.selectbox(
                    "Link to Project (Optional)",
                    project_options,
                    format_func=lambda item: item[0]
                )

            form_section("Opportunity")
            requirement = st.text_input(
                "Customer Requirement",
                placeholder="Example: Excavator required for quarry operations"
            )

            opp_col1, opp_col2, opp_col3 = st.columns(3)
            with opp_col1:
                equipment = st.selectbox(
                    "Equipment Interest",
                    [
                        "Hydraulic Excavator",
                        "Wheel Loader",
                        "Dump Truck",
                        "Motor Grader",
                        "Dozer",
                        "Other / Not Decided"
                    ]
                )
            with opp_col2:
                estimated_value = st.number_input(
                    "Estimated Opportunity Value (INR)",
                    min_value=0.0,
                    step=100000.0
                )
            with opp_col3:
                source = st.selectbox(
                    "Lead Source",
                    [
                        "Customer Reference",
                        "Site Visit",
                        "Exhibition",
                        "Website",
                        "Cold Call",
                        "Other"
                    ]
                )

            form_section("Timeline and stage")
            time_col1, time_col2, time_col3 = st.columns(3)
            with time_col1:
                expected_date = st.date_input(
                    "Expected Purchase Date",
                    value=date.today()
                )
            with time_col2:
                follow_up = st.date_input(
                    "Next Follow-up Date",
                    value=date.today()
                )
            with time_col3:
                stage = st.selectbox(
                    "Sales Stage",
                    [
                        "New",
                        "Contacted",
                        "Qualified",
                        "Proposal",
                        "Negotiation",
                        "Won",
                        "Lost"
                    ]
                )

            notes = st.text_area("Meeting Notes / Additional Details")

            submitted = st.form_submit_button("Save Lead")

            
            if submitted:

                if not requirement.strip():
                    st.error("Please enter the customer requirement.")

                else:
                    selected_customer_id = selected_customer[1]
                    selected_project_id = selected_project[1]
                    selected_territory_id = selected_territory[1]

                    # Get the selected project details.
                    selected_project_record = next(
                        (
                            project for project in projects
                            if project["id"] == selected_project_id
                        ),
                        None
                    )

                    # Get the selected customer details.
                    selected_customer_record = next(
                        (
                            customer for customer in customers
                            if customer["id"] == selected_customer_id
                        ),
                        None
                    )

                    # A project always belongs to its own territory.
                    if selected_project_record:
                        project_territory_id = (
                            selected_project_record["territory_id"]
                        )

                        if (
                            selected_territory_id is not None
                            and selected_territory_id != project_territory_id
                        ):
                            st.error(
                                "The selected project belongs to a "
                                "different territory. Please select "
                                "the correct territory."
                            )

                        else:
                            selected_territory_id = project_territory_id

                    # If no territory was selected, inherit the customer's.
                    elif (
                        selected_territory_id is None
                        and selected_customer_record
                    ):
                        selected_territory_id = (
                            selected_customer_record["territory_id"]
                        )

                    # Save the lead with territory and project links.
                    if (
                        selected_project_record is None
                        or selected_territory_id
                        == selected_project_record["territory_id"]
                    ):
                        add_lead(
                            selected_customer_id,
                            requirement.strip(),
                            equipment,
                            estimated_value,
                            expected_date.isoformat(),
                            source,
                            stage,
                            follow_up.isoformat(),
                            notes.strip(),
                            selected_territory_id,
                            selected_project_id
                        )

                        st.success("Sales lead saved successfully!")


    # LEAD PIPELINE
    with tab4:

        section_header("Sales Lead Pipeline", "Search, filter and progress every opportunity")

        pf1, pf2 = st.columns([3, 2])
        with pf1:
            search = st.text_input(
                "Search leads by customer or requirement",
                key="lead_search"
            )

        stages = [
            "All",
            "New",
            "Contacted",
            "Qualified",
            "Proposal",
            "Negotiation",
            "Won",
            "Lost"
        ]

        with pf2:
            selected_stage = st.selectbox(
                "Filter by Sales Stage",
                stages
            )

        leads = get_leads(search, selected_stage)

        st.caption(f"Matching leads: {len(leads)}")

        render(stage_strip_html([
            (
                stage_name,
                sum(1 for x in leads if x["stage"] == stage_name),
                money(sum(float(x["estimated_value"] or 0) for x in leads if x["stage"] == stage_name)),
            )
            for stage_name in stages[1:]
        ]))

        if not leads:
            empty_state("No leads match these filters", "Adjust the search or stage filter, or add a lead in the Add Lead tab.", "layers")

        for lead in leads:

            customer_name = (
                lead["company_name"]
                if lead["company_name"]
                else "Not linked"
            )

            with st.container(border=True):

                st.markdown(
                    record_card_html(
                        customer_name,
                        record_id=f"Lead #{lead['id']}",
                        subtitle=lead["requirement"],
                        badges=[pill(lead["stage"])],
                        anchor=True,
                        fields=[
                            ("Equipment", lead["equipment_interest"]),
                            ("Sales Territory", lead["territory_name"] or "Not assigned"),
                            ("Project", lead["project_name"] or "Not linked"),
                            ("Estimated Value", f"₹{lead['estimated_value']:,.2f}"),
                            ("Lead Source", lead["source"]),
                            ("Expected Purchase", lead["expected_purchase_date"]),
                            ("Next Follow-up", lead["next_follow_up"]),
                        ],
                        blocks=[("Notes", lead["notes"] or "No notes")],
                    ),
                    unsafe_allow_html=True,
                )

                upd1, upd2 = st.columns([3, 1], vertical_alignment="bottom")
                with upd1:
                    new_stage = st.selectbox(
                        "Update Sales Stage",
                        stages[1:],
                        index=stages[1:].index(lead["stage"]),
                        key=f"stage_{lead['id']}"
                    )

                with upd2:
                    update_clicked = st.button(
                        "Update Stage",
                        key=f"update_{lead['id']}"
                    )

                if update_clicked:

                    update_lead_stage(
                        lead["id"],
                        new_stage
                    )

                    st.success("Lead stage updated!")
                    st.rerun()

# SITE ASSESSMENT
elif page == "Site Assessment":

    render_module_header(
        "Site Assessment",
        "Capture project conditions and customer requirements before recommending equipment.",
        "03", "📋"
    )

    tab1, tab2 = st.tabs(["New Assessment", "Assessment Records"])

    with tab1:

        customers = get_customers()
        projects = get_projects()

        customer_options = [("Not linked to a customer", None)]
        for customer in customers:
            customer_options.append((
                f"{customer['company_name']} (Customer #{customer['id']})",
                customer["id"]
            ))

        project_options = [("Not linked to a project", None)]
        for project in projects:
            project_options.append((
                f"{project['project_name']} - {project['district']}, {project['state']}",
                project["id"]
            ))

        with st.form("site_assessment_form"):

            form_section("Project and Customer")

            sa1, sa2 = st.columns(2)
            with sa1:
                selected_customer = st.selectbox(
                    "Customer",
                    customer_options,
                    format_func=lambda item: item[0]
                )
            with sa2:
                selected_project = st.selectbox(
                    "Project",
                    project_options,
                    format_func=lambda item: item[0]
                )

            sa3, sa4 = st.columns(2)
            with sa3:
                assessment_date = st.date_input(
                    "Assessment Date",
                    value=date.today()
                )
            with sa4:
                site_location = st.text_input(
                    "Site Location",
                    placeholder="Village, district, state or project-site address"
                )

            form_section("Site and Application Conditions")

            sa5, sa6 = st.columns(2)
            with sa5:
                terrain = st.selectbox(
                    "Terrain / Ground Condition",
                    [
                        "Flat",
                        "Hilly / Uneven",
                        "Rocky",
                        "Muddy / Soft",
                        "Sandy",
                        "Sloped",
                        "Mixed"
                    ]
                )
            with sa6:
                material_type = st.selectbox(
                    "Material to be Handled",
                    [
                        "Soil",
                        "Overburden",
                        "Hard Rock",
                        "Soft Rock",
                        "Coal",
                        "Sand",
                        "Gravel",
                        "Clay",
                        "Construction Debris",
                        "Mixed Material",
                        "Other"
                    ]
                )

            operating_conditions = st.text_area(
                "Operating Conditions",
                placeholder=(
                    "Describe working hours, access, haul distance, "
                    "weather, ground condition or other site constraints."
                )
            )

            customer_requirement = st.text_area(
                "Customer Requirement",
                placeholder=(
                    "What work must be completed? Include required output, "
                    "capacity, timeline or current machine-related problem."
                )
            )

            notes = st.text_area("Additional Site Notes")

            submitted = st.form_submit_button("Save Site Assessment")

            if submitted:

                if not customer_requirement.strip():
                    st.error("Please enter the customer's requirement.")

                else:
                    add_site_assessment(
                        selected_project[1],
                        selected_customer[1],
                        assessment_date.isoformat(),
                        site_location.strip(),
                        terrain,
                        material_type,
                        operating_conditions.strip(),
                        customer_requirement.strip(),
                        notes.strip()
                    )

                    st.success("Site assessment saved successfully!")
                    st.rerun()

    with tab2:

        section_header("Saved Site Assessments", "Structured records of site conditions and customer requirements")

        search_text = st.text_input(
            "Search by customer, project, location, terrain or material",
            key="site_assessment_search"
        )

        assessments = get_site_assessments(search_text)

        st.caption(f"Assessment records: {len(assessments)}")

        if assessments:

            terrain_counts = {}
            material_counts = {}
            for assessment in assessments:
                terrain_counts[assessment["terrain"]] = terrain_counts.get(assessment["terrain"], 0) + 1
                material_counts[assessment["material_type"]] = material_counts.get(assessment["material_type"], 0) + 1

            list_col, mix_col = st.columns([3, 1], gap="large")

            with mix_col:
                panel(
                    bars_html([(k, v, str(v), CHART_COLORS[1]) for k, v in terrain_counts.items()]),
                    "Terrain mix", "Records by ground condition",
                )
                panel(
                    bars_html([(k, v, str(v), CHART_COLORS[0]) for k, v in material_counts.items()]),
                    "Material mix", "Records by material handled",
                )

            with list_col:
                for assessment in assessments:
                    record_card(
                        assessment["project_name"] or "Project not linked",
                        record_id=f"Assessment #{assessment['id']}",
                        subtitle=assessment["company_name"] or "Customer not linked",
                        badges=[pill(assessment["terrain"], "navy"), pill(assessment["material_type"], "brand")],
                        fields=[
                            ("Assessment Date", assessment["assessment_date"]),
                            ("Site Location", assessment["site_location"] or "Not specified"),
                        ],
                        blocks=[
                            ("Customer Requirement", assessment["customer_requirement"]),
                            ("Operating Conditions", assessment["operating_conditions"] or "Not specified"),
                            ("Additional Notes", assessment["notes"] or "None"),
                        ],
                    )

        else:
            empty_state(
                "No site assessments found",
                "Add your first assessment in the New Assessment tab.",
                "clipboard",
            )


# EQUIPMENT LIBRARY
elif page == "Equipment Library":

    render_module_header(
        "Equipment Library",
        "Maintain a structured catalogue of construction and mining equipment models.",
        "04", "🚜"
    )

    tab1, tab2 = st.tabs(["Add Equipment", "Equipment Catalogue"])

    with tab1:

        section_header("Register Equipment Model", "Add a verified machine to the catalogue")

        with st.form("equipment_form"):

            form_section("Identification")
            eq1, eq2, eq3 = st.columns(3)
            with eq1:
                manufacturer = st.text_input(
                    "Manufacturer / Brand",
                    placeholder="Enter manufacturer name"
                )
            with eq2:
                model_name = st.text_input(
                    "Model Name",
                    placeholder="Enter exact model designation"
                )
            with eq3:
                equipment_type = st.selectbox(
                    "Equipment Category",
                    [
                        "Hydraulic Excavator",
                        "Wheel Loader",
                        "Motor Grader",
                        "Dump Truck",
                        "Dozer",
                        "Backhoe Loader",
                        "Other"
                    ]
                )

            primary_application = st.text_area(
                "Primary Application",
                placeholder="Describe the machine's intended work and typical application."
            )

            form_section("Specifications")
            st.caption("Enter specifications only when verified. Use 0 if not applicable or not available.")

            col1, col2 = st.columns(2)

            with col1:
                operating_weight_t = st.number_input(
                    "Operating Weight (tonnes)",
                    min_value=0.0,
                    value=0.0,
                    step=0.1
                )

                engine_power_kw = st.number_input(
                    "Engine Power (kW)",
                    min_value=0.0,
                    value=0.0,
                    step=1.0
                )

            with col2:
                bucket_capacity_m3 = st.number_input(
                    "Bucket Capacity (m³)",
                    min_value=0.0,
                    value=0.0,
                    step=0.1
                )

                rated_payload_t = st.number_input(
                    "Rated Payload (tonnes)",
                    min_value=0.0,
                    value=0.0,
                    step=0.1
                )

            notes = st.text_area(
                "Notes / Source Reference",
                placeholder="Record brochure name, URL, publication date or other verification details."
            )

            submitted = st.form_submit_button("Save Equipment")

            if submitted:

                if not manufacturer.strip() or not model_name.strip() or not primary_application.strip():
                    st.error("Please enter manufacturer, model name and primary application.")

                else:
                    saved = add_equipment(
                        manufacturer,
                        model_name,
                        equipment_type,
                        primary_application,
                        operating_weight_t,
                        engine_power_kw,
                        bucket_capacity_m3,
                        rated_payload_t,
                        notes
                    )

                    if saved:
                        st.success("Equipment model saved successfully!")
                        st.rerun()
                    else:
                        st.warning("This manufacturer and model combination already exists.")

    with tab2:

        section_header("Equipment Catalogue", "Browse models and their verified specifications")

        equipment_types = [
            "All",
            "Hydraulic Excavator",
            "Wheel Loader",
            "Motor Grader",
            "Dump Truck",
            "Dozer",
            "Backhoe Loader",
            "Other"
        ]

        all_equipment = get_equipment("", "All")

        manufacturers = sorted({
            machine["manufacturer"] for machine in all_equipment
        })

        kpi_grid([
            kpi("Equipment Models", len(all_equipment), "truck"),
            kpi("Manufacturers", len(manufacturers), "layers", "info"),
            kpi("Categories", len({m["equipment_type"] for m in all_equipment}), "filter", "navy"),
        ], cols=3)

        cat1, cat2, cat3 = st.columns([2, 1, 1])
        with cat1:
            search_text = st.text_input(
                "Search by manufacturer, model, category or application",
                key="equipment_search"
            )
        with cat2:
            selected_type = st.selectbox(
                "Filter by Equipment Category",
                equipment_types
            )
        with cat3:
            selected_manufacturer = st.selectbox(
                "Filter by Manufacturer",
                ["All"] + manufacturers
            )

        equipment_records = get_equipment(search_text, selected_type)

        if selected_manufacturer != "All":
            equipment_records = [
                machine for machine in equipment_records
                if machine["manufacturer"] == selected_manufacturer
            ]

        st.caption(f"Equipment models: {len(equipment_records)}")

        if equipment_records:
            def _spec(label, value, unit):
                shown = f"{value:g} {unit}" if value else "Not entered"
                css = "eq-spec-v" if value else "eq-spec-v na"
                return (
                    f'<div class="eq-spec"><div class="eq-spec-l">{esc(label)}</div>'
                    f'<div class="{css}">{esc(shown)}</div></div>'
                )

            cards = ""
            for machine in equipment_records:
                cards += (
                    '<div class="eq-equip">'
                    f'<div class="eq-equip-banner">{icon_svg("truck", 40, 1.5)}'
                    f'<div class="eq-equip-cat">{esc(machine["equipment_type"])}</div></div>'
                    '<div class="eq-equip-body">'
                    f'<div><div class="eq-equip-brand">{esc(machine["manufacturer"])}</div>'
                    f'<div class="eq-equip-name">{esc(machine["model_name"])}</div></div>'
                    f'<div class="eq-equip-app">{esc(machine["primary_application"])}</div>'
                    '<div class="eq-specs">'
                    + _spec("Operating Weight", machine["operating_weight_t"], "t")
                    + _spec("Engine Power", machine["engine_power_kw"], "kW")
                    + _spec("Bucket Capacity", machine["bucket_capacity_m3"], "m³")
                    + _spec("Rated Payload", machine["rated_payload_t"], "t")
                    + '</div>'
                    f'<div class="eq-equip-note"><b>Notes / Source:</b> {esc(machine["notes"] or "No source details entered")}</div>'
                    '</div></div>'
                )
            render(f'<div class="eq-equip-grid">{cards}</div>')
        else:
            empty_state(
                "No equipment models found",
                "Add a model in the Add Equipment tab.",
                "truck",
            )

# EQUIPMENT RECOMMENDATION
elif page == "Equipment Recommendation":

    render_module_header(
        "Equipment Recommendation",
        "Generate an initial equipment shortlist from site requirements and saved models.",
        "05", "🎯"
    )

    note(
        "This is a preliminary, rule-based shortlist—not an engineering approval. "
        "Confirm machine suitability, production requirements, site constraints, "
        "attachments, safety requirements and specifications with the manufacturer "
        "and a qualified application engineer before making a customer proposal.",
        "warn"
    )

    assessments = get_site_assessments()
    equipment_records = get_equipment()

    if not assessments:
        empty_state(
            "No site assessments available yet",
            "Open Site Assessment and save the customer's site conditions first.",
            "clipboard",
        )
    elif not equipment_records:
        empty_state(
            "Your Equipment Library is empty",
            "Add equipment models and their verified applications before generating a shortlist.",
            "truck",
        )
    else:
        assessment_options = {
            (
                f"Assessment #{item['id']} | "
                f"{item['company_name'] or 'Customer not linked'} | "
                f"{item['site_location'] or 'Location not specified'} | "
                f"{item['assessment_date']}"
            ): item['id']
            for item in assessments
        }

        selected_assessment_label = st.selectbox(
            "Select a saved site assessment",
            list(assessment_options.keys())
        )
        selected_assessment_id = assessment_options[selected_assessment_label]
        assessment = next(
            item for item in assessments if item['id'] == selected_assessment_id
        )

        section_header("Site requirement summary", "The assessment the shortlist is based on", 1)
        kpi_grid([
            kpi("Terrain", assessment['terrain'], "map", "navy"),
            kpi("Material", assessment['material_type'], "layers"),
            kpi("Customer", assessment['company_name'] or "Not linked", "users", "info"),
        ], cols=3)
        render(
            '<div class="eq-card">'
            + text_blocks_html([
                ("Customer requirement", assessment['customer_requirement']),
                ("Operating conditions", assessment['operating_conditions'] or "Not specified"),
            ])
            + '</div>'
        )

        category_options = [
            "All",
            "Hydraulic Excavator",
            "Wheel Loader",
            "Motor Grader",
            "Dump Truck",
            "Dozer",
            "Backhoe Loader",
            "Other"
        ]
        selected_category = st.selectbox(
            "Limit shortlist to equipment category",
            category_options
        )

        requirement_text = " ".join([
            str(assessment['customer_requirement'] or ''),
            str(assessment['operating_conditions'] or ''),
            str(assessment['terrain'] or ''),
            str(assessment['material_type'] or '')
        ]).lower()

        category_keywords = {
            "Hydraulic Excavator": ["excavat", "dig", "trench", "rock", "quarry", "overburden", "break"],
            "Wheel Loader": ["load", "loading", "stockpile", "aggregate", "sand", "material handling"],
            "Motor Grader": ["road", "grading", "level", "levelling", "road maintenance"],
            "Dump Truck": ["haul", "hauling", "transport", "dump", "carry"],
            "Dozer": ["push", "pushing", "spread", "clearing", "dozing"],
            "Backhoe Loader": ["trench", "utility", "small excavation", "backhoe"]
        }

        candidates = [
            machine for machine in equipment_records
            if selected_category == "All" or machine['equipment_type'] == selected_category
        ]

        ranked = []
        for machine in candidates:
            category_terms = category_keywords.get(machine['equipment_type'], [])
            category_hits = [term for term in category_terms if term in requirement_text]
            application_text = str(machine['primary_application'] or '').lower()
            application_words = [
                word.strip(".,;:/()[]{}")
                for word in application_text.split()
                if len(word.strip(".,;:/()[]{}")) >= 4
            ]
            application_hits = sorted({
                word for word in application_words
                if word in requirement_text
            })
            score = len(category_hits) * 2 + len(application_hits)
            ranked.append((score, machine, category_hits, application_hits))

        ranked.sort(key=lambda item: item[0], reverse=True)

        section_header("Equipment shortlist", "Models ranked by keyword overlap with the site assessment", 2)
        if not ranked:
            empty_state(
                "No equipment models match the selected category",
                "Add a model or choose All.",
                "target",
            )
        else:
            if ranked[0][0] == 0:
                note(
                    "No clear keyword match was found. The catalogue models are shown "
                    "for manual review rather than presented as confirmed recommendations."
                )

            top_score = ranked[0][0]

            def _rec_spec(label, value, unit):
                shown = f"{value:g} {unit}" if value else "Not entered"
                css = "eq-spec-v" if value else "eq-spec-v na"
                return (
                    f'<div class="eq-spec"><div class="eq-spec-l">{esc(label)}</div>'
                    f'<div class="{css}">{esc(shown)}</div></div>'
                )

            for position, (score, machine, category_hits, application_hits) in enumerate(ranked, 1):
                reason_html = ""
                if category_hits:
                    reason_html += (
                        '<div class="eq-field-l" style="margin-top:10px">Site requirement keywords</div>'
                        + "".join(f'<span class="eq-chip">{esc(t)}</span>' for t in category_hits)
                    )
                if application_hits:
                    reason_html += (
                        '<div class="eq-field-l" style="margin-top:10px">Application description overlaps</div>'
                        + "".join(f'<span class="eq-chip">{esc(t)}</span>' for t in application_hits)
                    )
                if not reason_html:
                    reason_html = '<div class="eq-field-v" style="margin-top:10px;color:#64748B">No direct keyword match; review this model manually.</div>'

                is_top = position == 1 and score > 0
                tag = pill("Top match", "brand") if is_top else (pill("Manual review", "neutral") if score == 0 else "")
                share = (score / top_score * 100) if top_score else 0
                notes_html = (
                    f'<div class="eq-equip-note" style="margin-top:12px"><b>Source / notes:</b> {esc(machine["notes"])}</div>'
                    if machine['notes'] else ""
                )
                render(
                    f'<div class="eq-rank{" top" if is_top else ""}">'
                    f'<div class="eq-rank-badge">{position}</div>'
                    '<div class="eq-rank-main"><div class="eq-rank-head">'
                    f'<div><div class="eq-equip-brand">{esc(machine["manufacturer"])} · {esc(machine["equipment_type"])}</div>'
                    f'<div class="eq-equip-name">{esc(machine["model_name"])}</div></div>'
                    f'<div class="eq-rank-score"><div class="eq-badges" style="justify-content:flex-end;margin-bottom:6px">{tag}</div>'
                    + progress_html(share, "Keyword match score", f"{score}")
                    + '</div></div>'
                    f'<div class="eq-equip-app"><b>Recorded application:</b> {esc(machine["primary_application"])}</div>'
                    + reason_html
                    + '<div class="eq-specs" style="grid-template-columns:repeat(auto-fit,minmax(130px,1fr));margin-top:14px">'
                    + _rec_spec("Operating weight", machine['operating_weight_t'], "t")
                    + _rec_spec("Engine power", machine['engine_power_kw'], "kW")
                    + _rec_spec("Bucket capacity", machine['bucket_capacity_m3'], "m³")
                    + _rec_spec("Rated payload", machine['rated_payload_t'], "t")
                    + '</div>' + notes_html + '</div></div>'
                )

        st.caption(
            "Matching is based only on text entered in the site assessment and equipment catalogue. "
            "It does not calculate cycle time, hourly production, fuel consumption, compatibility "
            "or total cost of ownership. Verify all technical data before use."
        )

# EQUIPMENT COMPARISON
elif page == "Equipment Comparison":

    render_module_header(
        "Equipment Comparison",
        "Review equipment specifications side by side to support selection decisions.",
        "06", "⚖️"
    )

    equipment_records = get_equipment()

    if len(equipment_records) < 2:
        empty_state(
            "At least two equipment models are required",
            "Add verified models in Equipment Library first.",
            "scale",
        )
    else:
        equipment_options = {
            f"{item['manufacturer']} {item['model_name']} (ID: {item['id']})": item
            for item in equipment_records
        }

        selected_models = st.multiselect(
            "Select equipment models to compare",
            list(equipment_options.keys()),
            max_selections=3
        )

        if len(selected_models) >= 2:

            machines = [
                equipment_options[name] for name in selected_models
            ]

            spec_rows = [
                ("Operating Weight", "operating_weight_t", "t"),
                ("Engine Power", "engine_power_kw", "kW"),
                ("Bucket Capacity", "bucket_capacity_m3", "m³"),
                ("Rated Payload", "rated_payload_t", "t"),
            ]

            head = "".join(
                f'<th><div class="eq-cmp-brand">{esc(m["manufacturer"])}</div>'
                f'<div class="eq-cmp-name">{esc(m["model_name"])}</div></th>'
                for m in machines
            )
            body = (
                '<tr><td class="rowlabel">Category</td>'
                + "".join(f'<td>{pill(m["equipment_type"], "navy")}</td>' for m in machines)
                + '</tr><tr><td class="rowlabel">Application</td>'
                + "".join(f'<td>{esc(m["primary_application"])}</td>' for m in machines)
                + '</tr>'
            )
            for label, field, unit in spec_rows:
                values = [float(m[field] or 0) for m in machines]
                peak = max(values)
                body += f'<tr><td class="rowlabel">{esc(label)}</td>'
                for m, value in zip(machines, values):
                    if value:
                        highest = peak > 0 and value == peak and len(set(values)) > 1
                        tag = '<span class="eq-cmp-tag">Highest</span>' if highest else ""
                        body += (
                            f'<td class="{"eq-cmp-hi" if highest else ""}">'
                            f'<div class="eq-cmp-val">{value:g} {esc(unit)}{tag}</div>'
                            f'<div class="eq-cmp-bar"><i style="width:{value / peak * 100:.0f}%"></i></div></td>'
                        )
                    else:
                        body += '<td><div class="eq-cmp-val na">Not entered</div></td>'
                body += '</tr>'
            body += (
                '<tr><td class="rowlabel">Notes</td>'
                + "".join(f'<td>{esc(m["notes"] or "Not entered")}</td>' for m in machines)
                + '</tr>'
            )
            render(
                '<div class="eq-compare-wrap"><table class="eq-compare"><thead><tr>'
                '<th></th>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>'
            )
            st.caption(
                "Bars show each value relative to the largest value in that row. "
                "\"Highest\" marks the largest entered value and is not a quality ranking."
            )

        else:
            empty_state("Select at least two models to compare", "Choose up to three models above.", "scale")

# PRODUCTIVITY AND ROI
elif page == "Productivity & ROI":

    render_module_header(
        "Productivity & ROI",
        "Estimate production output, operating economics and potential customer value.",
        "07", "📈"
    )

    note(
        "This is a planning estimate, not a manufacturer performance guarantee. "
        "Use verified machine data and site-measured cycle times wherever possible."
    )

    section_header("Site and production assumptions", "How output is estimated for the planned work", 1)

    method = st.radio(
        "How will you estimate production?",
        [
            "Bucket-cycle estimate (excavators / loaders)",
            "Enter a verified production rate"
        ],
        horizontal=True
    )

    left, right = st.columns(2)

    if method == "Bucket-cycle estimate (excavators / loaders)":
        with left:
            bucket_capacity = st.number_input(
                "Bucket capacity (m³)",
                min_value=0.01,
                value=1.0,
                step=0.1,
                help="Use the bucket capacity from the verified machine specification."
            )
            fill_factor = st.number_input(
                "Bucket fill factor",
                min_value=0.10,
                max_value=1.50,
                value=0.90,
                step=0.05,
                help="Site-dependent estimate. 0.90 means 90% of nominal bucket volume."
            )
        with right:
            cycle_seconds = st.number_input(
                "Average cycle time (seconds)",
                min_value=1.0,
                value=25.0,
                step=1.0,
                help="Use a site-observed cycle time where available."
            )
            efficiency_percent = st.slider(
                "Effective operating efficiency (%)",
                min_value=10,
                max_value=100,
                value=80,
                help="Allows for delays and non-productive time during the shift."
            )

        theoretical_rate = (
            bucket_capacity * fill_factor * (3600.0 / cycle_seconds)
            * (efficiency_percent / 100.0)
        )
        production_rate = theoretical_rate
        st.caption(
            "Formula: bucket capacity × fill factor × cycles per hour × "
            "effective operating efficiency."
        )
    else:
        production_rate = st.number_input(
            "Verified production rate (m³/hour)",
            min_value=0.01,
            value=30.0,
            step=1.0,
            help="Enter a rate measured at the site or supported by an approved application estimate."
        )
        st.caption(
            "This option is useful when the site team already has a measured production rate "
            "or when the machine's work cycle is not represented by a bucket."
        )

    col_a, col_b = st.columns(2)
    with col_a:
        productive_hours_day = st.number_input(
            "Productive operating hours per day",
            min_value=0.5,
            max_value=24.0,
            value=8.0,
            step=0.5
        )
    with col_b:
        working_days = st.number_input(
            "Planned working days",
            min_value=1,
            max_value=3650,
            value=26,
            step=1
        )

    planned_volume = production_rate * productive_hours_day * working_days

    section_header("Operating cost assumptions", "Fuel, operator, maintenance and other hourly costs", 2)

    cost1, cost2, cost3 = st.columns(3)
    with cost1:
        fuel_burn = st.number_input(
            "Fuel consumption (litres/hour)",
            min_value=0.0,
            value=12.0,
            step=0.5
        )
    with cost2:
        diesel_price = st.number_input(
            "Diesel price (₹/litre)",
            min_value=0.0,
            value=95.0,
            step=1.0
        )
    with cost3:
        other_hourly_cost = st.number_input(
            "Operator + maintenance + other cost (₹/hour)",
            min_value=0.0,
            value=500.0,
            step=100.0
        )

    hourly_fuel_cost = fuel_burn * diesel_price
    total_hourly_cost = hourly_fuel_cost + other_hourly_cost
    daily_operating_cost = total_hourly_cost * productive_hours_day
    project_operating_cost = total_hourly_cost * productive_hours_day * working_days

    if production_rate > 0:
        cost_per_cubic_metre = total_hourly_cost / production_rate
    else:
        cost_per_cubic_metre = 0.0

    section_header("Estimated productivity and operating economics", "Calculated live from the assumptions above", 3)

    kpi_grid([
        kpi("Estimated output / hour", f"{production_rate:,.2f} m³", "activity"),
        kpi("Estimated output / day", f"{production_rate * productive_hours_day:,.2f} m³", "calendar", "info"),
        kpi("Planned total output", f"{planned_volume:,.2f} m³", "layers", "navy"),
        kpi("Operating cost / hour", f"₹{total_hourly_cost:,.2f}", "rupee", "warning"),
    ], cols=4)

    kpi_grid([
        kpi("Fuel cost / hour", f"₹{hourly_fuel_cost:,.2f}", "rupee"),
        kpi("Operating cost / day", f"₹{daily_operating_cost:,.2f}", "calendar", "info"),
        kpi("Estimated cost / m³", f"₹{cost_per_cubic_metre:,.2f}", "target", "navy"),
        kpi("Estimated operating cost for planned period", f"₹{project_operating_cost:,.2f}", "trending", "warning"),
    ], cols=4)

    _fuel_share = (hourly_fuel_cost / total_hourly_cost * 100.0) if total_hourly_cost > 0 else 0.0
    panel(
        '<div class="eq-split">'
        f'<div style="width:{_fuel_share:.1f}%;background:#F28C28"></div>'
        f'<div style="width:{100 - _fuel_share if total_hourly_cost > 0 else 0:.1f}%;background:#1F3A5F"></div></div>'
        '<div class="eq-legend">'
        f'<span><i style="background:#F28C28"></i>Fuel ₹{hourly_fuel_cost:,.2f}/h ({_fuel_share:.0f}%)</span>'
        f'<span><i style="background:#1F3A5F"></i>Operator + maintenance + other ₹{other_hourly_cost:,.2f}/h ({100 - _fuel_share if total_hourly_cost > 0 else 0:.0f}%)</span>'
        '</div>',
        "Hourly cost composition",
        "Share of fuel versus other operating cost",
    )

    section_header(
        "Customer value and payback comparison",
        "Compare the estimated equipment cost with the customer's current cost for completing the same unit of work.",
        4,
    )

    compare1, compare2 = st.columns(2)
    with compare1:
        current_cost_per_unit = st.number_input(
            "Customer's current cost (₹/m³)",
            min_value=0.0,
            value=0.0,
            step=10.0,
            help="Enter a customer-provided or otherwise verified baseline cost."
        )
    with compare2:
        acquisition_cost = st.number_input(
            "Equipment investment amount (₹)",
            min_value=0.0,
            value=0.0,
            step=100000.0,
            help="Optional purchase investment for a simple payback estimate."
        )

    if current_cost_per_unit > 0:
        saving_per_unit = current_cost_per_unit - cost_per_cubic_metre
        total_customer_saving = saving_per_unit * planned_volume
        saving_per_day = saving_per_unit * production_rate * productive_hours_day

        _value_cards = [
            kpi(
                "Estimated saving / m³", f"₹{saving_per_unit:,.2f}", "rupee",
                "success" if saving_per_unit > 0 else "danger",
                sub="Lower cost" if saving_per_unit > 0 else "Higher cost",
                sub_tone="up" if saving_per_unit > 0 else "down",
            ),
            kpi("Estimated saving over planned period", f"₹{total_customer_saving:,.2f}", "trending", "info"),
        ]

        if acquisition_cost > 0 and saving_per_day > 0:
            payback_days = acquisition_cost / saving_per_day
            _value_cards.append(kpi("Simple payback period", f"{payback_days:,.1f} working days", "clock", "navy"))
            roi_percent = (total_customer_saving / acquisition_cost) * 100.0
            _value_cards.append(kpi("Estimated project-period return on investment", f"{roi_percent:,.1f}%", "target", "success" if roi_percent > 0 else "danger"))
            kpi_grid(_value_cards, cols=4)
            panel(
                progress_html(
                    min(payback_days / working_days * 100.0, 100.0),
                    "Payback period versus planned working days",
                    f"{payback_days:,.1f} of {int(working_days)} working days",
                    tone="green" if payback_days <= working_days else None,
                ),
                "Payback visualisation",
                "The bar fills as the payback period approaches the planned working days (capped at 100%).",
            )
        else:
            _value_cards.append(kpi("Simple payback period", "Not available", "clock", "navy"))
            kpi_grid(_value_cards, cols=3)
            if acquisition_cost <= 0:
                st.caption("Enter an equipment investment amount to estimate simple payback.")
            else:
                st.warning(
                    "The entered equipment cost is not lower than the current baseline, "
                    "so a positive payback estimate cannot be calculated."
                )

        if saving_per_unit <= 0:
            st.warning(
                "Under the assumptions entered, the proposed equipment does not show "
                "a unit-cost saving against the customer's baseline. Review the inputs "
                "and site application before making a proposal."
            )
    else:
        empty_state(
            "Enter the customer's current cost per m³",
            "This calculates estimated savings and simple payback. Do not use an unverified baseline.",
            "rupee",
        )

    section_header("Sales Engineer's assumptions checklist", None, 5)
    checklist([
        "Confirm material density, fragmentation, swell and loading conditions where relevant.",
        "Validate cycle time, bucket fill, haul distance, road condition and operator practices at site.",
        "Use manufacturer-approved fuel and performance information for the exact machine configuration.",
        "Include finance, depreciation, tyres/GET, wear parts, taxes, transport and downtime in a full ownership-cost study.",
        "Review the result with the application / product specialist before presenting it as a customer proposal.",
    ])

    st.caption(
        "Scope note: this first calculator uses a simplified volume-based production estimate. "
        "It does not model payload limits, material density, truck-matching, haul cycles, "
        "gradeability, hydraulic limits, availability studies or full life-cycle cost. "
        "Those application checks are required before a commercial recommendation."
    )


elif page == "Sales Management":

    render_module_header(
        "Sales Management",
        "Track opportunity value, deal progress, sales targets and follow-up priorities.",
        "08", "💼"
    )

    sales_leads = get_leads()
    sales_stages = ["New", "Contacted", "Qualified", "Proposal", "Negotiation", "Won", "Lost"]
    stage_probability = {
        "New": 0.10,
        "Contacted": 0.20,
        "Qualified": 0.40,
        "Proposal": 0.60,
        "Negotiation": 0.80,
        "Won": 1.00,
        "Lost": 0.00,
    }

    total_pipeline = sum(float(x["estimated_value"] or 0) for x in sales_leads if x["stage"] != "Lost")
    weighted_pipeline = sum(
        float(x["estimated_value"] or 0) * stage_probability.get(x["stage"], 0)
        for x in sales_leads if x["stage"] != "Lost"
    )
    won_value = sum(float(x["estimated_value"] or 0) for x in sales_leads if x["stage"] == "Won")
    open_count = sum(1 for x in sales_leads if x["stage"] not in ("Won", "Lost"))
        # Territory-wise pipeline calculations
    territory_pipeline = {}

    for lead in sales_leads:
        territory_id = lead["territory_id"]

        if territory_id is None:
            continue

        if territory_id not in territory_pipeline:
            territory_pipeline[territory_id] = {
                "open_pipeline": 0.0,
                "weighted_pipeline": 0.0,
                "won_value": 0.0
            }

        lead_value = float(lead["estimated_value"] or 0)
        lead_stage = lead["stage"]

        if lead_stage not in ("Won", "Lost"):
            territory_pipeline[territory_id]["open_pipeline"] += lead_value
            territory_pipeline[territory_id]["weighted_pipeline"] += (
                lead_value * stage_probability.get(lead_stage, 0)
            )

        elif lead_stage == "Won":
            territory_pipeline[territory_id]["won_value"] += lead_value

    section_header("Sales pipeline overview", "Open pipeline, weighted value and won orders", 1)
    kpi_grid([
        kpi("Open opportunities", open_count, "target", "navy"),
        kpi("Open pipeline value", f"₹{total_pipeline:,.0f}", "rupee"),
        kpi("Weighted pipeline", f"₹{weighted_pipeline:,.0f}", "trending", "info"),
        kpi("Won order value", f"₹{won_value:,.0f}", "check", "success"),
    ], cols=4)

    st.caption(
        "Weighted pipeline is an illustrative planning estimate using stage-based "
        "probabilities (10% to 80%). It is not a company-approved forecast."
    )

    section_header("Opportunity stage summary", "Count and value of opportunities in every stage", 2)
    render(stage_strip_html([
        (
            stage,
            sum(1 for x in sales_leads if x["stage"] == stage),
            money(sum(float(x["estimated_value"] or 0) for x in sales_leads if x["stage"] == stage)),
        )
        for stage in sales_stages
    ]))

    section_header("Update an opportunity", "Select an opportunity and move it to a new stage", 3)
    if sales_leads:
        lead_options = {
            f"#{x['id']} — {x['company_name'] or 'Unlinked customer'} — {x['requirement'][:55]}": x
            for x in sales_leads
        }
        selected_label = st.selectbox("Select opportunity", list(lead_options.keys()))
        selected_lead = lead_options[selected_label]
        render(
            '<div class="eq-card">'
            + fields_html([
                ("Equipment interest", selected_lead['equipment_interest'] or 'Not specified'),
                ("Estimated order value", f"₹{float(selected_lead['estimated_value'] or 0):,.0f}"),
                ("Lead source", selected_lead['source'] or 'Not specified'),
                ("Expected purchase date", selected_lead['expected_purchase_date'] or 'Not specified'),
                ("Next follow-up", selected_lead['next_follow_up'] or 'Not scheduled'),
                ("Current stage", pill(selected_lead['stage'])),
            ])
            + '</div>'
        )

        new_stage = st.selectbox(
            "Move opportunity to stage",
            sales_stages,
            index=sales_stages.index(selected_lead["stage"]) if selected_lead["stage"] in sales_stages else 0,
            key="sales_management_new_stage"
        )
        if st.button("Save opportunity stage", type="primary"):
            update_lead_stage(selected_lead["id"], new_stage)
            st.success("Opportunity stage updated successfully.")
            st.rerun()
    else:
        empty_state(
            "No opportunities are available yet",
            "Add a lead in Customers & Leads; it will appear here automatically.",
            "briefcase",
        )

    section_header("Opportunity register", "Every opportunity with its stage and key dates", 4)
    if sales_leads:
        table(
            ["Opportunity", "Requirement", "Equipment", "Order value", "Stage", "Next follow-up", "Expected purchase"],
            [
                [
                    cell_with_sub(x["company_name"] or "Unlinked customer", f"Opportunity #{x['id']}"),
                    x["requirement"] or "Not specified",
                    x["equipment_interest"] or "Not specified",
                    money(x["estimated_value"]),
                    pill(x["stage"]),
                    x["next_follow_up"] or "Not scheduled",
                    x["expected_purchase_date"] or "Not specified",
                ]
                for x in sales_leads
            ],
            num_cols=(3,),
        )
    else:
        empty_state("No opportunities to display yet", "", "briefcase")

    section_header("Territory-wise pipeline vs monthly target", None, 5)

    from database import get_territories

    territories = get_territories()

    if territories:
        today = date.today()

        comparison_month = today.month
        comparison_year = today.year

        st.caption(
            f"Monthly target comparison for "
            f"{today.strftime('%B %Y')}. "
            "Pipeline values exclude Won and Lost opportunities."
        )

        for territory in territories:
            territory_id = territory["id"]

            pipeline = territory_pipeline.get(
                territory_id,
                {
                    "open_pipeline": 0.0,
                    "weighted_pipeline": 0.0,
                    "won_value": 0.0
                }
            )

            target_record = get_territory_monthly_target(
                territory_id,
                comparison_year,
                comparison_month
            )

            monthly_target = (
                float(target_record["target_amount"])
                if target_record else 0.0
            )

            open_value = pipeline["open_pipeline"]
            coverage = (
                open_value / monthly_target * 100
                if monthly_target > 0 else 0.0
            )

            coverage_text = f"{coverage:.1f}%" if monthly_target > 0 else "Target not set"
            st.markdown(
                record_card_html(
                    territory['territory_name'],
                    subtitle=f"{territory['district']}, {territory['state']}",
                    badges=[pill(f"Pipeline coverage: {coverage_text}", "info" if monthly_target > 0 else "neutral")],
                    fields=[
                        ("Monthly sales target", f"₹{monthly_target:,.0f}"),
                        ("Open pipeline", f"₹{open_value:,.0f}"),
                        ("Weighted pipeline", f"₹{pipeline['weighted_pipeline']:,.0f}"),
                        ("Won opportunity value", f"₹{pipeline['won_value']:,.0f}"),
                    ],
                    extra=(
                        progress_html(min(coverage, 100.0), "Open pipeline vs monthly target", coverage_text)
                        if monthly_target > 0 else ""
                    ),
                ),
                unsafe_allow_html=True,
            )

    else:
        empty_state("No sales territories have been created yet", "", "map")

    render_sales_target_tracking()

    section_header("Sales Engineer's review points")
    checklist([
        "Prioritise qualified opportunities with confirmed site requirements and purchase timelines.",
        "Keep the next customer action and follow-up date current.",
        "Progress a proposal only after checking application suitability and commercial scope.",
        "Record the reason for a Won or Lost outcome in the lead notes.",
        "Review pipeline value against the territory's assigned sales target with your manager.",
    ])


# AFTER-SALES AND CUSTOMER RELATIONSHIP
elif page == "After-Sales":

    render_module_header(
        "After-Sales & Customer Relationship",
        "Coordinate customer follow-ups, service concerns and ongoing relationships.",
        "09", "🛠️"
    )

    initialize_after_sales_table()

    tab1, tab2 = st.tabs(["Record Customer Activity", "Activity History"])

    with tab1:
        customer_rows = get_customer_options()

        customer_choices = [("Not linked to a customer", None)]
        for customer_id, company_name in customer_rows:
            customer_choices.append(
                (f"{company_name} (Customer #{customer_id})", customer_id)
            )

        with st.form("after_sales_activity_form"):
            form_section("Customer and Equipment")

            as1, as2, as3 = st.columns(3)
            with as1:
                selected_customer = st.selectbox(
                    "Customer",
                    customer_choices,
                    format_func=lambda item: item[0],
                )
            with as2:
                equipment_model = st.text_input(
                    "Equipment Model",
                    placeholder="Example: Hydraulic Excavator model",
                )
            with as3:
                serial_number = st.text_input(
                    "Machine Serial Number (optional)"
                )

            has_delivery_date = st.checkbox("Record equipment delivery date")
            delivery_date = None
            if has_delivery_date:
                delivery_date = st.date_input(
                    "Delivery Date",
                    value=date.today(),
                ).isoformat()

            form_section("Customer Relationship Activity")

            as4, as5, as6 = st.columns(3)
            with as4:
                activity_type = st.selectbox(
                    "Activity Type",
                    [
                        "Customer Follow-up",
                        "Delivery Check-in",
                        "Service Concern",
                        "Maintenance Coordination",
                        "Customer Satisfaction Review",
                        "Product Demonstration / Training",
                        "Future Equipment Requirement",
                        "Other",
                    ],
                )
            with as5:
                activity_date = st.date_input(
                    "Activity Date",
                    value=date.today(),
                )
            with as6:
                satisfaction = st.selectbox(
                    "Customer Satisfaction",
                    [
                        "Not recorded",
                        "Very satisfied",
                        "Satisfied",
                        "Neutral",
                        "Dissatisfied",
                        "Very dissatisfied",
                    ],
                )

            concern_details = st.text_area(
                "Customer Feedback / Service Concern / Discussion",
                placeholder="Record the customer's concern, feedback or discussion points.",
            )

            has_follow_up = st.checkbox("Schedule a next follow-up")
            follow_up_date = None
            if has_follow_up:
                follow_up_date = st.date_input(
                    "Next Follow-up Date",
                    value=date.today(),
                    key="after_sales_follow_up_date",
                ).isoformat()

            future_requirement = st.text_area(
                "Future Equipment / Business Requirement",
                placeholder="Example: Customer may need another excavator for a new project.",
            )

            notes = st.text_area("Additional Notes")

            submitted = st.form_submit_button("Save Customer Activity")

            if submitted:
                if not concern_details.strip() and not future_requirement.strip() and not notes.strip():
                    st.warning(
                        "Please enter at least one discussion point, future requirement or note."
                    )
                else:
                    add_after_sales_activity(
                        selected_customer[1],
                        equipment_model.strip(),
                        serial_number.strip(),
                        delivery_date,
                        activity_type,
                        concern_details.strip(),
                        follow_up_date,
                        satisfaction,
                        future_requirement.strip(),
                        notes.strip(),
                        activity_date.isoformat(),
                    )
                    st.success("Customer activity saved successfully.")
                    st.rerun()

    with tab2:
        section_header("Customer Relationship History", "Service concerns, follow-ups and satisfaction")
        activities = get_after_sales_activities()

        kpi_grid([
            kpi("Saved activities", len(activities), "wrench"),
            kpi("Service concerns", sum(1 for r in activities if r[4] == "Service Concern"), "alert", "warning"),
            kpi("With follow-up scheduled", sum(1 for r in activities if r[6]), "calendar", "info"),
        ], cols=3)

        st.caption(f"Saved activities: {len(activities)}")

        if activities:
            for activity in activities:
                (
                    activity_id,
                    customer_name,
                    equipment_model,
                    serial_number,
                    activity_type,
                    activity_date,
                    follow_up_date,
                    satisfaction,
                    concern_details,
                    future_requirement,
                    notes,
                ) = activity

                record_card(
                    customer_name,
                    record_id=f"Activity #{activity_id}",
                    subtitle=activity_type,
                    badges=[pill(satisfaction or "Not recorded")],
                    fields=[
                        ("Activity date", activity_date),
                        ("Equipment", equipment_model or "Not specified"),
                        ("Serial number", serial_number or "Not entered"),
                        ("Next follow-up", follow_up_date or "Not scheduled"),
                    ],
                    blocks=[
                        ("Customer feedback / concern", concern_details or "Not entered"),
                        ("Future requirement", future_requirement or "Not entered"),
                        ("Additional notes", notes or "None"),
                    ],
                )
        else:
            empty_state(
                "No after-sales activities recorded yet",
                "Use the Record Customer Activity tab to add the first entry.",
                "wrench",
            )

    section_header("Sales Engineer's after-sales review points")
    checklist([
        "Follow up after delivery and check whether the equipment is meeting the customer's application needs.",
        "Record service concerns clearly and coordinate them with the appropriate service team.",
        "Keep promised follow-up dates current.",
        "Capture customer satisfaction and future fleet expansion requirements.",
        "Do not promise a repair timeline or technical outcome unless confirmed by the responsible service team.",
    ])

# FIELD ACTIVITIES MANAGEMENT
elif page == "Field Activities Management":

    render_field_activities_page()
    
elif page == "Reports":

    render_module_header(
        "Reports & Business Intelligence",
        "Turn recorded customer, territory and sales activity into actionable reports.",
        "11", "📊"
    )
    st.caption(
        "These reports summarize records entered in this project. "
        "They are planning and review tools, not official company forecasts."
    )

    customers = get_customers()
    leads = get_leads()
    territories = get_territories()
    projects = get_projects()
    assessments = get_site_assessments()

    initialize_after_sales_table()
    activities = get_after_sales_activities()
    initialize_field_activities_table()
    field_activities = get_field_activities()

    stages = ["New", "Contacted", "Qualified", "Proposal", "Negotiation", "Won", "Lost"]
    open_leads = [x for x in leads if x["stage"] not in ("Won", "Lost")]
    pipeline_value = sum(float(x["estimated_value"] or 0) for x in open_leads)
    won_value = sum(float(x["estimated_value"] or 0) for x in leads if x["stage"] == "Won")
    weighted_probability = {
        "New": 0.10, "Contacted": 0.20, "Qualified": 0.40,
        "Proposal": 0.60, "Negotiation": 0.80, "Won": 1.00, "Lost": 0.00
    }
    weighted_value = sum(
        float(x["estimated_value"] or 0) * weighted_probability.get(x["stage"], 0)
        for x in leads
    )

    rep_tabs = st.tabs([
        "Overview", "Pipeline", "Territories", "Site Assessments",
        "After-Sales", "Field Activities", "Export Data"
    ])

    with rep_tabs[0]:
        section_header("Business overview", "Headline figures across every module", 1)
        kpi_grid([
            kpi("Customers", len(customers), "users"),
            kpi("Sales leads", len(leads), "layers", "info"),
            kpi("Open pipeline", f"₹{pipeline_value:,.0f}", "rupee", "warning"),
            kpi("Won order value", f"₹{won_value:,.0f}", "check", "success"),
            kpi("Territories", len(territories), "map", "navy"),
            kpi("Projects", len(projects), "briefcase"),
            kpi("Site assessments", len(assessments), "clipboard", "info"),
            kpi("After-sales activities", len(activities), "wrench", "navy"),
        ], cols=4)
        checklist([
            "Review open opportunities and next follow-up actions regularly.",
            "Compare territory project activity with the business development plan.",
            "Complete site assessments before making application recommendations.",
            "Use verified machine and site information when discussing productivity and operating economics.",
            "Track customer meetings, demonstrations, exhibitions and roadshows as they occur.",
            "Review customer feedback and future fleet requirements to support retention and account growth.",
        ], "Sales Engineer's management review")

    with rep_tabs[1]:
        section_header("Sales pipeline report", "Stage distribution, value and lead sources", 2)
        kpi_grid([
            kpi("Illustrative weighted pipeline", f"₹{weighted_value:,.0f}", "trending", "info"),
            kpi("Open pipeline", f"₹{pipeline_value:,.0f}", "rupee", "warning"),
            kpi("Won order value", f"₹{won_value:,.0f}", "check", "success"),
        ], cols=3)
        st.caption(
            "Weighted value uses the same illustrative stage probabilities as Sales Management; "
            "it is not an approved forecast."
        )

        render(stage_strip_html([
            (
                stage,
                f"{sum(1 for item in leads if item['stage'] == stage)}",
                money(sum(float(item["estimated_value"] or 0) for item in leads if item["stage"] == stage)),
            )
            for stage in stages
        ]))

        source_totals = {}
        for item in leads:
            source = item["source"] or "Not specified"
            source_totals[source] = source_totals.get(source, 0) + 1
        if source_totals:
            panel(
                bars_html([
                    (s, c, str(c), CHART_COLORS[1])
                    for s, c in sorted(source_totals.items(), key=lambda pair: pair[1], reverse=True)
                ]),
                "Lead source summary",
                "Number of leads by source",
            )
        else:
            empty_state("No lead records are available yet", "", "layers")

    with rep_tabs[2]:
        section_header("Territory and project coverage", "Projects and estimated equipment units by territory", 3)
        if territories:
            for territory in territories:
                territory_projects = [
                    project for project in projects
                    if project["territory_id"] == territory["id"]
                ]
                estimated_units = sum(int(project["estimated_units"] or 0) for project in territory_projects)
                if territory_projects:
                    projects_html = table_html(
                        ["Project", "Type", "Equipment", "Status", "Units"],
                        [
                            [p["project_name"], p["project_type"], p["equipment_interest"],
                             pill(p["status"] or "Not specified"), int(p["estimated_units"] or 0)]
                            for p in territory_projects
                        ],
                        num_cols=(4,),
                    )
                else:
                    projects_html = '<div class="eq-card-sub" style="margin-top:14px">No projects registered in this territory.</div>'
                st.markdown(
                    record_card_html(
                        territory['territory_name'],
                        subtitle=f"{territory['district']}, {territory['state']}",
                        fields=[
                            ("Projects registered", len(territory_projects)),
                            ("Estimated equipment units", estimated_units),
                        ],
                        extra=projects_html,
                    ),
                    unsafe_allow_html=True,
                )
        else:
            empty_state("No territories registered yet", "", "map")

    with rep_tabs[3]:
        section_header("Site assessment report", "All saved assessments", 4)
        if assessments:
            table(
                ["Assessment", "Project", "Location", "Terrain", "Material", "Customer requirement"],
                [
                    [
                        cell_with_sub(item["company_name"] or "Customer not linked",
                                      f"#{item['id']} · {item['assessment_date']}"),
                        item["project_name"] or "Not linked",
                        item["site_location"] or "Not specified",
                        pill(item["terrain"], "navy"),
                        pill(item["material_type"], "brand"),
                        item["customer_requirement"],
                    ]
                    for item in assessments
                ],
            )
        else:
            empty_state("No site assessments recorded yet", "", "clipboard")

    with rep_tabs[4]:
        section_header("Customer relationship and after-sales report", "Activities, follow-ups and satisfaction", 5)
        follow_ups = [item for item in activities if item[6]]
        kpi_grid([
            kpi("Total recorded customer activities", len(activities), "wrench"),
            kpi("Activities with a scheduled next follow-up", len(follow_ups), "calendar", "info"),
        ], cols=2)
        if activities:
            table(
                ["Activity", "Type", "Equipment", "Date", "Next follow-up", "Satisfaction", "Feedback / concern"],
                [
                    [
                        cell_with_sub(item[1], f"#{item[0]}"),
                        item[4],
                        item[2] or "Not specified",
                        item[5],
                        item[6] or "Not scheduled",
                        pill(item[7] or "Not recorded"),
                        item[8] or "Not entered",
                    ]
                    for item in activities
                ],
            )
        else:
            empty_state("No after-sales activities recorded yet", "", "wrench")

    with rep_tabs[5]:
        section_header("Field activities report", "Visits, demonstrations and territory engagement", 6)
        completed_count = sum(1 for item in field_activities if item["status"] == "Completed")
        planned_count = sum(1 for item in field_activities if item["status"] == "Planned")
        kpi_grid([
            kpi("Total Field Activities", len(field_activities), "compass"),
            kpi("Completed Activities", completed_count, "check", "success"),
            kpi("Planned Activities", planned_count, "calendar", "info"),
        ], cols=3)

        if field_activities:
            activity_types = {}
            for item in field_activities:
                activity_type = item["activity_type"]
                activity_types[activity_type] = activity_types.get(activity_type, 0) + 1

            panel(
                bars_html([(k, v, str(v), CHART_COLORS[0]) for k, v in activity_types.items()]),
                "Activity type summary",
                "Number of activities by type",
            )
            table(
                ["Activity", "Type", "Date", "Location", "Contact", "Status", "Outcome", "Next follow-up"],
                [
                    [
                        cell_with_sub(item["customer_name"] or "Not linked", f"#{item['id']}"),
                        item["activity_type"],
                        item["activity_date"],
                        item["location"],
                        item["contact_person"],
                        pill(item["status"] or "Not specified"),
                        item["outcome"],
                        item["next_follow_up_date"] or "Not scheduled",
                    ]
                    for item in field_activities
                ],
            )
        else:
            empty_state("No field activities recorded yet", "", "compass")

    with rep_tabs[6]:
        section_header("Export data", "Download any report dataset as a CSV file for Excel", 7)
        exports = [
            ("Sales leads", "leads",
             ["ID", "Customer", "Requirement", "Equipment", "Estimated value", "Stage", "Source", "Next follow-up", "Expected purchase"],
             [[x["id"], x["company_name"], x["requirement"], x["equipment_interest"], x["estimated_value"],
               x["stage"], x["source"], x["next_follow_up"], x["expected_purchase_date"]] for x in leads]),
            ("Customers", "customers",
             ["ID", "Customer", "Category", "Location", "Contact", "Phone", "Email"],
             [[x["id"], x["company_name"], x["category"], x["location"], x["contact_person"], x["phone"], x["email"]]
              for x in customers]),
            ("Territories and projects", "territory_projects",
             ["Territory", "State", "District", "Project", "Type", "Equipment", "Status", "Estimated units"],
             [[t["territory_name"], t["state"], t["district"], p["project_name"], p["project_type"],
               p["equipment_interest"], p["status"], p["estimated_units"]]
              for t in territories for p in projects if p["territory_id"] == t["id"]]),
            ("Site assessments", "site_assessments",
             ["ID", "Customer", "Project", "Date", "Location", "Terrain", "Material", "Requirement", "Operating conditions"],
             [[x["id"], x["company_name"], x["project_name"], x["assessment_date"], x["site_location"], x["terrain"],
               x["material_type"], x["customer_requirement"], x["operating_conditions"]] for x in assessments]),
            ("After-sales activities", "after_sales",
             ["ID", "Customer", "Equipment", "Serial", "Type", "Date", "Next follow-up", "Satisfaction", "Concern", "Future requirement", "Notes"],
             [list(x) for x in activities]),
            ("Field activities", "field_activities",
             ["ID", "Customer", "Type", "Date", "Location", "Contact", "Equipment", "Status", "Outcome", "Next follow-up"],
             [[x["id"], x["customer_name"], x["activity_type"], x["activity_date"], x["location"], x["contact_person"],
               x["equipment_model"], x["status"], x["outcome"], x["next_follow_up_date"]] for x in field_activities]),
        ]
        ex_cols = st.columns(3)
        for position, (label, slug, headers, rows) in enumerate(exports):
            with ex_cols[position % 3]:
                st.download_button(
                    f"Download {label} ({len(rows)} rows)",
                    data=csv_bytes(headers, rows),
                    file_name=f"equipsales360_{slug}.csv",
                    mime="text/csv",
                    key=f"export_{slug}",
                )
