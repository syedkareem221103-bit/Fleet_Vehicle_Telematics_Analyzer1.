from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

from database.db_manager import (
    authenticate_user,
    create_driver_signup,
    create_owner_signup,
    get_demo_user,
    get_user_by_id,
    init_db,
    list_drivers,
    list_trips,
    list_vehicles,
)
from utils.ui_3d import get_navbar_logo_data_uri


def init_auth_session() -> None:
    """Ensure SQLite is initialized and auth keys exist in st.session_state."""
    init_db()
    if "authenticated" not in st.session_state:
        st.session_state["authenticated"] = False
    if "user" not in st.session_state:
        st.session_state["user"] = None


def set_logged_in_user(user: Dict[str, Any]) -> None:
    """Persist authenticated user in session state."""
    safe_user = {k: v for k, v in user.items() if k != "password_hash"}
    st.session_state["authenticated"] = True
    st.session_state["user"] = safe_user
    st.session_state["role"] = safe_user["role"]
    st.session_state["user_id"] = safe_user["id"]


def refresh_session_user() -> Optional[Dict[str, Any]]:
    """Reload current user record from SQLite so approval/vehicle updates reflect live."""
    init_auth_session()
    if not st.session_state.get("authenticated") or not st.session_state.get("user"):
        return None
    fresh = get_user_by_id(st.session_state["user"]["id"])
    if fresh:
        set_logged_in_user(fresh)
        return st.session_state["user"]
    logout_user()
    return None


def login_with_credentials(identifier: str, password: str) -> Optional[Dict[str, Any]]:
    """Verify credentials and store session state on success."""
    user = authenticate_user(identifier, password)
    if user:
        set_logged_in_user(user)
        return st.session_state["user"]
    return None


def login_demo_role(role: str) -> Optional[Dict[str, Any]]:
    """Log into the seeded Owner or Driver demo account."""
    user = get_demo_user(role)
    if user:
        set_logged_in_user(user)
        return st.session_state["user"]
    return None


def register_driver(**kwargs) -> Dict[str, Any]:
    """Create a pending driver account."""
    return create_driver_signup(**kwargs)


def register_owner(**kwargs) -> Dict[str, Any]:
    """Create a fleet owner account."""
    return create_owner_signup(**kwargs)


def logout_user() -> None:
    """Clear auth state."""
    for key in ("authenticated", "user", "role", "user_id"):
        if key in st.session_state:
            del st.session_state[key]
    st.session_state["authenticated"] = False
    st.session_state["user"] = None


def _get_role_nav_items(user: Optional[Dict[str, Any]]) -> List[Tuple[str, str, str, str]]:
    """Return role-filtered navigation items for search & dropdowns."""
    items: List[Tuple[str, str, str, str]] = [
        ("portal", "app.py", "Dashboard", "🛸"),
    ]
    if user and user["role"] == "owner":
        items.append(("owner", "pages/1_Owner_Dashboard.py", "Owner HUD", "🛰️"))
    elif user and user["role"] == "driver":
        items.append(("driver", "pages/2_Driver_Dashboard.py", "Driver Cockpit", "🚚"))

    items.extend(
        [
            ("idling", "pages/3_Idling_Analysis.py", "Idling", "⛽"),
            ("routes", "pages/5_Route_Efficiency.py", "Route", "🛣️"),
            ("overview", "pages/6_Fleet_Overview.py", "Fleet", "📊"),
            ("scorecard", "pages/4_Driver_Scorecard.py", "Scorecard", "🏆"),
            ("explorer", "pages/7_Dataset_Explorer.py", "Dataset Explorer", "🔬"),
        ]
    )
    return items


def _safe_nav_link(page_path: str, label: str, icon: str, is_active: bool = False) -> None:
    """Render st.page_link cleanly under multipage runtime or fallback in standalone AppTest."""
    try:
        st.page_link(page_path, label=label, icon=icon, use_container_width=True)
    except Exception:
        btn_type = "primary" if is_active else "secondary"
        st.button(
            f"{icon} {label}",
            key=f"fallback_nav_{page_path}_{label}",
            type=btn_type,
            use_container_width=True,
            disabled=True,
        )


def _safe_switch_page(page_path: str) -> None:
    try:
        st.switch_page(page_path)
    except Exception:
        st.rerun()


