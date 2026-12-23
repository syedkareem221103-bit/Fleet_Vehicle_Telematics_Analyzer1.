import numpy as np
import plotly.express as px
import streamlit as st

from utils.analytics import compute_route_detour_ratios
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
    page_title="Route Efficiency Analysis",
    page_icon=FAVICON_PATH,
    layout="wide",
)

inject_spatial_css(show_sidebar=True)
render_top_navbar(active_page="routes", show_deploy_slot=True)

render_hero_banner(
    title="Route Efficiency & Detour Analytics // Spatial Corridors",
    subtitle=(
        "Analyze route performance, Actual-vs-Straight-Line Detour Ratios, "
        "route deviations, and financial detour losses."
    ),
    badge_text="TELEMETRY ANALYTICS // ROUTING & DETOUR",
)

df = render_telemetry_source_selector()

st.sidebar.header("⚙️ Route & Cost Controls")
vehicle = st.sidebar.selectbox(
    "Select Vehicle",
    ["All Vehicles"] + sorted(df["Vehicle_ID"].unique()),
)
deviation_threshold = st.sidebar.slider(
    "Route Deviation Threshold (KM)",
    min_value=1,
    max_value=50,
    value=10,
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

route_summary = (
    filtered_df.groupby("Vehicle_ID")
    .agg(
        Total_Distance=("Distance_KM", "sum"),
        Avg_Speed=("Speed_KMH", "mean"),
        Fuel_Used=("fuel_consumption_rate", "sum"),
    )
    .reset_index()
)

route_summary["Route_Efficiency"] = (
    (route_summary["Total_Distance"] / (route_summary["Fuel_Used"] + 1)) * 100.0
).round(2)
route_summary["Fuel_Spend"] = (route_summary["Fuel_Used"] * fuel_cost).round(2)

average_distance = route_summary["Total_Distance"].mean()
route_summary["Route_Deviation"] = np.where(
    route_summary["Total_Distance"] > (average_distance + deviation_threshold),
    "High",
    "Normal",
)

detour_df = compute_route_detour_ratios(filtered_df, fuel_cost_per_l=fuel_cost)
avg_detour = round(float(detour_df["Detour_Ratio"].mean()), 2) if not detour_df.empty else 1.0
detour_cost_total = round(float(detour_df["Detour_Fuel_Cost"].sum()), 2) if not detour_df.empty else 0.0

total_distance = round(float(filtered_df["Distance_KM"].sum()), 2)
avg_speed = round(float(filtered_df["Speed_KMH"].mean()), 2)
fuel_used = round(float(filtered_df["fuel_consumption_rate"].sum()), 2)
avg_efficiency = round(float(route_summary["Route_Efficiency"].mean()), 2)

render_kpi_deck(
    [
        {
            "label": "Total Distance",
            "value": f"{total_distance:,.2f} KM",
            "delta": vehicle,
            "accent": "#00F5D4",
        },
        {
            "label": "Avg Detour Ratio",
            "value": f"{avg_detour:.2f}x",
            "delta": "Actual / Straight-Line",
            "accent": "#7B2CBF",
        },
        {
            "label": "Est. Detour Cost",
            "value": f"{currency}{detour_cost_total:,.0f}",
            "delta": f"@ {currency}{fuel_cost:.2f}/L",
            "accent": "#FF0055",
        },
        {
            "label": "Avg Efficiency",
            "value": f"{avg_efficiency}",
            "delta": f"Avg Speed {avg_speed:.1f} KM/H",
            "accent": "#FFB703",
        },
    ]
)

st.markdown("<br/>", unsafe_allow_html=True)

st.subheader("🗺️ 3D Fleet Route Density (PyDeck)")
render_telemetry_columns_3d(
    filtered_df,
    value_col="Distance_KM",
    label="Segment Distance (KM)",
    color_rgb=[0, 245, 212, 210],
)

st.subheader("📐 Route Detour Ratio Analysis (Actual Distance / Straight-Line Distance)")
if not detour_df.empty:
    st.dataframe(
        detour_df.rename(columns={"Detour_Fuel_Cost": f"Detour_Fuel_Cost ({currency})"}),
        use_container_width=True,
        hide_index=True,
    )

st.subheader("🏆 Distance Travelled Ranking")
distance_rank = route_summary.sort_values("Total_Distance", ascending=False)
st.dataframe(
    distance_rank.rename(columns={"Fuel_Spend": f"Fuel_Spend ({currency})"}),
    use_container_width=True,
    hide_index=True,
)

c1, c2 = st.columns(2)
with c1:
    fig1 = apply_plotly_cyber_theme(
        px.bar(
            route_summary,
            x="Vehicle_ID",
            y="Route_Efficiency",
            color="Route_Efficiency",
            title="Vehicle Route Efficiency",
        )
    )
    st.plotly_chart(fig1, use_container_width=True)
with c2:
    fig2 = apply_plotly_cyber_theme(
        px.bar(
            route_summary,
            x="Vehicle_ID",
            y="Total_Distance",
            color="Total_Distance",
            title="Distance Covered by Vehicle",
        )
    )
    st.plotly_chart(fig2, use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    fig5 = apply_plotly_cyber_theme(
        px.scatter(
            route_summary,
            x="Fuel_Used",
            y="Total_Distance",
            size="Route_Efficiency",
            color="Route_Efficiency",
            hover_name="Vehicle_ID",
            title="Fuel vs Distance",
        )
    )
    st.plotly_chart(fig5, use_container_width=True)
with c4:
    fig6 = apply_plotly_cyber_theme(
        px.pie(
            route_summary.head(10),
            names="Vehicle_ID",
            values="Route_Efficiency",
            title="Top 10 Route Efficiency Share",
        )
    )
    st.plotly_chart(fig6, use_container_width=True)

st.subheader("🚨 Route Deviation Detection")
deviation_df = route_summary[route_summary["Route_Deviation"] == "High"]
if len(deviation_df) > 0:
    st.dataframe(deviation_df, use_container_width=True, hide_index=True)
else:
    st.success("No route anomalies detected.")

st.subheader("📅 Route Activity Timeline")
timeline = (
    filtered_df.groupby(filtered_df["timestamp"].dt.date)["Distance_KM"]
    .sum()
    .reset_index()
)
timeline.columns = ["Date", "Distance_KM"]
fig7 = apply_plotly_cyber_theme(
    px.line(timeline, x="Date", y="Distance_KM", markers=True, title="Daily Fleet Distance")
)
st.plotly_chart(fig7, use_container_width=True)

if len(route_summary) > 0:
    top_vehicle = route_summary.sort_values("Route_Efficiency", ascending=False).iloc[0]
    bottom_vehicle = route_summary.sort_values("Route_Efficiency", ascending=True).iloc[0]
    lc1, lc2 = st.columns(2)
    with lc1:
        st.success(
            f"🏆 Best Route: {top_vehicle['Vehicle_ID']} — Efficiency {top_vehicle['Route_Efficiency']:.2f}"
        )
    with lc2:
        st.error(
            f"🚨 Lowest Efficiency: {bottom_vehicle['Vehicle_ID']} — Efficiency {bottom_vehicle['Route_Efficiency']:.2f}"
        )
