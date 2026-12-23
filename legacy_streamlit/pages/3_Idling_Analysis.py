import numpy as np
import plotly.express as px
import streamlit as st

from utils.analytics import cluster_idling_hotspots, detect_fuel_anomalies
from utils.auth import render_top_navbar
from utils.preprocessing import render_telemetry_source_selector
from utils.ui_3d import (
    FAVICON_PATH,
    apply_plotly_cyber_theme,
    inject_spatial_css,
    render_hero_banner,
    render_kpi_deck,
    render_telemetry_columns_3d,
)


st.set_page_config(
    page_title="Idling Analysis",
    page_icon=FAVICON_PATH,
    layout="wide",
)

inject_spatial_css(show_sidebar=True)
render_top_navbar(active_page="idling", show_deploy_slot=True)

render_hero_banner(
    title="Fleet Idling Analysis // Fuel & Financial Loss Telemetry",
    subtitle=(
        "Distinguish short operational stops from excessive idling, cluster recurring hotspots, "
        "quantify financial waste, and flag fuel anomalies."
    ),
    badge_text="TELEMETRY ANALYTICS // IDLING & COST",
)

df = render_telemetry_source_selector()

st.sidebar.header("⚙️ Idling & Financial Controls")
vehicle = st.sidebar.selectbox(
    "Select Vehicle",
    ["All Vehicles"] + sorted(df["Vehicle_ID"].unique()),
)
idling_threshold = st.sidebar.slider(
    "Fuel Consumption Threshold",
    min_value=0.1,
    max_value=5.0,
    value=0.5,
    step=0.1,
)
speed_limit = st.sidebar.slider(
    "Idling Speed Limit (KM/H)",
    min_value=0,
    max_value=10,
    value=5,
)
currency = st.sidebar.selectbox("Currency Symbol", ["₹", "$"], index=0)
fuel_cost = st.sidebar.number_input(
    f"Fuel Cost per Liter ({currency})",
    min_value=1.0,
    max_value=500.0,
    value=95.0 if currency == "₹" else 3.80,
    step=1.0,
)

filtered_df = (
    df[df["Vehicle_ID"] == vehicle].copy()
    if vehicle != "All Vehicles"
    else df.copy()
)

filtered_df["Is_Idling"] = (
    (filtered_df["Speed_KMH"] <= speed_limit)
    & (filtered_df["fuel_consumption_rate"] > idling_threshold)
)
filtered_df["Idle_Minutes"] = np.where(
    filtered_df["Is_Idling"],
    np.where(filtered_df["Time_Delta_Minutes"] > 0, filtered_df["Time_Delta_Minutes"], 1.0),
    0.0,
)
filtered_df["Idle_Tier"] = np.where(
    ~filtered_df["Is_Idling"],
    "Moving",
    np.where(
        filtered_df["Idle_Minutes"] < 3.0,
        "Short Stop (<3 min)",
        np.where(
            filtered_df["Idle_Minutes"] <= 5.0,
            "Moderate Stop (3-5 min)",
            "Excessive Idling (>5 min)",
        ),
    ),
)
filtered_df["Fuel_Wasted"] = np.where(
    filtered_df["Is_Idling"],
    filtered_df["fuel_consumption_rate"],
    0.0,
)
filtered_df["Financial_Loss"] = (filtered_df["Fuel_Wasted"] * fuel_cost).round(2)

idle_locations = filtered_df[filtered_df["Is_Idling"]].copy()
total_idling_events = int(filtered_df["Is_Idling"].sum())
short_stops = int((filtered_df["Idle_Tier"] == "Short Stop (<3 min)").sum())
excessive_stops = int((filtered_df["Idle_Tier"] == "Excessive Idling (>5 min)").sum())
total_fuel_wasted = round(float(filtered_df["Fuel_Wasted"].sum()), 2)
total_financial_loss = round(total_fuel_wasted * fuel_cost, 2)

render_kpi_deck(
    [
        {
            "label": "Total Idling Events",
            "value": f"{total_idling_events:,}",
            "delta": f"Short (<3m): {short_stops} | Excessive (>5m): {excessive_stops}",
            "accent": "#FF0055",
        },
        {
            "label": "Fuel Wasted",
            "value": f"{total_fuel_wasted:,.2f} L",
            "delta": f"Speed ≤ {speed_limit} KM/H",
            "accent": "#FFB703",
        },
        {
            "label": "Financial Loss",
            "value": f"{currency}{total_financial_loss:,.2f}",
            "delta": f"@ {currency}{fuel_cost:.2f}/L",
            "accent": "#FF0055",
        },
        {
            "label": "Excessive Idling (>5m)",
            "value": f"{excessive_stops:,}",
            "delta": "Actionable Waste Events",
            "accent": "#7B2CBF",
        },
    ]
)

