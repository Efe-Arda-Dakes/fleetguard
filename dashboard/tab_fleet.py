from __future__ import annotations

import streamlit as st

from dashboard import fleet_table
from dashboard.ui import REQUIRED_HISTORY, history_count


def render(vehicles: list[dict]) -> None:
    total = len(vehicles)
    ready = [v for v in vehicles if history_count(v) == REQUIRED_HISTORY]
    red_count = sum(v.get("level") == "red" for v in ready)
    yellow_count = sum(v.get("level") == "yellow" for v in ready)
    total_cost = sum(float(v.get("expected_cost") or 0) for v in ready)
    metrics = st.columns(4)
    metrics[0].metric("Toplam araç", total)
    metrics[1].metric("Kırmızı alarm", red_count)
    metrics[2].metric("Sarı alarm", yellow_count)
    metrics[3].metric("Toplam beklenen maliyet", f"{total_cost:,.0f} TL")

    fleet_table.render(vehicles)