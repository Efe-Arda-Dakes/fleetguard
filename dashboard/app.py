"""FleetGuard filo yöneticisi paneli."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# `streamlit run dashboard/app.py` may omit the repository root from sys.path.
PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from dashboard.api_client import DEFAULT_API_BASE_URL, find_new_red_alarms, get_alarms, get_history, get_vehicles

SENSORS = ["volt", "rotate", "pressure", "vibration"]
LEVEL_ICON = {"red": "🔴", "yellow": "🟡", "green": "🟢"}

st.set_page_config(page_title="FleetGuard", page_icon="🛠️", layout="wide")
st.title("FleetGuard Filo Sağlık Paneli")
api_base_url = st.sidebar.text_input("API adresi", value=DEFAULT_API_BASE_URL)


@st.fragment(run_every="2s")
def render_dashboard() -> None:
    vehicles, vehicle_error = get_vehicles(api_base_url)
    alarms, alarm_error = get_alarms(20, api_base_url)

    if vehicle_error:
        st.warning(vehicle_error)
    if alarm_error:
        st.warning(alarm_error)

    total = len(vehicles)
    red_count = sum(v.get("level") == "red" for v in vehicles)
    yellow_count = sum(v.get("level") == "yellow" for v in vehicles)
    total_cost = sum(float(v.get("expected_cost") or 0) for v in vehicles)
    metrics = st.columns(4)
    metrics[0].metric("Toplam araç", total)
    metrics[1].metric("Kırmızı alarm", red_count)
    metrics[2].metric("Sarı alarm", yellow_count)
    metrics[3].metric("Toplam beklenen maliyet", f"{total_cost:,.0f} TL")

    if not alarm_error and "alarms_initialized" not in st.session_state:
        st.session_state.known_alarm_ids = {alarm["id"] for alarm in alarms if "id" in alarm}
        st.session_state.alarms_initialized = True
    elif not alarm_error:
        new_red, known_ids = find_new_red_alarms(alarms, st.session_state.known_alarm_ids)
        st.session_state.known_alarm_ids = known_ids
        for alarm in new_red:
            st.toast(f"Yeni kritik alarm: makine {alarm.get('machine_id', '?')}", icon="🚨")

    st.subheader("Araç öncelik listesi")
    if vehicles:
        display = pd.DataFrame(vehicles)
        display["durum"] = display.get("level", pd.Series(dtype=str)).map(LEVEL_ICON).fillna("⚪")
        preferred = ["durum", "machine_id", "component", "health_score", "failure_prob", "priority_score", "expected_cost", "level", "last_seen"]
        st.dataframe(display[[column for column in preferred if column in display.columns]], use_container_width=True, hide_index=True)
    else:
        st.info("Henüz araç verisi yok. Simülatörü başlatın veya API bağlantısını kontrol edin.")

    st.subheader("Son alarmlar")
    if alarms:
        st.dataframe(pd.DataFrame(alarms), use_container_width=True, hide_index=True)
    else:
        st.caption("Sarı veya kırmızı alarm yok.")

    if vehicles:
        choices = {str(vehicle["machine_id"]): vehicle["machine_id"] for vehicle in vehicles if vehicle.get("machine_id") is not None}
        if not choices:
            st.warning("API yanıtında makine kimliği bulunamadı.")
            return
        selected_label = st.selectbox("Araç detayı", list(choices), key="selected_machine")
        selected_machine = choices[selected_label]
        history, history_error = get_history(int(selected_machine), api_base_url)
        if history_error:
            st.warning(history_error)
        elif history:
            history_frame = pd.DataFrame(history)
            history_frame["datetime"] = pd.to_datetime(history_frame["datetime"])
            history_frame = history_frame.set_index("datetime").sort_index()
            columns = st.columns(2)
            for index, sensor in enumerate(SENSORS):
                with columns[index % 2]:
                    st.caption(sensor)
                    if sensor in history_frame.columns:
                        st.line_chart(history_frame[[sensor]])
                    else:
                        st.caption("Sensör verisi yok.")
        else:
            st.caption("Bu araç için henüz geçmiş telemetri yok.")


render_dashboard()
