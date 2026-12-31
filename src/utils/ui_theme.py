"""
Centralized theme management system for AlphaAgents v2.0.
Provides complete Dark & Light design tokens, comprehensive CSS overrides
for all Streamlit/BaseWeb components, and Altair chart theme helpers.
"""

from typing import Dict
import altair as alt


THEME_TOKENS: Dict[str, Dict[str, str]] = {
    "Dark": {
        "name": "Dark",
        "bg_app": "#0b1120",
        "bg_app_gradient": "linear-gradient(135deg, #070b14 0%, #0b1120 55%, #0f172a 100%)",
        "bg_sidebar": "#0f172a",
        "bg_surface": "#111c32",
        "bg_surface_alt": "#16233d",
        "bg_input": "#0f172a",
        "bg_hover": "#1d2e4f",
        "bg_header": "linear-gradient(135deg, #13294b 0%, #0f203d 60%, #0b172c 100%)",
        "border": "#223453",
        "border_strong": "#314b76",
        "text_primary": "#f1f5f9",
        "text_secondary": "#cbd5e1",
        "text_muted": "#94a3b8",
        "accent": "#3b82f6",
        "accent_hover": "#2563eb",
        "accent_soft": "rgba(59, 130, 246, 0.14)",
        "accent_text": "#93c5fd",
        "success": "#10b981",
        "success_soft": "rgba(16, 185, 129, 0.14)",
        "warning": "#f59e0b",
        "warning_soft": "rgba(245, 158, 11, 0.14)",
        "danger": "#ef4444",
        "danger_soft": "rgba(239, 68, 68, 0.14)",
        "chart_grid": "#1e293b",
        "chart_bg": "#111c32",
        "shadow": "0 4px 20px rgba(0, 0, 0, 0.35)",
    },
    "Light": {
        "name": "Light",
        "bg_app": "#f4f6fa",
        "bg_app_gradient": "linear-gradient(135deg, #f8fafc 0%, #f1f5f9 60%, #eef2f7 100%)",
        "bg_surface": "#ffffff",
        "bg_sidebar": "#ffffff",
        "bg_surface_alt": "#f8fafc",
        "bg_input": "#ffffff",
        "bg_hover": "#eff6ff",
        "bg_header": "linear-gradient(135deg, #1e40af 0%, #1d4ed8 60%, #2563eb 100%)",
        "border": "#d8e0eb",
        "border_strong": "#b8c5d6",
        "text_primary": "#0f172a",
        "text_secondary": "#334155",
        "text_muted": "#64748b",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "accent_soft": "rgba(37, 99, 235, 0.08)",
        "accent_text": "#1d4ed8",
        "success": "#059669",
        "success_soft": "rgba(5, 150, 105, 0.10)",
        "warning": "#b45309",
        "warning_soft": "rgba(217, 119, 6, 0.10)",
        "danger": "#dc2626",
        "danger_soft": "rgba(220, 38, 38, 0.09)",
        "chart_grid": "#e2e8f0",
        "chart_bg": "#ffffff",
        "shadow": "0 2px 12px rgba(15, 23, 42, 0.06)",
    },
}


def get_theme_tokens(theme: str = "Dark") -> Dict[str, str]:
    return THEME_TOKENS["Light" if theme == "Light" else "Dark"]


def style_altair_chart(chart: alt.Chart, theme: str = "Dark", height: int = 250) -> alt.Chart:
    """Apply active theme tokens consistently to any Altair visualization."""
    t = get_theme_tokens(theme)
    return (
        chart.properties(height=height, background=t["chart_bg"])
        .configure_view(strokeWidth=0, fill=t["chart_bg"])
        .configure_axis(
            labelColor=t["text_secondary"],
            titleColor=t["text_secondary"],
            gridColor=t["chart_grid"],
            domainColor=t["border"],
            tickColor=t["border"],
        )
        .configure_legend(
            labelColor=t["text_secondary"],
            titleColor=t["text_primary"],
        )
        .configure_title(color=t["text_primary"])
    )


def get_theme_css(theme: str = "Dark") -> str:
    t = get_theme_tokens(theme)
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {{
    --aa-bg: {t["bg_app"]};
    --aa-surface: {t["bg_surface"]};
    --aa-surface-alt: {t["bg_surface_alt"]};
    --aa-border: {t["border"]};
    --aa-text: {t["text_primary"]};
    --aa-text-sec: {t["text_secondary"]};
    --aa-text-muted: {t["text_muted"]};
    --aa-accent: {t["accent"]};
    --aa-accent-soft: {t["accent_soft"]};
}}

html, body, [class*="css"], .stApp {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    color: {t["text_primary"]};
}}

