import pandas as pd
import streamlit as st

from database.db_manager import init_db, list_maintenance_alerts, list_trips, list_vehicles
from utils.auth import logout_user, render_top_navbar
from utils.preprocessing import get_active_dataset_summary
from utils.twin_3d import render_vehicle_digital_twin
from utils.ui_3d import (
    FAVICON_PATH,
    inject_spatial_css,
    render_footer,
    render_hero_banner,
    render_kpi_deck,
)


st.set_page_config(
    page_title="Fleet Vehicle Telematics Analyzer",
    page_icon=FAVICON_PATH,
    layout="wide",
    initial_sidebar_state="collapsed",
)

init_db()
inject_spatial_css(show_sidebar=False)
current_user = render_top_navbar(active_page="portal")


def _route_for_role(role: str) -> None:
    if role == "owner":
        st.switch_page("pages/1_Owner_Dashboard.py")
    else:
        st.switch_page("pages/2_Driver_Dashboard.py")


vehicles = list_vehicles()
trips = list_trips()
open_alerts = list_maintenance_alerts(status="Open")

try:
    ds_summary = get_active_dataset_summary()
    telemetry_card_label = ds_summary["card_label"]
    telemetry_rows = ds_summary["rows_str"]
    telemetry_delta = ds_summary["delta_str"]
except Exception:
    telemetry_card_label = "Historical GPS Pings"
    telemetry_rows = "32,065"
    telemetry_delta = "25 Tracked Units • Vectorized"

# Pick showcase truck (prefer critical/active demo showcase matching blueprint reference)
showcase_vehicle = (
    next((v for v in vehicles if v["reg_no"] == "KA-51-EF-9012"), None)
    or (vehicles[0] if vehicles else {})
)
if showcase_vehicle and showcase_vehicle.get("engine_temp_c", 0) == 82.0:
    showcase_vehicle = dict(showcase_vehicle)
    showcase_vehicle["engine_temp_c"] = 88.0

render_hero_banner(
    title="Fleet Vehicle Telematics Analyzer",
    subtitle=(
        "Role-based holographic fleet command with SQLite persistence, "
        "3D Vehicle Digital Twin diagnostics, PyDeck orbital radar, and historical telematics intelligence."
    ),
    badge_text="CYBER-HOLOGRAPHIC FLEET OS v3.0",
)

if current_user:
    target_label = (
        "Open Owner Command Center"
        if current_user["role"] == "owner"
        else "Open Driver Cockpit"
    )
    st.markdown(
        f"""
        <div class="glass-section">
            <h3 style="margin:0 0 6px 0; color:#0F172A;">🟢 Active Session: {current_user['username']} ({current_user['role'].upper()})</h3>
            <p style="margin:0; color:#475569;">
                Your spatial workspace is ready. Launch your role-specific terminal below or use the sticky top navbar.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c_go, c_out, _ = st.columns([2, 1, 3])
    with c_go:
        if st.button(f"🚀 {target_label}", type="primary", use_container_width=True):
            _route_for_role(current_user["role"])
    with c_out:
        if st.button("⏻ Sign Out", use_container_width=True, key="main_signout"):
            logout_user()
            st.rerun()

# ---------------------------------------------------
# 3 KPI CARDS (MATCHING WIREFRAME LAYOUT)
# ---------------------------------------------------
fit_count = sum(1 for v in vehicles if v["overall_health"] == "Fit")
active_trips = sum(1 for t in trips if t["trip_status"] in ("Assigned", "In_Progress"))

render_kpi_deck(
    [
        {
            "label": "Total Vehicles",
            "value": str(len(vehicles)),
            "delta": f"{fit_count} Fit • {active_trips} Active Corridors",
            "accent": "#00F5D4",
            "status_dot": "#00F5D4",
            "spark": [1, 2, 2, 3, 3, max(len(vehicles), 1)],
        },
        {
            "label": telemetry_card_label,
            "value": telemetry_rows,
            "delta": telemetry_delta,
            "accent": "#38BDF8",
            "status_dot": "#38BDF8",
            "spark": [18, 22, 26, 29, 31, 32],
        },
        {
            "label": "Persistence Engine",
            "value": "SQLite3",
            "delta": f"{len(open_alerts)} Open Maint. Alerts",
            "accent": "#FF3B5C" if open_alerts else "#00F5D4",
            "status_dot": "#FF3B5C" if open_alerts else "#00F5D4",
            "spark": [0, 1, 1, 2, 1, len(open_alerts)],
        },
    ]
)

st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------
# FULL-WIDTH 3D VEHICLE DESIGN WITH DATA (ALL 10 FLEET UNITS)
# ---------------------------------------------------
hdr_col, sel_col = st.columns([0.62, 0.38], vertical_alignment="center")
with hdr_col:
    st.markdown(
        "<div style=\"font-family:'JetBrains Mono', monospace; font-size:0.84rem; "
        "letter-spacing:0.10em; color:#0284C7; font-weight:800; margin-bottom:4px;\">"
        "🚛 3D VEHICLE DESIGN WITH DATA // INTERACTIVE HOLOGRAM</div>",
        unsafe_allow_html=True,
    )
with sel_col:
    if vehicles:
        default_idx = next(
            (i for i, v in enumerate(vehicles) if v["reg_no"] == "KA-51-EF-9012"),
            0,
        )
        sel_idx = st.selectbox(
            "Select Fleet Unit (10 Types)",
            range(len(vehicles)),
            index=default_idx,
            format_func=lambda i: (
                f"{vehicles[i]['reg_no']} • {vehicles[i].get('vehicle_type', 'Truck')} "
                f"[{vehicles[i]['operational_status']} / {vehicles[i]['overall_health']}]"
            ),
            label_visibility="collapsed",
            key="landing_showcase_unit",
        )
        showcase_vehicle = dict(vehicles[sel_idx])

render_vehicle_digital_twin(
    showcase_vehicle,
    height=520,
    show_data_stream=True,
    title_prefix="3D VEHICLE DESIGN WITH DATA",
)

with st.expander(f"📊 Live Fleet Telemetry Matrix — All {len(vehicles)} Units & Vehicle Types", expanded=False):
    if vehicles:
        fleet_df = pd.DataFrame(vehicles)[
            [
                "reg_no",
                "vehicle_type",
                "model",
                "operational_status",
                "overall_health",
                "current_fuel_pct",
                "odometer_km",
                "engine_status",
                "engine_temp_c",
                "tire_status",
                "tire_psi",
                "brake_status",
                "battery_status",
                "assigned_driver",
            ]
        ]
        st.dataframe(fleet_df, use_container_width=True, hide_index=True)

# ---------------------------------------------------
# REFERENCE CYBER FOOTER (WITH CUSTOM PNG LOGO)
# ---------------------------------------------------
render_footer(gps_pings=telemetry_rows)
