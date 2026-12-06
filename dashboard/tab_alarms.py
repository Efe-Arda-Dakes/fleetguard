from __future__ import annotations

import pandas as pd
import streamlit as st


def render(alarms: list[dict]) -> None:
    st.subheader("Son alarmlar")
    if alarms:
        st.dataframe(pd.DataFrame(alarms), width="stretch", hide_index=True)
    else:
        st.caption("Sarı veya kırmızı alarm yok.")