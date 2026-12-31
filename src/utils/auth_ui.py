"""
Authentication UI (Login, Signup, Forgot Password) for AlphaAgents v2.0.
Keeps authentication presentation cleanly separated from research logic.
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

    # Top theme toggle on auth page
    _, tcol = st.columns([5, 1])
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

    _, center, _ = st.columns([1.2, 1.8, 1.2])
    with center:
        st.markdown(
            """
            <div class="aa-auth-wrap">
                <div style="font-size:2rem; font-weight:700; margin-bottom:4px;">AlphaAgents <span class="aa-pill aa-pill-accent">v2.0</span></div>
                <div style="opacity:0.78; font-size:0.9rem;">AI-Powered Equity Research Platform</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        view = st.session_state.auth_view

        if view == "login":
            st.subheader("Sign in to your account")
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
            show_pw = st.checkbox("Show password", key="login_show_pw", value=False)
            with st.form("login_form"):
                email = st.text_input("Email address", placeholder="you@example.com")
                password = st.text_input(
                    "Password",
                    type="default" if show_pw else "password",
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
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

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
            st.subheader("Create your account")
            show_spw = st.checkbox("Show passwords", key="signup_show_pw", value=False)
            with st.form("signup_form"):
                full_name = st.text_input("Full name", placeholder="Jane Doe")
                email = st.text_input("Email address", placeholder="you@example.com")
                pw_type = "default" if show_spw else "password"
                password = st.text_input("Password", type=pw_type, placeholder="Min 8 chars, letters & numbers")
                confirm = st.text_input("Confirm password", type=pw_type, placeholder="Re-enter password")
                submitted = st.form_submit_button("Create Account", use_container_width=True, type="primary")

            if submitted:
                ok, msg, user = register_user(full_name, email, password, confirm)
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

            if st.button("← Back to Sign In", use_container_width=True, type="secondary"):
                st.session_state.auth_view = "login"
                st.rerun()

        else:
            st.subheader("Reset password")
            st.info(
                "Self-service email reset links require an SMTP provider configured by the administrator. "
                "If you are already signed in, you can change your password anytime from **Account Settings** in the sidebar. "
                "For locked accounts, please contact your workspace administrator."
            )
            if st.button("← Back to Sign In", use_container_width=True, type="secondary"):
                st.session_state.auth_view = "login"
                st.rerun()

        st.caption(f"Storage: {get_storage_backend()}")

    return False
