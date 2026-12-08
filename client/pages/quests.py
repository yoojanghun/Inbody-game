import streamlit as st

from client.api import ApiError, SessionExpired
from client.auth import ensure_login
from client.view_models import friendly_error

api = ensure_login()
st.title("💧 회복 퀘스트")

try:
    quests = api.get_quests()
except SessionExpired:
    st.session_state.pop("token", None)
    st.stop()
except ApiError as exc:
    st.error(friendly_error(exc))
    st.stop()

for q in quests:
    with st.container(border=True):
        c1, c2 = st.columns([3, 1])
        c1.write(f"**{q['name']}**")
        c1.caption(f"체력 회복: ▲ +{q['heal_hp']}")
        done = bool(q.get("completed_today"))
        label = "오늘 완료" if done else "완료하기"
        if c2.button(label, key=f"q_{q['code']}", disabled=done):
            try:
                res = api.complete_quest(q["code"])
                st.toast(f"{q['name']} 완료! 체력 +{res['hp_restored']}")
                st.rerun()
            except ApiError as exc:
                st.error(friendly_error(exc))
