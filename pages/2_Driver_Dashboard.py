from datetime import date, datetime

import pandas as pd
import streamlit as st

from database.db_manager import (
    get_active_trip_for_driver,
    get_driver_telemetry_summary,
    get_vehicle_by_id,
    list_maintenance_alerts,
    list_trips,
    report_vehicle_issue,
    update_trip_status,
)
from utils.auth import require_role
from utils.routing import compute_optimal_route
from utils.twin_3d import render_vehicle_digital_twin
from utils.ui_3d import (
    FAVICON_PATH,
    inject_spatial_css,
    render_footer,
    render_hero_banner,
    render_kpi_deck,
    render_readiness_shield,
    render_route_arc_3d,
    render_trip_progress_bar,
)


st.set_page_config(
    page_title="Driver Cockpit",
    page_icon=FAVICON_PATH,
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_spatial_css()
driver = require_role("driver")

assigned_vehicle = (
    get_vehicle_by_id(driver["assigned_vehicle_id"])
    if driver.get("assigned_vehicle_id")
    else None
)
active_trip = get_active_trip_for_driver(driver["id"])
telemetry_summary = get_driver_telemetry_summary(driver["id"])
driver_trips = list_trips(driver_id=driver["id"])

render_hero_banner(
    title=f"Driver Cockpit // Pilot {driver['username']}",
    subtitle=(
        f"License: {driver.get('license_no') or 'N/A'} ({driver.get('license_type') or 'N/A'}) "
        f"| Region: {driver.get('state', '')}, {driver.get('country', '')}"
    ),
    badge_text="DRIVER TERMINAL // TACTICAL HUD",
)

# ---------------------------------------------------
# HOLOGRAPHIC PRE-TRIP READINESS SHIELD
# ---------------------------------------------------
blockers = []
if driver["approval_status"] != "approved":
    blockers.append(
        f"Driver onboarding approval is '{driver['approval_status'].upper()}'. Owner verification required."
    )
if not assigned_vehicle:
    blockers.append("No fleet vehicle is currently assigned to your profile.")
elif assigned_vehicle["overall_health"] != "Fit":
    blockers.append(
        f"Assigned vehicle {assigned_vehicle['reg_no']} is marked UNFIT "
        f"(Engine: {assigned_vehicle['engine_status']}, Tires: {assigned_vehicle['tire_status']}, "
        f"Brakes: {assigned_vehicle['brake_status']})."
    )
if not active_trip:
    blockers.append("No active trip corridor has been dispatched to you yet.")

is_ready = len(blockers) == 0

if is_ready:
    render_readiness_shield(
        is_ready=True,
        headline=f"🟢 READY TO GO — {active_trip['origin_name']} → {active_trip['dest_name']}",
        summary=(
            f"Vehicle {assigned_vehicle['reg_no']} ({assigned_vehicle['model']}) cleared for dispatch "
            f"| Status: {active_trip['trip_status']}"
        ),
        details=[
            f"Optimal Shortest Path: {active_trip['shortest_distance_km']} km",
            f"Allocated Fuel Budget: {active_trip['estimated_fuel_l']} L (Tank at {assigned_vehicle['current_fuel_pct']}%)",
            f"Dispatch Briefing: {active_trip.get('dispatch_note') or 'Standard highway corridor'}",
        ],
    )

    tc1, tc2, _ = st.columns([1.2, 1.4, 2.4])
    with tc1:
        if active_trip["trip_status"] == "Assigned":
            if st.button("▶ Start Dispatched Trip", type="primary", use_container_width=True):
                update_trip_status(active_trip["id"], "In_Progress")
                st.success("Trip status updated to In_Progress!")
                st.rerun()
    with tc2:
        if st.button("✅ Mark Trip Completed", use_container_width=True):
            update_trip_status(
                active_trip["id"],
                "Completed",
                distance_travelled_km=active_trip["shortest_distance_km"],
                fuel_consumed_l=active_trip["estimated_fuel_l"],
            )
            st.success("Trip marked Completed and logged to fleet ledger!")
            st.rerun()
else:
    render_readiness_shield(
        is_ready=False,
        headline="🔴 NOT READY / HOLD — Dispatch Clearance Blocked",
        summary="Resolve all blockers below with Fleet Command before departing.",
        details=blockers,
    )

# ---------------------------------------------------
# DRIVER PROFILE & TELEMETRY KPI DECK (SPARKLINES)
# ---------------------------------------------------
expiry_str = driver.get("license_expiry") or ""
days_left_label = "N/A"
expiry_accent = "#00F5D4"
license_warning_msg = None
if expiry_str:
    try:
        exp_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
        days_left = (exp_date - date.today()).days
        if days_left < 0:
            days_left_label = f"EXPIRED ({abs(days_left)}d)"
            expiry_accent = "#FF0055"
            license_warning_msg = f"🚨 Driving License {driver.get('license_no')} EXPIRED {abs(days_left)} days ago! Renewal required."
        elif days_left < 30:
            days_left_label = f"⚠️ {days_left} days"
            expiry_accent = "#FFB703"
            license_warning_msg = f"⚠️ Driving License {driver.get('license_no')} expires in {days_left} days (<30 days). Schedule renewal."
        else:
            days_left_label = f"{days_left} days"
            expiry_accent = "#00F5D4"
    except ValueError:
        days_left_label = expiry_str

render_kpi_deck(
    [
        {
            "label": "Distance Travelled",
            "value": f"{telemetry_summary['total_distance_km']:,.1f} km",
            "delta": f"{telemetry_summary['total_trips']} Logged Trips",
            "accent": "#00F5D4",
            "status_dot": "#00F5D4",
            "spark": [120, 240, 349, 520, 718, max(telemetry_summary["total_distance_km"], 10)],
        },
        {
            "label": "Fuel Consumed",
            "value": f"{telemetry_summary['total_fuel_l']:,.1f} L",
            "delta": f"Efficiency: {telemetry_summary['fuel_efficiency_km_l']} km/L",
            "accent": "#0EA5E9",
            "status_dot": "#0EA5E9",
            "spark": [35, 68, 84, 140, 181, max(telemetry_summary["total_fuel_l"], 5)],
        },
        {
            "label": "Safety Score",
            "value": f"{driver.get('safety_score', 90.0):.1f}/100",
            "delta": f"Experience: {driver.get('experience_years', 0)} yrs",
            "accent": "#00F5D4",
            "status_dot": "#00F5D4",
            "spark": [88, 90, 91, 93, 94, float(driver.get("safety_score", 90.0))],
        },
        {
            "label": "License Countdown",
            "value": days_left_label,
            "delta": f"{driver.get('license_no') or 'N/A'} ({driver.get('license_type') or 'LMV'})",
            "accent": expiry_accent,
            "status_dot": expiry_accent,
            "spark": [10, 9, 8, 7, 6, 5],
        },
    ]
)

if license_warning_msg:
    st.warning(license_warning_msg)

st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------
# 60% / 40% SPLIT TACTICAL HUD (DRIVER COCKPIT)
# ---------------------------------------------------
left_hud, right_hud = st.columns([0.58, 0.42], gap="medium")

with left_hud:
    st.markdown(
        "<div style=\"font-family:'JetBrains Mono', monospace; font-size:0.80rem; "
        "letter-spacing:0.10em; color:#0284C7; font-weight:800; margin-bottom:6px;\">"
        "🧭 3D SHORTEST-PATH NAVIGATION & VEHICLE TWIN</div>",
        unsafe_allow_html=True,
    )
    if active_trip:
        route_info = compute_optimal_route(
            active_trip["origin_name"],
            active_trip["origin_lat"],
            active_trip["origin_lon"],
            active_trip["dest_name"],
            active_trip["dest_lat"],
            active_trip["dest_lon"],
        )
        render_route_arc_3d(
            origin_name=active_trip["origin_name"],
            origin_lat=active_trip["origin_lat"],
            origin_lon=active_trip["origin_lon"],
            dest_name=active_trip["dest_name"],
            dest_lat=active_trip["dest_lat"],
            dest_lon=active_trip["dest_lon"],
            waypoints=route_info["waypoints"],
            distance_km=active_trip["shortest_distance_km"],
            estimated_fuel_l=active_trip["estimated_fuel_l"],
            height=300,
        )
        trip_bar_payload = dict(active_trip)
        trip_bar_payload["driver_name"] = driver["username"]
        render_trip_progress_bar(trip_bar_payload)
    else:
        st.info(
            "No active route assigned. When the Owner dispatches a trip, "
            "your 3D optimal route arc will render here."
        )

    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
    if assigned_vehicle:
        render_vehicle_digital_twin(assigned_vehicle, height=390)
    else:
        st.info(
            "No vehicle assigned yet. Once approved and assigned a truck, "
            "its interactive 3D Digital Twin will appear here."
        )

with right_hud:
    st.markdown(
        "<div style=\"font-family:'JetBrains Mono', monospace; font-size:0.80rem; "
        "letter-spacing:0.10em; color:#0066FF; font-weight:800; margin-bottom:6px;\">"
        "🎛️ PILOT DIAGNOSTICS & ISSUE DOCK</div>",
        unsafe_allow_html=True,
    )
    drv_dock = st.segmented_control(
        "Pilot Dock",
        options=["Diagnostics", "Report Issue", "Trip Log"],
        default="Diagnostics",
        key="driver_control_dock",
        label_visibility="collapsed",
    )
    if not drv_dock:
        drv_dock = "Diagnostics"

    if drv_dock == "Diagnostics":
        if assigned_vehicle:
            d1, d2 = st.columns(2)
            d1.metric("Engine", assigned_vehicle["engine_status"], f"{assigned_vehicle['engine_temp_c']} °C")
            d2.metric("Tires", assigned_vehicle["tire_status"], f"{assigned_vehicle['tire_psi']} PSI")
            d3, d4 = st.columns(2)
            d3.metric("Brakes", assigned_vehicle["brake_status"], "ABS / Air")
            d4.metric("Battery", assigned_vehicle["battery_status"], f"Fuel {assigned_vehicle['current_fuel_pct']}%")

            st.markdown(
                f"""
                <div class="glass-section" style="margin-top:8px;">
                    <div><b>Assigned Unit:</b> {assigned_vehicle['reg_no']} — {assigned_vehicle['model']}</div>
                    <div><b>Odometer:</b> {assigned_vehicle['odometer_km']:,.1f} km &nbsp;|&nbsp;
                         <b>Status:</b> {assigned_vehicle['operational_status']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if assigned_vehicle.get("issue_report"):
                st.warning(f"📌 Open Alert: {assigned_vehicle['issue_report']}")

            veh_alerts = list_maintenance_alerts(vehicle_id=assigned_vehicle["id"])
            if veh_alerts:
                st.caption(f"Maintenance Alerts ({assigned_vehicle['reg_no']})")
                st.dataframe(
                    pd.DataFrame(veh_alerts)[["id", "issue_type", "description", "status"]],
                    use_container_width=True,
                    hide_index=True,
                )
        else:
            st.markdown(
                """
                <div class="glass-section">
                    <b>Pilot Profile Summary</b><br/>
                    • Name: {username}<br/>
                    • Email: {email}<br/>
                    • Phone: {phone}<br/>
                    • Location: {state}, {country}<br/>
                    • Approval: {approval}
                </div>
                """.format(
                    username=driver["username"],
                    email=driver["email"],
                    phone=driver.get("phone") or "N/A",
                    state=driver.get("state") or "N/A",
                    country=driver.get("country") or "N/A",
                    approval=driver["approval_status"].upper(),
                ),
                unsafe_allow_html=True,
            )

    elif drv_dock == "Report Issue":
        if assigned_vehicle:
            with st.form("driver_dock_issue_form"):
                subsys = st.selectbox("Affected Subsystem", ["Engine", "Tires", "Brakes", "Battery"])
                sev = st.selectbox("Severity Level", ["Warning", "Critical"], index=1)
                desc = st.text_area(
                    "Describe Issue",
                    placeholder="e.g. Rear brake air pressure drop detected.",
                )
                hold_veh = st.checkbox(
                    "Mark vehicle Unfit & place on Maintenance Hold",
                    value=True,
                )
                rep_submit = st.form_submit_button(
                    "📡 Transmit Issue Alert to Owner",
                    type="primary",
                    use_container_width=True,
                )

            if rep_submit:
                if not desc.strip():
                    st.error("Please enter an issue description before transmitting.")
                else:
                    report_vehicle_issue(
                        vehicle_id=assigned_vehicle["id"],
                        subsystem=subsys,
                        severity=sev,
                        issue_description=desc,
                        reported_by=driver["username"],
                        mark_unfit=hold_veh,
                        driver_id=driver["id"],
                    )
                    st.warning("Maintenance alert logged & transmitted to Owner Command Center!")
                    st.rerun()
        else:
            st.info("Issue reporting unlocks once a vehicle is assigned to your profile.")

    else:
        if driver_trips:
            st.dataframe(
                pd.DataFrame(driver_trips)[
                    [
                        "id",
                        "vehicle_reg_no",
                        "origin_name",
                        "dest_name",
                        "shortest_distance_km",
                        "trip_status",
                    ]
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No trips logged under your driver profile yet.")

render_footer()