def _render_signin_popover(key_prefix: str) -> None:
    with st.popover("🔑 Sign In", use_container_width=True):
        tab_owner_in, tab_driver_in = st.tabs(["🛰️ Owner Login", "🚚 Driver Login"])

        with tab_owner_in:
            st.caption("Fleet Owner Command Access")
            if st.button("⚡ One-Click Owner Demo", key=f"{key_prefix}_demo_owner", type="primary", use_container_width=True):
                u = login_demo_role("owner")
                if u:
                    _safe_switch_page("pages/1_Owner_Dashboard.py")

            with st.form(f"{key_prefix}_owner_signin_form"):
                o_id = st.text_input("Owner Email or Username", placeholder="owner@fleetos.in")
                o_pw = st.text_input("Password", type="password", placeholder="Password")
                o_btn = st.form_submit_button("Sign In as Owner", type="primary", use_container_width=True)

            if o_btn:
                if not o_id.strip() or not o_pw:
                    st.error("Enter email/username and password.")
                else:
                    auth_u = authenticate_user(o_id, o_pw)
                    if not auth_u:
                        st.error("Invalid credentials.")
                    elif auth_u["role"] != "owner":
                        st.warning("This is a Driver account — please use the **Driver Login** tab.")
                    else:
                        set_logged_in_user(auth_u)
                        _safe_switch_page("pages/1_Owner_Dashboard.py")

            st.caption("Demo Owner: `owner@fleetos.in` / `owner123`")

        with tab_driver_in:
            st.caption("Fleet Pilot Access")
            d1, d2 = st.columns(2)
            with d1:
                if st.button("🟢 Approved Demo", key=f"{key_prefix}_demo_drv_ok", type="primary", use_container_width=True):
                    u = login_demo_role("driver_approved")
                    if u:
                        _safe_switch_page("pages/2_Driver_Dashboard.py")
            with d2:
                if st.button("🟡 Pending Demo", key=f"{key_prefix}_demo_drv_pend", use_container_width=True):
                    u = login_demo_role("driver_pending")
                    if u:
                        _safe_switch_page("pages/2_Driver_Dashboard.py")

            with st.form(f"{key_prefix}_driver_signin_form"):
                d_id = st.text_input("Driver Email or Username", placeholder="arjun@fleetos.in")
                d_pw = st.text_input("Password", type="password", placeholder="Password")
                d_btn = st.form_submit_button("Sign In as Driver", type="primary", use_container_width=True)

            if d_btn:
                if not d_id.strip() or not d_pw:
                    st.error("Enter email/username and password.")
                else:
                    auth_u = authenticate_user(d_id, d_pw)
                    if not auth_u:
                        st.error("Invalid credentials.")
                    elif auth_u["role"] != "driver":
                        st.warning("This is an Owner account — please use the **Owner Login** tab.")
                    else:
                        set_logged_in_user(auth_u)
                        _safe_switch_page("pages/2_Driver_Dashboard.py")

            st.caption("Demo Driver: `arjun@fleetos.in` / `driver123`")


