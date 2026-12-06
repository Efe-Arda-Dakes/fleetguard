from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard import api_client
from dashboard.ui import REQUIRED_HISTORY, history_count

SENSORS = ["volt", "rotate", "pressure", "vibration"]


def render(vehicles: list[dict], api_base_url: str) -> None:
    if vehicles:
        choices = {str(vehicle["machine_id"]): vehicle["machine_id"] for vehicle in vehicles if vehicle.get("machine_id") is not None}
        if not choices:
            st.warning("API yanıtında makine kimliği bulunamadı.")
            return
        selected_label = st.selectbox("Araç detayı", list(choices), key="selected_machine")
        selected_machine = choices[selected_label]
        selected_vehicle = next(v for v in vehicles if v.get("machine_id") == selected_machine)
        count = history_count(selected_vehicle)
        if count is None:
            st.warning("Bu araç için veri durumu bilinmiyor. API sürümünü kontrol edin.")
        elif count < REQUIRED_HISTORY:
            st.info(f"Veri bekleniyor ({count}/{REQUIRED_HISTORY}). Tahmin için 24 kesintisiz saatlik kayıt gerekli.")
        history, history_error = api_client.get_history(int(selected_machine), api_base_url)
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