from datetime import date, datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from backend.auth_utils import get_current_user, get_optional_user, require_driver, require_owner
from backend.core.db_manager import (
    assign_vehicle_to_driver,
    create_vehicle,
    dispatch_trip,
    get_active_trip_for_driver,
    get_driver_telemetry_summary,
    get_vehicle_by_id,
    list_drivers,
    list_maintenance_alerts,
    list_trips,
    list_vehicles,
    report_vehicle_issue,
    resolve_maintenance_alert,
    update_driver_approval,
    update_trip_status,
    update_vehicle_health,
)
from backend.core.preprocessing import get_active_dataset_summary
from backend.core.routing import INDIAN_CITIES, compute_optimal_route


router = APIRouter(prefix="/api/fleet", tags=["Fleet Command"])


class VehicleCreateRequest(BaseModel):
    reg_no: str = Field(..., min_length=2)
    model: str = Field(..., min_length=2)
    vehicle_type: str = "Heavy Truck"
    fuel_capacity_l: float = Field(360.0, ge=20.0, le=2000.0)
    current_fuel_pct: float = Field(90.0, ge=0.0, le=100.0)
    odometer_km: float = Field(1200.0, ge=0.0)
    city: Optional[str] = "Bengaluru"
    lat: Optional[float] = None
    lon: Optional[float] = None


class VehicleHealthRequest(BaseModel):
    engine_status: str = Field(..., pattern="^(Healthy|Warning|Critical)$")
    engine_temp_c: float = Field(..., ge=20.0, le=160.0)
    tire_status: str = Field(..., pattern="^(Healthy|Warning|Critical)$")
    tire_psi: float = Field(..., ge=10.0, le=180.0)
    brake_status: str = Field(..., pattern="^(Healthy|Warning|Critical)$")
    battery_status: str = Field(..., pattern="^(Healthy|Warning|Critical)$")
    current_fuel_pct: float = Field(..., ge=0.0, le=100.0)
    odometer_km: float = Field(..., ge=0.0)
    overall_health: str = Field(..., pattern="^(Fit|Unfit)$")
    operational_status: str = Field(..., pattern="^(Active|Idle|Maintenance)$")
    clear_issue: bool = False


class DriverApprovalRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|assign|reject)$")
    assigned_vehicle_id: Optional[int] = None


class RoutePreviewRequest(BaseModel):
    origin_name: str
    origin_lat: float
    origin_lon: float
    dest_name: str
    dest_lat: float
    dest_lon: float
    mileage_km_per_l: float = Field(4.0, ge=1.0, le=20.0)


class DispatchTripRequest(BaseModel):
    driver_id: int
    vehicle_id: int
    origin_name: str
    origin_lat: float
    origin_lon: float
    dest_name: str
    dest_lat: float
    dest_lon: float
    mileage_km_per_l: float = 4.0
    cargo_item: str = Field("General Commercial Freight", min_length=2)
    cargo_weight_tons: float = Field(10.0, ge=0.0, le=200.0)
    dispatch_note: str = "Follow shortest highway corridor and maintain eco-cruise speed."


class TripStatusUpdateRequest(BaseModel):
    new_status: str = Field(..., pattern="^(Assigned|In_Progress|Completed|Hold)$")
    distance_travelled_km: Optional[float] = None
    fuel_consumed_l: Optional[float] = None


class ReportIssueRequest(BaseModel):
    subsystem: str = Field(..., pattern="^(Engine|Tires|Brakes|Battery)$")
    severity: str = Field(..., pattern="^(Warning|Critical)$")
    issue_description: str = Field(..., min_length=3)
    mark_unfit: bool = True


def _cities_payload() -> List[Dict[str, Any]]:
    return [{"name": k, "lat": v[0], "lon": v[1]} for k, v in INDIAN_CITIES.items()]


