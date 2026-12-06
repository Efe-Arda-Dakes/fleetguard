"""FleetGuard filo yöneticisi paneli."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# `streamlit run dashboard/app.py` may omit the repository root from sys.path.
PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from dashboard import tab_alarms, tab_detail, tab_fleet
from dashboard.api_client import DEFAULT_API_BASE_URL, find_new_red_alarms, get_alarms, get_vehicles
from dashboard.ui import TABS

st.set_page_config(page_title="FleetGuard", page_icon="🛠️", layout="wide")
st.title("FleetGuard")
st.caption("Kestirimci bakım ve maliyet odaklı önceliklendirme")
api_base_url = st.sidebar.text_input("API adresi", value=DEFAULT_API_BASE_URL)


@st.fragment(run_every="2s")
def render_dashboard() -> None:
    vehicles, vehicle_error = get_vehicles(api_base_url)
    alarms, alarm_error = get_alarms(20, api_base_url)

    if vehicle_error:
        st.warning(vehicle_error)
    if alarm_error:
        st.warning(alarm_error)

    if not alarm_error and "alarms_initialized" not in st.session_state:
        st.session_state.known_alarm_ids = {alarm["id"] for alarm in alarms if "id" in alarm}
        st.session_state.alarms_initialized = True
    elif not alarm_error:
        new_red, known_ids = find_new_red_alarms(alarms, st.session_state.known_alarm_ids)
        st.session_state.known_alarm_ids = known_ids
        for alarm in new_red:
            st.toast(f"Yeni kritik alarm: makine {alarm.get('machine_id', '?')}", icon=":material/warning:")

    last_seen = max((v.get("last_seen") or "" for v in vehicles), default="")
    if last_seen:
        st.caption(f"Son veri: {last_seen.replace('T', ' ')[:16]}")

    st.session_state.setdefault("tab", "Filo")
    st.segmented_control(
        "Bölüm",
        list(TABS),
        key="tab",
        format_func=lambda name: f"{TABS[name]} {name}",
        label_visibility="collapsed",
    )
    tab = st.session_state.tab or "Filo"

    if tab == "Filo":
        tab_fleet.render(vehicles)
    elif tab == "Araç detayı":
        tab_detail.render(vehicles, api_base_url)
    else:
        tab_alarms.render(alarms)


render_dashboard()