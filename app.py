import json
import os
from datetime import date, timedelta
import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="The Daily Brief — Executive View",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Hide Streamlit's default header, padding, and footer so index.html fills the screen cleanly
st.markdown(
    """
    <style>
    header[data-testid="stHeader"], footer, #MainMenu { display: none !important; }
    .stApp { background-color: #0b1120; }
    .block-container { padding: 0 !important; max-width: 100% !important; }
    iframe { display: block; border: none; }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_connection():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        return None
    try:
        return psycopg2.connect(db_url, cursor_factory=RealDictCursor)
    except psycopg2.OperationalError:
        return None


@st.cache_data(ttl=120)
def fetch_neon_payload(window_days: int = 7) -> dict:
    """Queries Neon PostgreSQL and formats the exact JSON payload expected by the HTML dashboard."""
    conn = get_connection()
    if conn is None:
        return build_demo_payload()

    try:
        with conn.cursor() as cur:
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
            start_date = anchor_date - timedelta(days=window_days - 1)
            end_exclusive = anchor_date + timedelta(days=1)

            # Active projects
            cur.execute(
                """
                SELECT project_name
                FROM project
                WHERE LOWER(status) IN ('active', 'in progress', 'in_progress')
                ORDER BY project_name;
                """
            )
            projects = [r["project_name"] for r in cur.fetchall()]

            # Daily activity per project
            cur.execute(
                """
                SELECT
                    DATE(ae."timestamp") AS activity_date,
                    p.project_name,
                    COUNT(ae.event_id) AS total_activities
                FROM activity_event ae
                JOIN event_project ep ON ae.event_id = ep.event_id
                JOIN project p ON ep.project_id = p.project_id
                WHERE ae."timestamp" >= %s AND ae."timestamp" < %s
                GROUP BY DATE(ae."timestamp"), p.project_name
                ORDER BY activity_date, p.project_name;
                """,
                (start_date, end_exclusive),
            )
            act_rows = cur.fetchall()

            # Daily briefs & synthesized briefing items
            cur.execute(
                """
                SELECT
                    p.project_name,
                    db.generated_for_date,
                    db.summary,
                    bi.item_order,
                    bi.narrative AS briefing_item,
                    ae.source_type,
                    ae.title AS related_activity,
                    ae.url AS source_url
                FROM daily_brief db
                JOIN project p ON db.project_id = p.project_id
                LEFT JOIN briefing_item bi ON db.brief_id = bi.brief_id
                LEFT JOIN activity_event ae ON bi.event_id = ae.event_id
                WHERE db.generated_for_date >= %s AND db.generated_for_date <= %s
                ORDER BY db.generated_for_date DESC, p.project_name, bi.item_order;
                """,
                (start_date, anchor_date),
            )
            brief_rows = cur.fetchall()

            # Key Slack decisions
            cur.execute(
                """
                SELECT DISTINCT
                    p.project_name,
                    i.description AS decision,
                    i.confidence_score,
                    DATE(ae."timestamp") AS decision_date
                FROM insight i
                JOIN project p ON i.project_id = p.project_id
                JOIN insight_event ie ON i.insight_id = ie.insight_id
                JOIN activity_event ae ON ie.event_id = ae.event_id
                WHERE LOWER(i.insight_type) IN ('decision', 'key_decision')
                  AND ae.source_type = 'slack'
                  AND ae."timestamp" >= %s AND ae."timestamp" < %s
                ORDER BY i.confidence_score DESC, decision_date DESC;
                """,
                (start_date, end_exclusive),
            )
            decision_rows = cur.fetchall()

            # Open blockers & risks
            cur.execute(
                """
                SELECT
                    p.project_name,
                    i.insight_type,
                    i.description,
                    i.confidence_score,
                    DATE(i.created_at) AS created_date
                FROM insight i
                JOIN project p ON i.project_id = p.project_id
                WHERE LOWER(i.insight_type) IN ('blocker', 'issue', 'risk')
                  AND LOWER(i.status) IN ('open', 'unresolved', 'active')
                ORDER BY i.confidence_score DESC, i.created_at DESC;
                """
            )
            blocker_rows = cur.fetchall()

        all_dates = [start_date + timedelta(days=i) for i in range(window_days)]
        date_labels = [d.strftime("%b %d") for d in all_dates]

        if not projects:
            projects = sorted({r["project_name"] for r in act_rows} | {r["project_name"] for r in brief_rows})

        # Build series per project aligned to all_dates
        act_lookup = {(r["project_name"], r["activity_date"]): int(r["total_activities"]) for r in act_rows}
        daily_series = {
            p: [act_lookup.get((p, d), 0) for d in all_dates]
            for p in projects
        }

        # Build briefings list
        briefings = []
        summaries_by_date_proj = {}
        for r in brief_rows:
            d_str = r["generated_for_date"].strftime("%b %d")
            p_name = r["project_name"]
            if r.get("summary"):
                summaries_by_date_proj[(d_str, p_name)] = r["summary"]
            if r.get("briefing_item"):
                src = str(r["source_type"]).upper() if r.get("source_type") else "EVENT"
                ref = str(r["related_activity"]) if r.get("related_activity") else src
                briefings.append({
                    "project": p_name,
                    "date": d_str,
                    "narrative": r["briefing_item"],
                    "ref": f"{ref} • {src}",
                    "url": r.get("source_url") or "#",
                })

        decisions = [
            {
                "project": r["project_name"],
                "date": r["decision_date"].strftime("%b %d") if r.get("decision_date") else "",
                "confidence": f"{int(float(r['confidence_score']) * 100)}%" if r.get("confidence_score") is not None else "—",
                "text": r["decision"],
            }
            for r in decision_rows
        ]

        blockers = [
            {
                "project": r["project_name"],
                "date": r["created_date"].strftime("%b %d") if r.get("created_date") else "",
                "type": str(r.get("insight_type") or "Blocker").title(),
                "confidence": f"{int(float(r['confidence_score']) * 100)}%" if r.get("confidence_score") is not None else "—",
                "text": r["description"],
            }
            for r in blocker_rows
        ]

        return {
            "projects": projects,
            "allDates": date_labels,
            "dailySeries": daily_series,
            "summariesRaw": [
                {"date": k[0], "project": k[1], "summary": v}
                for k, v in summaries_by_date_proj.items()
            ],
            "briefings": briefings,
            "decisions": decisions,
            "blockers": blockers,
        }
    finally:
        conn.close()


def build_demo_payload() -> dict:
    return {
        "projects": ["Core API", "Auth & SSO", "Mobile App"],
        "allDates": ["Dec 02", "Dec 03", "Dec 04", "Dec 05", "Dec 06", "Dec 07", "Dec 08"],
        "dailySeries": {
            "Core API": [7, 9, 12, 10, 8, 11, 9],
            "Auth & SSO": [5, 7, 6, 8, 6, 4, 5],
            "Mobile App": [3, 4, 5, 4, 4, 5, 3],
        },
        "summariesRaw": [
            {"date": "Dec 08", "project": "Core API", "summary": "Shipped Redis query caching for the briefing endpoint."},
            {"date": "Dec 08", "project": "Auth & SSO", "summary": "Resolved refresh-token race conditions."},
        ],
        "briefings": [
            {
                "project": "Core API",
                "date": "Dec 08",
                "narrative": "Deployed Redis caching layer on the daily brief aggregation endpoint.",
                "ref": "PR #142 • GITHUB",
                "url": "#",
            }
        ],
        "decisions": [
            {
                "project": "Core API",
                "date": "Dec 08",
                "confidence": "94%",
                "text": "Cap Slack channel ingestion lookback at 500 messages/day.",
            }
        ],
        "blockers": [
            {
                "project": "Auth & SSO",
                "date": "Dec 08",
                "type": "Blocker",
                "confidence": "88%",
                "text": "Staging SSO callback certificate expires in 48 hours.",
            }
        ],
    }


payload_json = json.dumps(fetch_neon_payload(window_days=7))

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body { background-color: #0b1120; color: #f8fafc; font-family: 'Inter', system-ui, sans-serif; margin: 0; }
    .card { background-color: #131c31; border: 1px solid #24324d; border-radius: 0.75rem; }
  </style>
</head>
<body class="min-h-screen p-6 md:p-10">
  <div class="max-w-6xl mx-auto space-y-6">

    <!-- Header & Custom Smooth Dropdowns -->
    <header class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 border-b border-slate-800 pb-6">
      <div>
        <div class="flex items-center gap-2.5">
          <span class="h-2.5 w-2.5 rounded-full bg-emerald-400"></span>
          <h1 class="text-2xl font-bold tracking-tight">The Daily Brief</h1>
          <span class="text-xs font-medium px-2.5 py-0.5 rounded-md bg-slate-800 text-slate-300 border border-slate-700">Executive View</span>
        </div>
        <p class="text-slate-400 text-sm mt-1">Synthesized engineering progress, key decisions, and open risks</p>
      </div>

      <div class="flex flex-wrap items-center gap-3">
        <!-- Custom Smooth Project Dropdown -->
        <div class="relative" id="project-dropdown-wrapper">
          <button type="button" onclick="toggleMenu('project-menu')" class="flex items-center gap-2.5 bg-slate-900 hover:bg-slate-800/80 border border-slate-700 rounded-xl px-3.5 py-2 text-sm transition">
            <span class="text-xs uppercase tracking-wider text-slate-400">Project:</span>
            <span id="project-label" class="font-medium text-white">All Active Projects</span>
            <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg>
          </button>
          <div id="project-menu" class="hidden absolute right-0 mt-2 w-56 rounded-xl bg-slate-900 border border-slate-700 shadow-2xl py-1.5 z-50 max-h-72 overflow-y-auto"></div>
        </div>

        <!-- Custom Smooth Period Dropdown -->
        <div class="relative" id="period-dropdown-wrapper">
          <button type="button" onclick="toggleMenu('period-menu')" class="flex items-center gap-2.5 bg-slate-900 hover:bg-slate-800/80 border border-indigo-500/50 rounded-xl px-3.5 py-2 text-sm transition">
            <span class="text-xs uppercase tracking-wider text-indigo-400">Period:</span>
            <span id="period-label" class="font-medium text-white">Last 7 Days</span>
            <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg>
          </button>
          <div id="period-menu" class="hidden absolute right-0 mt-2 w-56 rounded-xl bg-slate-900 border border-slate-700 shadow-2xl py-1.5 z-50 max-h-80 overflow-y-auto"></div>
        </div>
      </div>
    </header>

    <!-- KPI Row -->
    <section class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="card p-4">
        <p class="text-xs uppercase tracking-wider text-slate-400">Total Signal Events</p>
        <div class="flex items-baseline justify-between mt-2">
          <h2 id="kpi-total" class="text-3xl font-bold text-white">0</h2>
          <span class="text-xs text-slate-400">GitHub + Slack</span>
        </div>
      </div>
      <div class="card p-4">
        <p class="text-xs uppercase tracking-wider text-slate-400">Active Projects</p>
        <div class="flex items-baseline justify-between mt-2">
          <h2 id="kpi-projects" class="text-3xl font-bold text-indigo-400">0</h2>
          <span id="kpi-top-project" class="text-xs text-slate-300 truncate max-w-[140px]">Lead: —</span>
        </div>
      </div>
      <div class="card p-4">
        <p class="text-xs uppercase tracking-wider text-slate-400">Key Decisions Logged</p>
        <div class="flex items-baseline justify-between mt-2">
          <h2 id="kpi-decisions" class="text-3xl font-bold text-emerald-400">0</h2>
          <span class="text-xs text-emerald-300/80">High confidence</span>
        </div>
      </div>
      <div class="card p-4">
        <p class="text-xs uppercase tracking-wider text-slate-400">Open Blockers &amp; Risks</p>
        <div class="flex items-baseline justify-between mt-2">
          <h2 id="kpi-blockers" class="text-3xl font-bold text-rose-400">0</h2>
          <span class="text-xs text-rose-300/80">Requires attention</span>
        </div>
      </div>
    </section>

    <!-- Executive Summary Banner -->
    <section class="card p-5 border-l-4 border-l-indigo-500">
      <div class="flex items-center justify-between mb-1.5">
        <h3 class="text-xs font-semibold uppercase tracking-wider text-indigo-400">Executive Summary</h3>
        <span id="summary-scope" class="text-xs text-slate-400">All Active Projects • Last 7 Days</span>
      </div>
      <div id="digest-text" class="text-slate-200 text-sm leading-relaxed space-y-1.5"></div>
    </section>

    <!-- Charts Row -->
    <section class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div class="card p-5 lg:col-span-2">
        <div class="flex items-center justify-between mb-4">
          <div>
            <h3 class="font-semibold text-slate-100">Daily Momentum by Project</h3>
            <p class="text-xs text-slate-400">Click any day bar to inspect that day's brief</p>
          </div>
        </div>
        <div class="h-64">
          <canvas id="projectBarChart"></canvas>
        </div>
      </div>

      <div class="card p-5 flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between mb-1">
            <h3 class="font-semibold text-slate-100">Bandwidth Split</h3>
            <span class="text-[11px] text-indigo-400">Click slice to filter</span>
          </div>
          <p class="text-xs text-slate-400 mb-3">Share of total project activity</p>
        </div>
        <div class="h-60 flex items-center justify-center">
          <canvas id="projectDonutChart"></canvas>
        </div>
      </div>
    </section>

    <!-- Bottom Section -->
    <section class="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <div class="card p-5 lg:col-span-7">
        <div class="flex items-center justify-between mb-4">
          <div>
            <h3 class="font-semibold text-slate-100">Synthesized Progress Briefings</h3>
            <p class="text-xs text-slate-400">AI-distilled milestones from daily_brief &amp; briefing_item</p>
          </div>
        </div>
        <div id="briefing-list" class="space-y-3"></div>
      </div>

      <div class="space-y-6 lg:col-span-5">
        <div class="card p-5 border-t-2 border-t-rose-500/70">
          <div class="flex items-center justify-between mb-3">
            <h3 class="font-semibold text-rose-300 text-sm uppercase tracking-wider">Open Blockers &amp; Risks</h3>
            <span class="text-xs text-slate-400">Status: Open</span>
          </div>
          <div id="blocker-list" class="space-y-2.5"></div>
        </div>

        <div class="card p-5 border-t-2 border-t-emerald-500/70">
          <div class="flex items-center justify-between mb-3">
            <h3 class="font-semibold text-emerald-300 text-sm uppercase tracking-wider">Key Decisions</h3>
            <span class="text-xs text-slate-400">From Slack insights</span>
          </div>
          <div id="decision-list" class="space-y-2.5"></div>
        </div>
      </div>
    </section>

  </div>

  <script>
    const DATA = __PAYLOAD_JSON__;
    const PALETTE = ['#6366f1', '#10b981', '#f59e0b', '#38bdf8', '#a855f7', '#ec4899', '#14b8a6', '#f97316', '#8b5cf6', '#eab308'];

    const projectColors = {};
    DATA.projects.forEach((p, i) => { projectColors[p] = PALETTE[i % PALETTE.length]; });

    let selectedProject = 'ALL';
    let selectedPeriod = '7d';
    let selectedPeriodLabel = 'Last 7 Days';
    let barChart, donutChart;

    function toggleMenu(menuId) {
      ['project-menu', 'period-menu'].forEach(id => {
        if (id !== menuId) document.getElementById(id).classList.add('hidden');
      });
      document.getElementById(menuId).classList.toggle('hidden');
    }

    document.addEventListener('click', (e) => {
      if (!document.getElementById('project-dropdown-wrapper').contains(e.target)) {
        document.getElementById('project-menu').classList.add('hidden');
      }
      if (!document.getElementById('period-dropdown-wrapper').contains(e.target)) {
        document.getElementById('period-menu').classList.add('hidden');
      }
    });

    function buildDropdownMenus() {
      const projMenu = document.getElementById('project-menu');
      const projItems = [{ value: 'ALL', label: 'All Active Projects' }, ...DATA.projects.map(p => ({ value: p, label: p }))];
      projMenu.innerHTML = projItems.map(item => `
        <button type="button" onclick="selectProject('${item.value.replace(/'/g, "\\'")}')"
          class="w-full text-left px-3.5 py-2 text-sm hover:bg-slate-800 transition flex items-center justify-between ${selectedProject === item.value ? 'text-indigo-400 font-semibold' : 'text-slate-200'}">
          <span>${item.label}</span>
        </button>
      `).join('');

      const periodMenu = document.getElementById('period-menu');
      const reversedDates = [...DATA.allDates].reverse();
      let html = `<div class="px-3.5 py-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Rolling Windows</div>`;
      html += [
        { value: '7d', label: 'Last 7 Days' },
        { value: '3d', label: 'Last 3 Days' }
      ].map(item => `
        <button type="button" onclick="selectPeriod('${item.value}', '${item.label}')"
          class="w-full text-left px-3.5 py-2 text-sm hover:bg-slate-800 transition ${selectedPeriod === item.value ? 'text-indigo-400 font-semibold' : 'text-slate-200'}">
          ${item.label}
        </button>
      `).join('');

      html += `<div class="border-t border-slate-800 my-1"></div><div class="px-3.5 py-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Specific Daily Briefs</div>`;
      html += reversedDates.map((d, idx) => {
        const suffix = idx === 0 ? ' (Latest)' : (idx === 1 ? ' (Yesterday)' : '');
        const label = `${d}${suffix}`;
        return `
          <button type="button" onclick="selectPeriod('${d}', '${label}')"
            class="w-full text-left px-3.5 py-2 text-sm hover:bg-slate-800 transition ${selectedPeriod === d ? 'text-indigo-400 font-semibold' : 'text-slate-200'}">
            ${label}
          </button>
        `;
      }).join('');
      periodMenu.innerHTML = html;
    }

    function selectProject(val) {
      selectedProject = val;
      document.getElementById('project-label').textContent = val === 'ALL' ? 'All Active Projects' : val;
      document.getElementById('project-menu').classList.add('hidden');
      buildDropdownMenus();
      updateDashboard();
    }

    function selectPeriod(val, label) {
      selectedPeriod = val;
      selectedPeriodLabel = label;
      document.getElementById('period-label').textContent = label;
      document.getElementById('period-menu').classList.add('hidden');
      buildDropdownMenus();
      updateDashboard();
    }

    function matchesTimeframe(itemDate) {
      if (selectedPeriod === '7d') return true;
      if (selectedPeriod === '3d') return DATA.allDates.slice(-3).includes(itemDate);
      return itemDate === selectedPeriod;
    }

    function initCharts() {
      const ctxBar = document.getElementById('projectBarChart').getContext('2d');
      barChart = new Chart(ctxBar, {
        type: 'bar',
        data: { labels: DATA.allDates, datasets: [] },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          onClick: (evt, elements) => {
            if (elements.length > 0) {
              const clickedDate = DATA.allDates[elements[0].index];
              if (selectedPeriod === clickedDate) {
                selectPeriod('7d', 'Last 7 Days');
              } else {
                selectPeriod(clickedDate, clickedDate);
              }
            }
          },
          scales: {
            x: { stacked: true, grid: { display: false }, ticks: { color: '#94a3b8' } },
            y: { stacked: true, beginAtZero: true, grid: { color: '#1e293b' }, ticks: { color: '#94a3b8' } }
          },
          plugins: {
            legend: { labels: { color: '#cbd5e1', usePointStyle: true, pointStyle: 'circle', boxWidth: 8 } }
          }
        }
      });

      const ctxDonut = document.getElementById('projectDonutChart').getContext('2d');
      donutChart = new Chart(ctxDonut, {
        type: 'doughnut',
        data: {
          labels: [],
          datasets: [{
            data: [],
            backgroundColor: [],
            borderWidth: 2,
            borderColor: '#131c31',
            hoverOffset: 6
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: '64%',
          onClick: (evt, elements) => {
            if (elements.length > 0) {
              const clickedProject = donutChart.data.labels[elements[0].index];
              selectProject(selectedProject === clickedProject ? 'ALL' : clickedProject);
            }
          },
          plugins: {
            legend: { position: 'bottom', labels: { color: '#cbd5e1', usePointStyle: true, pointStyle: 'circle', boxWidth: 8, font: { size: 11 } } }
          }
        }
      });
    }

    function updateDashboard() {
      const activeIndices = DATA.allDates
        .map((d, idx) => matchesTimeframe(d) ? idx : -1)
        .filter(idx => idx !== -1);

      const projectTotals = {};
      let grandTotal = 0;
      DATA.projects.forEach(p => {
        const series = DATA.dailySeries[p] || [];
        const sum = activeIndices.reduce((acc, idx) => acc + (series[idx] || 0), 0);
        projectTotals[p] = sum;
        grandTotal += sum;
      });

      const filteredTotal = selectedProject === 'ALL' ? grandTotal : (projectTotals[selectedProject] || 0);
      const filteredBriefings = DATA.briefings.filter(b =>
        (selectedProject === 'ALL' || b.project === selectedProject) && matchesTimeframe(b.date)
      );
      const filteredDecisions = DATA.decisions.filter(x =>
        (selectedProject === 'ALL' || x.project === selectedProject) && matchesTimeframe(x.date)
      );
      const filteredBlockers = DATA.blockers.filter(x =>
        (selectedProject === 'ALL' || x.project === selectedProject)
      );

      // KPIs
      document.getElementById('kpi-total').textContent = filteredTotal;
      document.getElementById('kpi-projects').textContent = selectedProject === 'ALL' ? DATA.projects.length : '1';
      const topProj = DATA.projects.length
        ? DATA.projects.reduce((a, b) => (projectTotals[a] || 0) >= (projectTotals[b] || 0) ? a : b)
        : '—';
      document.getElementById('kpi-top-project').textContent = selectedProject === 'ALL' ? `Lead: ${topProj}` : selectedProject;
      document.getElementById('kpi-decisions').textContent = filteredDecisions.length;
      document.getElementById('kpi-blockers').textContent = filteredBlockers.length;

      // Executive Summary
      document.getElementById('summary-scope').textContent = `${selectedProject === 'ALL' ? 'All Active Projects' : selectedProject} • ${selectedPeriodLabel}`;
      const matchingSummaries = DATA.summariesRaw.filter(s =>
        (selectedProject === 'ALL' || s.project === selectedProject) && matchesTimeframe(s.date)
      );
      document.getElementById('digest-text').innerHTML = matchingSummaries.length
        ? matchingSummaries.slice(0, 5).map(s => `<p><strong class="text-white">${s.project} (${s.date}):</strong> ${s.summary}</p>`).join('')
        : `<p class="text-slate-400">No executive summary recorded for this project and timeframe.</p>`;

      // Stacked Bar Chart
      const visibleProjects = selectedProject === 'ALL' ? DATA.projects : [selectedProject];
      barChart.data.datasets = visibleProjects.map(p => ({
        label: p,
        data: DATA.dailySeries[p] || [],
        backgroundColor: DATA.allDates.map(d => matchesTimeframe(d) ? projectColors[p] : `${projectColors[p]}30`),
        borderRadius: 4
      }));
      barChart.update();

      // Donut Chart (only projects with >0 events in window so 0% labels never overlap)
      const activeSliceProjects = DATA.projects.filter(p => (projectTotals[p] || 0) > 0);
      donutChart.data.labels = activeSliceProjects;
      donutChart.data.datasets[0].data = activeSliceProjects.map(p => projectTotals[p]);
      donutChart.data.datasets[0].backgroundColor = activeSliceProjects.map(p => projectColors[p]);
      donutChart.update();

      // Synthesized Briefings
      document.getElementById('briefing-list').innerHTML = filteredBriefings.length
        ? filteredBriefings.map(b => `
          <div class="p-3.5 rounded-lg bg-slate-900/80 border border-slate-800 hover:border-slate-700 transition">
            <div class="flex items-center justify-between gap-2 mb-1.5">
              <span class="text-xs font-semibold px-2 py-0.5 rounded" style="background-color: ${projectColors[b.project]}25; color: ${projectColors[b.project]}">${b.project}</span>
              <span class="text-xs text-slate-400">${b.date}</span>
            </div>
            <p class="text-sm text-slate-200 leading-relaxed">${b.narrative}</p>
            <div class="mt-2 flex items-center justify-end">
              <a href="${b.url}" target="_blank" class="text-xs text-indigo-400 hover:text-indigo-300">Source: ${b.ref} &rarr;</a>
            </div>
          </div>
        `).join('')
        : `<p class="text-sm text-slate-400">No briefing items logged for this selection.</p>`;

      // Open Blockers
      document.getElementById('blocker-list').innerHTML = filteredBlockers.length
        ? filteredBlockers.map(item => `
          <div class="p-3 rounded-lg bg-rose-950/20 border border-rose-900/40">
            <div class="flex items-center justify-between mb-1">
              <span class="text-xs font-medium text-rose-300">${item.project} • ${item.type}</span>
              <span class="text-[11px] text-slate-400">${item.date} • Conf: ${item.confidence}</span>
            </div>
            <p class="text-sm text-slate-200">${item.text}</p>
          </div>
        `).join('')
        : `<p class="text-xs text-slate-400">No open blockers or risks for this project.</p>`;

      // Key Decisions
      document.getElementById('decision-list').innerHTML = filteredDecisions.length
        ? filteredDecisions.map(item => `
          <div class="p-3 rounded-lg bg-emerald-950/20 border border-emerald-900/40">
            <div class="flex items-center justify-between mb-1">
              <span class="text-xs font-medium text-emerald-300">${item.project}</span>
              <span class="text-[11px] text-slate-400">${item.date} • Conf: ${item.confidence}</span>
            </div>
            <p class="text-sm text-slate-200">${item.text}</p>
          </div>
        `).join('')
        : `<p class="text-xs text-slate-400">No key decisions recorded in this window.</p>`;
    }

    buildDropdownMenus();
    initCharts();
    updateDashboard();
  </script>
</body>
</html>
"""

rendered_html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_json)
components.html(rendered_html, height=1350, scrolling=True)