import streamlit as st

from client.api import ApiError, SessionExpired
from client.auth import ensure_login
from client.view_models import boss_card, character_view, friendly_error


def _handle_session_expired() -> None:
    st.session_state.pop("token", None)
    st.warning("세션이 만료되었어요. 다시 로그인해 주세요.")
    st.stop()


api = ensure_login()

try:
    char_data = api.get_character()
    bosses_data = api.get_bosses()
    quests_data = api.get_quests() if char_data.get("status") == "exhausted" else []
except SessionExpired:
    _handle_session_expired()
except ApiError as exc:
    st.error(friendly_error(exc))
    st.stop()

cv = character_view(char_data)
st.title("🏠 모험가 상태")

col1, col2 = st.columns(2)
col1.metric("상태", cv.status_badge)
col2.metric("단계", cv.phase_badge)

st.write(f"**체력 ({cv.hp_zone_label})**: {cv.hp_text}")
st.progress(cv.hp_ratio)
st.write(f"**보호막**: {cv.shield_text}")
st.progress(cv.shield_ratio)
st.caption(f"🔥 연속 성실일: {cv.diligence_streak}일 · 🛡️ 봉인 유지: {cv.seal_weeks}주")

if cv.titles:
    st.write("🎖️ **보유 칭호**: " + ", ".join(cv.titles))

if char_data.get("status") == "exhausted":
    st.subheader("💧 회복 퀘스트")
    st.info("지금은 잠시 쉬어가는 중이에요. 가볍게 하나만 해볼까요?")
    for q in quests_data:
        c1, c2 = st.columns([3, 1])
        c1.write(f"**{q['name']}** (체력 ▲ +{q['heal_hp']})")
        disabled = bool(q.get("completed_today"))
        label = "완료됨" if disabled else "완료"
        if c2.button(label, key=f"home_q_{q['code']}", disabled=disabled):
            try:
                api.complete_quest(q["code"])
                st.toast(f"{q['name']} 완료! 체력 +{q['heal_hp']}")
                st.rerun()
            except ApiError as exc:
                st.error(friendly_error(exc))
    st.stop()

if any(b.get("status") == "cracked" for b in bosses_data):
    st.warning("봉인에 균열이 생겼어요. 이번 주 측정을 확인해 보세요.")

if char_data.get("phase") == "sealed":
    st.success(f"🛡️ 모든 보스를 봉인한 상태예요! (연속 유지 {cv.seal_weeks}주)")
else:
    st.subheader("⚔️ 현재 보스")
    if not bosses_data:
        st.info("인바디를 입력하면 나만의 보스가 등장합니다.")
    for b in bosses_data:
        card = boss_card(b)
        with st.container(border=True):
            st.markdown(f"**{card.name}** ({card.tier_label}) · {card.status_badge}")
            st.progress(card.hp_ratio, text=f"HP {card.hp_text}")
            if card.hint:
                st.caption(card.hint)
