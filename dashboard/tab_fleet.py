from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from dashboard import fleet_table
from dashboard.ui import LEVELS, REQUIRED_HISTORY, component_label, format_tl, history_count, open_vehicle


def _kpi(column, icon: str, label: str, value, note: str) -> None:
    with column.container(border=True):
        st.metric(f"{icon} {label}", value)
        st.caption(note)


def _status_bar(counts: dict[str, int]) -> None:
    rows = [
        {"durum": LEVELS[key]["label"], "adet": count, "sira": order}
        for order, (key, count) in enumerate(counts.items())
        if count > 0
    ]
    if not rows:
        return
    scale = alt.Scale(
        domain=[LEVELS[key]["label"] for key in counts],
        range=[LEVELS[key]["color"] for key in counts],
    )
    chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_bar(size=16, cornerRadius=4)
        .encode(
            x=alt.X("adet:Q", stack="zero", axis=None),
            color=alt.Color("durum:N", scale=scale, legend=None),
            order=alt.Order("sira:Q"),
            tooltip=["durum:N", "adet:Q"],
        )
        .properties(height=30)
    )
    with st.container(border=True):
        st.markdown("**Filo durumu**")
        st.altair_chart(chart)
        st.markdown(" · ".join(
            f":{LEVELS[key]['badge']}[●] {LEVELS[key]['label']} **{count}**"
            for key, count in counts.items()
        ))


def _attention_cards(ready: list[dict]) -> None:
    st.subheader("Dikkat gerektiren araçlar")
    st.caption("Öncelik, arıza olasılığı ile onarım ve çekici maliyetinin birlikte değerlendirilmesiyle hesaplanır.")
    attention = sorted(
        (v for v in ready if v.get("level") in ("red", "yellow")),
        key=lambda v: v.get("priority_score") or 0,
        reverse=True,
    )[:3]
    if not attention:
        st.success("Şu an dikkat gerektiren araç yok.")
        return
    columns = st.columns(3)
    for rank, (column, vehicle) in enumerate(zip(columns, attention), start=1):
        level = LEVELS[vehicle["level"]]
        machine_id = vehicle.get("machine_id")
        prob = float(vehicle.get("failure_prob") or 0)
        with column.container(border=True):
            st.markdown(f"**Öncelik sırası {rank}** · :{level['badge']}[{level['label']}]")
            st.markdown(f"### Araç {machine_id}")
            st.caption(f"{component_label(vehicle.get('component'))} arızası bekleniyor")
            st.markdown(
                f"Olasılık **%{prob * 100:.0f}** · Öncelik **{vehicle.get('priority_score', 0)}** · "
                f"Beklenen maliyet **{format_tl(vehicle.get('expected_cost'))}**"
            )
            st.button(
                "Aracı incele",
                key=f"incele-{machine_id}",
                on_click=open_vehicle,
                args=(machine_id,),
                type="primary",
            )


def render(vehicles: list[dict]) -> None:
    ready = [v for v in vehicles if history_count(v) == REQUIRED_HISTORY]
    counts = {
        "red": sum(v.get("level") == "red" for v in ready),
        "yellow": sum(v.get("level") == "yellow" for v in ready),
        "green": sum(v.get("level") == "green" for v in ready),
        "waiting": len(vehicles) - len(ready),
    }
    total_cost = sum(float(v.get("expected_cost") or 0) for v in ready)

    metrics = st.columns(4)
    _kpi(metrics[0], ":material/local_shipping:", "Toplam araç", len(vehicles),
         f"{len(ready)} izleniyor · {counts['waiting']} veri bekleniyor")
    _kpi(metrics[1], ":material/warning:", "Kritik", counts["red"], "Bakıma alınmalı")
    _kpi(metrics[2], ":material/visibility:", "Uyarı", counts["yellow"], "Yakından izlenmeli")
    _kpi(metrics[3], ":material/payments:", "Toplam beklenen maliyet", format_tl(total_cost),
         "Tahmini hazır araçlar")

    _status_bar(counts)
    _attention_cards(ready)
    fleet_table.render(vehicles)