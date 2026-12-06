"""En son alarmların okunabilir özeti."""

from __future__ import annotations

import html
import streamlit as st

from dashboard.ui import LEVELS, format_tl


def alarm_count(alarms: list[dict]) -> int:
    """Sekme başlığında kullanılacak mevcut alarm sayısı."""
    return len(alarms)


def render(alarms: list[dict]) -> None:
    st.subheader("Alarmlar")
    if not alarms:
        st.info("Henüz alarm yok.")
        return

    for alarm in sorted(alarms, key=lambda a: (str(a.get("ts") or ""), a.get("id") or 0), reverse=True):
        level = alarm.get("level") if alarm.get("level") in LEVELS else "waiting"
        label = LEVELS[level]["label"]
        color = LEVELS[level]["color"]
        machine = html.escape(str(alarm.get("machine_id", "—")))
        component = str(alarm.get("component") or "")
        component_text = f"Bileşen {component[4:]} arızası bekleniyor" if component.startswith("comp") and component[4:].isdigit() else "Bileşen bilgisi yok"
        probability = 100 * float(alarm.get("failure_prob") or 0)
        when = html.escape(str(alarm.get("ts") or "—").replace("T", " ")[:16])
        with st.container(border=True):
            st.markdown(f'<span style="color:{color}">● {html.escape(label)}</span> · **Araç {machine}** · {component_text}, olasılık %{probability:.0f}', unsafe_allow_html=True)
            st.write(f"Öncelik: {alarm.get('priority_score', '—')} · Beklenen maliyet: {format_tl(alarm.get('expected_cost'))} · {when}")
