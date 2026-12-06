from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.ui import vehicle_status


def render(vehicles: list[dict]) -> None:
    st.subheader("Araç öncelik listesi")
    if vehicles:
        display = pd.DataFrame(vehicles)
        display["durum"] = [vehicle_status(v) for v in vehicles]
        waiting = display["durum"].str.startswith(("⏳", "⚪ Veri"))
        for column in ("component", "health_score", "failure_prob", "priority_score", "expected_cost", "level"):
            if column in display.columns:
                display.loc[waiting, column] = None
        preferred = ["durum", "machine_id", "component", "health_score", "failure_prob", "priority_score", "expected_cost", "level", "last_seen"]
        st.dataframe(display[[column for column in preferred if column in display.columns]], width="stretch", hide_index=True)
    else:
        st.info("Henüz araç verisi yok. Simülatörü başlatın veya API bağlantısını kontrol edin.")