@router.get("/overview")
def get_public_overview():
    vehicles = list_vehicles()
    trips = list_trips()
    open_alerts = list_maintenance_alerts(status="Open")
    ds_summary = get_active_dataset_summary()
    return {
        "vehicles": vehicles,
        "trips": trips,
        "open_alerts": open_alerts,
        "dataset_summary": ds_summary,
        "cities": _cities_payload(),
        "stats": {
            "total_vehicles": len(vehicles),
            "fit_count": sum(1 for v in vehicles if v["overall_health"] == "Fit"),
            "active_trips": sum(1 for t in trips if t["trip_status"] in ("Assigned", "In_Progress")),
            "open_alerts_count": len(open_alerts),
        },
    }


@router.get("/search")
def global_search(q: str = Query(""), user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    query = q.strip().lower()
    if not query:
        return {"modules": [], "vehicles": [], "trips": [], "drivers": []}

    modules = [
        {"key": "portal", "path": "/", "label": "Dashboard Portal", "icon": "🛸"},
        {"key": "idling", "path": "/idling", "label": "Idling Analysis", "icon": "⛽"},
        {"key": "routes", "path": "/routes", "label": "Route Efficiency", "icon": "🛣️"},
        {"key": "overview", "path": "/overview", "label": "Fleet Overview", "icon": "📊"},
        {"key": "scorecard", "path": "/scorecard", "label": "Driver Scorecard", "icon": "🏆"},
        {"key": "explorer", "path": "/explorer", "label": "Dataset Explorer", "icon": "🔬"},
    ]
    if user and user["role"] == "owner":
        modules.insert(1, {"key": "owner", "path": "/owner", "label": "Owner Command Center", "icon": "🛰️"})
    elif user and user["role"] == "driver":
        modules.insert(1, {"key": "driver", "path": "/driver", "label": "Driver Cockpit", "icon": "🚚"})

    matched_modules = [
        m for m in modules if query in m["label"].lower() or query in m["key"].lower()
    ][:5]

    matched_vehicles = [
        v for v in list_vehicles()
        if query in v["reg_no"].lower()
        or query in v["model"].lower()
        or query in v.get("vehicle_type", "").lower()
        or query in v["overall_health"].lower()
        or query in v["operational_status"].lower()
    ][:6]

    trips = list_trips(driver_id=user["id"] if user and user["role"] == "driver" else None)
    matched_trips = [
        t for t in trips
        if query in t["origin_name"].lower()
        or query in t["dest_name"].lower()
        or query in t.get("vehicle_reg_no", "").lower()
        or query in (t.get("cargo_item") or "").lower()
        or query in t.get("trip_status", "").lower()
    ][:5]

    matched_drivers = []
    if user and user["role"] == "owner":
        matched_drivers = [
            {k: v for k, v in d.items() if k != "password_hash"}
            for d in list_drivers()
            if query in d["username"].lower()
            or query in d["email"].lower()
            or query in (d.get("license_no") or "").lower()
            or query in d["approval_status"].lower()
        ][:5]

    return {
        "modules": matched_modules,
        "vehicles": matched_vehicles,
        "trips": matched_trips,
        "drivers": matched_drivers,
    }


@router.get("/owner/dashboard")
def get_owner_dashboard(_=Depends(require_owner)):
    vehicles = list_vehicles()
    drivers = [{k: v for k, v in d.items() if k != "password_hash"} for d in list_drivers()]
    trips = list_trips()
    alerts = list_maintenance_alerts()
    return {
        "vehicles": vehicles,
        "drivers": drivers,
        "trips": trips,
        "alerts": alerts,
        "open_alerts": [a for a in alerts if a["status"] == "Open"],
        "cities": _cities_payload(),
        "kpis": {
            "total_vehicles": len(vehicles),
            "fit_units": sum(1 for v in vehicles if v["overall_health"] == "Fit"),
            "active_count": sum(1 for v in vehicles if v["operational_status"] == "Active"),
            "idle_count": sum(1 for v in vehicles if v["operational_status"] == "Idle"),
            "maintenance_count": sum(1 for v in vehicles if v["operational_status"] == "Maintenance"),
            "pending_drivers": sum(1 for d in drivers if d["approval_status"] == "pending"),
            "open_alerts": sum(1 for a in alerts if a["status"] == "Open"),
            "total_alerts": len(alerts),
        },
    }


@router.post("/owner/vehicles")
def owner_create_vehicle(payload: VehicleCreateRequest, _=Depends(require_owner)):
    lat = payload.lat
    lon = payload.lon
    if lat is None or lon is None:
        lat, lon = INDIAN_CITIES.get(payload.city or "Bengaluru", INDIAN_CITIES["Bengaluru"])
    try:
        vehicle = create_vehicle(
            reg_no=payload.reg_no,
            model=payload.model,
            vehicle_type=payload.vehicle_type,
            fuel_capacity_l=payload.fuel_capacity_l,
            current_fuel_pct=payload.current_fuel_pct,
            odometer_km=payload.odometer_km,
            lat=float(lat),
            lon=float(lon),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return {"vehicle": vehicle}


@router.put("/owner/vehicles/{vehicle_id}/health")
def owner_update_vehicle_health(
    vehicle_id: int,
    payload: VehicleHealthRequest,
    _=Depends(require_owner),
):
    update_vehicle_health(
        vehicle_id=vehicle_id,
        engine_status=payload.engine_status,
        engine_temp_c=payload.engine_temp_c,
        tire_status=payload.tire_status,
        tire_psi=payload.tire_psi,
        brake_status=payload.brake_status,
        battery_status=payload.battery_status,
        current_fuel_pct=payload.current_fuel_pct,
        odometer_km=payload.odometer_km,
        overall_health=payload.overall_health,
        operational_status=payload.operational_status,
        clear_issue=payload.clear_issue,
    )
    return {"ok": True, "vehicle": get_vehicle_by_id(vehicle_id)}


@router.post("/owner/alerts/{alert_id}/resolve")
def owner_resolve_alert(alert_id: int, mark_vehicle_fit: bool = True, _=Depends(require_owner)):
    resolve_maintenance_alert(alert_id, mark_vehicle_fit=mark_vehicle_fit)
    return {"ok": True}


@router.post("/owner/drivers/{driver_id}/approval")
def owner_driver_approval(driver_id: int, payload: DriverApprovalRequest, _=Depends(require_owner)):
    if payload.action == "approve":
        update_driver_approval(driver_id, "approved", payload.assigned_vehicle_id)
    elif payload.action == "assign":
        assign_vehicle_to_driver(driver_id, payload.assigned_vehicle_id)
    else:
        update_driver_approval(driver_id, "rejected", None)
    return {"ok": True}


@router.post("/owner/route-preview")
def owner_route_preview(payload: RoutePreviewRequest, _=Depends(require_owner)):
    return compute_optimal_route(
        origin_name=payload.origin_name,
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        dest_name=payload.dest_name,
        dest_lat=payload.dest_lat,
        dest_lon=payload.dest_lon,
        mileage_km_per_l=payload.mileage_km_per_l,
    )


@router.post("/owner/trips")
def owner_dispatch_trip(payload: DispatchTripRequest, _=Depends(require_owner)):
    route_plan = compute_optimal_route(
        origin_name=payload.origin_name,
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        dest_name=payload.dest_name,
        dest_lat=payload.dest_lat,
        dest_lon=payload.dest_lon,
        mileage_km_per_l=payload.mileage_km_per_l,
    )
    if float(route_plan["shortest_distance_km"]) <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Origin and Destination must be distinct locations.",
        )
    trip = dispatch_trip(
        driver_id=payload.driver_id,
        vehicle_id=payload.vehicle_id,
        origin_name=payload.origin_name,
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        dest_name=payload.dest_name,
        dest_lat=payload.dest_lat,
        dest_lon=payload.dest_lon,
        shortest_distance_km=float(route_plan["shortest_distance_km"]),
        estimated_fuel_l=float(route_plan["estimated_fuel_l"]),
        dispatch_note=payload.dispatch_note,
        cargo_item=payload.cargo_item,
        cargo_weight_tons=payload.cargo_weight_tons,
    )
    return {"trip": trip, "route_plan": route_plan}


@router.put("/trips/{trip_id}/status")
def update_trip_status_endpoint(
    trip_id: int,
    payload: TripStatusUpdateRequest,
    user: Dict[str, Any] = Depends(get_current_user),
):
    all_trips = list_trips()
    trip = next((t for t in all_trips if t["id"] == trip_id), None)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found.")
    if user["role"] == "driver" and trip["driver_id"] != user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your assigned trip.")

    dist_done = payload.distance_travelled_km
    fuel_done = payload.fuel_consumed_l
    if payload.new_status == "Completed":
        if dist_done is None:
            dist_done = trip["shortest_distance_km"]
        if fuel_done is None:
            fuel_done = trip["estimated_fuel_l"]

    update_trip_status(trip_id, payload.new_status, dist_done, fuel_done)
    return {"ok": True}


@router.get("/driver/dashboard")
def get_driver_dashboard(driver: Dict[str, Any] = Depends(require_driver)):
    assigned_vehicle = (
        get_vehicle_by_id(driver["assigned_vehicle_id"])
        if driver.get("assigned_vehicle_id")
        else None
    )
    active_trip = get_active_trip_for_driver(driver["id"])
    telemetry_summary = get_driver_telemetry_summary(driver["id"])
    driver_trips = list_trips(driver_id=driver["id"])

    blockers: List[str] = []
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

    route_info = None
    if active_trip:
        route_info = compute_optimal_route(
            active_trip["origin_name"],
            active_trip["origin_lat"],
            active_trip["origin_lon"],
            active_trip["dest_name"],
            active_trip["dest_lat"],
            active_trip["dest_lon"],
        )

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
                license_warning_msg = (
                    f"Driving License {driver.get('license_no')} EXPIRED {abs(days_left)} days ago! Renewal required."
                )
            elif days_left < 30:
                days_left_label = f"Warning: {days_left} days"
                expiry_accent = "#FFB703"
                license_warning_msg = (
                    f"Driving License {driver.get('license_no')} expires in {days_left} days (<30 days). Schedule renewal."
                )
            else:
                days_left_label = f"{days_left} days"
        except ValueError:
            days_left_label = expiry_str

    vehicle_alerts = (
        list_maintenance_alerts(vehicle_id=assigned_vehicle["id"])
        if assigned_vehicle
        else []
    )

    return {
        "driver": driver,
        "assigned_vehicle": assigned_vehicle,
        "active_trip": active_trip,
        "route_info": route_info,
        "telemetry_summary": telemetry_summary,
        "trips": driver_trips,
        "vehicle_alerts": vehicle_alerts,
        "blockers": blockers,
        "is_ready": len(blockers) == 0,
        "license_status": {
            "days_left_label": days_left_label,
            "accent": expiry_accent,
            "warning_msg": license_warning_msg,
        },
    }


@router.post("/driver/report-issue")
def driver_report_issue(payload: ReportIssueRequest, driver: Dict[str, Any] = Depends(require_driver)):
    if not driver.get("assigned_vehicle_id"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Issue reporting unlocks once a vehicle is assigned to your profile.",
        )
    alert = report_vehicle_issue(
        vehicle_id=driver["assigned_vehicle_id"],
        subsystem=payload.subsystem,
        severity=payload.severity,
        issue_description=payload.issue_description,
        reported_by=driver["username"],
        mark_unfit=payload.mark_unfit,
        driver_id=driver["id"],
    )
    return {"alert": alert}
