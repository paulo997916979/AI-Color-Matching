import math
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st


st.set_page_config(
    page_title="AI Color Match",
    page_icon="🎨",
    layout="wide",
)

EXPERT_PIN = "2026"
DATABASE_PATH = Path(__file__).parent / "ai_color_match.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_tables():
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_name TEXT NOT NULL,
                city TEXT NOT NULL,
                school TEXT NOT NULL,
                event_date TEXT NOT NULL,
                start_time TEXT,
                target_weight REAL NOT NULL DEFAULT 50.0
            );

            CREATE TABLE IF NOT EXISTS competitors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                competitor_code TEXT NOT NULL UNIQUE,
                access_code TEXT NOT NULL,
                competitor_name TEXT NOT NULL,
                school TEXT NOT NULL,
                category TEXT NOT NULL,
                FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS trials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                competitor_id INTEGER NOT NULL,
                expert_name TEXT NOT NULL,
                record_date TEXT NOT NULL,
                record_time TEXT NOT NULL,
                task_name TEXT NOT NULL,
                colour_name TEXT NOT NULL,
                recommended_application TEXT NOT NULL,
                target_l REAL NOT NULL,
                target_a REAL NOT NULL,
                target_b REAL NOT NULL,
                sample_l REAL NOT NULL,
                sample_a REAL NOT NULL,
                sample_b REAL NOT NULL,
                delta_l REAL NOT NULL,
                delta_a REAL NOT NULL,
                delta_b REAL NOT NULL,
                delta_e REAL NOT NULL,
                classification TEXT NOT NULL,
                white_g REAL NOT NULL,
                red_g REAL NOT NULL,
                yellow_g REAL NOT NULL,
                blue_g REAL NOT NULL,
                black_g REAL NOT NULL,
                formula_total REAL NOT NULL,
                trial_number INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE,
                FOREIGN KEY (competitor_id) REFERENCES competitors(id) ON DELETE CASCADE
            );
            """
        )
        connection.commit()


create_tables()


def calculate_delta_e(target_l, target_a, target_b, sample_l, sample_a, sample_b):
    difference_l = sample_l - target_l
    difference_a = sample_a - target_a
    difference_b = sample_b - target_b
    delta_e = math.sqrt(difference_l**2 + difference_a**2 + difference_b**2)
    return difference_l, difference_a, difference_b, delta_e


def classify_delta_e(delta_e):
    if delta_e <= 1:
        return "Outstanding"
    if delta_e <= 2:
        return "Excellent"
    if delta_e <= 3:
        return "Very Good"
    if delta_e <= 5:
        return "Good"
    return "Needs Improvement"


def get_events():
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM events ORDER BY event_date, start_time, id"
        ).fetchall()
    return [dict(row) for row in rows]


def get_event(event_id):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM events WHERE id = ?", (event_id,)
        ).fetchone()
    return dict(row) if row else None


def get_competitors(event_id=None):
    with get_connection() as connection:
        if event_id is None:
            rows = connection.execute(
                "SELECT * FROM competitors ORDER BY competitor_name"
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM competitors WHERE event_id = ? ORDER BY competitor_name",
                (event_id,),
            ).fetchall()
    return [dict(row) for row in rows]


def authenticate_competitor(code, password):
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT * FROM competitors
            WHERE UPPER(competitor_code) = UPPER(?) AND access_code = ?
            """,
            (code.strip(), password.strip()),
        ).fetchone()
    return dict(row) if row else None


def delete_event(event_id):
    with get_connection() as connection:
        connection.execute("DELETE FROM events WHERE id = ?", (event_id,))
        connection.commit()


def delete_competitor(competitor_id):
    with get_connection() as connection:
        connection.execute("DELETE FROM competitors WHERE id = ?", (competitor_id,))
        connection.commit()


def logout():
    st.session_state.role = None
    st.session_state.user = None
    st.session_state.selected_event_id = None
    st.session_state.last_result = None
    st.rerun()


