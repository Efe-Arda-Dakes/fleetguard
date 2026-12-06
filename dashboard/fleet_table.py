"""Bakım öncelik listesi ve durum filtresi."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.ui import LEVELS, REQUIRED_HISTORY, format_tl, history_count, open_vehicle


def _level(vehicle: dict) -> str:
    if history_count(vehicle) != REQUIRED_HISTORY:
        return "waiting"
    level = vehicle.get("level")
    return level if level in ("red", "yellow", "green") else "waiting"


def _component(value: str | None) -> str:
    if value and value.startswith("comp") and value[4:].isdigit():
        return f"Bileşen {value[4:]}"
    return "—"


def _build_table(vehicles: list[dict]) -> pd.DataFrame:
    rows = []
    for vehicle in vehicles:
        level = _level(vehicle)
        ready = level != "waiting"
        count = history_count(vehicle)
        label = LEVELS[level]["label"]
        if not ready:
            label = f"{label} {count}/{REQUIRED_HISTORY}" if count is not None else "Veri durumu bilinmiyor"
        rows.append({
            "durum": f"● {label}",
            "machine_id": vehicle.get("machine_id"),
            "component": _component(vehicle.get("component")) if ready else "—",
            "failure_prob": 100 * float(vehicle.get("failure_prob") or 0) if ready else None,
            "health_score": f"{vehicle.get('health_score')}/100" if ready and vehicle.get("health_score") is not None else "—",
            "priority_score": vehicle.get("priority_score") if ready else None,
            "expected_cost": format_tl(vehicle.get("expected_cost")) if ready else "—",
            "last_seen": (vehicle.get("last_seen") or "—").replace("T", " ")[:16],
            "_level": level,
        })
    return pd.DataFrame(rows)


def _open_selected() -> None:
    selection = st.session_state.get("fleet_table_selection", {}).get("selection", {}).get("rows", [])
    ids = st.session_state.get("fleet_table_ids", [])
    if selection and 0 <= selection[0] < len(ids):
        open_vehicle(int(ids[selection[0]]))


def render(vehicles: list[dict]) -> None:
    st.subheader("Bakım öncelik listesi")
    levels = [_level(vehicle) for vehicle in vehicles]
    options = ["Tümü", "Kritik", "Uyarı", "Normal", "Bekleniyor"]
    keys = {"Kritik": "red", "Uyarı": "yellow", "Normal": "green", "Bekleniyor": "waiting"}
    counts = {"Tümü": len(vehicles), **{name: levels.count(level) for name, level in keys.items()}}
    selected = st.segmented_control(
        "Durum filtresi", options, default="Tümü", key="fleet_status_filter",
        format_func=lambda option: f"{option} {counts[option]}",
        label_visibility="collapsed",
    ) or "Tümü"
    filtered = [vehicle for vehicle in vehicles if selected == "Tümü" or _level(vehicle) == keys[selected]]
    filtered.sort(key=lambda v: (_level(v) == "waiting", -(v.get("priority_score") or 0), v.get("machine_id") or 0))
    if not filtered:
        st.info("Bu durumda araç yok.")
        return

    frame = _build_table(filtered)
    colors = frame.pop("_level").map(lambda level: LEVELS[level]["color"])
    styled = frame.style.map(lambda _: "", subset=["durum"])
    styled = styled.apply(lambda _: [f"color: {color}" for color in colors], subset=["durum"])
    st.session_state["fleet_table_ids"] = frame["machine_id"].tolist()
    st.dataframe(
        styled, hide_index=True, width="stretch", key="fleet_table_selection",
        on_select=_open_selected, selection_mode="single-row",
        column_config={
            "durum": "Durum", "machine_id": "Araç", "component": "Beklenen arıza",
            "failure_prob": st.column_config.ProgressColumn("Arıza olasılığı", min_value=0, max_value=100, format="%.0f%%"),
            "health_score": "Sağlık",
            "priority_score": st.column_config.ProgressColumn("Öncelik", min_value=0, max_value=100, format="%d"),
            "expected_cost": "Beklenen maliyet", "last_seen": "Son veri",
        },
    )
    st.caption("Detay için tablodan bir araç seçin.")
