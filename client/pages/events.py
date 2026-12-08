import streamlit as st

from client.api import ApiError, SessionExpired
from client.auth import ensure_login
from client.view_models import friendly_error

api = ensure_login()
st.title("📜 이벤트 기록")

cursor: int | None = st.session_state.get("events_cursor")
try:
    data = api.get_events(limit=20, before=cursor)
except SessionExpired:
    st.session_state.pop("token", None)
    st.stop()
except ApiError as exc:
    st.error(friendly_error(exc))
    st.stop()

items = data.get("items", [])
if not items:
    st.info("아직 기록된 이벤트가 없어요.")
for ev in items:
    st.write(f"- **{ev['type']}** · `{ev.get('created_at', '')}` · {ev.get('payload', {})}")

c1, c2 = st.columns(2)
if data.get("next_cursor") is not None and c1.button("더 보기"):
    st.session_state["events_cursor"] = data["next_cursor"]
    st.rerun()
if cursor is not None and c2.button("처음으로"):
    st.session_state.pop("events_cursor", None)
    st.rerun()
