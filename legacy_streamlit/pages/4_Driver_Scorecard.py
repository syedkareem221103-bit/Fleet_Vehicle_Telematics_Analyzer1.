import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import render_top_navbar
from utils.preprocessing import render_telemetry_source_selector
from utils.ui_3d import (
    FAVICON_PATH,
    apply_plotly_cyber_theme,
    inject_spatial_css,
    render_hero_banner,
    render_kpi_deck,
)


st.set_page_config(
    page_title="Driver Scorecard",
    page_icon=FAVICON_PATH,
    layout="wide",
)

inject_spatial_css(show_sidebar=True)
render_top_navbar(active_page="scorecard", show_deploy_slot=True)

render_hero_banner(
    title="Driver Performance Scorecard // Safety & Eco-Driving Index",
    subtitle="Analyze driver efficiency, safety ratings, fuel economy, and financial spend rankings.",
    badge_text="TELEMETRY ANALYTICS // SCORECARD",
)

df = render_telemetry_source_selector()

st.sidebar.header("⚙ Driver & Cost Controls")
currency = st.sidebar.selectbox("Currency Symbol", ["₹", "$"], index=0)
fuel_cost = st.sidebar.number_input(
    f"Fuel Cost per Liter ({currency})",
    min_value=1.0,
    max_value=500.0,
    value=95.0 if currency == "₹" else 3.80,
    step=1.0,
)

driver_df = (
    df.groupby("Vehicle_ID")
    .agg(
        Total_Distance=("Distance_KM", "sum"),
        Avg_Speed=("Speed_KMH", "mean"),
        Fuel_Usage=("fuel_consumption_rate", "sum"),
        Behavior_Raw=("driver_behavior_score", "mean"),
        Risk_Raw=("risk_score", "mean"),
    )
    .reset_index()
)

max_speed = driver_df["Avg_Speed"].max() or 1.0
max_fuel = driver_df["Fuel_Usage"].max() or 1.0
max_risk = driver_df["Risk_Raw"].max() or 1.0

driver_df["Driver_Behavior"] = (driver_df["Avg_Speed"] / max_speed) * 100.0
driver_df["Risk_Score"] = (driver_df["Fuel_Usage"] / max_fuel) * 100.0
driver_df["Fuel_Efficiency_Score"] = 100.0 - (driver_df["Fuel_Usage"] / max_fuel) * 100.0
driver_df["Safety_Score"] = 100.0 - (driver_df["Risk_Raw"] / max_risk) * 100.0
driver_df["Fuel_Spend"] = (driver_df["Fuel_Usage"] * fuel_cost).round(2)

driver_df["Performance_Score"] = (
    driver_df["Driver_Behavior"] * 0.40
    + driver_df["Fuel_Efficiency_Score"] * 0.30
    + driver_df["Safety_Score"] * 0.30
).round(2)

driver_df["Rank"] = (
    driver_df["Performance_Score"]
    .rank(ascending=False, method="dense")
    .astype(int)
)
driver_df = driver_df.sort_values("Performance_Score", ascending=False).reset_index(drop=True)

selected_driver = st.sidebar.selectbox(
    "Choose Driver / Vehicle",
    ["All Drivers"] + list(driver_df["Vehicle_ID"]),
)

best_driver = driver_df.iloc[0]
avg_score = round(float(driver_df["Performance_Score"].mean()), 2)
avg_safety = round(float(driver_df["Safety_Score"].mean()), 2)
avg_fuel_efficiency = round(float(driver_df["Fuel_Efficiency_Score"].mean()), 2)

render_kpi_deck(
    [
        {
            "label": "Top Performer",
            "value": str(best_driver["Vehicle_ID"]),
            "delta": f"Score: {best_driver['Performance_Score']:.1f}",
            "accent": "#00F5D4",
        },
        {
            "label": "Avg Performance",
            "value": f"{avg_score}",
            "delta": f"{len(driver_df)} Drivers Evaluated",
            "accent": "#7B2CBF",
        },
        {
            "label": "Avg Safety Score",
            "value": f"{avg_safety}",
            "delta": "Fleet Risk Adjusted",
            "accent": "#00F5D4",
        },
        {
            "label": "Avg Fuel Efficiency",
            "value": f"{avg_fuel_efficiency}",
            "delta": f"Total Spend {currency}{driver_df['Fuel_Spend'].sum():,.0f}",
            "accent": "#FFB703",
        },
    ]
)

