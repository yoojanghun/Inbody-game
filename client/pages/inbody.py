from datetime import date

import streamlit as st

from client.api import ApiError, SessionExpired
from client.auth import ensure_login
from client.view_models import battle_feedback, friendly_error

api = ensure_login()
st.title("📊 인바디 입력")
st.caption(
    "인바디 수치는 수분·식사·측정 시간대에 따라 오차가 클 수 있어 "
    "단일 값이 아닌 21일 이동평균 추세로 판정합니다."
)

try:
    history = api.get_inbody(limit=30)
except SessionExpired:
    st.session_state.pop("token", None)
    st.stop()
except ApiError as exc:
    st.error(friendly_error(exc))
    history = []

latest = history[0] if history else {}

with st.form("inbody_form"):
    measured_on = st.date_input("측정일", value=date.today())  # noqa: DTZ011
    c1, c2, c3 = st.columns(3)
    muscle = c1.number_input(
        "골격근량 (kg)",
        min_value=5.0,
        max_value=80.0,
        value=float(latest.get("skeletal_muscle_kg", 30.0)),
        step=0.1,
    )
    fat = c2.number_input(
        "체지방률 (%)",
        min_value=2.0,
        max_value=60.0,
        value=float(latest.get("body_fat_pct", 24.0)),
        step=0.1,
    )
    visceral = c3.number_input(
        "내장지방레벨 (1~30)",
        min_value=1,
        max_value=30,
        value=int(latest.get("visceral_fat_level", 7)),
        step=1,
    )

    st.caption("인바디 결과지의 표준 범위 (이전 입력값이 기본 채워집니다)")
    s1, s2, s3, s4 = st.columns(4)
    m_min = s1.number_input(
        "근육 하한(kg)",
        min_value=1.0,
        max_value=80.0,
        value=float(latest.get("muscle_std_min", 28.0)),
        step=0.5,
    )
    m_max = s2.number_input(
        "근육 상한(kg)",
        min_value=1.0,
        max_value=80.0,
        value=float(latest.get("muscle_std_max", 36.0)),
        step=0.5,
    )
    f_min = s3.number_input(
        "체지방 하한(%)",
        min_value=1.0,
        max_value=60.0,
        value=float(latest.get("fat_std_min", 10.0)),
        step=0.5,
    )
    f_max = s4.number_input(
        "체지방 상한(%)",
        min_value=1.0,
        max_value=60.0,
        value=float(latest.get("fat_std_max", 25.0)),
        step=0.5,
    )
    submitted = st.form_submit_button("기록 및 평가하기")

if submitted:
    payload = {
        "measured_on": measured_on.isoformat(),
        "skeletal_muscle_kg": muscle,
        "body_fat_pct": fat,
        "visceral_fat_level": int(visceral),
        "muscle_std": {"min": m_min, "max": m_max},
        "fat_std": {"min": f_min, "max": f_max},
    }
    try:
        res = api.post_inbody(payload)
        delta = battle_feedback(res)
        st.info(delta.notice)
        for line in delta.lines:
            st.write(line)
        if delta.celebrate:
            st.balloons()
    except ApiError as exc:
        st.error(friendly_error(exc))

if history:
    st.subheader("최근 체지방률 / 골격근량 추이")
    chart_rows = [
        {
            "날짜": r["measured_on"],
            "체지방률(%)": r["body_fat_pct"],
            "골격근량(kg)": r["skeletal_muscle_kg"],
        }
        for r in reversed(history)
    ]
    st.line_chart(chart_rows, x="날짜")
