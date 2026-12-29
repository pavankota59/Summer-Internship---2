"""
Theme stylesheets (Dark & Light Fintech modes) with responsive layout support
for AlphaAgents.
"""


def get_theme_css(theme: str = "Dark") -> str:
    is_light = theme == "Light"

    if is_light:
        bg_app = "linear-gradient(135deg, #f4f7fb 0%, #eef2f9 55%, #f8fafc 100%)"
        bg_sidebar = "linear-gradient(180deg, #ffffff 0%, #f1f5f9 100%)"
        border = "#cbd5e1"
        border_soft = "#e2e8f0"
        text_primary = "#0f172a"
        text_secondary = "#334155"
        text_muted = "#64748b"
        card_bg = "linear-gradient(135deg, #ffffff 0%, #f8fafc 100%)"
        header_bg = "linear-gradient(135deg, #1d4ed8 0%, #1e40af 50%, #1e3a8a 100%)"
        memo_bg = "#ffffff"
        memo_text = "#1e293b"
        input_bg = "#ffffff"
        info_bg = "rgba(37, 99, 235, 0.08)"
        info_text = "#1e40af"
        warn_bg = "rgba(217, 119, 6, 0.10)"
        warn_text = "#92400e"
        sec_btn_bg = "#f1f5f9"
        sec_btn_text = "#0f172a"
        sec_btn_border = "#cbd5e1"
        stepper_bg = "#ffffff"
    else:
        bg_app = "linear-gradient(135deg, #0b0e18 0%, #0f172a 50%, #0b1120 100%)"
        bg_sidebar = "linear-gradient(180deg, #0f172a 0%, #162036 100%)"
        border = "#1e3a5f"
        border_soft = "rgba(148, 163, 184, 0.14)"
        text_primary = "#f1f5f9"
        text_secondary = "#cbd5e1"
        text_muted = "#94a3b8"
        card_bg = "linear-gradient(135deg, #162136 0%, #131c31 100%)"
        header_bg = "linear-gradient(135deg, #1a3a6e 0%, #0f2d5e 45%, #17203a 100%)"
        memo_bg = "#0f172a"
        memo_text = "#e2e8f0"
        input_bg = "#1e293b"
        info_bg = "rgba(37, 99, 235, 0.11)"
        info_text = "#bfdbfe"
        warn_bg = "rgba(234, 179, 8, 0.11)"
        warn_text = "#fef08a"
        sec_btn_bg = "rgba(30, 41, 59, 0.9)"
        sec_btn_text = "#e2e8f0"
        sec_btn_border = "#33558a"
        stepper_bg = "rgba(15, 23, 42, 0.85)"

    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}}

.stApp {{
    background: {bg_app};
    color: {text_primary};
}}

/* ── Sidebar ── */
section[data-testid="stSidebar"] {{
    background: {bg_sidebar};
    border-right: 1px solid {border};
}}
section[data-testid="stSidebar"] > div:first-child {{
    padding-top: 0.6rem;
}}

/* ── Hero Header ── */
.alpha-header {{
    background: {header_bg};
    border: 1px solid rgba(96, 165, 250, 0.35);
    border-radius: 16px;
    padding: 18px 26px;
    margin-bottom: 14px;
    box-shadow: 0 8px 30px rgba(15, 23, 42, 0.25);
    animation: fadeInDown 0.35s ease;
}}
.alpha-header h1 {{
    color: #ffffff !important;
    font-size: 1.85rem;
    font-weight: 700;
    margin: 0;
    letter-spacing: -0.4px;
}}
.alpha-header p {{
    color: #dbeafe !important;
    margin: 4px 0 0 0;
    font-size: 0.88rem;
}}
.badge {{
    display: inline-block;
    background: rgba(255, 255, 255, 0.16);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.32);
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.72rem;
    font-weight: 600;
    margin-left: 8px;
    vertical-align: middle;
}}