st.markdown("<br/>", unsafe_allow_html=True)

display_df = (
    driver_df[driver_df["Vehicle_ID"] == selected_driver]
    if selected_driver != "All Drivers"
    else driver_df
)

st.subheader("🏆 Driver Leaderboard")
st.dataframe(
    display_df[
        [
            "Rank",
            "Vehicle_ID",
            "Performance_Score",
            "Safety_Score",
            "Fuel_Efficiency_Score",
            "Driver_Behavior",
            "Fuel_Spend",
        ]
    ].rename(columns={"Fuel_Spend": f"Fuel_Spend ({currency})"}),
    use_container_width=True,
    hide_index=True,
)

c1, c2 = st.columns(2)
with c1:
    fig1 = apply_plotly_cyber_theme(
        px.bar(
            driver_df,
            x="Vehicle_ID",
            y="Performance_Score",
            color="Performance_Score",
            text="Rank",
            title="Driver Performance Scores",
        )
    )
    st.plotly_chart(fig1, use_container_width=True)

with c2:
    fig2 = apply_plotly_cyber_theme(
        px.bar(
            driver_df,
            x="Vehicle_ID",
            y="Safety_Score",
            color="Safety_Score",
            title="Safety Score Analysis",
        )
    )
    st.plotly_chart(fig2, use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    fig3 = apply_plotly_cyber_theme(
        px.bar(
            driver_df,
            x="Vehicle_ID",
            y="Fuel_Efficiency_Score",
            color="Fuel_Efficiency_Score",
            title="Fuel Efficiency Ranking",
        )
    )
    st.plotly_chart(fig3, use_container_width=True)

with c4:
    fig5 = apply_plotly_cyber_theme(
        px.scatter(
            driver_df,
            x="Fuel_Usage",
            y="Safety_Score",
            size="Performance_Score",
            color="Performance_Score",
            hover_name="Vehicle_ID",
            title="Fuel Usage vs Safety",
        )
    )
    st.plotly_chart(fig5, use_container_width=True)

st.subheader("🎯 Driver Radar Comparison")
compare_driver = st.selectbox("Compare Driver", driver_df["Vehicle_ID"])
compare_data = driver_df[driver_df["Vehicle_ID"] == compare_driver].iloc[0]

radar_df = pd.DataFrame(
    {
        "Metric": ["Performance", "Safety", "Fuel Efficiency", "Behavior"],
        "Score": [
            compare_data["Performance_Score"],
            compare_data["Safety_Score"],
            compare_data["Fuel_Efficiency_Score"],
            compare_data["Driver_Behavior"],
        ],
    }
)
fig6 = apply_plotly_cyber_theme(
    px.line_polar(
        radar_df,
        r="Score",
        theta="Metric",
        line_close=True,
        title=f"Performance Radar — {compare_driver}",
    )
)
st.plotly_chart(fig6, use_container_width=True)

col_top, col_bot = st.columns(2)
with col_top:
    st.subheader("🥇 Top 10 Drivers")
    st.dataframe(
        driver_df.head(10)[["Rank", "Vehicle_ID", "Performance_Score", "Safety_Score"]],
        use_container_width=True,
        hide_index=True,
    )
with col_bot:
    st.subheader("🚨 Drivers Requiring Attention")
    st.dataframe(
        driver_df.tail(5)[["Rank", "Vehicle_ID", "Performance_Score", "Risk_Score"]],
        use_container_width=True,
        hide_index=True,
    )

worst_driver = driver_df.iloc[-1]
st.success(
    f"🏆 Best Driver: {best_driver['Vehicle_ID']} | "
    f"Performance: {best_driver['Performance_Score']:.2f} | Safety: {best_driver['Safety_Score']:.2f}"
)
st.error(
    f"🚨 Driver Requiring Coaching: {worst_driver['Vehicle_ID']} | "
    f"Performance: {worst_driver['Performance_Score']:.2f} | Risk: {worst_driver['Risk_Score']:.2f}"
)