/* ── Global App Background ── */
.stApp, [data-testid="stAppViewContainer"] {{
    background: {t["bg_app_gradient"]} !important;
    color: {t["text_primary"]} !important;
}}
[data-testid="stHeader"] {{
    background: transparent !important;
}}

/* ── Typography ── */
.stApp p, .stApp span, .stApp label, .stApp li, .stApp div {{
    color: inherit;
}}
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
    color: {t["text_primary"]} !important;
    letter-spacing: -0.02em;
}}
.stCaption, [data-testid="stCaptionContainer"] p {{
    color: {t["text_muted"]} !important;
}}
.stMarkdown, .stMarkdown p, .stMarkdown li {{
    color: {t["text_secondary"]};
}}

/* ── Sidebar collapsed/hidden cleanly for top-nav SaaS layout ── */
section[data-testid="stSidebar"] {{
    background: {t["bg_sidebar"]} !important;
    border-right: 1px solid {t["border"]} !important;
}}
.block-container {{
    padding-top: 1.25rem !important;
    padding-bottom: 2.25rem !important;
    max-width: 1280px !important;
}}
/* Consistent refined card border */
.aa-card, .aa-kpi, .aa-memo, .aa-auth-wrap {{
    border-color: {"rgba(255,255,255,0.10)" if t["name"] == "Dark" else t["border"]} !important;
}}
/* Popover styling */
[data-testid="stPopover"] > button {{
    background: {t["bg_surface"]} !important;
    color: {t["text_primary"]} !important;
    border: 1px solid {"rgba(255,255,255,0.14)" if t["name"] == "Dark" else t["border_strong"]} !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 0.82rem !important;
}}
[data-testid="stPopoverBody"] {{
    background: {t["bg_surface"]} !important;
    border: 1px solid {"rgba(255,255,255,0.12)" if t["name"] == "Dark" else t["border"]} !important;
    border-radius: 12px !important;
}}
/* Subtle top nav bar divider */
.aa-topnav-divider {{
    height: 1px;
    background: {"rgba(255,255,255,0.08)" if t["name"] == "Dark" else t["border"]};
    margin: 4px 0 14px 0;
}}
/* Clean underline navigation buttons */
div[data-testid="stHorizontalBlock"] .aa-nav-active > button {{
    border: none !important;
    border-bottom: 2px solid {t["accent"]} !important;
    border-radius: 0 !important;
    background: transparent !important;
    color: {t["text_primary"]} !important;
    font-weight: 700 !important;
}}
/* Visual Bull vs Bear score bars */
.aa-score-track {{
    width: 100%;
    height: 8px;
    background: {"rgba(255,255,255,0.09)" if t["name"] == "Dark" else "#e2e8f0"};
    border-radius: 999px;
    overflow: hidden;
    margin-top: 6px;
}}
.aa-score-fill-bull {{
    height: 100%;
    background: linear-gradient(90deg, #059669, #10b981);
    border-radius: 999px;
}}
.aa-score-fill-bear {{
    height: 100%;
    background: linear-gradient(90deg, #dc2626, #ef4444);
    border-radius: 999px;
}}
/* Compact command bar container */
.aa-cmd-bar {{
    background: {t["bg_surface"]};
    border: 1px solid {"rgba(255,255,255,0.10)" if t["name"] == "Dark" else t["border"]};
    border-radius: 12px;
    padding: 12px 14px 8px 14px;
    margin-bottom: 14px;
}}

/* ── Inputs, Textareas, Selectboxes, Popovers ── */
.stTextInput input,
.stNumberInput input,
.stTextArea textarea {{
    background: {t["bg_input"]} !important;
    color: {t["text_primary"]} !important;
    border: 1px solid {t["border"]} !important;
    border-radius: 8px !important;
}}
.stTextInput input::placeholder,
.stTextArea textarea::placeholder {{
    color: {t["text_muted"]} !important;
    opacity: 0.85;
}}
.stTextInput input:focus,
.stNumberInput input:focus,
.stTextArea textarea:focus {{
    border-color: {t["accent"]} !important;
    box-shadow: 0 0 0 2px {t["accent_soft"]} !important;
}}

[data-baseweb="select"] > div {{
    background: {t["bg_input"]} !important;
    color: {t["text_primary"]} !important;
    border-color: {t["border"]} !important;
    border-radius: 8px !important;
}}
[data-baseweb="select"] span,
[data-baseweb="select"] div,
[data-baseweb="select"] svg {{
    color: {t["text_primary"]} !important;
    fill: {t["text_primary"]} !important;
}}
[data-baseweb="popover"],
[data-baseweb="menu"],
ul[role="listbox"] {{
    background: {t["bg_surface"]} !important;
    color: {t["text_primary"]} !important;
    border: 1px solid {t["border"]} !important;
    border-radius: 8px !important;
}}
ul[role="listbox"] li,
[role="option"] {{
    background: {t["bg_surface"]} !important;
    color: {t["text_primary"]} !important;
}}
ul[role="listbox"] li:hover,
[role="option"]:hover,
[aria-selected="true"] {{
    background: {t["bg_hover"]} !important;
    color: {t["text_primary"]} !important;
}}

/* ── Expanders ── */
[data-testid="stExpander"] {{
    background: {t["bg_surface"]} !important;
    border: 1px solid {t["border"]} !important;
    border-radius: 10px !important;
    margin-bottom: 8px;
}}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary span,
[data-testid="stExpander"] summary p {{
    color: {t["text_primary"]} !important;
    font-weight: 500;
}}
[data-testid="stExpander"] details {{
    background: {t["bg_surface"]} !important;
}}

/* ── Tabs ── */
[data-testid="stTabs"] button[role="tab"] {{
    color: {t["text_muted"]} !important;
    background: transparent !important;
    border-bottom: 2px solid transparent !important;
    font-weight: 500;
    padding: 8px 14px;
}}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
    color: {t["accent_text"]} !important;
    border-bottom: 2px solid {t["accent"]} !important;
    font-weight: 600;
}}

