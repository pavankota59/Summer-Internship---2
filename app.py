"""
AlphaAgents — Streamlit Dashboard
Multi-Agent Equity Research Workflow (Week 3)
"""

import sys
import os
import time
import streamlit as st

# ── Path & env setup ───────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dotenv import load_dotenv
load_dotenv()

from src.graph import app_graph

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AlphaAgents — Equity Research",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── Global ── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* Dark gradient background */
.stApp {
    background: linear-gradient(135deg, #0d0f1a 0%, #111827 50%, #0d1117 100%);
}

/* ── Sidebar ── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #111827 0%, #1a2035 100%);
    border-right: 1px solid #1e3a5f;
}

/* ── Header ── */
.alpha-header {
    background: linear-gradient(135deg, #1a3a6e 0%, #0f2d5e 40%, #1a1f3e 100%);
    border: 1px solid #1e4080;
    border-radius: 16px;
    padding: 28px 36px;
    margin-bottom: 28px;
    box-shadow: 0 4px 32px rgba(30, 64, 128, 0.3);
}

.alpha-header h1 {
    color: #e2e8f0;
    font-size: 2.2rem;
    font-weight: 700;
    margin: 0;
    letter-spacing: -0.5px;
}

.alpha-header p {
    color: #94a3b8;
    margin: 6px 0 0 0;
    font-size: 0.95rem;
}

.badge {
    display: inline-block;
    background: rgba(59, 130, 246, 0.2);
    color: #60a5fa;
    border: 1px solid rgba(59, 130, 246, 0.4);
    border-radius: 20px;
    padding: 3px 12px;
    font-size: 0.78rem;
    font-weight: 600;
    margin-left: 10px;
    vertical-align: middle;
}

/* ── Metric cards ── */
.metric-card {
    background: linear-gradient(135deg, #1e293b 0%, #1a2744 100%);
    border: 1px solid #1e3a5f;
    border-radius: 12px;
    padding: 20px;
    text-align: center;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.metric-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 24px rgba(30, 64, 128, 0.25);
}

.metric-card .label {
    color: #64748b;
    font-size: 0.78rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    margin-bottom: 6px;
}

.metric-card .value {
    color: #e2e8f0;
    font-size: 1.5rem;
    font-weight: 700;
}

.metric-card .sub {
    color: #60a5fa;
    font-size: 0.8rem;
    margin-top: 4px;
}

/* ── Status pill ── */
.pill-approved {
    display: inline-block;
    background: rgba(16, 185, 129, 0.15);
    color: #34d399;
    border: 1px solid rgba(16, 185, 129, 0.4);
    border-radius: 20px;
    padding: 4px 14px;
    font-size: 0.82rem;
    font-weight: 600;
}

.pill-revise {
    display: inline-block;
    background: rgba(245, 158, 11, 0.15);
    color: #fbbf24;
    border: 1px solid rgba(245, 158, 11, 0.4);
    border-radius: 20px;
    padding: 4px 14px;
    font-size: 0.82rem;
    font-weight: 600;
}

/* ── Node status row ── */
.node-row {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 14px;
    border-radius: 8px;
    background: rgba(255,255,255,0.03);
    margin-bottom: 6px;
    border: 1px solid rgba(255,255,255,0.05);
}

.node-dot-done { color: #34d399; font-size: 1.1rem; }
.node-dot-pending { color: #334155; font-size: 1.1rem; }
.node-label { color: #94a3b8; font-size: 0.85rem; font-weight: 500; }
.node-label.done { color: #e2e8f0; }

/* ── Section headers ── */
.section-header {
    color: #60a5fa;
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1.2px;
    margin: 24px 0 12px 0;
    padding-bottom: 8px;
    border-bottom: 1px solid #1e3a5f;
}

/* ── Memo container ── */
.memo-container {
    background: #0f172a;
    border: 1px solid #1e3a5f;
    border-radius: 12px;
    padding: 32px;
    line-height: 1.8;
    color: #cbd5e1;
}

.memo-container h1, .memo-container h2, .memo-container h3 {
    color: #e2e8f0;
}

.memo-container h2 {
    border-bottom: 1px solid #1e3a5f;
    padding-bottom: 8px;
    margin-top: 32px;
}

/* ── Run button ── */
.stButton > button {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
    color: white;
    border: none;
    border-radius: 10px;
    padding: 14px 28px;
    font-size: 1rem;
    font-weight: 600;
    width: 100%;
    letter-spacing: 0.3px;
    transition: all 0.2s ease;
    cursor: pointer;
}

.stButton > button:hover {
    background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
    box-shadow: 0 4px 20px rgba(37, 99, 235, 0.45);
    transform: translateY(-1px);
}

/* ── Input ── */
.stTextInput > div > div > input {
    background: #1e293b;
    border: 1px solid #1e3a5f;
    color: #e2e8f0;
    border-radius: 8px;
    padding: 10px 14px;
}

.stTextInput > div > div > input:focus {
    border-color: #2563eb;
    box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.2);
}

/* ── Select box ── */
.stSelectbox > div > div {
    background: #1e293b;
    border: 1px solid #1e3a5f;
    color: #e2e8f0;
    border-radius: 8px;
}

/* ── Divider ── */
hr { border-color: #1e3a5f !important; }

/* ── Spinner ── */
.stSpinner > div { border-top-color: #3b82f6 !important; }

/* ── Info / warning boxes ── */
.info-box {
    background: rgba(37, 99, 235, 0.08);
    border: 1px solid rgba(37, 99, 235, 0.25);
    border-radius: 10px;
    padding: 16px 20px;
    color: #93c5fd;
    font-size: 0.88rem;
    margin-bottom: 16px;
}

.warn-box {
    background: rgba(234, 179, 8, 0.08);
    border: 1px solid rgba(234, 179, 8, 0.25);
    border-radius: 10px;
    padding: 16px 20px;
    color: #fde68a;
    font-size: 0.88rem;
    margin-bottom: 16px;
}

/* Hide default streamlit branding */
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("""
    <div style="text-align:center; padding: 16px 0 24px 0;">
        <div style="font-size:2.4rem;">📈</div>
        <div style="color:#e2e8f0; font-size:1.15rem; font-weight:700; margin-top:6px;">AlphaAgents</div>
        <div style="color:#64748b; font-size:0.8rem; margin-top:2px;">Multi-Agent Research System</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="section-header">Research Query</div>', unsafe_allow_html=True)

    # Preset quick-picks
    presets = {
        "Reliance Industries": "Analyze Reliance Industries",
        "TCS": "Analyze TCS",
        "Infosys": "Analyze Infosys",
        "Custom…": "__custom__",
    }
    preset_choice = st.selectbox("Quick pick", list(presets.keys()), label_visibility="collapsed")

    if presets[preset_choice] == "__custom__":
        query = st.text_input("Enter company / ticker", placeholder="e.g. Analyze INFY.NS")
    else:
        query = presets[preset_choice]
        st.markdown(f'<div class="info-box">🔍 Query: <b>{query}</b></div>', unsafe_allow_html=True)

    run_clicked = st.button("🚀  Run Research Workflow", use_container_width=True)

    st.markdown('<div class="section-header" style="margin-top:32px;">Agent Pipeline</div>', unsafe_allow_html=True)

    # Node checklist (will be updated post-run)
    nodes = [
        ("orchestrator",        "Orchestrator"),
        ("financial_data_agent","Financial Data Agent"),
        ("web_research_agent",  "Web Research Agent"),
        ("news_agent",          "News Agent"),
        ("writer",              "Writer Agent"),
        ("critic",              "Critic Agent"),
    ]

    node_placeholder = st.empty()

    def render_nodes(completed: set):
        html = ""
        for key, label in nodes:
            done = key in completed
            dot_cls = "node-dot-done" if done else "node-dot-pending"
            label_cls = "node-label done" if done else "node-label"
            icon = "✓" if done else "○"
            html += f'<div class="node-row"><span class="{dot_cls}">{icon}</span><span class="{label_cls}">{label}</span></div>'
        node_placeholder.markdown(html, unsafe_allow_html=True)

    render_nodes(set())

    st.markdown('<div class="section-header" style="margin-top:32px;">About</div>', unsafe_allow_html=True)
    st.markdown("""
    <div style="color:#64748b; font-size:0.82rem; line-height:1.7;">
        AlphaAgents uses a <b style="color:#94a3b8;">LangGraph</b> state machine to 
        coordinate specialized agents that fetch live financial data, web intelligence, 
        and news — then synthesize an institutional-grade investment memo.
    </div>
    """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════
# MAIN AREA
# ══════════════════════════════════════════════════════════════════════

st.markdown("""
<div class="alpha-header">
    <h1>📈 AlphaAgents <span class="badge">WEEK 3</span></h1>
    <p>Multi-Agent Equity Research Workflow — LangGraph · Gemini · Tavily · yFinance · NewsAPI</p>
</div>
""", unsafe_allow_html=True)

# ── Idle state ─────────────────────────────────────────────────────────────────
if not run_clicked:
    st.markdown("""
    <div class="info-box">
        👈 &nbsp;Select a company from the sidebar and click <b>Run Research Workflow</b> to generate a live institutional equity research memo.
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("""
        <div class="metric-card">
            <div class="label">Agents</div>
            <div class="value">6</div>
            <div class="sub">Orchestrated via LangGraph</div>
        </div>""", unsafe_allow_html=True)
    with col2:
        st.markdown("""
        <div class="metric-card">
            <div class="label">Data Sources</div>
            <div class="value">4</div>
            <div class="sub">yFinance · Tavily · NewsAPI · Web</div>
        </div>""", unsafe_allow_html=True)
    with col3:
        st.markdown("""
        <div class="metric-card">
            <div class="label">Output</div>
            <div class="value">Memo</div>
            <div class="sub">Critic-verified investment report</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("""
    <div style="margin-top:32px; color:#334155; text-align:center; font-size:0.85rem;">
        ─── Workflow: Orchestrator → Financial + Web + News (parallel) → Writer → Critic ───
    </div>
    """, unsafe_allow_html=True)

# ── Run workflow ───────────────────────────────────────────────────────────────
else:
    if not query or query.strip() == "":
        st.markdown('<div class="warn-box">⚠️ Please enter a valid company name or ticker.</div>', unsafe_allow_html=True)
        st.stop()

    initial_state = {
        "query": query,
        "ticker": "",
        "financial_data": {},
        "web_research": [],
        "news_data": {},
        "draft": "",
        "critic_feedback": [],
        "critic_verdict": "",
        "loop_count": 0,
        "published": False,
    }

    completed_nodes = set()
    start_time = time.time()

    # Status area
    status_bar = st.empty()
    status_bar.markdown('<div class="info-box">⚙️ &nbsp;Starting AlphaAgents workflow…</div>', unsafe_allow_html=True)

    final_state = {}

    with st.spinner("Running multi-agent pipeline…"):
        try:
            for event in app_graph.stream(initial_state):
                for node_name, state_update in event.items():
                    completed_nodes.add(node_name)
                    render_nodes(completed_nodes)
                    status_bar.markdown(
                        f'<div class="info-box">⚙️ &nbsp;Completed node: <b>{node_name}</b></div>',
                        unsafe_allow_html=True
                    )
                    final_state.update(state_update)

        except Exception as e:
            st.error(f"❌ Workflow error: {e}")
            import traceback
            st.code(traceback.format_exc(), language="python")
            st.stop()

    elapsed = time.time() - start_time
    render_nodes(completed_nodes)
    status_bar.markdown(
        f'<div class="info-box">✅ &nbsp;Workflow complete in <b>{elapsed:.1f}s</b></div>',
        unsafe_allow_html=True
    )

    # ── Summary metrics ──────────────────────────────────────────────────────
    st.markdown('<div class="section-header">Execution Summary</div>', unsafe_allow_html=True)

    ticker      = final_state.get("ticker", "—")
    fin_ok      = final_state.get("financial_data", {}).get("success", False)
    web_items   = len(final_state.get("web_research", []))
    news_ok     = final_state.get("news_data", {}).get("success", False)
    verdict     = final_state.get("critic_verdict", "—")
    iterations  = final_state.get("loop_count", 0)
    draft       = final_state.get("draft", "")
    word_count  = len(draft.split()) if draft else 0

    verdict_pill = (
        '<span class="pill-approved">✓ APPROVED</span>'
        if verdict == "APPROVED"
        else f'<span class="pill-revise">↺ {verdict}</span>'
    )

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    cards = [
        (c1, "Ticker",          ticker,                       "Resolved symbol"),
        (c2, "Financial Data",  "✅ Live" if fin_ok else "⚠️ Mock", "yFinance"),
        (c3, "Web Research",    f"{web_items} item(s)",       "Tavily search"),
        (c4, "News Digest",     "✅ Live" if news_ok else "⚠️ Mock","NewsAPI"),
        (c5, "Critic Loops",    str(iterations),              "Writer iterations"),
        (c6, "Draft Words",     str(word_count),              "Research memo"),
    ]
    for col, label, value, sub in cards:
        with col:
            st.markdown(f"""
            <div class="metric-card">
                <div class="label">{label}</div>
                <div class="value">{value}</div>
                <div class="sub">{sub}</div>
            </div>""", unsafe_allow_html=True)

    # Verdict row
    st.markdown(f"""
    <div style="margin-top:16px; padding:14px 20px; background:rgba(255,255,255,0.03);
         border:1px solid rgba(255,255,255,0.06); border-radius:10px; display:flex;
         align-items:center; gap:12px;">
        <span style="color:#94a3b8; font-size:0.85rem; font-weight:600;">CRITIC VERDICT</span>
        {verdict_pill}
        <span style="color:#475569; font-size:0.82rem; margin-left:auto;">⏱ {elapsed:.1f}s total runtime</span>
    </div>
    """, unsafe_allow_html=True)

    # ── Critic feedback ──────────────────────────────────────────────────────
    critic_feedback = final_state.get("critic_feedback", [])
    if critic_feedback:
        with st.expander("📋 Critic Agent Feedback", expanded=False):
            for i, fb in enumerate(critic_feedback, 1):
                st.markdown(f"**Iteration {i}:** {fb}")

    # ── Investment memo ──────────────────────────────────────────────────────
    st.markdown('<div class="section-header" style="margin-top:28px;">Generated Investment Research Memo</div>', unsafe_allow_html=True)

    tab_rendered, tab_raw = st.tabs(["📄 Formatted Memo", "🗒 Raw Markdown"])

    with tab_rendered:
        if draft:
            st.markdown('<div class="memo-container">', unsafe_allow_html=True)
            st.markdown(draft)
            st.markdown('</div>', unsafe_allow_html=True)
        else:
            st.warning("No draft was generated.")

    with tab_raw:
        if draft:
            st.code(draft, language="markdown")
        else:
            st.warning("No draft was generated.")

    # ── Download ─────────────────────────────────────────────────────────────
    if draft:
        st.download_button(
            label="⬇️  Download Memo (.md)",
            data=draft,
            file_name=f"AlphaAgents_{ticker}_research_memo.md",
            mime="text/markdown",
        )