def _render_signup_popover(key_prefix: str) -> None:
    with st.popover("📝 Sign Up", use_container_width=True):
        indian_states = [
            "Karnataka",
            "Maharashtra",
            "Tamil Nadu",
            "Telangana",
            "Kerala",
            "Andhra Pradesh",
            "Delhi",
            "Gujarat",
            "Rajasthan",
            "Other",
        ]
        tab_owner_up, tab_driver_up = st.tabs(["🛰️ Owner Sign Up", "🚚 Driver Sign Up"])

        with tab_owner_up:
            st.caption("Register New Fleet Owner Account")
            with st.form(f"{key_prefix}_owner_signup_form"):
                oc1, oc2 = st.columns(2)
                with oc1:
                    ou_user = st.text_input("Username *", placeholder="fleet_admin")
                    ou_email = st.text_input("Email *", placeholder="admin@myfleet.in")
                    ou_phone = st.text_input("Phone *", placeholder="+91-98450-12345")
                with oc2:
                    ou_fleet = st.text_input("Fleet / Company Name", placeholder="Apex Logistics")
                    ou_country = st.text_input("Country", value="India")
                    ou_state = st.selectbox("State", indian_states, index=0, key=f"{key_prefix}_own_state")
                ou_pass = st.text_input("Password * (min 6 chars)", type="password")
                ou_btn = st.form_submit_button("Register Owner Account", type="primary", use_container_width=True)

            if ou_btn:
                if not ou_user.strip() or not ou_email.strip() or not ou_phone.strip() or len(ou_pass) < 6:
                    st.error("Fill all required (*) fields and use a 6+ char password.")
                else:
                    try:
                        created_owner = register_owner(
                            username=ou_user,
                            email=ou_email,
                            password=ou_pass,
                            phone=ou_phone,
                            country=ou_country,
                            state=ou_state,
                            fleet_name=ou_fleet,
                        )
                        st.success(
                            f"✅ Owner account `{created_owner['username']}` created! "
                            "Sign in under **🔑 Sign In → Owner Login**."
                        )
                    except ValueError as err:
                        st.error(str(err))

        with tab_driver_up:
            st.caption("Driver Onboarding Registration")
            vehicles = list_vehicles()
            veh_opts = [v["reg_no"] for v in vehicles] + ["Any Available Vehicle"]
            with st.form(f"{key_prefix}_driver_signup_form"):
                c1, c2 = st.columns(2)
                with c1:
                    nu_user = st.text_input("Username *", placeholder="vikram_singh")
                    nu_email = st.text_input("Email *", placeholder="vikram@fleetos.in")
                    nu_phone = st.text_input("Phone *", placeholder="+91-98765-43210")
                    nu_country = st.text_input("Country", value="India", key=f"{key_prefix}_drv_country")
                    nu_state = st.selectbox("State", indian_states, index=0, key=f"{key_prefix}_drv_state")
                with c2:
                    nu_lic = st.text_input("License No *", placeholder="KA09-20220011223")
                    nu_ltype = st.selectbox("License Type", ["HMV", "LMV"])
                    nu_exp_dt = st.date_input(
                        "License Expiry",
                        value=date.today() + timedelta(days=365 * 4),
                        min_value=date.today(),
                    )
                    nu_exp = st.number_input("Experience (Yrs)", min_value=0, max_value=50, value=3)
                    nu_veh = st.selectbox("Requested Vehicle", veh_opts)
                nu_pass = st.text_input("Password * (min 6 chars)", type="password", key=f"{key_prefix}_drv_pw")
                nav_up_btn = st.form_submit_button("Register Driver Account", type="primary", use_container_width=True)

            if nav_up_btn:
                if (
                    not nu_user.strip()
                    or not nu_email.strip()
                    or not nu_phone.strip()
                    or not nu_lic.strip()
                    or len(nu_pass) < 6
                ):
                    st.error("Fill all required (*) fields and use a 6+ char password.")
                else:
                    try:
                        created = register_driver(
                            username=nu_user,
                            email=nu_email,
                            password=nu_pass,
                            phone=nu_phone,
                            country=nu_country,
                            state=nu_state,
                            license_no=nu_lic,
                            license_type=nu_ltype,
                            license_expiry=nu_exp_dt.isoformat(),
                            experience_years=int(nu_exp),
                            requested_vehicle_no="" if nu_veh == "Any Available Vehicle" else nu_veh,
                        )
                        st.success(
                            f"✅ Driver `{created['username']}` registered (`pending`). "
                            "Sign in under **🔑 Sign In → Driver Login**."
                        )
                    except ValueError as err:
                        st.error(str(err))