st.markdown("<br/>", unsafe_allow_html=True)

st.subheader("🗺️ 3D Idling Hotspots (PyDeck ColumnLayer)")
if len(idle_locations) > 0:
    render_telemetry_columns_3d(
        idle_locations,
        value_col="Fuel_Wasted",
        label="Fuel Wasted (L)",
        color_rgb=[255, 0, 85, 215],
    )
else:
    st.success("No idling locations detected under current thresholds.")

st.subheader("📍 Top Recurring Idling Hotspot Clusters (KMeans)")
hotspot_clusters = cluster_idling_hotspots(filtered_df, fuel_cost_per_l=fuel_cost, n_clusters=8)
if not hotspot_clusters.empty:
    hotspot_clusters = hotspot_clusters.rename(
        columns={"Financial_Loss": f"Financial_Loss ({currency})"}
    )
    st.dataframe(hotspot_clusters, use_container_width=True, hide_index=True)
else:
    st.info("No recurring idling clusters detected.")

st.subheader("⏱️ Stop Duration Breakdown (<3 min Operational vs >5 min Excessive)")
if len(idle_locations) > 0:
    tier_counts = (
        idle_locations.groupby("Idle_Tier")
        .agg(Events=("Is_Idling", "count"), Fuel_Wasted_L=("Fuel_Wasted", "sum"))
        .reset_index()
    )
    tier_counts[f"Financial_Loss ({currency})"] = (tier_counts["Fuel_Wasted_L"] * fuel_cost).round(2)
    tc1, tc2 = st.columns([1.1, 1.0])
    with tc1:
        st.dataframe(tier_counts, use_container_width=True, hide_index=True)
    with tc2:
        tier_fig = apply_plotly_cyber_theme(
            px.pie(
                tier_counts,
                names="Idle_Tier",
                values="Fuel_Wasted_L",
                title="Fuel Waste by Idling Duration Tier",
            )
        )
        st.plotly_chart(tier_fig, use_container_width=True)

st.subheader("🏆 Vehicle Fuel & Financial Waste Ranking")
ranking_df = (
    filtered_df.groupby("Vehicle_ID")
    .agg(
        Total_Fuel_Wasted=("Fuel_Wasted", "sum"),
        Financial_Loss=("Financial_Loss", "sum"),
        Total_Idling_Events=("Is_Idling", "sum"),
        Avg_Speed=("Speed_KMH", "mean"),
    )
    .reset_index()
    .sort_values("Total_Fuel_Wasted", ascending=False)
)
ranking_display = ranking_df.rename(columns={"Financial_Loss": f"Financial_Loss ({currency})"})
st.dataframe(ranking_display, use_container_width=True, hide_index=True)

c_bar, c_time = st.columns(2)
with c_bar:
    fuel_chart = apply_plotly_cyber_theme(
        px.bar(
            ranking_df,
            x="Vehicle_ID",
            y="Financial_Loss",
            color="Total_Fuel_Wasted",
            title=f"Financial Loss Due To Idling ({currency})",
        )
    )
    st.plotly_chart(fuel_chart, use_container_width=True)

with c_time:
    idle_time_fig = apply_plotly_cyber_theme(
        px.scatter(
            idle_locations,
            x="timestamp",
            y="fuel_consumption_rate",
            color="Idle_Tier",
            size="fuel_consumption_rate",
            title="Idling Events Over Time",
        )
    )
    st.plotly_chart(idle_time_fig, use_container_width=True)

st.subheader("🚨 Fuel Spike Anomaly Detection (IsolationForest)")
anomalies = detect_fuel_anomalies(filtered_df, fuel_cost_per_l=fuel_cost)
if not anomalies.empty:
    st.warning(
        f"Detected **{len(anomalies)}** abnormal fuel spikes "
        f"(Estimated Impact: **{currency}{anomalies['Est_Financial_Impact'].sum():,.2f}**)."
    )
    st.dataframe(anomalies.head(50), use_container_width=True, hide_index=True)
else:
    st.success("No abnormal fuel spikes flagged by IsolationForest.")
