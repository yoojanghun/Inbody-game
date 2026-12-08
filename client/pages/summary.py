import streamlit as st

from client.api import ApiError, SessionExpired
from client.auth import ensure_login
from client.view_models import MEDICAL_DISCLAIMER, boss_card, friendly_error

api = ensure_login()
st.title("🏆 요약 카드")

try:
    card = api.get_summary_card()
except SessionExpired:
    st.session_state.pop("token", None)
    st.stop()
except ApiError as exc:
    st.error(friendly_error(exc))
    st.stop()

stats = card.get("display_stats", {})
c1, c2, c3 = st.columns(3)
c1.metric("STR (근육)", stats.get("STR", 100))
c2.metric("CON (체지방)", stats.get("CON", 100))
c3.metric("DEF (내장지방)", stats.get("DEF", 100))

st.metric("🛡️ 봉인 유지 주수", f"{card.get('seal_weeks', 0)}주")
if card.get("titles"):
    st.write("🎖️ **획득 칭호**: " + ", ".join(card["titles"]))

st.subheader("보스 현황")
for b in card.get("bosses", []):
    bc = boss_card(b)
    st.write(f"- **{bc.name}** ({bc.tier_label}) · {bc.status_badge} ({bc.hp_text})")

st.divider()
st.caption(MEDICAL_DISCLAIMER)
