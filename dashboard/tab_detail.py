"""Seçilen aracın sağlık durumu ve son 24 saatlik sensör ölçümleri."""

import altair as alt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common.sensor_stats import SENSOR_STATS
from dashboard import api_client
from dashboard.ui import LEVELS, REQUIRED_HISTORY, component_label, format_tl, history_count


SENSORS = {
    "volt": "Voltaj",
    "rotate": "Dönüş hızı",
    "pressure": "Basınç",
    "vibration": "Titreşim",
}


def _prediction(vehicle: dict) -> None:
    # Göstergenin rengi sağlık puanına, başlıktaki rozet API seviyesine bağlıdır.
    score = vehicle["health_score"]
    if score < 30:
        level = "red"
    elif score < 70:
        level = "yellow"
    else:
        level = "green"

    color = LEVELS[level]["color"]
    gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"font": {"color": color, "size": 40}},
        gauge={
            "axis": {"range": [0, 100], "tickvals": [0, 30, 70, 100]},
            "bar": {"color": color, "thickness": 1},
            "borderwidth": 0,
            "bgcolor": st.get_option("theme.secondaryBackgroundColor"),
        },
    ))
    gauge.update_layout(height=177, margin=dict(l=44, r=44, t=22, b=12))

    health, cards = st.columns([1, 2], vertical_alignment="center")
    with health.container(border=True):
        st.markdown("**Sağlık puanı**")
        st.plotly_chart(gauge, config={"displayModeBar": False})
    with cards:
        left, right = st.columns(2)
        left.metric("Beklenen arıza", component_label(vehicle["component"]), border=True)
        right.metric("Arıza olasılığı · 24 saat", f"%{100 * vehicle['failure_prob']:.0f}", border=True)
        left.metric("Öncelik", vehicle["priority_score"], border=True)
        right.metric("Beklenen maliyet", format_tl(vehicle["expected_cost"]), border=True)


def _number(value: float) -> str:
    return f"{value:.2f}".replace(".", ",")


def _sensor_chart(history: pd.DataFrame, sensor: str) -> None:
    with st.container(horizontal=True, vertical_alignment="center"):
        st.markdown(f"**{SENSORS[sensor]}**", width="content")
        st.caption(sensor)

    if sensor not in history or history[sensor].isna().all():
        st.caption("Sensör verisi yok.")
        return

    # Bant bütün araçlarda aynı eğitim ortalamasına dayanır.
    mean = SENSOR_STATS[sensor]["mean"]
    spread = 2 * SENSOR_STATS[sensor]["std"]
    lower, upper = mean - spread, mean + spread
    last = history[sensor].iloc[-1]
    latest = _number(last) if pd.notna(last) else "—"
    st.markdown(f"Son **{latest}** · Ortalama {_number(mean)} · Aralık {_number(lower)}–{_number(upper)}")

    data = history[["datetime", sensor]].assign(lower=lower, upper=upper)
    base = alt.Chart(data).encode(
        x=alt.X("datetime:T", title=None, axis=alt.Axis(format="%H:%M", tickCount=5)),
    )
    band = base.mark_area(color=LEVELS["green"]["color"], opacity=0.16).encode(
        y=alt.Y("lower:Q", title=None, scale=alt.Scale(zero=False)),
        y2="upper:Q",
    )
    readings = base.encode(
        y=alt.Y(f"{sensor}:Q", title=None, scale=alt.Scale(zero=False)),
        tooltip=[
            alt.Tooltip("datetime:T", title="Ölçüm zamanı", format="%d.%m.%Y %H:%M"),
            alt.Tooltip(f"{sensor}:Q", title=SENSORS[sensor], format=".2f"),
        ],
    )
    # Tek ölçüm varsa da nokta görünür. Bant dışındaki noktaları belirginleştir.
    line_color = st.get_option("theme.primaryColor") or LEVELS["waiting"]["color"]
    line = readings.mark_line(color=line_color, strokeWidth=2.5)
    outside = (alt.datum[sensor] < lower) | (alt.datum[sensor] > upper)
    points = readings.mark_circle(size=42, opacity=1).encode(
        color=alt.condition(outside, alt.value(LEVELS["yellow"]["color"]), alt.value(line_color))
    )
    st.altair_chart((band + line + points).properties(height=165))


def render(vehicles: list[dict], api_base_url: str) -> None:
    if not vehicles:
        st.info("Henüz araç verisi yok.")
        return

    choices = {str(v["machine_id"]): v for v in vehicles if v.get("machine_id") is not None}
    if not choices:
        st.warning("API yanıtında makine kimliği bulunamadı.")
        return

    # Filo'dan gelen seçimi koru. Doğrudan bu sekme açılırsa araç 52'yi öner.
    ids = sorted(choices, key=int)
    if st.session_state.get("selected_machine") not in choices:
        st.session_state.selected_machine = "52" if "52" in choices else ids[0]

    title, picker = st.columns([3, 1], vertical_alignment="center")
    selected = picker.selectbox("Araç seç", ids, key="selected_machine")
    vehicle = choices[selected]
    count = history_count(vehicle)
    level = vehicle.get("level") if count == REQUIRED_HISTORY else "waiting"
    status = LEVELS.get(level, LEVELS["waiting"])
    with title.container(horizontal=True, vertical_alignment="center"):
        st.subheader(f"Araç {selected}", width="content")
        st.badge(status["label"], color=status["badge"])

    if count is None:
        st.warning("Bu araç için veri durumu bilinmiyor. API sürümünü kontrol edin.")
    elif count < REQUIRED_HISTORY:
        st.info(f"Veri bekleniyor ({count}/{REQUIRED_HISTORY}). Tahmin için 24 kesintisiz saatlik kayıt gerekli.")
    else:
        _prediction(vehicle)

    history, error = api_client.get_history(int(selected), api_base_url)
    if error:
        st.warning(error)
        return
    if not history:
        st.info("Bu araç için henüz sensör verisi yok.")
        return

    # Son 24 saati göster. Eksik saatlerde çizgiyi kesmek için boş satır bırak.
    frame = pd.DataFrame(history)
    frame["datetime"] = pd.to_datetime(frame["datetime"])
    frame = frame.set_index("datetime").sort_index()
    hours = pd.date_range(end=frame.index.max(), periods=REQUIRED_HISTORY, freq="h", name="datetime")
    frame = frame.reindex(hours).reset_index()

    st.subheader("Sensör geçmişi · Son 24 saat")
    st.markdown("Yeşil bant normal aralığı (ortalama ± 2 standart sapma), sarı noktalar bant dışındaki ölçümleri gösterir.")
    columns = st.columns(2)
    for index, sensor in enumerate(SENSORS):
        with columns[index % 2].container(border=True):
            _sensor_chart(frame, sensor)
