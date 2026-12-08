import streamlit as st

from client.view_models import MEDICAL_DISCLAIMER

st.set_page_config(page_title="인바디 RPG", page_icon="🏋️", layout="centered")

if "token" in st.session_state and st.sidebar.button("로그아웃"):
    st.session_state.pop("token", None)
    st.rerun()

pg = st.navigation(
    [
        st.Page("pages/home.py", title="홈 (캐릭터)", icon="🏠"),
        st.Page("pages/inbody.py", title="인바디 입력", icon="📊"),
        st.Page("pages/activity.py", title="오늘의 기록", icon="📝"),
        st.Page("pages/quests.py", title="회복 퀘스트", icon="💧"),
        st.Page("pages/events.py", title="기록 (이벤트)", icon="📜"),
        st.Page("pages/summary.py", title="요약 카드", icon="🏆"),
    ]
)
pg.run()
st.divider()
st.caption(MEDICAL_DISCLAIMER)
