from datetime import date, timedelta

import streamlit as st

from client.api import ApiError, SessionExpired
from client.auth import ensure_login
from client.view_models import friendly_error

api = ensure_login()
st.title("📝 오늘의 기록")

today = date.today()  # noqa: DTZ011
with st.form("activity_form"):
    log_date = st.date_input("날짜", value=today)
    exercised = st.checkbox("운동 완료", value=True)
    minutes = st.number_input("운동 시간 (분)", min_value=0, max_value=1440, value=30, step=5)
    meal_logged = st.checkbox("식단 기록 완료", value=True)
    sleep_hours = st.number_input("수면 시간", min_value=0.0, max_value=24.0, value=7.5, step=0.5)
    submitted = st.form_submit_button("저장하기")

if submitted:
    try:
        res = api.put_activity_log(
            log_date.isoformat(),
            {
                "exercised": exercised,
                "exercise_minutes": int(minutes),
                "meal_logged": meal_logged,
                "sleep_hours": sleep_hours,
            },
        )
        if res.get("is_diligent"):
            st.success(f"성실한 하루 달성! 현재 연속 {res.get('streak_count', 0)}일")
        else:
            st.info("기록을 저장했어요. (3가지 중 2가지 이상이면 성실한 날!)")
        if res.get("shield_bonus_applied", 0) > 0:
            st.toast(f"🛡️ 보호막 +{res['shield_bonus_applied']} 보너스!")
        for t in res.get("earned_titles", []):
            st.toast(f"🎖️ 새 칭호 획득: {t}")
    except SessionExpired:
        st.session_state.pop("token", None)
        st.stop()
    except ApiError as exc:
        st.error(friendly_error(exc))

try:
    logs = api.get_activity_logs((today - timedelta(days=13)).isoformat(), today.isoformat())
    if logs:
        st.subheader("최근 14일 기록")
        st.dataframe(logs, use_container_width=True)
except ApiError:
    pass