def _render_search_results(
    query: str,
    user: Optional[Dict[str, Any]],
    nav_items: List[Tuple[str, str, str, str]],
    key_prefix: str,
) -> None:
    """Render live search matches across modules, vehicles, drivers, and routes."""
    q = query.strip().lower()
    if not q:
        return

    matched_pages = [
        item for item in nav_items if q in item[2].lower() or q in item[0].lower()
    ]
    vehicles = list_vehicles()
    matched_vehicles = [
        v for v in vehicles
        if q in v["reg_no"].lower()
        or q in v["model"].lower()
        or q in v.get("vehicle_type", "").lower()
        or q in v["overall_health"].lower()
        or q in v["operational_status"].lower()
    ]
    trips = list_trips(driver_id=user["id"] if user and user["role"] == "driver" else None)
    matched_trips = [
        t for t in trips
        if q in t["origin_name"].lower()
        or q in t["dest_name"].lower()
        or q in t.get("vehicle_reg_no", "").lower()
        or q in t.get("trip_status", "").lower()
    ]
    matched_drivers: List[Dict[str, Any]] = []
    if user and user["role"] == "owner":
        matched_drivers = [
            d for d in list_drivers()
            if q in d["username"].lower()
            or q in d["email"].lower()
            or q in (d.get("license_no") or "").lower()
            or q in d["approval_status"].lower()
        ]

    with st.container():
        st.markdown('<div class="search-results-panel">', unsafe_allow_html=True)
        st.markdown(
            f"<div style=\"font-family:'JetBrains Mono', monospace; font-size:0.74rem; color:#0284C7; "
            f"font-weight:700; margin-bottom:8px;\">🔍 SEARCH RESULTS FOR \"{query.strip()}\"</div>",
            unsafe_allow_html=True,
        )

        if not (matched_pages or matched_vehicles or matched_trips or matched_drivers):
            st.caption("No matching modules, vehicles, drivers, or corridors found.")
        else:
            c1, c2, c3 = st.columns(3)
            with c1:
                st.caption("Modules")
                if matched_pages:
                    for _, path, label, icon in matched_pages[:4]:
                        if st.button(f"{icon} Open {label}", key=f"{key_prefix}_sr_pg_{label}", use_container_width=True):
                            _safe_switch_page(path)
                else:
                    st.write("—")
            with c2:
                st.caption("Fleet Units")
                if matched_vehicles:
                    for v in matched_vehicles[:4]:
                        label = f"🚛 {v['reg_no']} • {v.get('vehicle_type', 'Truck')} ({v['overall_health']})"
                        if user and user["role"] == "owner":
                            if st.button(label, key=f"{key_prefix}_sr_veh_{v['id']}", use_container_width=True):
                                st.session_state["owner_selected_vehicle_id"] = v["id"]
                                st.session_state["owner_control_dock"] = "3D Digital Twin"
                                _safe_switch_page("pages/1_Owner_Dashboard.py")
                        else:
                            st.write(f"🚛 **{v['reg_no']}** — {v.get('vehicle_type', 'Truck')} • {v['model']} (`{v['overall_health']}`)")
                else:
                    st.write("—")
            with c3:
                st.caption("Corridors & Drivers")
                for t in matched_trips[:3]:
                    st.write(f"🧭 **{t['origin_name']} → {t['dest_name']}** (`{t['trip_status']}`)")
                for d in matched_drivers[:3]:
                    if st.button(
                        f"🪪 {d['username']} ({d['approval_status']})",
                        key=f"{key_prefix}_sr_drv_{d['id']}",
                        use_container_width=True,
                    ):
                        st.session_state["owner_control_dock"] = "Driver Approvals"
                        _safe_switch_page("pages/1_Owner_Dashboard.py")
                if not matched_trips and not matched_drivers:
                    st.write("—")

        st.markdown("</div>", unsafe_allow_html=True)