/* ── Radio & Checkbox ── */
[data-testid="stRadio"] label p,
[data-testid="stCheckbox"] label p {{
    color: {t["text_primary"]} !important;
    font-size: 0.88rem;
}}

/* ── Buttons ── */
.stButton > button,
.stFormSubmitButton > button,
.stDownloadButton > button {{
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    padding: 7px 14px !important;
    transition: background-color 0.15s ease, border-color 0.15s ease;
}}
.stButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"],
.stFormSubmitButton > button:not([kind="secondary"]) {{
    background: {t["accent"]} !important;
    color: #ffffff !important;
    border: 1px solid {t["accent"]} !important;
}}
.stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button:hover {{
    background: {t["accent_hover"]} !important;
    border-color: {t["accent_hover"]} !important;
}}
.stButton > button[kind="secondary"],
.stDownloadButton > button {{
    background: {t["bg_surface"]} !important;
    color: {t["text_primary"]} !important;
    border: 1px solid {t["border_strong"]} !important;
}}
.stButton > button[kind="secondary"]:hover,
.stDownloadButton > button:hover {{
    background: {t["bg_hover"]} !important;
    border-color: {t["accent"]} !important;
    color: {t["accent_text"]} !important;
}}

/* ── Tables / DataFrames ── */
[data-testid="stDataFrame"],
[data-testid="stTable"] {{
    background: {t["bg_surface"]} !important;
    border: 1px solid {t["border"]} !important;
    border-radius: 10px !important;
    overflow: hidden;
}}
[data-testid="stTable"] table,
[data-testid="stTable"] th,
[data-testid="stTable"] td {{
    background: {t["bg_surface"]} !important;
    color: {t["text_primary"]} !important;
    border-color: {t["border"]} !important;
}}

/* ── Alerts, Notices, Chat Messages ── */
[data-testid="stAlert"] {{
    background: {t["bg_surface"]} !important;
    color: {t["text_primary"]} !important;
    border: 1px solid {t["border"]} !important;
    border-radius: 10px !important;
}}
[data-testid="stChatMessage"] {{
    background: {t["bg_surface"]} !important;
    border: 1px solid {t["border"]} !important;
    border-radius: 10px !important;
    padding: 12px 14px !important;
}}
[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] li {{
    color: {t["text_primary"]} !important;
}}

/* ── Code Blocks ── */
pre, code, [data-testid="stCodeBlock"] {{
    background: {t["bg_surface_alt"]} !important;
    color: {t["text_primary"]} !important;
    border-color: {t["border"]} !important;
}}

/* ── Forms ── */
[data-testid="stForm"] {{
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
}}

/* ── Custom Reusable Classes ── */
.aa-header {{
    background: {t["bg_header"]};
    border-radius: 14px;
    padding: 18px 24px;
    margin-bottom: 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    box-shadow: {t["shadow"]};
}}
.aa-header h1 {{
    color: #ffffff !important;
    font-size: 1.55rem;
    font-weight: 700;
    margin: 0;
}}
.aa-header .aa-sub {{
    color: rgba(255, 255, 255, 0.85) !important;
    font-size: 0.84rem;
    margin-top: 2px;
}}
.aa-version {{
    display: inline-block;
    background: rgba(255, 255, 255, 0.18);
    color: #ffffff !important;
    border: 1px solid rgba(255, 255, 255, 0.3);
    border-radius: 999px;
    padding: 1px 9px;
    font-size: 0.7rem;
    font-weight: 600;
    margin-left: 8px;
    vertical-align: middle;
}}
.aa-user-chip {{
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.25);
    color: #ffffff !important;
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 0.8rem;
    font-weight: 600;
}}