def event_label(event):
    return (
        f"{event['event_name']} — {event['city']} — "
        f"{event['school']} — {event['event_date']}"
    )


def save_trial(
    event,
    competitor,
    expert_name,
    record_date,
    record_time,
    task_name,
    colour_name,
    recommended_application,
    target_l,
    target_a,
    target_b,
    sample_l,
    sample_a,
    sample_b,
    white_g,
    red_g,
    yellow_g,
    blue_g,
    black_g,
):
    difference_l, difference_a, difference_b, delta_e = calculate_delta_e(
        target_l, target_a, target_b, sample_l, sample_a, sample_b
    )
    formula_total = white_g + red_g + yellow_g + blue_g + black_g
    classification = classify_delta_e(delta_e)

    with get_connection() as connection:
        trial_number = connection.execute(
            """
            SELECT COUNT(*) + 1 FROM trials
            WHERE event_id = ? AND competitor_id = ?
            """,
            (event["id"], competitor["id"]),
        ).fetchone()[0]

        connection.execute(
            """
            INSERT INTO trials (
                event_id, competitor_id, expert_name, record_date, record_time,
                task_name, colour_name, recommended_application,
                target_l, target_a, target_b, sample_l, sample_a, sample_b,
                delta_l, delta_a, delta_b, delta_e, classification,
                white_g, red_g, yellow_g, blue_g, black_g, formula_total,
                trial_number, created_at
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            (
                event["id"], competitor["id"], expert_name, str(record_date),
                record_time.strftime("%H:%M"), task_name, colour_name,
                recommended_application, target_l, target_a, target_b,
                sample_l, sample_a, sample_b, difference_l, difference_a,
                difference_b, delta_e, classification, white_g, red_g,
                yellow_g, blue_g, black_g, formula_total, trial_number,
                datetime.now().isoformat(),
            ),
        )
        connection.commit()

    return {
        "trial_number": trial_number,
        "target_l": target_l,
        "target_a": target_a,
        "target_b": target_b,
        "sample_l": sample_l,
        "sample_a": sample_a,
        "sample_b": sample_b,
        "difference_l": difference_l,
        "difference_a": difference_a,
        "difference_b": difference_b,
        "delta_e": delta_e,
        "classification": classification,
        "formula_total": formula_total,
    }


def show_result(result):
    st.divider()
    st.subheader("Result")
    lab_tab, delta_e_tab = st.tabs(["LAB Comparison", "Delta E Comparison"])

    with lab_tab:
        comparison = pd.DataFrame(
            {
                "LAB": ["L*", "a*", "b*"],
                "Target Example": [result["target_l"], result["target_a"], result["target_b"]],
                "Student Work": [result["sample_l"], result["sample_a"], result["sample_b"]],
                "Difference": [result["difference_l"], result["difference_a"], result["difference_b"]],
            }
        )
        for column in ["Target Example", "Student Work", "Difference"]:
            comparison[column] = comparison[column].round(2)
        st.dataframe(comparison, use_container_width=True, hide_index=True)

    with delta_e_tab:
        col1, col2 = st.columns(2)
        col1.metric("Target Example Delta E", "0.00")
        col2.metric("Student Work Delta E", f"{result['delta_e']:.2f}")
        st.write(f"**Classification:** {result['classification']}")
        if result["delta_e"] <= 2:
            st.success(result["classification"])
        elif result["delta_e"] <= 5:
            st.warning(result["classification"])
        else:
            st.error(result["classification"])

    st.write(f"**Trial:** {result['trial_number']}")


def competitor_form(event, competitor):
    st.title("🎨 AI Color Matching")
    st.info(
        f"Event: {event['event_name']} | City: {event['city']} | "
        f"School: {event['school']} | Date: {event['event_date']}"
    )

    with st.form("colour_matching_form"):
        st.subheader("General Information")
        col1, col2 = st.columns(2)

        with col1:
            expert_name = st.text_input("Expert Name", value="")
            st.text_input("Competitor Name", value=competitor["competitor_name"], disabled=True)
            record_date = st.date_input("Date", value=None)
            record_time = st.time_input("Time", value=None)

        with col2:
            task_name = st.text_input("Task Name", value="")
            colour_name = st.text_input("Color Name", value="")
            recommended_application = st.text_area("Recommended Application", value="")

        st.divider()
        st.subheader("LAB Scan Data")
        target_col, student_col = st.columns(2)

        with target_col:
            st.markdown("#### Target Example")
            target_l = st.number_input("Target L*", min_value=0.0, max_value=100.0, value=None, step=0.01)
            target_a = st.number_input("Target a*", value=None, step=0.01)
            target_b = st.number_input("Target b*", value=None, step=0.01)

        with student_col:
            st.markdown("#### Student Work")
            sample_l = st.number_input("Student L*", min_value=0.0, max_value=100.0, value=None, step=0.01)
            sample_a = st.number_input("Student a*", value=None, step=0.01)
            sample_b = st.number_input("Student b*", value=None, step=0.01)

        st.divider()
        st.subheader("Color Mixing Formula")
        f1, f2, f3 = st.columns(3)

        with f1:
            white_g = st.number_input("White (g)", min_value=0.0, value=None, step=0.1)
            red_g = st.number_input("Red (g)", min_value=0.0, value=None, step=0.1)

        with f2:
            yellow_g = st.number_input("Yellow (g)", min_value=0.0, value=None, step=0.1)
            blue_g = st.number_input("Blue (g)", min_value=0.0, value=None, step=0.1)

        with f3:
            black_g = st.number_input("Black (g)", min_value=0.0, value=None, step=0.1)
            st.write(f"**Required total:** {event['target_weight']:.2f} g")

        save = st.form_submit_button("Calculate and Save", type="primary", use_container_width=True)

    if save:
        required_text = [expert_name.strip(), task_name.strip(), colour_name.strip(), recommended_application.strip()]
        required_values = [
            record_date, record_time, target_l, target_a, target_b,
            sample_l, sample_a, sample_b, white_g, red_g,
            yellow_g, blue_g, black_g,
        ]

        if not all(required_text):
            st.error("Complete all general information fields.")
            return
        if any(value is None for value in required_values):
            st.error("Complete all date, time, LAB and formula fields.")
            return

        result = save_trial(
            event, competitor, expert_name.strip(), record_date, record_time,
            task_name.strip(), colour_name.strip(), recommended_application.strip(),
            target_l, target_a, target_b, sample_l, sample_a, sample_b,
            white_g, red_g, yellow_g, blue_g, black_g,
        )
        st.session_state.last_result = result
        st.success(f"Trial {result['trial_number']} saved successfully.")

        weight_difference = result["formula_total"] - event["target_weight"]
        if abs(weight_difference) <= 0.05:
            st.success("Formula weight matches the required total.")
        else:
            st.warning(f"Formula weight difference: {weight_difference:+.2f} g")

    if st.session_state.last_result:
        show_result(st.session_state.last_result)


if "role" not in st.session_state:
    st.session_state.role = None
if "user" not in st.session_state:
    st.session_state.user = None
if "selected_event_id" not in st.session_state:
    st.session_state.selected_event_id = None
if "last_result" not in st.session_state:
    st.session_state.last_result = None


if st.session_state.role is None:
    st.title("🎨 AI Color Match")
    st.subheader("Painting & Decorating Platform")
    access_type = st.radio("Access Type", ["Expert", "Competitor"], horizontal=True)

    if access_type == "Expert":
        pin = st.text_input("Expert PIN", type="password")
        if st.button("Login as Expert", type="primary"):
            if pin == EXPERT_PIN:
                st.session_state.role = "expert"
                st.session_state.user = {"name": "Expert"}
                st.rerun()
            else:
                st.error("Incorrect PIN.")
    else:
        competitor_code = st.text_input("Competitor Code")
        access_code = st.text_input("Access Code", type="password")
        if st.button("Login as Competitor", type="primary"):
            competitor = authenticate_competitor(competitor_code, access_code)
            if competitor:
                st.session_state.role = "competitor"
                st.session_state.user = competitor
                st.rerun()
            else:
                st.error("Incorrect competitor code or access code.")
    st.stop()


if st.session_state.role == "expert":
    st.sidebar.title("🎨 Expert Access")
    page = st.sidebar.radio(
        "Navigation",
        ["Dashboard", "Events", "Competitors", "Assessment", "Ranking", "Reports"],
    )
    if st.sidebar.button("Logout"):
        logout()

    if page == "Dashboard":
        st.title("🏠 Dashboard")
        with get_connection() as connection:
            event_count = connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            competitor_count = connection.execute("SELECT COUNT(*) FROM competitors").fetchone()[0]
            trial_count = connection.execute("SELECT COUNT(*) FROM trials").fetchone()[0]
        col1, col2, col3 = st.columns(3)
        col1.metric("Events", event_count)
        col2.metric("Competitors", competitor_count)
        col3.metric("Trials", trial_count)
        st.success("Ranking and reports are visible only to the Expert.")

    elif page == "Events":
        st.title("🏆 Events")
        with st.form("event_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                event_name = st.text_input("Event Name", value="")
                city = st.text_input("City", value="")
                school = st.text_input("School", value="")
            with col2:
                event_date = st.date_input("Date", value=None)
                start_time = st.time_input("Start Time", value=None)
                target_weight = st.number_input("Required Mixing Weight (g)", min_value=1.0, value=None, step=1.0)
            save_event = st.form_submit_button("Save Event", type="primary", use_container_width=True)

        if save_event:
            if not event_name.strip() or not city.strip() or not school.strip() or event_date is None or start_time is None or target_weight is None:
                st.error("Complete all event fields.")
            else:
                with get_connection() as connection:
                    connection.execute(
                        """
                        INSERT INTO events (event_name, city, school, event_date, start_time, target_weight)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (event_name.strip(), city.strip(), school.strip(), str(event_date), start_time.strftime("%H:%M"), target_weight),
                    )
                    connection.commit()
                st.success("Event saved.")
                st.rerun()

        events = get_events()
        if events:
            st.dataframe(pd.DataFrame(events), use_container_width=True, hide_index=True)
            st.divider()
            st.subheader("Delete Event")
            delete_options = {event_label(event): event for event in events}
            selected_delete_event = st.selectbox("Select Event to Delete", list(delete_options.keys()))
            confirm_event_delete = st.checkbox("I confirm that I want to delete this event, its competitors and its results.")
            if st.button("Delete Selected Event"):
                if not confirm_event_delete:
                    st.error("Confirm the deletion before continuing.")
                else:
                    delete_event(delete_options[selected_delete_event]["id"])
                    st.success("Event deleted.")
                    st.rerun()

    elif page == "Competitors":
        st.title("👥 Competitors")
        events = get_events()
        if not events:
            st.warning("Create an event first.")
            st.stop()
        event_options = {event_label(event): event for event in events}
        selected_event_name = st.selectbox("Initial Event", list(event_options.keys()))
        selected_event = event_options[selected_event_name]

        with st.form("competitor_form", clear_on_submit=True):
            competitor_name = st.text_input("Competitor Name", value="")
            competitor_code = st.text_input("Competitor Code", value="")
            access_code = st.text_input("Access Code", value="")
            competitor_school = st.text_input("Competitor School", value="")
            category = st.selectbox("Category", ["Senior", "Junior", "Training", "Demonstration"])
            save_competitor = st.form_submit_button("Save Competitor", type="primary", use_container_width=True)

        if save_competitor:
            if not competitor_name.strip() or not competitor_code.strip() or not access_code.strip() or not competitor_school.strip():
                st.error("Complete all competitor fields.")
            else:
                try:
                    with get_connection() as connection:
                        connection.execute(
                            """
                            INSERT INTO competitors (event_id, competitor_code, access_code, competitor_name, school, category)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (selected_event["id"], competitor_code.strip(), access_code.strip(), competitor_name.strip(), competitor_school.strip(), category),
                        )
                        connection.commit()
                    st.success("Competitor saved.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Competitor code already exists.")

        competitors = get_competitors(selected_event["id"])
        if competitors:
            st.dataframe(pd.DataFrame(competitors), use_container_width=True, hide_index=True)
            st.divider()
            st.subheader("Delete Competitor")
            delete_options = {
                f"{item['competitor_code']} — {item['competitor_name']}": item
                for item in competitors
            }
            selected_delete = st.selectbox("Select Competitor to Delete", list(delete_options.keys()))
            confirm_delete = st.checkbox("I confirm that I want to delete this competitor and all related results.")
            if st.button("Delete Selected Competitor"):
                if not confirm_delete:
                    st.error("Confirm the deletion before continuing.")
                else:
                    delete_competitor(delete_options[selected_delete]["id"])
                    st.success("Competitor deleted.")
                    st.rerun()

    elif page == "Assessment":
        st.title("✅ Assessment")
        st.caption("The Expert reviews work submitted by competitors.")
        events = get_events()
        if not events:
            st.info("No events are available.")
            st.stop()
        event_options = {event_label(event): event for event in events}
        selected_event_name = st.selectbox("Event", list(event_options.keys()))
        event = event_options[selected_event_name]
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT trials.*, competitors.competitor_name, competitors.competitor_code
                FROM trials
                INNER JOIN competitors ON competitors.id = trials.competitor_id
                WHERE trials.event_id = ?
                ORDER BY competitors.competitor_name, trials.trial_number
                """,
                (event["id"],),
            ).fetchall()
        assessments = [dict(row) for row in rows]
        if not assessments:
            st.info("No competitor work has been submitted for this event.")
        else:
            assessment_df = pd.DataFrame(assessments)
            display_columns = [
                "competitor_code", "competitor_name", "trial_number", "task_name",
                "colour_name", "target_l", "target_a", "target_b", "sample_l",
                "sample_a", "sample_b", "delta_e", "classification",
            ]
            st.dataframe(
                assessment_df[display_columns],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "competitor_code": "Code", "competitor_name": "Competitor",
                    "trial_number": "Trial", "task_name": "Task", "colour_name": "Color",
                    "target_l": "Target L*", "target_a": "Target a*", "target_b": "Target b*",
                    "sample_l": "Student L*", "sample_a": "Student a*", "sample_b": "Student b*",
                    "delta_e": "Delta E", "classification": "Result",
                },
            )

    elif page == "Ranking":
        st.title("📊 Ranking — Expert Only")
        events = get_events()
        if not events:
            st.info("No events.")
            st.stop()
        event_options = {event_label(event): event for event in events}
        selected_event_name = st.selectbox("Event", list(event_options.keys()))
        event = event_options[selected_event_name]
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT competitors.competitor_name, competitors.school,
                       MIN(trials.delta_e) AS best_delta_e, COUNT(trials.id) AS trials
                FROM trials
                INNER JOIN competitors ON trials.competitor_id = competitors.id
                WHERE trials.event_id = ?
                GROUP BY competitors.id
                ORDER BY best_delta_e ASC
                """,
                (event["id"],),
            ).fetchall()
        ranking = [dict(row) for row in rows]
        if ranking:
            ranking_df = pd.DataFrame(ranking)
            ranking_df.insert(0, "rank", range(1, len(ranking_df) + 1))
            ranking_df["best_delta_e"] = ranking_df["best_delta_e"].round(2)
            st.dataframe(ranking_df, use_container_width=True, hide_index=True)
        else:
            st.info("No results yet.")

    elif page == "Reports":
        st.title("📄 Reports — Expert Only")
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT events.event_name, events.city, events.school AS event_school,
                       events.event_date, competitors.competitor_name,
                       competitors.competitor_code, trials.*
                FROM trials
                INNER JOIN events ON events.id = trials.event_id
                INNER JOIN competitors ON competitors.id = trials.competitor_id
                ORDER BY trials.id
                """
            ).fetchall()
        report = [dict(row) for row in rows]
        if report:
            report_df = pd.DataFrame(report)
            st.dataframe(report_df, use_container_width=True, hide_index=True)
            st.download_button(
                "Download CSV",
                data=report_df.to_csv(index=False).encode("utf-8"),
                file_name="ai_color_match_report.csv",
                mime="text/csv",
            )
        else:
            st.info("No results yet.")

