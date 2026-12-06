from __future__ import annotations
import streamlit as st


LEVEL_ICON = {"red": "🔴", "yellow": "🟡", "green": "🟢"}
REQUIRED_HISTORY = 24


def history_count(vehicle: dict) -> int | None:
    count = vehicle.get("history_count")
    return count if isinstance(count, int) and not isinstance(count, bool) and 0 <= count <= REQUIRED_HISTORY else None


def vehicle_status(vehicle: dict) -> str:
    count = history_count(vehicle)
    if count is None:
        return "⚪ Veri durumu bilinmiyor"
    if count < REQUIRED_HISTORY:
        return f"⏳ Veri bekleniyor ({count}/{REQUIRED_HISTORY})"
    level = vehicle.get("level")
    return f"{LEVEL_ICON.get(level, '⚪')} {level or 'Bilinmiyor'}"


LEVELS = {
    "red": {"label": "Kritik", "color": "#F87171", "badge": "red"},
    "yellow": {"label": "Uyarı", "color": "#FBBF24", "badge": "orange"},
    "green": {"label": "Normal", "color": "#34D399", "badge": "green"},
    "waiting": {"label": "Bekleniyor", "color": "#A8B3C1", "badge": "gray"},
}

TABS = {
    "Filo": ":material/local_shipping:",
    "Araç detayı": ":material/monitoring:",
    "Alarmlar": ":material/notifications:",
}


def format_tl(value) -> str:
    return f"{float(value or 0):,.0f} TL".replace(",", ".")


def open_vehicle(machine_id: int) -> None:
    st.session_state.selected_machine = str(machine_id)
    st.session_state.tab = "Araç detayı"


def component_label(component: str | None) -> str:
    if not component or component == "none":
        return "—"
    return f"Bileşen {component.removeprefix('comp')}"