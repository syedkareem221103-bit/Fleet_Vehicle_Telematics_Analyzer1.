import plotly.express as px
import streamlit as st

from utils.analytics import detect_fuel_anomalies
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
    page_title="Fleet Overview",
    page_icon=FAVICON_PATH,
    layout="wide",
)

inject_spatial_css(show_sidebar=True)
render_top_navbar(active_page="overview", show_deploy_slot=True)

render_hero_banner(
    title="Historical Fleet Overview // Telemetry Observatory",
    subtitle=(
        "Comprehensive monitoring of historical or custom uploaded GPS telemetry, "
        "fuel spend, speeds, anomalies, and risk profiles."
    ),
    badge_text="TELEMETRY ANALYTICS // OVERVIEW",
)

df = render_telemetry_source_selector()

st.sidebar.header("⚙ Fleet & Cost Filters")
vehicle_list = sorted(df["Vehicle_ID"].unique())
selected_vehicle = st.sidebar.selectbox(
    "Select Vehicle",
    ["All Vehicles"] + vehicle_list,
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
    df[df["Vehicle_ID"] == selected_vehicle]
    if selected_vehicle != "All Vehicles"
    else df.copy()
)

total_vehicles = df["Vehicle_ID"].nunique()
total_distance = round(float(filtered_df["Distance_KM"].sum()), 2)
avg_speed = round(float(filtered_df["Speed_KMH"].mean()), 2)
fuel_used = round(float(filtered_df["fuel_consumption_rate"].sum()), 2)
fuel_spend = round(fuel_used * fuel_cost, 2)

anomalies = detect_fuel_anomalies(filtered_df, fuel_cost_per_l=fuel_cost)

render_kpi_deck(
    [
        {
            "label": "Tracked Vehicles",
            "value": str(total_vehicles),
            "delta": f"{len(filtered_df):,} Telemetry Pings",
            "accent": "#00F5D4",
        },
        {
            "label": "Distance (KM)",
            "value": f"{total_distance:,.2f}",
            "delta": selected_vehicle,
            "accent": "#7B2CBF",
        },
        {
            "label": "Total Fuel Spend",
            "value": f"{currency}{fuel_spend:,.0f}",
            "delta": f"{fuel_used:,.1f} L @ {currency}{fuel_cost:.1f}/L",
            "accent": "#FFB703",
        },
        {
            "label": "Fuel Spike Anomalies",
            "value": str(len(anomalies)),
            "delta": f"Avg Speed {avg_speed:.1f} KM/H",
            "accent": "#FF0055" if len(anomalies) else "#00F5D4",
        },
    ]
)

st.markdown("<br/>", unsafe_allow_html=True)

st.subheader("🗺 3D Fleet GPS Telemetry Distribution")
render_telemetry_columns_3d(
    filtered_df,
    value_col="fuel_consumption_rate",
    label="Fuel Consumption Rate",
    color_rgb=[123, 44, 191, 215],
)

c1, c2 = st.columns(2)
with c1:
    vehicle_counts = df["Vehicle_ID"].value_counts().reset_index()
    vehicle_counts.columns = ["Vehicle", "Records"]
    fig_vehicle = apply_plotly_cyber_theme(
        px.bar(vehicle_counts, x="Vehicle", y="Records", title="Telemetry Records per Vehicle")
    )
    st.plotly_chart(fig_vehicle, use_container_width=True)

with c2:
    distance_df = df.groupby("Vehicle_ID")["Distance_KM"].sum().reset_index()
    distance_fig = apply_plotly_cyber_theme(
        px.bar(
            distance_df,
            x="Vehicle_ID",
            y="Distance_KM",
            color="Distance_KM",
            title="Distance Travelled by Vehicle",
        )
    )
    st.plotly_chart(distance_fig, use_container_width=True)

st.subheader("🚨 Abnormal Fuel Spike Detection (IsolationForest)")
if not anomalies.empty:
    st.dataframe(anomalies.head(50), use_container_width=True, hide_index=True)
else:
    st.success("No abnormal fuel consumption spikes detected.")

st.subheader("🏆 Driver Performance Ranking")
driver_rank = (
    df.groupby("Vehicle_ID")
    .agg(
        Avg_Speed=("Speed_KMH", "mean"),
        Fuel_Usage=("fuel_consumption_rate", "sum"),
        Driver_Score=("driver_behavior_score", "mean"),
    )
    .reset_index()
    .sort_values("Driver_Score", ascending=False)
)
st.dataframe(driver_rank, use_container_width=True, hide_index=True)

if "risk_score" in df.columns:
    st.subheader("⚠ Risk Score Distribution")
    risk_fig = apply_plotly_cyber_theme(
        px.histogram(df, x="risk_score", nbins=30, title="Risk Score Distribution")
    )
    st.plotly_chart(risk_fig, use_container_width=True)
