import os
import re
from pathlib import Path
from datetime import timedelta
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import psycopg2
from psycopg2.extras import RealDictCursor
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------
# 1. PAGE CONFIG & OBSIDIAN DARK THEME 
# ---------------------------------------------------------
st.set_page_config(
    page_title="The Daily Brief",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"], .stApp {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        background-color: #0b0d11;
        color: #f4f4f5;
    }
    header[data-testid="stHeader"] { background: transparent; }
    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 3rem;
        max-width: 1360px;
    }
    /* Cards */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #111318;
        border: 1px solid #222631;
        border-radius: 12px;
        padding: 0.85rem 1rem 0.65rem 1rem;
    }
    /* Segmented control */
    div[data-testid="stSegmentedControl"] button {
        background-color: #111318;
        border-color: #262b36;
        color: #a1a1aa;
        font-size: 0.8rem;
        font-weight: 500;
    }
    div[data-testid="stSegmentedControl"] button[aria-checked="true"] {
        background-color: #1c1f2b !important;
        border-color: #6366f1 !important;
        color: #a5b4fc !important;
    }
    /* Top Selectboxes */
    div[data-baseweb="select"] > div {
        background-color: #111318 !important;
        border: 1px solid #262b36 !important;
        border-radius: 10px !important;
        color: #f4f4f5 !important;
        font-size: 0.85rem !important;
    }
    /* Header */
    .header-dot {
        display: inline-block;
        width: 10px;
        height: 10px;
        border-radius: 999px;
        background-color: #10b981;
        margin-right: 10px;
    }
    .header-title {
        font-size: 1.7rem;
        font-weight: 700;
        color: #ffffff;
        letter-spacing: -0.02em;
    }
    .header-badge {
        display: inline-block;
        background: #1b2030;
        border: 1px solid #2d3448;
        color: #a5b4fc;
        font-size: 0.72rem;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 6px;
        margin-left: 10px;
        vertical-align: middle;
    }
    .header-sub {
        font-size: 0.85rem;
        color: #71717a;
        margin-top: 2px;
    }
    /* Executive Summary Card */
    .exec-card {
        background: #111318;
        border: 1px solid #222631;
        border-left: 4px solid #6366f1;
        border-radius: 12px;
        padding: 1.15rem 1.4rem;
        margin: 0.8rem 0 1.2rem 0;
    }
    .exec-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 0.65rem;
    }
    .exec-label {
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        color: #818cf8;
        text-transform: uppercase;
    }
    .exec-meta {
        font-size: 0.75rem;
        color: #71717a;
    }
    .exec-line {
        font-size: 0.9rem;
        color: #e4e4e7;
        margin-bottom: 0.35rem;
        line-height: 1.45;
    }
    /* KPI Cards */
    .kpi-card {
        background: #111318;
        border: 1px solid #222631;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        min-height: 102px;
    }
    .kpi-label {
        font-size: 0.7rem;
        font-weight: 600;
        letter-spacing: 0.06em;
        color: #71717a;
        text-transform: uppercase;
        margin-bottom: 0.45rem;
    }
    .kpi-bottom {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
    }
    .kpi-value {
        font-size: 2rem;
        font-weight: 700;
        line-height: 1;
        letter-spacing: -0.02em;
    }
    .kpi-sub { font-size: 0.78rem; font-weight: 500; }
    /* Briefing Cards */
    .brief-card {
        background: #111318;
        border: 1px solid #222631;
        border-radius: 12px;
        padding: 0.95rem 1.1rem;
        margin-bottom: 0.7rem;
    }
    .brief-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 0.5rem;
    }
    .proj-pill {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 6px;
        font-size: 0.74rem;
        font-weight: 600;
    }
    .brief-text {
        font-size: 0.9rem;
        color: #e4e4e7;
        margin-bottom: 0.5rem;
        line-height: 1.45;
    }
    .card-title { font-size: 0.95rem; font-weight: 600; color: #f4f4f5; margin-bottom: 0.1rem; }
    .card-sub { font-size: 0.78rem; color: #71717a; margin-bottom: 0.45rem; }
    .item-row { background: #0d0f14; border: 1px solid #1f232d; border-radius: 8px; padding: 0.7rem 0.9rem; margin-bottom: 0.55rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

PALETTE = ["#6366f1", "#10b981", "#f59e0b", "#38bdf8", "#ec4899", "#a855f7", "#14b8a6", "#f97316"]


# ---------------------------------------------------------
# 2. DATABASE CONNECTION & CACHED QUERIES
# ---------------------------------------------------------
def get_connection():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        return None
    try:
        return psycopg2.connect(db_url, cursor_factory=RealDictCursor)
    except psycopg2.OperationalError:
        return None


def load_sql_queries() -> dict:
    """Load the twelve numbered dashboard queries from Database/queries.sql."""
    sql_path = Path(__file__).resolve().parent / "Database" / "queries.sql"
    if not sql_path.exists():
        raise FileNotFoundError(
            f"Could not find {sql_path}. Keep queries.sql inside the Database folder."
        )

    source = sql_path.read_text(encoding="utf-8")
    markers = list(re.finditer(r"(?m)^--\s*(\d+)\s+([^\n]+)", source))
    queries = {}
    for index, marker in enumerate(markers):
        number = int(marker.group(1))
        section_start = marker.end()
        section_end = markers[index + 1].start() if index + 1 < len(markers) else len(source)
        statement = source[section_start:section_end].strip()
        if statement:
            queries[number] = statement

    missing = sorted(set(range(1, 13)) - set(queries))
    if missing:
        raise ValueError(f"Could not parse query section(s): {missing}. Check the -- 1, -- 2, ... headings.")
    return queries


def fetch_dataframe(cursor, sql: str, params=None) -> pd.DataFrame:
    cursor.execute(sql, params or None)
    return pd.DataFrame(cursor.fetchall())


@st.cache_data(ttl=120)
def load_data(window_days: int = 7) -> dict:
    conn = get_connection()
    if conn is None:
        return build_demo_data(window_days)

    try:
        queries = load_sql_queries()
        with conn.cursor() as cur:
            # Anchor the dashboard to the latest date represented in the database.
            cur.execute(
                """
                SELECT COALESCE(
                    (SELECT MAX(generated_for_date) FROM daily_brief),
                    (SELECT MAX(DATE("timestamp")) FROM activity_event),
                    CURRENT_DATE
                ) AS anchor_date;
                """
            )
            anchor_date = cur.fetchone()["anchor_date"]

            if window_days <= 6:
                target_day = anchor_date - timedelta(days=window_days)
                start_date = target_day
                end_exclusive = target_day + timedelta(days=1)
                selected_dates = [target_day]
            else:
                start_date = anchor_date - timedelta(days=window_days - 1)
                end_exclusive = anchor_date + timedelta(days=1)
                selected_dates = [start_date + timedelta(days=i) for i in range(window_days)]

            params = (start_date, end_exclusive)

            # Execute all ten project dashboard queries from Database/queries.sql.
            q1_kpis = fetch_dataframe(cur, queries[1], params)
            q2_daily_activity = fetch_dataframe(cur, queries[2], params)
            q3_project_rows = fetch_dataframe(cur, queries[3])
            q4_project_activity = fetch_dataframe(cur, queries[4], params)
            q5_activity_details = fetch_dataframe(cur, queries[5], params)
            q6_github_details = fetch_dataframe(cur, queries[6], params)
            q7_slack_decisions = fetch_dataframe(cur, queries[7], params)
            q8_blockers = fetch_dataframe(cur, queries[8])
            q9_daily_briefs = fetch_dataframe(cur, queries[9], params)
            q10_activity_trend = fetch_dataframe(cur, queries[10], params)
            # Query 11: Projects performing above the average activity.
            q11_above_average = fetch_dataframe(
                cur,
                queries[11],
                (
                    start_date,
                    end_exclusive,
                    start_date,
                    end_exclusive
                )
            )

            # Query 12: Projects that recently became inactive.
            q12_inactive = fetch_dataframe(
                cur,
                queries[12],
                (
                    anchor_date, anchor_date,
                    anchor_date, anchor_date,
                    anchor_date, anchor_date
                )
            )

        # Query 5 is backed by activity_details_view; Query 7 is backed by
        # slack_decisions_view. Use Query 5 as the detailed event source.
        df_events = q5_activity_details.copy()
        if not df_events.empty:
            df_events["activity_date"] = pd.to_datetime(df_events["timestamp"]).dt.date
            df_events["timestamp"] = pd.to_datetime(df_events["timestamp"])
            df_events["activity_title"] = df_events["activity_title"].fillna("")
            df_events["event_id"] = range(1, len(df_events) + 1)
            df_events.rename(columns={"activity_title": "title"}, inplace=True)
        else:
            df_events = pd.DataFrame(columns=["event_id", "source_type", "timestamp", "activity_date", "project_name", "title"])

        projects = q3_project_rows["project_name"].dropna().tolist() if not q3_project_rows.empty else []
        project_ids = (
            dict(zip(q3_project_rows["project_name"], q3_project_rows["project_id"]))
            if not q3_project_rows.empty else {}
        )
        if not projects and not q4_project_activity.empty:
            projects = q4_project_activity["project_name"].dropna().tolist()
            project_ids = dict(zip(q4_project_activity["project_name"], q4_project_activity["project_id"]))

        # Keep the dashboard's existing display column names.
        df_briefs = q9_daily_briefs.copy()
        if not df_briefs.empty:
            df_briefs["source_type"] = df_briefs.get("related_insight_type", pd.Series(index=df_briefs.index, dtype=object))
            df_briefs["source_url"] = None
            df_briefs["summary"] = df_briefs["summary"].fillna("")

        df_decisions = q7_slack_decisions.copy()
        if not df_decisions.empty:
            df_decisions["decision_date"] = pd.to_datetime(df_decisions["timestamp"]).dt.date

        df_blockers = q8_blockers.copy()
        if not df_blockers.empty:
            df_blockers["created_date"] = pd.to_datetime(df_blockers["created_at"]).dt.date

        return {
            "is_live": True,
            "anchor_date": anchor_date,
            "start_date": start_date,
            "end_exclusive": end_exclusive,
            "all_dates": selected_dates,
            "projects": projects,
            "project_ids": project_ids,
            "events": df_events,
            "briefs": df_briefs,
            "decisions": df_decisions,
            "blockers": df_blockers,
            "query_results": {
                1: q1_kpis,
                2: q2_daily_activity,
                3: q3_project_rows,
                4: q4_project_activity,
                5: q5_activity_details,
                6: q6_github_details,
                7: q7_slack_decisions,
                8: q8_blockers,
                9: q9_daily_briefs,
                10: q10_activity_trend,
                11: q11_above_average,
                12: q12_inactive,
            },
        }
    finally:
        conn.close()

@st.cache_data(ttl=120)
def load_stored_function_results(
    project_id: int, report_date, start_date, end_date
) -> dict:

    conn = get_connection()

    if conn is None:
        return {
            "project_summary": pd.DataFrame(),
            "daily_brief_details": pd.DataFrame()
        }

    try:
        with conn.cursor() as cur:

            # Function 1: Project Activity Summary
            cur.execute(
                """
                SELECT *
                FROM get_project_activity_summary(%s, %s, %s);
                """,
                (
                    project_id,
                    start_date,
                    end_date - timedelta(days=1)
                ),
            )

            project_summary = pd.DataFrame(cur.fetchall())

            # Find the latest daily brief date for this project.
            cur.execute(
                """
                SELECT MAX(generated_for_date) AS report_date
                FROM daily_brief
                WHERE project_id = %s;
                """,
                (project_id,),
            )

            result = cur.fetchone()
            latest_report_date = result["report_date"]

            # Function 2: Daily Brief Details
            if latest_report_date is not None:
                cur.execute(
                    """
                    SELECT *
                    FROM get_daily_brief_details(%s, %s);
                    """,
                    (project_id, latest_report_date),
                )

                daily_brief_details = pd.DataFrame(cur.fetchall())
            else:
                daily_brief_details = pd.DataFrame()

        return {
            "project_summary": project_summary,
            "daily_brief_details": daily_brief_details,
        }

    finally:
        conn.close()

def build_demo_data(window_days: int = 7) -> dict:
    import datetime as dt
    anchor = dt.date.today()
    all_dates = [anchor - timedelta(days=i) for i in range(window_days - 1, -1, -1)]
    projects = ["Health Tracker", "Learning App", "E-Commerce", "Library System", "Inventory App"]
    ev_rows = []
    for i, d in enumerate(all_dates):
        for h in [10, 14, 16]:
            ev_rows.append(
                {
                    "event_id": f"e-{i}-{h}",
                    "source_type": "github" if h != 14 else "slack",
                    "timestamp": pd.Timestamp(d) + pd.Timedelta(hours=h),
                    "activity_date": d,
                    "project_name": projects[i % len(projects)],
                }
            )
    empty_results = {number: pd.DataFrame() for number in range(1, 13)}
    return {
        "is_live": False,
        "anchor_date": anchor,
        "start_date": all_dates[0] if all_dates else anchor,
        "end_exclusive": anchor + timedelta(days=1),
        "all_dates": all_dates,
        "projects": projects,
        "project_ids": {},
        "events": pd.DataFrame(ev_rows),
        "briefs": pd.DataFrame(),
        "decisions": pd.DataFrame(),
        "blockers": pd.DataFrame(),
        "query_results": empty_results,
    }


def pill_colors(project_name: str, color_map: dict):
    hex_c = color_map.get(project_name, "#6366f1").lstrip("#")
    r, g, b = tuple(int(hex_c[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},0.18)", f"#{hex_c}"

def render_styled_table(df: pd.DataFrame):
    """Render a dark-themed HTML table with a lighter indigo-tinted header."""
    if df is None or df.empty:
        return
    styled_html = (
        df.style
        .set_table_attributes('style="width:100%; border-collapse:collapse; font-size:0.82rem; border-radius:8px; overflow:hidden; margin-bottom:0.8rem;"')
        .set_table_styles([
            {"selector": "thead th", "props": [
                ("background-color", "#1e2336"),   # lighter slate-indigo header
                ("color", "#a5b4fc"),              # soft indigo header text
                ("font-weight", "600"),
                ("text-align", "left"),
                ("padding", "8px 12px"),
                ("border-bottom", "1px solid #2e354d"),
            ]},
            {"selector": "tbody td", "props": [
                ("background-color", "#0f1219"),
                ("color", "#e4e4e7"),
                ("padding", "7px 12px"),
                ("border-bottom", "1px solid #1b202d"),
            ]},
            {"selector": "tbody tr:nth-child(even) td", "props": [
                ("background-color", "#131722"),   # subtle alternating row tint
            ]},
            {"selector": "tbody tr:hover td", "props": [
                ("background-color", "#191e2c"),
            ]},
        ])
        .hide(axis="index")
        .to_html()
    )
    st.markdown(styled_html, unsafe_allow_html=True)
# ---------------------------------------------------------
# 3. TOP HEADER (Keeping Your Preferred Style)
# ---------------------------------------------------------
period_options = {
    "Today": 0,
    "1 Day Ago": 1,
    "2 Days Ago": 2,
    "3 Days Ago": 3,
    "4 Days Ago": 4,
    "5 Days Ago": 5,
    "6 Days Ago": 6,
    "Last 7 Days": 7,
    "Last 14 Days": 14,
    "Last 30 Days": 30,
    "Last 60 Days": 60,
}
default_period_label = st.query_params.get("period", "Last 7 Days")
if default_period_label not in period_options:
    default_period_label = "Last 7 Days"

h_left, h_proj, h_per = st.columns([4.2, 1.5, 1.3])
with h_left:
    st.markdown(
        """
        <div>
            <span class="header-dot"></span>
            <span class="header-title">The Daily Brief</span>
            <span class="header-badge">Executive View</span>
            <div class="header-sub">Synthesized engineering progress, key decisions, and open risks</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# Pre-load period so project dropdown is populated
with h_per:
    selected_period_label = st.selectbox(
        "PERIOD",
        list(period_options.keys()),
        index=list(period_options.keys()).index(default_period_label),
        label_visibility="visible",
    )
    if selected_period_label != default_period_label:
        st.query_params["period"] = selected_period_label

window_days = period_options[selected_period_label]
data = load_data(window_days)
projects = data["projects"]
color_map = {p: PALETTE[i % len(PALETTE)] for i, p in enumerate(projects)}

with h_proj:
    selected_project = st.selectbox(
        "PROJECT",
        ["All Active Projects"] + projects,
        label_visibility="visible",
    )

st.markdown("<hr style='border:0;border-top:1px solid #222631;margin:0.8rem 0 1.1rem 0;'>", unsafe_allow_html=True)

# Filter dataframes
df_ev = data["events"]
df_briefs = data["briefs"]
df_dec = data["decisions"]
df_blk = data["blockers"]

if selected_project != "All Active Projects":
    if not df_ev.empty:
        df_ev = df_ev[df_ev["project_name"] == selected_project]
    if not df_briefs.empty:
        df_briefs = df_briefs[df_briefs["project_name"] == selected_project]
    if not df_dec.empty:
        df_dec = df_dec[df_dec["project_name"] == selected_project]
    if not df_blk.empty:
        df_blk = df_blk[df_blk["project_name"] == selected_project]

all_dates = data["all_dates"]
total_events = len(df_ev)
gh_count = int((df_ev["source_type"].astype(str).str.lower() == "github").sum()) if not df_ev.empty else 0
sl_count = int((df_ev["source_type"].astype(str).str.lower() == "slack").sum()) if not df_ev.empty else 0
lead_proj = df_ev["project_name"].value_counts().idxmax() if not df_ev.empty else "—"
active_count = len(projects) if selected_project == "All Active Projects" else 1

# ---------------------------------------------------------
# 4. KPI ROW (Matching Your Reference Accents)
# ---------------------------------------------------------
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Total Signal Events</div>
            <div class="kpi-bottom">
                <span class="kpi-value" style="color:#ffffff;">{total_events}</span>
                <span class="kpi-sub" style="color:#a1a1aa;">{gh_count} GitHub + {sl_count} Slack</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Active Projects</div>
            <div class="kpi-bottom">
                <span class="kpi-value" style="color:#818cf8;">{active_count}</span>
                <span class="kpi-sub" style="color:#a5b4fc;">Lead: {lead_proj}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Key Decisions Logged</div>
            <div class="kpi-bottom">
                <span class="kpi-value" style="color:#10b981;">{len(df_dec)}</span>
                <span class="kpi-sub" style="color:#34d399;">High confidence</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k4:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Open Blockers & Risks</div>
            <div class="kpi-bottom">
                <span class="kpi-value" style="color:#fb7185;">{len(df_blk)}</span>
                <span class="kpi-sub" style="color:#fb7185;">Requires attention</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------
# 5. EXECUTIVE SUMMARY CARD (Kept from Your Screenshot)
# ---------------------------------------------------------
summary_lines = ""
if not df_briefs.empty:
    seen = set()
    for _, row in df_briefs.iterrows():
        s_text = str(row.get("summary") or "").strip()
        key = (row["project_name"], row["generated_for_date"])
        if s_text and key not in seen:
            seen.add(key)
            d_str = pd.to_datetime(row["generated_for_date"]).strftime("%b %d")
            summary_lines += f'<div class="exec-line"><b>{row["project_name"]} ({d_str}):</b> {s_text}</div>'
        if len(seen) >= 5:
            break
if not summary_lines:
    summary_lines = '<div class="exec-line" style="color:#71717a;">No synthesized summaries logged in this timeframe.</div>'

st.markdown(
    f"""
    <div class="exec-card">
        <div class="exec-header">
            <span class="exec-label">Executive Summary</span>
            <span class="exec-meta">{selected_project} • {selected_period_label}</span>
        </div>
        {summary_lines}
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# 6. NAVIGATION TABS FOR ANALYTICS / BRIEFINGS / RISKS
# ---------------------------------------------------------
view_tab = st.segmented_control(
    "View",
    options=["Analytics Overview", "Synthesized Briefings", "Risks & Decisions"],
    default="Analytics Overview",
    label_visibility="collapsed",
)

visible_projs = projects if selected_project == "All Active Projects" else [selected_project]


# Call both stored functions for the selected project.
function_project_name = (
    selected_project
    if selected_project != "All Active Projects"
    else (projects[0] if projects else None)
)

function_project_id = (
    data["project_ids"].get(function_project_name)
    if function_project_name else None
)

function_results = {
    "project_summary": pd.DataFrame(),
    "daily_brief_details": pd.DataFrame()
}

if data["is_live"] and function_project_id is not None:
    function_results = load_stored_function_results(
        int(function_project_id),
        None,
        data["start_date"],
        data["end_exclusive"],
    )

with st.expander("Database Query Results (Queries 1–12)", expanded=False):
    query_titles = {
        1: "Dashboard KPIs", 2: "Daily Activity", 3: "Projects Currently In Progress",
        4: "Project-wise Activity", 5: "Activity Details (activity_details_view)",
        6: "GitHub Commit Details", 7: "Slack Decisions (slack_decisions_view)",
        8: "Blockers and Unresolved Issues", 9: "Daily Briefing Details", 10: "Sixty Day Activity Trend",
        11: "Projects Performing Above Company Average",
        12: "Projects That Have Recently Become Inactive",
    }
    for query_number, query_title in query_titles.items():
        result_df = data["query_results"].get(query_number, pd.DataFrame())
        st.markdown(f"**Query {query_number}: {query_title}**")
        if result_df is not None and not result_df.empty:
            render_styled_table(result_df)
        else:
            st.caption("No rows returned for this selection/date range.")

with st.expander("Stored PostgreSQL Function Results", expanded=False):

    st.caption(
        "Results from the two PostgreSQL functions "
        "for the selected project."
    )

    st.markdown("**Function 1 — Project Activity Summary**")

    if not function_results["project_summary"].empty:
        render_styled_table(function_results["project_summary"])
    else:
        st.info("No project activity summary returned.")

    st.markdown("**Function 2 — Daily Brief Details**")

    if not function_results["daily_brief_details"].empty:
        render_styled_table(function_results["daily_brief_details"])
    else:
        st.info("No daily brief details exist for this project.")
        
if view_tab == "Analytics Overview":
    # Row 1: Stacked Area + Signal Bridge Waterfall
    c_area, c_bridge = st.columns([1.45, 1])
    with c_area:
        with st.container(border=True):
            t1, t2 = st.columns([3, 1])
            with t1:
                st.markdown('<div class="card-title">Activity by Project</div><div class="card-sub">Cumulative signal events stacked by project</div>', unsafe_allow_html=True)
            with t2:
                area_mode = st.segmented_control("Mode", ["#", "%"], default="#", label_visibility="collapsed")

            fig_area = go.Figure()
            x_labels = [d.strftime("%b %d") for d in all_dates]
            for p in visible_projs:
                y_raw = [int(len(df_ev[(df_ev["activity_date"] == d) & (df_ev["project_name"] == p)])) if not df_ev.empty else 0 for d in all_dates]
                fig_area.add_trace(
                    go.Scatter(
                        name=p,
                        x=x_labels,
                        y=list(np.cumsum(y_raw)),
                        mode="lines",
                        stackgroup="one",
                        groupnorm="percent" if area_mode == "%" else "",
                        line=dict(color=color_map[p], width=2),
                    )
                )
            fig_area.update_layout(
                height=280,
                margin=dict(l=8, r=8, t=12, b=8),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#a1a1aa", size=11),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
                xaxis=dict(showgrid=False),
                yaxis=dict(gridcolor="#1f232d", zeroline=False, ticksuffix="%" if area_mode == "%" else ""),
            )
            st.plotly_chart(fig_area, use_container_width=True, config={"displayModeBar": False})

    with c_bridge:
        with st.container(border=True):
            st.markdown('<div class="card-title">Signal Bridge</div><div class="card-sub">How activity breaks down into outcomes</div>', unsafe_allow_html=True)
            fig_wf = go.Figure(
                go.Waterfall(
                    orientation="v",
                    measure=["relative", "relative", "total", "relative", "relative"],
                    x=["GitHub", "Slack", "Total", "Decisions", "Blockers"],
                    y=[gh_count, sl_count, 0, len(df_dec), -len(df_blk)],
                    text=[f"+{gh_count}", f"+{sl_count}", f"{total_events}", f"{len(df_dec)}", f"-{len(df_blk)}"],
                    textposition="outside",
                    increasing=dict(marker=dict(color="#10b981")),
                    decreasing=dict(marker=dict(color="#f97316")),
                    totals=dict(marker=dict(color="#6366f1")),
                    connector=dict(line=dict(color="#2e3444", width=1)),
                )
            )
            fig_wf.update_layout(
                height=280,
                margin=dict(l=8, r=8, t=22, b=8),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#a1a1aa", size=11),
                xaxis=dict(showgrid=False),
                yaxis=dict(gridcolor="#1f232d", zeroline=False),
            )
            st.plotly_chart(fig_wf, use_container_width=True, config={"displayModeBar": False})

    # Row 2: Weekday x Hour Heatmap
    with st.container(border=True):
        st.markdown('<div class="card-title">When the Team Ships</div><div class="card-sub">Activity events by weekday and hour</div>', unsafe_allow_html=True)
        days_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        heat_z = np.zeros((7, 24), dtype=int)
        if not df_ev.empty:
            for dt_val in pd.to_datetime(df_ev["timestamp"]):
                heat_z[dt_val.dayofweek, dt_val.hour] += 1
        fig_heat = go.Figure(
            data=go.Heatmap(
                z=heat_z,
                x=[f"{h:02d}:00" for h in range(24)],
                y=days_order,
                colorscale=[[0, "#151828"], [0.4, "#3b3f9e"], [1, "#c7d2fe"]],
                showscale=True,
                colorbar=dict(thickness=10, len=0.8, outlinewidth=0),
                xgap=2,
                ygap=2,
            )
        )
        fig_heat.update_layout(
            height=220,
            margin=dict(l=8, r=8, t=8, b=8),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#a1a1aa", size=11),
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig_heat, use_container_width=True, config={"displayModeBar": False})

    # Row 3: Donut + Project Health Sparkline Table
    c_donut, c_table = st.columns([1, 1.6])
    with c_donut:
        with st.container(border=True):
            st.markdown('<div class="card-title">Activity Share</div><div class="card-sub">Total events by project</div>', unsafe_allow_html=True)
            if not df_ev.empty:
                totals = df_ev.groupby("project_name").size().sort_values(ascending=False)
                fig_donut = go.Figure(
                    data=[
                        go.Pie(
                            labels=totals.index.tolist(),
                            values=totals.values.tolist(),
                            hole=0.68,
                            marker=dict(colors=[color_map.get(p, "#6366f1") for p in totals.index], line=dict(color="#111318", width=2)),
                            textinfo="none",
                            hovertemplate="<b>%{label}</b><br>Events: %{value} (%{percent})<extra></extra>",
                        )
                    ]
                )
                fig_donut.add_annotation(
                    text=f"<b style='font-size:26px;color:#ffffff'>{total_events}</b><br><span style='font-size:12px;color:#a1a1aa'>events</span>",
                    x=0.5, y=0.5, showarrow=False,
                )
                fig_donut.update_layout(
                    height=290,
                    margin=dict(l=8, r=8, t=12, b=36),
                    paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#cbd5e1", size=11),
                    legend=dict(orientation="h", yanchor="top", y=-0.06, xanchor="center", x=0.5),
                )
                st.plotly_chart(fig_donut, use_container_width=True, config={"displayModeBar": False})
            else:
                st.info("No activity events in this timeframe.")

    with c_table:
        with st.container(border=True):
            st.markdown('<div class="card-title">Active Projects</div><div class="card-sub">Event volume, daily trend, and open blocker health</div>', unsafe_allow_html=True)
            table_rows = []
            for p in visible_projs:
                p_ev = df_ev[df_ev["project_name"] == p] if not df_ev.empty else pd.DataFrame()
                p_blk = df_blk[df_blk["project_name"] == p] if not df_blk.empty else pd.DataFrame()
                trend = [int(len(p_ev[p_ev["activity_date"] == d])) if not p_ev.empty else 0 for d in all_dates]
                health = max(15, 100 - len(p_blk) * 20)
                table_rows.append({"Project": p, "Events": len(p_ev), "Trend": trend, "Blockers": len(p_blk), "Health": health})

            df_tbl = pd.DataFrame(table_rows).sort_values("Events", ascending=False)
            st.dataframe(
                df_tbl,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "Trend": st.column_config.LineChartColumn("Trend", y_min=0),
                    "Health": st.column_config.ProgressColumn("Health", min_value=0, max_value=100, format="%d"),
                },
            )

elif view_tab == "Synthesized Briefings":
    with st.container(border=True):
        st.markdown('<div class="card-title">Synthesized Progress Briefings</div><div class="card-sub">AI-distilled milestones from daily_brief & briefing_item</div>', unsafe_allow_html=True)
        if not df_briefs.empty:
            for _, row in df_briefs.dropna(subset=["briefing_item"]).iterrows():
                p_name = row["project_name"]
                bg_c, fg_c = pill_colors(p_name, color_map)
                d_str = pd.to_datetime(row["generated_for_date"]).strftime("%b %d")
                related_activity = str(row.get("related_activity") or "").strip()
                related_insight = str(row.get("related_insight_type") or "").strip()
                context_parts = []
                if related_activity:
                    context_parts.append(f"Activity: {related_activity}")
                if related_insight:
                    context_parts.append(f"Insight: {related_insight}")
                context_html = (
                    f'<div style="color:#71717a;font-size:0.76rem;margin-top:6px;">{" · ".join(context_parts)}</div>'
                    if context_parts else ""
                )
                st.markdown(
                    f"""
                    <div class="brief-card">
                        <div class="brief-top">
                            <span class="proj-pill" style="background:{bg_c};color:{fg_c};">{p_name}</span>
                            <span style="font-size:0.76rem;color:#71717a;">{d_str}</span>
                        </div>
                        <div class="brief-text">{row['briefing_item']}</div>
                        {context_html}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.info("No briefing items logged for this selection.")

else:
    c_blk, c_dec = st.columns(2)
    with c_blk:
        with st.container(border=True):
            st.markdown('<div class="card-title">Open Blockers & Risks</div><div class="card-sub">Status: Open / Unresolved</div>', unsafe_allow_html=True)
            if not df_blk.empty:
                for _, r in df_blk.iterrows():
                    conf = f"{int(float(r['confidence_score']) * 100)}%" if pd.notna(r.get("confidence_score")) else "—"
                    st.markdown(f'<div class="item-row"><div style="display:flex;justify-content:space-between;"><span style="font-size:0.76rem;font-weight:600;color:#fb7185;">{r["project_name"]}</span><span style="font-size:0.72rem;color:#71717a;">Conf: {conf}</span></div><div style="font-size:0.86rem;color:#e4e4e7;margin-top:4px;">{r["description"]}</div></div>', unsafe_allow_html=True)
            else:
                st.info("No open blockers or risks.")
    with c_dec:
        with st.container(border=True):
            st.markdown('<div class="card-title">Key Slack Decisions</div><div class="card-sub">Extracted from Slack messages</div>', unsafe_allow_html=True)
            if not df_dec.empty:
                for _, r in df_dec.iterrows():
                    conf = f"{int(float(r['confidence_score']) * 100)}%" if pd.notna(r.get("confidence_score")) else "—"
                    st.markdown(f'<div class="item-row"><div style="display:flex;justify-content:space-between;"><span style="font-size:0.76rem;font-weight:600;color:#34d399;">{r["project_name"]}</span><span style="font-size:0.72rem;color:#71717a;">Conf: {conf}</span></div><div style="font-size:0.86rem;color:#e4e4e7;margin-top:4px;">{r["decision"]}</div></div>', unsafe_allow_html=True)
            else:
                st.info("No key decisions recorded in this window.")