.aa-card {{
    background: {t["bg_surface"]};
    border: 1px solid {t["border"]};
    border-radius: 12px;
    padding: 14px 16px;
    box-shadow: {t["shadow"]};
}}
.aa-kpi {{
    background: {t["bg_surface"]};
    border: 1px solid {t["border"]};
    border-radius: 12px;
    padding: 13px 15px;
    text-align: left;
}}
.aa-kpi-label {{
    color: {t["text_muted"]};
    font-size: 0.71rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 4px;
}}
.aa-kpi-value {{
    color: {t["text_primary"]};
    font-size: 1.28rem;
    font-weight: 700;
    line-height: 1.2;
}}
.aa-kpi-sub {{
    color: {t["text_muted"]};
    font-size: 0.76rem;
    margin-top: 3px;
}}
.aa-pos {{ color: {t["success"]} !important; font-weight: 600; }}
.aa-neg {{ color: {t["danger"]} !important; font-weight: 600; }}

.aa-section-title {{
    color: {t["text_primary"]};
    font-size: 0.96rem;
    font-weight: 700;
    margin: 16px 0 8px 0;
    padding-bottom: 6px;
    border-bottom: 1px solid {t["border"]};
}}
.aa-sidebar-label {{
    color: {t["text_muted"]};
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin: 12px 0 5px 0;
}}

.aa-memo {{
    background: {t["bg_surface"]};
    border: 1px solid {t["border"]};
    border-radius: 12px;
    padding: 22px 26px;
    color: {t["text_primary"]};
    line-height: 1.68;
}}
.aa-memo table {{
    width: 100%;
    border-collapse: collapse;
    margin: 10px 0;
}}
.aa-memo th, .aa-memo td {{
    border: 1px solid {t["border"]};
    padding: 7px 10px;
    color: {t["text_primary"]};
}}
.aa-memo th {{
    background: {t["bg_surface_alt"]};
}}

.aa-banner-info {{
    background: {t["accent_soft"]};
    border: 1px solid {t["border_strong"]};
    color: {t["text_primary"]};
    border-radius: 10px;
    padding: 10px 14px;
    font-size: 0.85rem;
    margin-bottom: 10px;
}}
.aa-banner-warn {{
    background: {t["warning_soft"]};
    border: 1px solid {t["warning"]};
    color: {t["text_primary"]};
    border-radius: 10px;
    padding: 10px 14px;
    font-size: 0.84rem;
    margin-bottom: 10px;
}}

.aa-pill {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 600;
    margin-right: 6px;
    margin-bottom: 4px;
}}
.aa-pill-ok {{ background: {t["success_soft"]}; color: {t["success"]}; border: 1px solid {t["success"]}; }}
.aa-pill-warn {{ background: {t["warning_soft"]}; color: {t["warning"]}; border: 1px solid {t["warning"]}; }}
.aa-pill-err {{ background: {t["danger_soft"]}; color: {t["danger"]}; border: 1px solid {t["danger"]}; }}
.aa-pill-accent {{ background: {t["accent_soft"]}; color: {t["accent_text"]}; border: 1px solid {t["accent"]}; }}

.aa-bull {{
    background: {t["success_soft"]};
    border: 1px solid {t["success"]};
    border-radius: 10px;
    padding: 12px 15px;
    color: {t["text_primary"]};
    margin-bottom: 8px;
}}
.aa-bear {{
    background: {t["danger_soft"]};
    border: 1px solid {t["danger"]};
    border-radius: 10px;
    padding: 12px 15px;
    color: {t["text_primary"]};
    margin-bottom: 8px;
}}

.aa-auth-wrap {{
    background: {t["bg_surface"]};
    border: 1px solid {t["border"]};
    border-radius: 16px;
    padding: 28px 30px;
    box-shadow: {t["shadow"]};
    margin-bottom: 14px;
    text-align: center;
}}

hr {{ border-color: {t["border"]} !important; }}
#MainMenu, footer {{ visibility: hidden; }}

@media (max-width: 768px) {{
    .aa-header {{ padding: 14px 16px; }}
    .aa-header h1 {{ font-size: 1.25rem; }}
    .aa-kpi-value {{ font-size: 1.08rem; }}
    .aa-memo {{ padding: 14px 16px; }}
}}
</style>
"""
