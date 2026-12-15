import streamlit as st
from datetime import date

from ui_theme import (
    render_module_header, section_header, form_section, kpi, kpi_grid, record_card,
    pill, bars_html, panel, empty_state, CHART_COLORS,
)

from field_activities_db import (
    initialize_field_activities_table,
    get_customers_for_field_activities,
    add_field_activity,
    get_field_activities,
)


def render_field_activities_page():
    initialize_field_activities_table()

    render_module_header(
        "Field Activities Management",
        "Plan customer visits, meetings, demonstrations and territory engagement.",
        "10", "🧭"
    )

    customers = get_customers_for_field_activities()
    customer_options = {"No customer linked": None}
    for customer in customers:
        customer_options[
            f'{customer["customer_name"]} (ID: {customer["id"]})'
        ] = customer["id"]

    section_header("Register a Field Activity", "Plan or log a visit, meeting, demonstration or roadshow")

    with st.form("field_activity_form", clear_on_submit=True):
        form_section("Activity")
        fa1, fa2, fa3 = st.columns(3)
        with fa1:
            customer_label = st.selectbox("Customer", options=list(customer_options.keys()))
        with fa2:
            activity_type = st.selectbox(
                "Activity type",
                [
                    "Customer Visit", "Customer Meeting", "Equipment Demonstration",
                    "Exhibition", "Roadshow", "Dealer Visit", "Site Visit", "Other",
                ],
            )
        with fa3:
            activity_date = st.date_input("Activity date", value=date.today())

        form_section("Where and with whom")
        fb1, fb2, fb3 = st.columns(3)
        with fb1:
            location = st.text_input("Location / project site")
        with fb2:
            contact_person = st.text_input("Customer contact person")
        with fb3:
            equipment_model = st.text_input("Equipment discussed / demonstrated")

        form_section("Purpose and outcome")
        purpose = st.text_area("Purpose of activity")
        outcome = st.text_area("Meeting outcome / customer response")

        col1, col2 = st.columns(2)
        with col1:
            next_follow_up_date = st.date_input("Next follow-up date", value=None)
        with col2:
            status = st.selectbox(
                "Activity status",
                ["Planned", "Completed", "Follow-up Required", "Cancelled"],
            )
        notes = st.text_area("Additional notes")
        submitted = st.form_submit_button("Save Field Activity")

    if submitted:
        if not location.strip() and not purpose.strip():
            st.error("Please enter at least a location or the activity purpose.")
        else:
            add_field_activity(
                customer_id=customer_options[customer_label],
                activity_type=activity_type,
                activity_date=activity_date.isoformat(),
                location=location.strip(),
                contact_person=contact_person.strip(),
                equipment_model=equipment_model.strip(),
                purpose=purpose.strip(),
                outcome=outcome.strip(),
                next_follow_up_date=(
                    next_follow_up_date.isoformat() if next_follow_up_date else None
                ),
                status=status,
                notes=notes.strip(),
            )
            st.success("Field activity saved successfully.")
            st.rerun()

    section_header("Field Activity History", "Team activity records, status and outcomes")
    activities = get_field_activities()

    if not activities:
        empty_state(
            "No field activities recorded yet",
            "Save your first activity above.",
            "compass",
        )
    else:
        def _count(status_name):
            return sum(1 for item in activities if item.get("status") == status_name)

        kpi_grid([
            kpi("Total recorded activities", len(activities), "compass"),
            kpi("Planned", _count("Planned"), "calendar", "info"),
            kpi("Completed", _count("Completed"), "check", "success"),
            kpi("Follow-up required", _count("Follow-up Required"), "alert", "warning"),
        ], cols=4)

        type_counts = {}
        for item in activities:
            key = item.get("activity_type") or "Not specified"
            type_counts[key] = type_counts.get(key, 0) + 1
        panel(
            bars_html([(k, v, str(v), CHART_COLORS[0]) for k, v in
                       sorted(type_counts.items(), key=lambda kv: kv[1], reverse=True)]),
            "Activities by type",
            "Distribution of recorded field activity",
        )

        st.caption(f"Total recorded activities: {len(activities)}")
        for activity in activities:
            customer_name = activity.get("customer_name") or "No customer linked"
            record_card(
                customer_name,
                record_id=f'Activity #{activity["id"]} · {activity["activity_date"]}',
                subtitle=activity["activity_type"],
                badges=[pill(activity.get("status") or "Not specified")],
                fields=[
                    ("Location", activity.get("location") or "—"),
                    ("Contact person", activity.get("contact_person") or "—"),
                    ("Equipment", activity.get("equipment_model") or "—"),
                    ("Next follow-up", activity.get("next_follow_up_date") or "Not scheduled"),
                ],
                blocks=[
                    ("Purpose", activity.get("purpose") or "—"),
                    ("Outcome", activity.get("outcome") or "—"),
                    ("Notes", activity.get("notes") or "—"),
                ],
            )
