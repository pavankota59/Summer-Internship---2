"""
Authentication & Reviewer Onboarding UI for AlphaAgents v2.0.
Split-layout institutional terminal login screen with real user accounts
and an isolated, read-only/sandboxed Reviewer Demo session.
"""

import streamlit as st
from src.utils.auth import register_user, authenticate_user
from src.utils.ui_theme import get_theme_css, get_theme_tokens


def _enter_demo_session(theme: str) -> None:
    """Launch an isolated in-memory Reviewer Demo session (no DB writes)."""
    st.session_state.is_demo = True
    st.session_state.auth_token = None
    st.session_state.user = {
        "id": -1,
        "full_name": "pavan kota",
        "email": "demo@alphaagents.app",
        "theme": theme,
        "is_demo": True,
    }
    st.session_state.theme = theme
    st.session_state.active_run = None
    st.session_state.run_history = []
    st.session_state.watchlist = ["INFY.NS", "TCS.NS", "AAPL", "NVDA", "MSFT"]
    st.session_state.qa_history = {}
    st.session_state.compare_results = None
    st.rerun()


def render_auth_screen() -> bool:
    """Render the clean split-layout Login / Create Account / Reviewer Demo screen."""
    theme = st.session_state.get("theme", "Dark")
    tokens = get_theme_tokens(theme)
    st.markdown(get_theme_css(theme), unsafe_allow_html=True)

    # Standalone institutional chrome suppression on login view
    st.markdown(
        """
        <style>
        #MainMenu { visibility: hidden !important; }
        header { visibility: hidden !important; height: 0px !important; }
        footer { visibility: hidden !important; }
        section[data-testid="stSidebar"] { display: none !important; }
        [data-testid="collapsedControl"] { display: none !important; }
        .block-container {
            padding-top: 2.2rem !important;
            padding-bottom: 2rem !important;
            max-width: 1080px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Crisp top-right Dark / Light segmented control
    _, theme_col = st.columns([5.0, 1.3])
    with theme_col:
        if hasattr(st, "segmented_control"):
            chosen = st.segmented_control(
                "Theme",
                options=["Dark", "Light"],
                default=theme,
                label_visibility="collapsed",
                key="auth_theme_seg",
            )
            if chosen and chosen != theme:
                st.session_state.theme = chosen
                st.rerun()
        else:
            chosen = st.radio(
                "Theme",
                ["Dark", "Light"],
                horizontal=True,
                index=0 if theme == "Dark" else 1,
                label_visibility="collapsed",
                key="auth_theme_radio",
            )
            if chosen != theme:
                st.session_state.theme = chosen
                st.rerun()

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Split-layout: left brand & reviewer demo panel | right sign-in / signup card
    left, spacer, right = st.columns([1.25, 0.15, 1.1])

    with left:
        st.markdown(
            f"""
            <div style="padding: 18px 8px 16px 4px;">
                <div style="font-size:2.2rem; font-weight:700; letter-spacing:-0.03em; line-height:1.1; color:{tokens['text_primary']};">
                    AlphaAgents <span class="aa-pill aa-pill-accent" style="vertical-align:middle; margin-left:6px;">v2.0</span>
                </div>
                <div style="font-size:1.02rem; color:{tokens['text_secondary']}; margin-top:10px; line-height:1.5;">
                    Institutional-grade AI equity research terminal powered by multi-agent workflows.
                </div>
                <div style="margin-top:22px; display:flex; flex-direction:column; gap:12px;">
                    <div class="aa-card" style="padding:12px 15px;">
                        <div style="font-weight:600; font-size:0.9rem; color:{tokens['text_primary']};">1. Multi-Agent Research Pipeline</div>
                        <div style="font-size:0.82rem; color:{tokens['text_muted']}; margin-top:2px;">Orchestrator dispatches live yFinance, Tavily, and NewsAPI agents in parallel.</div>
                    </div>
                    <div class="aa-card" style="padding:12px 15px;">
                        <div style="font-weight:600; font-size:0.9rem; color:{tokens['text_primary']};">2. Bull vs. Bear Debate &amp; Synthesis</div>
                        <div style="font-size:0.82rem; color:{tokens['text_muted']}; margin-top:2px;">Structured bull/bear scoring, technical signals, and Critic-verified memos.</div>
                    </div>
                    <div class="aa-card" style="padding:12px 15px;">
                        <div style="font-weight:600; font-size:0.9rem; color:{tokens['text_primary']};">3. Institutional Exports &amp; Analytics</div>
                        <div style="font-size:0.82rem; color:{tokens['text_muted']}; margin-top:2px;">Compare peers, analyze portfolios, ask follow-up questions, export PDF/Excel.</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)
        if st.button("Try Reviewer Demo (pavan kota)", use_container_width=True, type="primary", key="btn_reviewer_demo"):
            _enter_demo_session(theme)
        st.caption("Sandboxed demo session — no writes to real user watchlists, portfolios, or passwords.")

    with spacer:
        st.empty()

    with right:
        st.markdown('<div class="aa-card" style="padding: 20px 22px;">', unsafe_allow_html=True)
        tab_in, tab_up = st.tabs(["Sign In", "Create Account"])

        with tab_in:
            with st.form("login_form"):
                email = st.text_input("Email address", placeholder="you@gmail.com")
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                remember = st.checkbox("Remember me for 14 days", value=True)
                submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

            if submitted:
                ok, msg, user, token = authenticate_user(email, password, remember_me=remember)
                if ok and user and token:
                    st.session_state.is_demo = False
                    st.session_state.auth_token = token
                    st.session_state.user = user
                    st.session_state.theme = user.get("theme", theme)
                    st.session_state.active_run = None
                    st.session_state.run_history = None
                    st.session_state.watchlist = None
                    st.rerun()
                else:
                    st.error(msg)

            with st.expander("Forgot password?", expanded=False):
                st.caption(
                    "Password resets require an SMTP provider configured by the administrator. "
                    "When signed in, update your password under **Settings → Security**."
                )

        with tab_up:
            with st.form("signup_form"):
                full_name = st.text_input("Full name", placeholder="Jane Doe")
                s_email = st.text_input("Email address", placeholder="you@gmail.com")
                s_password = st.text_input("Password", type="password", placeholder="Min 8 chars, letters & numbers")
                s_confirm = st.text_input("Confirm password", type="password", placeholder="Re-enter password")
                s_submit = st.form_submit_button("Create Account", use_container_width=True, type="primary")

            if s_submit:
                ok, msg, _user = register_user(full_name, s_email, s_password, s_confirm)
                if ok:
                    st.success("Account created! Signing you in…")
                    _, _, u, tok = authenticate_user(s_email, s_password, remember_me=False)
                    if u and tok:
                        st.session_state.is_demo = False
                        st.session_state.auth_token = tok
                        st.session_state.user = u
                        st.session_state.active_run = None
                        st.session_state.run_history = None
                        st.session_state.watchlist = None
                        st.rerun()
                else:
                    st.error(msg)

        st.markdown("</div>", unsafe_allow_html=True)

    return False
