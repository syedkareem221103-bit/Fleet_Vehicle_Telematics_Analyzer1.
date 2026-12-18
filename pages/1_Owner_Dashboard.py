import html
import pandas as pd
import streamlit as st

from database.db_manager import (
    assign_vehicle_to_driver,
    create_vehicle,
    dispatch_trip,
    list_drivers,
    list_maintenance_alerts,
    list_trips,
    list_vehicles,
    resolve_maintenance_alert,
    update_driver_approval,
    update_trip_status,
    update_vehicle_health,
)
from utils.auth import require_role
from utils.routing import INDIAN_CITIES, compute_optimal_route
from utils.twin_3d import render_vehicle_digital_twin
from utils.ui_3d import (
    FAVICON_PATH,
    inject_spatial_css,
    render_fleet_radar_3d,
    render_footer,
    render_hero_banner,
    render_kpi_deck,
    render_route_arc_3d,
    render_trip_progress_bar,
)


st.set_page_config(
    page_title="Owner Command Center",
    page_icon=FAVICON_PATH,
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_spatial_css()
owner = require_role("owner")

if "owner_control_dock" not in st.session_state:
    st.session_state["owner_control_dock"] = "3D Digital Twin"

render_hero_banner(
    title="Owner Command Center // Tactical Glass HUD",
    subtitle=(
        f"Commander: {owner['username']} | Live 3D Fleet Radar, 3D Vehicle Digital Twin Diagnostics, "
        "Driver Verification, and Dijkstra Corridor Dispatch."
    ),
    badge_text="OWNER CLEARANCE // TACTICAL HUD",
)

vehicles = list_vehicles()
drivers = list_drivers()
trips = list_trips()
all_alerts = list_maintenance_alerts()
open_alerts = [a for a in all_alerts if a["status"] == "Open"]

total_vehicles = len(vehicles)
active_count = sum(1 for v in vehicles if v["operational_status"] == "Active")
idle_count = sum(1 for v in vehicles if v["operational_status"] == "Idle")
maint_count = sum(1 for v in vehicles if v["operational_status"] == "Maintenance")
pending_drivers = [d for d in drivers if d["approval_status"] == "pending"]

# ---------------------------------------------------
# 6 TACTICAL KPI CARDS WITH STATUS DOTS & SPARKLINES
# ---------------------------------------------------
render_kpi_deck(
    [
        {
            "label": "Total Vehicles",
            "value": str(total_vehicles),
            "delta": f"{sum(1 for v in vehicles if v['overall_health'] == 'Fit')} Fit Units",
            "accent": "#00F5D4",
            "status_dot": "#00F5D4",
            "spark": [2, 2, 3, 3, 3, max(total_vehicles, 1)],
        },
        {
            "label": "Active On-Route",
            "value": str(active_count),
            "delta": "Live Corridor Transit",
            "accent": "#00F5D4",
            "status_dot": "#00F5D4" if active_count else "#94A3B8",
            "spark": [0, 1, 1, 2, 1, active_count],
        },
        {
            "label": "Idle / Standby",
            "value": str(idle_count),
            "delta": "Ready for Dispatch",
            "accent": "#FFB703",
            "status_dot": "#FFB703",
            "spark": [2, 1, 2, 1, 2, idle_count],
        },
        {
            "label": "Maintenance",
            "value": str(maint_count),
            "delta": "Yard Hold",
            "accent": "#FF0055" if maint_count else "#00F5D4",
            "status_dot": "#FF0055" if maint_count else "#00F5D4",
            "spark": [0, 0, 1, 1, 1, maint_count],
        },
        {
            "label": "Pending Drivers",
            "value": str(len(pending_drivers)),
            "delta": "Verification Queue",
            "accent": "#0EA5E9",
            "status_dot": "#FFB703" if pending_drivers else "#00F5D4",
            "spark": [0, 1, 1, 2, 1, len(pending_drivers)],
        },
        {
            "label": "Open Alerts",
            "value": str(len(open_alerts)),
            "delta": f"{len(all_alerts)} Total Logged",
            "accent": "#FF0055" if open_alerts else "#00F5D4",
            "status_dot": "#FF0055" if open_alerts else "#00F5D4",
            "spark": [0, 1, 2, 1, 1, len(open_alerts)],
        },
    ]
)

# ---------------------------------------------------
# ACTIONABLE CRITICAL ALERT BANNER (INLINE ACTIONS)
# ---------------------------------------------------
if open_alerts:
    st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
    for al in open_alerts[:3]:
        ab_col, btn_inspect_col, btn_resolve_col = st.columns([0.66, 0.17, 0.17], gap="small")
        with ab_col:
            st.markdown(
                f"""
                <div class="tactical-alert-bar">
                    <div style="font-family:'JetBrains Mono', monospace; font-size:0.78rem; color:#E11D48; font-weight:800;">
                        🚨 CRITICAL MAINTENANCE ALERT #{al['id']} // {html.escape(al['vehicle_reg_no'])} [{html.escape(al['issue_type'])}]
                    </div>
                    <div style="font-size:0.86rem; color:#0F172A; margin-top:2px;">
                        {html.escape(al['description'])}
                        <span style="color:#475569; font-size:0.78rem;"> — Reported by <code>{html.escape(al['driver_name'])}</code></span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with btn_inspect_col:
            if st.button(
                "🛸 Inspect 3D Twin",
                key=f"banner_inspect_{al['id']}",
                use_container_width=True,
            ):
                st.session_state["owner_selected_vehicle_id"] = al["vehicle_id"]
                st.session_state["owner_control_dock"] = "3D Digital Twin"
                st.rerun()
        with btn_resolve_col:
            if st.button(
                "✅ Mark Resolved",
                key=f"banner_resolve_{al['id']}",
                type="primary",
                use_container_width=True,
            ):
                resolve_maintenance_alert(al["id"], mark_vehicle_fit=True)
                st.success(f"Alert #{al['id']} resolved & {al['vehicle_reg_no']} restored to Fit.")
                st.rerun()

st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

# ---------------------------------------------------
# 60% / 40% SPLIT COMMAND VIEW (TACTICAL HUD)
# ---------------------------------------------------
radar_col, dock_col = st.columns([0.60, 0.40], gap="medium")

# ===================================================
# LEFT COLUMN (60%): PERSISTENT 3D FLEET RADAR & LIVE CORRIDORS
# ===================================================
with radar_col:
    st.markdown(
        "<div style=\"font-family:'JetBrains Mono', monospace; font-size:0.80rem; "
        "letter-spacing:0.10em; color:#0284C7; font-weight:800; margin-bottom:6px;\">"
        "🛰️ PERSISTENT 3D FLEET RADAR & LIVE CORRIDOR MAP</div>",
        unsafe_allow_html=True,
    )
    render_fleet_radar_3d(vehicles, trips, height=440)

    active_corridors = [
        t for t in trips if t.get("trip_status") in ("Assigned", "In_Progress")
    ]
    st.markdown(
        "<div style=\"font-family:'JetBrains Mono', monospace; font-size:0.74rem; "
        "letter-spacing:0.10em; color:#475569; font-weight:700; margin:10px 0 4px 0;\">"
        "ACTIVE DISPATCH CORRIDOR TELEMETRY</div>",
        unsafe_allow_html=True,
    )
    if active_corridors:
        for tr in active_corridors[:3]:
            render_trip_progress_bar(tr)
    else:
        st.info("No active corridor trips in progress. Dispatch a route from the Control Dock.")

    with st.expander("📋 Live Unit Telemetry Matrix", expanded=False):
        if vehicles:
            radar_df = pd.DataFrame(vehicles)[
                [
                    "reg_no",
                    "vehicle_type",
                    "model",
                    "assigned_driver",
                    "operational_status",
                    "overall_health",
                    "current_fuel_pct",
                    "odometer_km",
                ]
            ]
            st.dataframe(radar_df, use_container_width=True, hide_index=True)

# ===================================================
# RIGHT COLUMN (40%): INTERACTIVE CONTROL DOCK
# ===================================================
with dock_col:
    st.markdown(
        "<div style=\"font-family:'JetBrains Mono', monospace; font-size:0.80rem; "
        "letter-spacing:0.10em; color:#0066FF; font-weight:800; margin-bottom:6px;\">"
        "🎛️ INTERACTIVE CONTROL DOCK</div>",
        unsafe_allow_html=True,
    )
    dock_mode = st.segmented_control(
        "Control Dock Mode",
        options=["3D Digital Twin", "Route Dispatcher", "Driver Approvals"],
        key="owner_control_dock",
        label_visibility="collapsed",
    )
    if not dock_mode:
        dock_mode = "3D Digital Twin"

    # -----------------------------------------------
    # DOCK VIEW 1: 3D DIGITAL TWIN & HEALTH MANAGER
    # -----------------------------------------------
    if dock_mode == "3D Digital Twin":
        if not vehicles:
            st.warning("No vehicles registered yet.")
        else:
            veh_ids = [v["id"] for v in vehicles]
            veh_by_id = {v["id"]: v for v in vehicles}
            if st.session_state.get("owner_selected_vehicle_id") not in veh_by_id:
                st.session_state["owner_selected_vehicle_id"] = veh_ids[0]

            selected_vid = st.selectbox(
                "Inspect Fleet Unit",
                veh_ids,
                index=veh_ids.index(st.session_state["owner_selected_vehicle_id"]),
                format_func=lambda vid: (
                    f"{veh_by_id[vid]['reg_no']} — {veh_by_id[vid].get('vehicle_type', 'Truck')} "
                    f"[{veh_by_id[vid]['overall_health']}]"
                ),
                key="owner_twin_veh_select",
            )
            st.session_state["owner_selected_vehicle_id"] = selected_vid
            selected_veh = veh_by_id[selected_vid]

            render_vehicle_digital_twin(selected_veh, height=340)

            health_opts = ["Healthy", "Warning", "Critical"]
            readiness_opts = ["Fit", "Unfit"]
            op_opts = ["Active", "Idle", "Maintenance"]

            with st.form("dock_vehicle_health_form"):
                h1, h2 = st.columns(2)
                with h1:
                    eng_s = st.selectbox(
                        "Engine",
                        health_opts,
                        index=health_opts.index(selected_veh["engine_status"]),
                    )
                    eng_t = st.number_input(
                        "Engine Temp (°C)",
                        min_value=40.0,
                        max_value=140.0,
                        value=float(selected_veh["engine_temp_c"]),
                        step=0.5,
                    )
                    tire_s = st.selectbox(
                        "Tires",
                        health_opts,
                        index=health_opts.index(selected_veh["tire_status"]),
                    )
                    tire_psi = st.number_input(
                        "Tire PSI",
                        min_value=40.0,
                        max_value=140.0,
                        value=float(selected_veh["tire_psi"]),
                        step=1.0,
                    )
                    fuel_pct = st.slider(
                        "Fuel (%)",
                        0,
                        100,
                        int(round(float(selected_veh["current_fuel_pct"]))),
                    )
                with h2:
                    brake_s = st.selectbox(
                        "Brakes",
                        health_opts,
                        index=health_opts.index(selected_veh["brake_status"]),
                    )
                    batt_s = st.selectbox(
                        "Battery",
                        health_opts,
                        index=health_opts.index(selected_veh["battery_status"]),
                    )
                    odom = st.number_input(
                        "Odometer (KM)",
                        min_value=0.0,
                        value=float(selected_veh["odometer_km"]),
                        step=50.0,
                    )
                    overall_h = st.selectbox(
                        "Fitness",
                        readiness_opts,
                        index=readiness_opts.index(selected_veh["overall_health"]),
                    )
                    op_s = st.selectbox(
                        "Status",
                        op_opts,
                        index=op_opts.index(selected_veh["operational_status"]),
                    )

                clear_issue = st.checkbox(
                    "Resolve Open Issue Alerts for this Unit",
                    value=bool(selected_veh.get("issue_report")),
                )
                save_veh = st.form_submit_button(
                    "💾 Commit Diagnostics to 3D Twin",
                    type="primary",
                    use_container_width=True,
                )

            if save_veh:
                update_vehicle_health(
                    vehicle_id=selected_veh["id"],
                    engine_status=eng_s,
                    engine_temp_c=eng_t,
                    tire_status=tire_s,
                    tire_psi=tire_psi,
                    brake_status=brake_s,
                    battery_status=batt_s,
                    current_fuel_pct=fuel_pct,
                    odometer_km=odom,
                    overall_health=overall_h,
                    operational_status=op_s,
                    clear_issue=clear_issue,
                )
                st.success(f"Diagnostics committed for {selected_veh['reg_no']}.")
                st.rerun()

            with st.expander("➕ Register New Vehicle", expanded=False):
                with st.form("dock_register_vehicle_form"):
                    nv_reg = st.text_input("Registration No *", placeholder="KA-05-GH-4321")
                    nv_model = st.text_input("Model *", placeholder="Volvo FH16")
                    nv_type = st.selectbox(
                        "Vehicle Type",
                        [
                            "Heavy Truck",
                            "Container Carrier",
                            "Refrigerated Truck",
                            "Flatbed Trailer",
                            "Box Truck",
                            "Tanker Truck",
                            "EV Delivery Van",
                            "Cargo Van",
                            "Pickup Utility",
                            "Mini Truck",
                        ],
                    )
                    r1, r2 = st.columns(2)
                    with r1:
                        nv_cap = st.number_input("Fuel Cap (L)", 50.0, 1000.0, 360.0)
                        nv_fuel = st.slider("Fuel (%)", 10, 100, 90)
                    with r2:
                        nv_city = st.selectbox("Hub City", list(INDIAN_CITIES.keys()))
                        nv_odom = st.number_input("Odometer (KM)", 0.0, 500000.0, 1200.0)
                    reg_submit = st.form_submit_button("Register Unit", type="primary", use_container_width=True)

                if reg_submit:
                    if not nv_reg.strip() or not nv_model.strip():
                        st.error("Registration No and Model are required.")
                    else:
                        c_lat, c_lon = INDIAN_CITIES[nv_city]
                        try:
                            create_vehicle(
                                reg_no=nv_reg,
                                model=nv_model,
                                vehicle_type=nv_type,
                                fuel_capacity_l=nv_cap,
                                current_fuel_pct=nv_fuel,
                                odometer_km=nv_odom,
                                lat=c_lat,
                                lon=c_lon,
                            )
                            st.success(f"Registered {nv_reg.upper()} ({nv_type})!")
                            st.rerun()
                        except ValueError as err:
                            st.error(str(err))

            with st.expander(f"🛠️ Maintenance Alert History ({len(all_alerts)})", expanded=False):
                if all_alerts:
                    st.dataframe(
                        pd.DataFrame(all_alerts)[
                            ["id", "vehicle_reg_no", "issue_type", "status", "created_at"]
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                else:
                    st.success("No maintenance alerts logged.")

    # -----------------------------------------------
    # DOCK VIEW 2: DIJKSTRA ROUTE DISPATCHER
    # -----------------------------------------------
    elif dock_mode == "Route Dispatcher":
        approved_drivers = [d for d in drivers if d["approval_status"] == "approved"]
        fit_vehicles = [v for v in vehicles if v["overall_health"] == "Fit"]

        if not approved_drivers or not fit_vehicles:
            st.warning("Dispatch requires at least one Approved driver and one Fit vehicle.")
        else:
            sel_driver_idx = st.selectbox(
                "Approved Pilot",
                range(len(approved_drivers)),
                format_func=lambda i: (
                    f"{approved_drivers[i]['username']} (Safety {approved_drivers[i]['safety_score']})"
                ),
            )
            chosen_driver = approved_drivers[sel_driver_idx]

            default_v_idx = 0
            for idx, fv in enumerate(fit_vehicles):
                if fv["id"] == chosen_driver.get("assigned_vehicle_id"):
                    default_v_idx = idx
                    break

            sel_veh_idx = st.selectbox(
                "Fit Vehicle",
                range(len(fit_vehicles)),
                index=default_v_idx,
                format_func=lambda i: (
                    f"{fit_vehicles[i]['reg_no']} — {fit_vehicles[i]['model']} "
                    f"({fit_vehicles[i]['current_fuel_pct']}% Fuel)"
                ),
            )
            chosen_vehicle = fit_vehicles[sel_veh_idx]

            coord_mode = st.radio(
                "Coordinates",
                ["Preset Indian Cities", "Custom Lat / Lon"],
                horizontal=True,
            )
            city_names = list(INDIAN_CITIES.keys())
            if coord_mode == "Preset Indian Cities":
                oc1, oc2 = st.columns(2)
                with oc1:
                    origin_name = st.selectbox("Origin", city_names, index=0)
                    o_lat, o_lon = INDIAN_CITIES[origin_name]
                with oc2:
                    dest_name = st.selectbox("Destination", city_names, index=1)
                    d_lat, d_lon = INDIAN_CITIES[dest_name]
            else:
                oc1, oc2 = st.columns(2)
                with oc1:
                    origin_name = st.text_input("Origin Label", value="Custom Origin")
                    o_lat = st.number_input("Origin Lat", value=12.2958, format="%.4f")
                    o_lon = st.number_input("Origin Lon", value=76.6394, format="%.4f")
                with oc2:
                    dest_name = st.text_input("Dest Label", value="Custom Dest")
                    d_lat = st.number_input("Dest Lat", value=12.9716, format="%.4f")
                    d_lon = st.number_input("Dest Lon", value=77.5946, format="%.4f")

            mileage_est = st.slider("Truck Mileage (km/L)", 2.5, 7.0, 4.0, 0.25)
            dispatch_note = st.text_input(
                "Dispatch Note",
                value="Follow shortest highway corridor and maintain eco-cruise speed.",
            )

            route_plan = compute_optimal_route(
                origin_name, o_lat, o_lon, dest_name, d_lat, d_lon, mileage_est
            )

            m1, m2, m3 = st.columns(3)
            m1.metric("Distance", f"{route_plan['shortest_distance_km']} km")
            m2.metric("Fuel Budget", f"{route_plan['estimated_fuel_l']} L")
            m3.metric("ETA", f"{route_plan['estimated_duration_hrs']} h")
            st.caption(f"Algorithm: **{route_plan['corridor_mode']}**")

            if st.button("🚀 Dispatch Trip & Activate Ready-to-Go", type="primary", use_container_width=True):
                if route_plan["shortest_distance_km"] <= 0:
                    st.error("Origin and Destination must be distinct locations.")
                else:
                    dispatch_trip(
                        driver_id=chosen_driver["id"],
                        vehicle_id=chosen_vehicle["id"],
                        origin_name=origin_name,
                        origin_lat=o_lat,
                        origin_lon=o_lon,
                        dest_name=dest_name,
                        dest_lat=d_lat,
                        dest_lon=d_lon,
                        shortest_distance_km=route_plan["shortest_distance_km"],
                        estimated_fuel_l=route_plan["estimated_fuel_l"],
                        dispatch_note=dispatch_note,
                    )
                    st.success(
                        f"Dispatched {chosen_vehicle['reg_no']} ({origin_name} → {dest_name})!"
                    )
                    st.rerun()

            with st.expander("🛰️ 3D Corridor Arc Preview", expanded=False):
                render_route_arc_3d(
                    origin_name=origin_name,
                    origin_lat=o_lat,
                    origin_lon=o_lon,
                    dest_name=dest_name,
                    dest_lat=d_lat,
                    dest_lon=d_lon,
                    waypoints=route_plan["waypoints"],
                    distance_km=route_plan["shortest_distance_km"],
                    estimated_fuel_l=route_plan["estimated_fuel_l"],
                    height=260,
                )

        with st.expander(f"📋 Trip Ledger & Status Control ({len(trips)})", expanded=False):
            if trips:
                st.dataframe(
                    pd.DataFrame(trips)[
                        ["id", "driver_name", "vehicle_reg_no", "origin_name", "dest_name", "trip_status"]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
                active_list = [t for t in trips if t["trip_status"] in ("Assigned", "In_Progress", "Hold")]
                if active_list:
                    sel_trip_id = st.selectbox(
                        "Select Active Trip",
                        [t["id"] for t in active_list],
                        format_func=lambda tid: next(
                            f"#{t['id']} {t['driver_name']} ({t['origin_name']}→{t['dest_name']})"
                            for t in active_list
                            if t["id"] == tid
                        ),
                    )
                    c_st, c_btn = st.columns([1.4, 1.0])
                    with c_st:
                        new_t_status = st.selectbox("Status", ["In_Progress", "Completed", "Hold"])
                    with c_btn:
                        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
                        if st.button("Update", use_container_width=True):
                            sel_trip = next(t for t in active_list if t["id"] == sel_trip_id)
                            dist_done = (
                                sel_trip["shortest_distance_km"]
                                if new_t_status == "Completed"
                                else sel_trip["distance_travelled_km"]
                            )
                            fuel_done = (
                                sel_trip["estimated_fuel_l"]
                                if new_t_status == "Completed"
                                else sel_trip["fuel_consumed_l"]
                            )
                            update_trip_status(sel_trip_id, new_t_status, dist_done, fuel_done)
                            st.success(f"Trip #{sel_trip_id} -> {new_t_status}")
                            st.rerun()

    # -----------------------------------------------
    # DOCK VIEW 3: DRIVER APPROVALS & ASSIGNMENT
    # -----------------------------------------------
    else:
        if not drivers:
            st.info("No drivers found in database.")
        else:
            veh_choice_map = {None: "— Unassigned —"}
            for v in vehicles:
                veh_choice_map[v["id"]] = f"{v['reg_no']} ({v['overall_health']})"
            veh_ids = list(veh_choice_map.keys())

            for drv in drivers:
                status_badge = drv["approval_status"].upper()
                border_col = (
                    "#059669"
                    if drv["approval_status"] == "approved"
                    else ("#D97706" if drv["approval_status"] == "pending" else "#E11D48")
                )
                st.markdown(
                    f"""
                    <div class="glass-section" style="border-color:{border_col};">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <div>
                                <span style="font-weight:700; color:#0F172A;">{html.escape(drv['username'])}</span>
                                <span style="color:#475569; font-size:0.78rem; margin-left:6px;">
                                    {html.escape(drv['email'])}
                                </span>
                            </div>
                            <span style="
                                font-family:'JetBrains Mono', monospace; padding:2px 8px; border-radius:6px;
                                font-size:0.70rem; font-weight:700; color:{border_col}; border:1px solid {border_col};
                            ">{status_badge}</span>
                        </div>
                        <div style="margin-top:6px; color:#334155; font-size:0.79rem; line-height:1.45;">
                            <b>Lic:</b> {html.escape(drv.get('license_no') or 'N/A')} ({html.escape(drv.get('license_type') or 'N/A')})
                            • <b>Exp:</b> {html.escape(drv.get('license_expiry') or 'N/A')}<br/>
                            <b>Exp Yrs:</b> {drv.get('experience_years', 0)}
                            • <b>Req Unit:</b> {html.escape(drv.get('requested_vehicle_no') or 'Any')}
                            • <b>Safety:</b> {drv.get('safety_score', 90.0)}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                current_vid = drv.get("assigned_vehicle_id")
                default_idx = veh_ids.index(current_vid) if current_vid in veh_ids else 0
                chosen_vid = st.selectbox(
                    f"Assign Vehicle ({drv['username']})",
                    veh_ids,
                    index=default_idx,
                    format_func=lambda vid: veh_choice_map[vid],
                    key=f"veh_sel_{drv['id']}",
                )
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("✅ Approve", key=f"app_{drv['id']}", type="primary", use_container_width=True):
                        update_driver_approval(drv["id"], "approved", chosen_vid)
                        st.success(f"Approved {drv['username']}!")
                        st.rerun()
                with b2:
                    if st.button("🔗 Assign", key=f"sav_{drv['id']}", use_container_width=True):
                        assign_vehicle_to_driver(drv["id"], chosen_vid)
                        st.success("Assigned!")
                        st.rerun()
                with b3:
                    if st.button("❌ Reject", key=f"rej_{drv['id']}", use_container_width=True):
                        update_driver_approval(drv["id"], "rejected", None)
                        st.warning(f"Rejected {drv['username']}.")
                        st.rerun()
                st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)

render_footer()