def render_top_navbar(
    active_page: str = "portal",
    show_deploy_slot: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Render the Sticky Top Navbar:
    - On app.py / Owner / Driver: [PNG Logo] [Dashboard] [Idling] <space> [Search] [Sign In] [Sign Up]
    - On analytics dashboards (show_deploy_slot=True): replaces [Sign In] [Sign Up] with space for [Deploy] [⋮]
    """
    user = refresh_session_user()
    nav_items = _get_role_nav_items(user)
    key_prefix = f"topnav_{active_page or 'page'}"
    logo_uri = get_navbar_logo_data_uri()

    with st.container(key="sticky_top_navbar"):
        if show_deploy_slot and not user:
            # cols[0..2] = logo + Dashboard + Idling, cols[3] = spacer, cols[4] = Search, cols[5] = Deploy + 3-dots slot
            cols = st.columns(
                [1.85, 1.08, 0.96, 0.45, 2.05, 1.25],
                vertical_alignment="center",
                gap="small",
            )
        elif show_deploy_slot and user:
            cols = st.columns(
                [1.75, 1.05, 0.92, 0.25, 1.65, 0.95, 0.85, 1.20],
                vertical_alignment="center",
                gap="small",
            )
        else:
            cols = st.columns(
                [1.75, 1.05, 0.95, 0.30, 1.70, 1.02, 1.05],
                vertical_alignment="center",
                gap="small",
            )

        with cols[0]:
            if logo_uri:
                st.markdown(
                    f'<div class="nav-logo-wrap"><img src="{logo_uri}" alt="Fleet Analyzer Logo" class="nav-logo-img" /></div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown('<div style="color:#0284C7; font-weight:800;">FLEET OS</div>', unsafe_allow_html=True)

        with cols[1]:
            if user and user["role"] == "owner":
                if st.button("🛰️ Dashboard", key=f"{key_prefix}_nav_dash", use_container_width=True):
                    _safe_switch_page("pages/1_Owner_Dashboard.py")
            elif user and user["role"] == "driver":
                if st.button("🚚 Dashboard", key=f"{key_prefix}_nav_dash", use_container_width=True):
                    _safe_switch_page("pages/2_Driver_Dashboard.py")
            else:
                if st.button("🛸 Dashboard", key=f"{key_prefix}_nav_dash", use_container_width=True):
                    _safe_switch_page("app.py")

        with cols[2]:
            with st.popover("⛽ Idling", use_container_width=True):
                _safe_nav_link("app.py", label="Command Portal", icon="🛸", is_active=(active_page == "portal"))
                if user and user["role"] == "owner":
                    _safe_nav_link("pages/1_Owner_Dashboard.py", label="Owner HUD", icon="🛰️", is_active=(active_page == "owner"))
                elif user and user["role"] == "driver":
                    _safe_nav_link("pages/2_Driver_Dashboard.py", label="Driver Cockpit", icon="🚚", is_active=(active_page == "driver"))
                st.markdown("---")
                _safe_nav_link("pages/3_Idling_Analysis.py", label="Idling", icon="⛽", is_active=(active_page == "idling"))
                _safe_nav_link("pages/5_Route_Efficiency.py", label="Route", icon="🛣️", is_active=(active_page == "routes"))
                _safe_nav_link("pages/6_Fleet_Overview.py", label="Fleet", icon="📊", is_active=(active_page == "overview"))
                _safe_nav_link("pages/4_Driver_Scorecard.py", label="Scorecard", icon="🏆", is_active=(active_page == "scorecard"))
                _safe_nav_link("pages/7_Dataset_Explorer.py", label="Dataset Explorer", icon="🔬", is_active=(active_page == "explorer"))

        # cols[3] intentionally empty spacer between left nav and right search/auth cluster

        with cols[4]:
            search_q = st.text_input(
                "Search",
                placeholder="🔍 Search vehicles, routes, drivers...",
                label_visibility="collapsed",
                key=f"{key_prefix}_search_input",
            )

        if user:
            role_tag = "OWNER" if user["role"] == "owner" else "PILOT"
            with cols[5]:
                with st.popover(f"● {user['username']}", use_container_width=True):
                    st.markdown(
                        f"**{user['username']}** (`{role_tag}`)  \n"
                        f"{user['email']} • {user.get('state', '')}, {user.get('country', '')}"
                    )
                    target = (
                        "pages/1_Owner_Dashboard.py"
                        if user["role"] == "owner"
                        else "pages/2_Driver_Dashboard.py"
                    )
                    if st.button("🚀 Open Cockpit", key=f"{key_prefix}_open_cp", type="primary", use_container_width=True):
                        _safe_switch_page(target)
                    if st.button("🛸 Command Portal", key=f"{key_prefix}_open_portal", use_container_width=True):
                        _safe_switch_page("app.py")
            with cols[6]:
                if st.button("⏻ Sign Out", key=f"{key_prefix}_signout_btn", use_container_width=True):
                    logout_user()
                    _safe_switch_page("app.py")
            # cols[7] when show_deploy_slot=True remains empty for Deploy + 3-dots
        elif not show_deploy_slot:
            with cols[5]:
                _render_signin_popover(key_prefix=key_prefix)
            with cols[6]:
                _render_signup_popover(key_prefix=key_prefix)
        # else (show_deploy_slot and not user): cols[5] remains empty for Deploy + 3-dots

    if search_q and search_q.strip():
        _render_search_results(search_q, user, nav_items, key_prefix=key_prefix)

    return user


def render_sidebar_session_badge(active_page: str = "portal") -> Optional[Dict[str, Any]]:
    """Backwards-compatible wrapper rendering the unified Sticky Top Navbar."""
    return render_top_navbar(active_page=active_page)


def require_role(required_role: str) -> Dict[str, Any]:
    """
    Guard a role-specific page. Renders the sticky top navbar and stops execution with a
    clear tactical alert if unauthenticated or holding a different role.
    """
    user = render_top_navbar(active_page=required_role)
    if not user:
        st.error("🔒 Authentication Required. Use **🔑 Sign In** in the top navbar to access your cockpit.")
        if st.button("Go to Command Portal", type="primary"):
            _safe_switch_page("app.py")
        st.stop()

    if user["role"] != required_role:
        st.warning(
            f"⛔ Access Restricted: This terminal is locked to **{required_role.upper()}** clearance. "
            f"You are signed in as **{user['username']}** (`{user['role']}`)."
        )
        target_page = (
            "pages/1_Owner_Dashboard.py"
            if user["role"] == "owner"
            else "pages/2_Driver_Dashboard.py"
        )
        if st.button("Return to My Assigned Cockpit", type="primary"):
            _safe_switch_page(target_page)
        st.stop()

    return user