else:
    competitor = st.session_state.user
    st.sidebar.title("🎨 Competitor Access")
    st.sidebar.write(competitor["competitor_name"])
    page = st.sidebar.radio("Navigation", ["My Event", "Color Matching", "My Results"])
    if st.sidebar.button("Logout"):
        logout()

    events = get_events()

    if page == "My Event":
        st.title("🏆 My Event")
        if not events:
            st.warning("No events are currently available.")
            st.stop()
        event_options = {event_label(event): event for event in events}
        default_index = 0
        if st.session_state.selected_event_id:
            for index, item in enumerate(events):
                if item["id"] == st.session_state.selected_event_id:
                    default_index = index
                    break
        selected_event_name = st.selectbox(
            "Select Event / Location / Date",
            list(event_options.keys()),
            index=default_index,
        )
        selected_event = event_options[selected_event_name]
        st.session_state.selected_event_id = selected_event["id"]
        st.divider()
        st.write(f"**Event:** {selected_event['event_name']}")
        st.write(f"**City:** {selected_event['city']}")
        st.write(f"**School:** {selected_event['school']}")
        st.write(f"**Date:** {selected_event['event_date']}")
        st.write(f"**Start Time:** {selected_event['start_time'] or 'Not defined'}")
        st.success("This event is selected for your Color Matching form.")
        st.info("You cannot access ranking or other competitors' results.")

    elif page == "Color Matching":
        if not events:
            st.warning("No events are currently available.")
            st.stop()
        if st.session_state.selected_event_id is None:
            st.session_state.selected_event_id = events[0]["id"]
        selected_event = get_event(st.session_state.selected_event_id)
        if selected_event is None:
            st.error("The selected event could not be found.")
            st.stop()
        competitor_form(selected_event, competitor)

    elif page == "My Results":
        st.title("📋 My Results")
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT events.event_name, events.city, events.event_date,
                       trials.trial_number, trials.task_name, trials.colour_name,
                       trials.record_date, trials.record_time, trials.target_l,
                       trials.target_a, trials.target_b, trials.sample_l,
                       trials.sample_a, trials.sample_b, trials.delta_e,
                       trials.classification
                FROM trials
                INNER JOIN events ON events.id = trials.event_id
                WHERE trials.competitor_id = ?
                ORDER BY trials.event_id, trials.trial_number
                """,
                (competitor["id"],),
            ).fetchall()
        results = [dict(row) for row in rows]
        if results:
            result_df = pd.DataFrame(results)
            result_df["delta_e"] = result_df["delta_e"].round(2)
            st.dataframe(
                result_df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "event_name": "Event", "city": "City", "event_date": "Event Date",
                    "trial_number": "Trial", "task_name": "Task", "colour_name": "Color",
                    "record_date": "Date", "record_time": "Time",
                    "target_l": "Target L*", "target_a": "Target a*", "target_b": "Target b*",
                    "sample_l": "Student L*", "sample_a": "Student a*", "sample_b": "Student b*",
                    "delta_e": "Delta E", "classification": "Result",
                },
            )
        else:
            st.info("No results recorded.")
