import os
from collections.abc import Callable

import streamlit as st

from client.api import ApiClient, ApiError
from client.view_models import MEDICAL_DISCLAIMER, friendly_error

DEFAULT_API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")


def get_api_url() -> str:
    return os.getenv("API_URL", DEFAULT_API_URL)


def build_client(token: str | None = None) -> ApiClient:
    factory: Callable[[str | None], ApiClient] | None = st.session_state.get("_client_factory")
    if factory is not None:
        return factory(token)
    return ApiClient(get_api_url(), token=token)


def show_login_form() -> None:
    st.title("🏋️ 인바디 RPG 로그인")
    tab_login, tab_signup = st.tabs(["로그인", "회원가입"])

    with tab_login, st.form("login_form"):
        email = st.text_input("이메일", placeholder="hero@example.com")
        password = st.text_input("비밀번호", type="password")
        submitted = st.form_submit_button("로그인")
        if submitted:
            try:
                token = build_client().login(email, password)
                st.session_state["token"] = token
                st.rerun()
            except ApiError as exc:
                st.error(friendly_error(exc))

    with tab_signup, st.form("signup_form"):
        s_email = st.text_input("이메일", key="su_email", placeholder="hero@example.com")
        s_pw = st.text_input("비밀번호 (8자 이상)", type="password", key="su_pw")
        s_nick = st.text_input("닉네임", key="su_nick", placeholder="모험가")
        st.caption(MEDICAL_DISCLAIMER)
        agreed = st.checkbox(
            "이 서비스는 의료 서비스가 아님을 이해했습니다.",
            key="su_agree_disclaimer",
        )
        s_submitted = st.form_submit_button("가입하기")
        if s_submitted:
            if not agreed:
                st.warning("가입을 위해 안내 사항 확인에 체크해 주세요.")
                return
            try:
                c = build_client()
                c.signup(s_email, s_pw, s_nick)
                token = c.login(s_email, s_pw)
                st.session_state["token"] = token
                st.toast("가입을 환영합니다!")
                st.rerun()
            except ApiError as exc:
                st.error(friendly_error(exc))


def ensure_login() -> ApiClient:
    """Return an authenticated ApiClient or stop rendering after showing login form."""
    token = st.session_state.get("token")
    if not token:
        show_login_form()
        st.stop()
    return build_client(token=str(token))