/* ── Stepper ── */
.stepper-wrap {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 5px;
    background: {stepper_bg};
    border: 1px solid {border};
    border-radius: 12px;
    padding: 9px 12px;
    margin-bottom: 12px;
    flex-wrap: wrap;
}}
.step-item {{
    display: flex;
    align-items: center;
    gap: 5px;
    padding: 4px 9px;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    border: 1px solid transparent;
    white-space: nowrap;
    transition: all 0.2s ease;
}}
.step-done {{
    background: rgba(16, 185, 129, 0.15);
    color: #10b981;
    border-color: rgba(16, 185, 129, 0.35);
}}
.step-running {{
    background: rgba(59, 130, 246, 0.18);
    color: #3b82f6;
    border-color: rgba(59, 130, 246, 0.5);
}}
.step-pending {{
    background: rgba(148, 163, 184, 0.08);
    color: {text_muted};
    border-color: {border_soft};
}}
.step-arrow {{
    color: {text_muted};
    font-size: 0.8rem;
    font-weight: 700;
}}

/* ── Cards ── */
.welcome-card {{
    background: {card_bg};
    border: 1px solid {border};
    border-radius: 14px;
    padding: 22px 26px 16px 26px;
    margin-bottom: 14px;
}}
.welcome-card h2 {{
    color: {text_primary};
    font-size: 1.32rem;
    font-weight: 700;
    margin: 0 0 8px 0;
}}
.welcome-card p {{
    color: {text_secondary};
    font-size: 0.92rem;
    margin: 0 0 10px 0;
    line-height: 1.55;
}}

