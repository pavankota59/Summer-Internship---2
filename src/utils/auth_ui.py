"""
Authentication UI (Login, Signup, Forgot Password) for AlphaAgents v2.0.
Standalone SaaS / fin-tech login card with native password visibility toggle.
"""

import streamlit as st
from src.utils.auth import register_user, authenticate_user, count_users, get_storage_backend
from src.utils.ui_theme import get_theme_css


def render_auth_screen() -> bool:
    """
    Render the Login / Signup / Forgot Password screen.
    Returns True if the user just authenticated and app should rerun.
    """
    theme = st.session_state.get("theme", "Dark")
    st.markdown(get_theme_css(theme), unsafe_allow_html=True)

    # Hide Streamlit chrome & sidebar on standalone login view
    st.markdown(
        """
        <style>
        #MainMenu { visibility: hidden !important; }
        header { visibility: hidden !important; height: 0px !important; }
        footer { visibility: hidden !important; }
        section[data-testid="stSidebar"] { display: none !important; }
        [data-testid="collapsedControl"] { display: none !important; }
        .block-container {
            padding-top: 2.5rem !important;
            padding-bottom: 2rem !important;
            max-width: 1100px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Minimal top-right theme toggle
    _, tcol = st.columns([5.2, 1.0])
    with tcol:
        new_theme = st.radio(
            "Theme",
            ["Dark", "Light"],
            horizontal=True,
            index=0 if theme == "Dark" else 1,
            label_visibility="collapsed",
            key="auth_theme_toggle",
        )
        if new_theme != theme:
            st.session_state.theme = new_theme
            st.rerun()

    if "auth_view" not in st.session_state:
        st.session_state.auth_view = "login"

    _, center, _ = st.columns([1.25, 1.5, 1.25])
    with center:
        st.markdown(
            """
            <div class="aa-auth-wrap" style="padding: 24px 26px 18px 26px; margin-bottom: 16px;">
                <div style="font-size:1.75rem; font-weight:700; letter-spacing:-0.03em; margin-bottom:4px;">
                    AlphaAgents <span class="aa-pill aa-pill-accent" style="vertical-align:middle; margin-left:6px;">v2.0</span>
                </div>
                <div style="opacity:0.74; font-size:0.86rem; font-weight:400;">
                    Institutional AI Equity Research Platform
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        view = st.session_state.auth_view

        if view == "login":
            st.markdown("<h4 style='margin:0 0 10px 0; font-weight:600;'>Sign in</h4>", unsafe_allow_html=True)
            backend = get_storage_backend()
            if count_users() == 0:
                st.info(
                    "No accounts exist on this instance yet. Click **Create an account** below to register."
                    + (
                        " (Note: Local SQLite resets on cloud restarts — set `DATABASE_URL` in Streamlit Secrets for permanent persistence.)"
                        if backend == "Local SQLite"
                        else ""
                    )
                )

            with st.form("login_form"):
                email = st.text_input("Email address", placeholder="you@gmail.com")
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                )
                remember = st.checkbox("Remember me for 14 days", value=True)
                submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

            if submitted:
                ok, msg, user, token = authenticate_user(email, password, remember_me=remember)
                if ok and user and token:
                    st.session_state.auth_token = token
                    st.session_state.user = user
                    st.session_state.theme = user.get("theme", theme)
                    st.session_state.active_run = None
                    st.session_state.run_history = None
                    st.session_state.watchlist = None
                    st.rerun()
                else:
                    st.error(msg)

            st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Create an account", use_container_width=True, type="secondary"):
                    st.session_state.auth_view = "signup"
                    st.rerun()
            with c2:
                if st.button("Forgot password?", use_container_width=True, type="secondary"):
                    st.session_state.auth_view = "forgot"
                    st.rerun()

        elif view == "signup":
            st.markdown("<h4 style='margin:0 0 10px 0; font-weight:600;'>Create your account</h4>", unsafe_allow_html=True)
            with st.form("signup_form"):
                full_name = st.text_input("Full name", placeholder="Jane Doe")
                email = st.text_input("Email address", placeholder="you@gmail.com")
                password = st.text_input("Password", type="password", placeholder="Min 8 chars, letters & numbers")
                confirm = st.text_input("Confirm password", type="password", placeholder="Re-enter password")
                submitted = st.form_submit_button("Create Account", use_container_width=True, type="primary")

            if submitted:
                ok, msg, _user = register_user(full_name, email, password, confirm)
                if ok:
                    st.success("Account created! Signing you in…")
                    _, _, u, tok = authenticate_user(email, password, remember_me=False)
                    if u and tok:
                        st.session_state.auth_token = tok
                        st.session_state.user = u
                        st.session_state.active_run = None
                        st.session_state.run_history = None
                        st.session_state.watchlist = None
                        st.rerun()
                    st.session_state.auth_view = "login"
                else:
                    st.error(msg)

            st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
            if st.button("← Back to Sign In", use_container_width=True, type="secondary"):
                st.session_state.auth_view = "login"
                st.rerun()

        else:
            st.markdown("<h4 style='margin:0 0 10px 0; font-weight:600;'>Reset password</h4>", unsafe_allow_html=True)
            st.info(
                "Self-service email reset links require an SMTP provider configured by the administrator. "
                "When signed in, you can update your password anytime from **Settings → Security**."
            )
            if st.button("← Back to Sign In", use_container_width=True, type="secondary"):
                st.session_state.auth_view = "login"
                st.rerun()

        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        st.caption(f"Storage backend: {get_storage_backend()}")

    return False