.metric-card {{
    background: {card_bg};
    border: 1px solid {border};
    border-radius: 12px;
    padding: 13px 15px;
    text-align: center;
    transition: transform 0.16s ease, box-shadow 0.16s ease;
}}
.metric-card:hover {{
    transform: translateY(-2px);
    box-shadow: 0 8px 22px rgba(37, 99, 235, 0.16);
}}
.metric-card .label {{
    color: {text_muted};
    font-size: 0.69rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    margin-bottom: 4px;
}}
.metric-card .value {{
    color: {text_primary};
    font-size: 1.22rem;
    font-weight: 700;
    line-height: 1.2;
}}
.metric-card .sub {{
    color: #3b82f6;
    font-size: 0.74rem;
    margin-top: 3px;
    font-weight: 500;
}}
.delta-pos {{ color: #10b981 !important; font-weight: 600; }}
.delta-neg {{ color: #ef4444 !important; font-weight: 600; }}

/* ── Bull vs Bear Cards ── */
.bull-card {{
    background: rgba(16, 185, 129, 0.08);
    border: 1px solid rgba(16, 185, 129, 0.35);
    border-radius: 12px;
    padding: 16px 18px;
    color: {text_primary};
}}
.bear-card {{
    background: rgba(239, 68, 68, 0.08);
    border: 1px solid rgba(239, 68, 68, 0.35);
    border-radius: 12px;
    padding: 16px 18px;
    color: {text_primary};
}}

/* ── Health Badges ── */
.health-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    align-items: center;
    margin: 6px 0 10px 0;
}}
.health-badge {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 600;
    border: 1px solid transparent;
}}
.hb-live {{ background: rgba(16, 185, 129, 0.14); color: #10b981; border-color: rgba(16, 185, 129, 0.38); }}
.hb-mock {{ background: rgba(245, 158, 11, 0.14); color: #d97706; border-color: rgba(245, 158, 11, 0.38); }}
.hb-failed {{ background: rgba(239, 68, 68, 0.14); color: #ef4444; border-color: rgba(239, 68, 68, 0.38); }}

.pill-approved {{
    display: inline-block;
    background: rgba(16, 185, 129, 0.16);
    color: #10b981;
    border: 1px solid rgba(16, 185, 129, 0.42);
    border-radius: 999px;
    padding: 3px 12px;
    font-size: 0.76rem;
    font-weight: 700;
}}
.pill-revise {{
    display: inline-block;
    background: rgba(245, 158, 11, 0.16);
    color: #d97706;
    border: 1px solid rgba(245, 158, 11, 0.42);
    border-radius: 999px;
    padding: 3px 12px;
    font-size: 0.76rem;
    font-weight: 700;
}}

/* ── Sidebar Nodes ── */
.node-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 5px 10px;
    border-radius: 7px;
    background: rgba(148, 163, 184, 0.06);
    margin-bottom: 4px;
    border: 1px solid {border_soft};
}}
.node-left {{ display: flex; align-items: center; gap: 7px; }}
.node-dot-done {{ color: #10b981; font-size: 0.88rem; font-weight: 700; }}
.node-dot-run {{ color: #3b82f6; font-size: 0.88rem; font-weight: 700; }}
.node-dot-pending {{ color: {text_muted}; font-size: 0.88rem; }}
.node-label {{ color: {text_secondary}; font-size: 0.78rem; font-weight: 500; }}
.node-time {{ color: {text_muted}; font-size: 0.70rem; font-weight: 600; }}

/* ── Section Header ── */
.section-header {{
    color: #3b82f6;
    font-size: 0.73rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1.05px;
    margin: 14px 0 8px 0;
    padding-bottom: 5px;
    border-bottom: 1px solid {border};
}}

/* ── Memo Container ── */
.memo-container {{
    background: {memo_bg};
    border: 1px solid {border};
    border-radius: 12px;
    padding: 22px 26px;
    line-height: 1.7;
    color: {memo_text};
}}

/* ── Info / Warn Boxes ── */
.info-box {{
    background: {info_bg};
    border: 1px solid rgba(59, 130, 246, 0.34);
    border-radius: 9px;
    padding: 10px 14px;
    color: {info_text};
    font-size: 0.84rem;
    margin-bottom: 10px;
}}
.warn-box {{
    background: {warn_bg};
    border: 1px solid rgba(234, 179, 8, 0.36);
    border-radius: 9px;
    padding: 10px 14px;
    color: {warn_text};
    font-size: 0.84rem;
    margin-bottom: 10px;
}}

/* ── Workflow Footer ── */
.workflow-footer {{
    margin-top: 22px;
    padding: 11px 16px;
    background: {stepper_bg};
    border: 1px solid {border};
    border-radius: 12px;
    text-align: center;
    color: {text_secondary};
    font-size: 0.82rem;
    font-weight: 500;
}}
.wf-pill {{
    display: inline-block;
    background: rgba(59, 130, 246, 0.14);
    color: {info_text};
    border: 1px solid rgba(59, 130, 246, 0.32);
    border-radius: 999px;
    padding: 2px 9px;
    margin: 2px 2px;
    font-size: 0.74rem;
    font-weight: 600;
}}

/* ── Buttons & Inputs ── */
.stButton > button {{
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
    color: #ffffff;
    border: none;
    border-radius: 9px;
    padding: 8px 14px;
    font-size: 0.86rem;
    font-weight: 600;
    transition: all 0.16s ease;
}}
.stButton > button:hover {{
    background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
    box-shadow: 0 4px 16px rgba(37, 99, 235, 0.35);
}}
button[kind="secondary"] {{
    background: {sec_btn_bg} !important;
    border: 1px solid {sec_btn_border} !important;
    color: {sec_btn_text} !important;
}}
button[kind="secondary"]:hover {{
    border-color: #3b82f6 !important;
}}
.stTextInput > div > div > input {{
    background: {input_bg};
    border: 1px solid {border};
    color: {text_primary};
    border-radius: 8px;
}}

@keyframes fadeInDown {{
    from {{ opacity: 0; transform: translateY(-6px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}

/* Responsive adjustments */
@media (max-width: 768px) {{
    .alpha-header {{ padding: 14px 16px; }}
    .alpha-header h1 {{ font-size: 1.35rem; }}
    .metric-card .value {{ font-size: 1.05rem; }}
    .stepper-wrap {{ justify-content: flex-start; }}
}}

hr {{ border-color: {border} !important; }}
#MainMenu, footer {{ visibility: hidden; }}
header[data-testid="stHeader"] {{ background: transparent; }}
</style>
"""
