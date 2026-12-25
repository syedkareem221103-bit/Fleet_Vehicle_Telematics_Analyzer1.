from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path as ApiPath, Query, status
from pydantic import BaseModel, Field

from backend.auth_utils import get_current_user, get_optional_user, require_driver, require_owner
from backend.core.db_manager import (
    assign_vehicle_to_driver,
    create_vehicle,
    dispatch_trip,
    get_active_trip_for_driver,
    get_alert_by_id,
    get_driver_telemetry_summary,
    get_trip_by_id,
    get_user_by_id,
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
from backend.core.ml_engine import predict_trip_analytics, predict_vehicle_risk
from backend.core.preprocessing import get_active_dataset_summary
from backend.core.routing import INDIAN_CITIES, compute_optimal_route
from backend.routers.ml import TripMLPredictionOut, VehicleRiskOut


router = APIRouter(prefix="/api/fleet", tags=["Fleet Command"])


class VehicleCreateRequest(BaseModel):
    reg_no: str = Field(..., min_length=2, max_length=32)
    model: str = Field(..., min_length=2, max_length=80)
    vehicle_type: str = Field("Heavy Truck", min_length=2, max_length=60)
    fuel_capacity_l: float = Field(360.0, ge=20.0, le=2000.0)
    current_fuel_pct: float = Field(90.0, ge=0.0, le=100.0)
    odometer_km: float = Field(1200.0, ge=0.0, le=5_000_000.0)
    city: Optional[str] = Field("Bengaluru", max_length=60)
    lat: Optional[float] = Field(None, ge=-90.0, le=90.0)
    lon: Optional[float] = Field(None, ge=-180.0, le=180.0)


class VehicleHealthRequest(BaseModel):
    engine_status: Literal["Healthy", "Warning", "Critical"]
    engine_temp_c: float = Field(..., ge=20.0, le=160.0)
    tire_status: Literal["Healthy", "Warning", "Critical"]
    tire_psi: float = Field(..., ge=10.0, le=180.0)
    brake_status: Literal["Healthy", "Warning", "Critical"]
    battery_status: Literal["Healthy", "Warning", "Critical"]
    current_fuel_pct: float = Field(..., ge=0.0, le=100.0)
    odometer_km: float = Field(..., ge=0.0, le=5_000_000.0)
    overall_health: Literal["Fit", "Unfit"]
    operational_status: Literal["Active", "Idle", "Maintenance"]
    clear_issue: bool = False


class DriverApprovalRequest(BaseModel):
    action: Literal["approve", "assign", "reject"]
    assigned_vehicle_id: Optional[int] = Field(None, ge=1)


class RoutePreviewRequest(BaseModel):
    origin_name: str = Field(..., min_length=1, max_length=80)
    origin_lat: float = Field(..., ge=-90.0, le=90.0)
    origin_lon: float = Field(..., ge=-180.0, le=180.0)
    dest_name: str = Field(..., min_length=1, max_length=80)
    dest_lat: float = Field(..., ge=-90.0, le=90.0)
    dest_lon: float = Field(..., ge=-180.0, le=180.0)
    mileage_km_per_l: float = Field(4.0, ge=1.0, le=30.0)
    cargo_weight_tons: float = Field(10.0, ge=0.0, le=200.0)
    traffic_level: float = Field(4.5, ge=1.0, le=10.0)
    weather_severity: float = Field(0.2, ge=0.0, le=1.0)
    driver_id: Optional[int] = Field(None, ge=1)
    vehicle_id: Optional[int] = Field(None, ge=1)


class DispatchTripRequest(BaseModel):
    driver_id: int = Field(..., ge=1)
    vehicle_id: int = Field(..., ge=1)
    origin_name: str = Field(..., min_length=1, max_length=80)
    origin_lat: float = Field(..., ge=-90.0, le=90.0)
    origin_lon: float = Field(..., ge=-180.0, le=180.0)
    dest_name: str = Field(..., min_length=1, max_length=80)
    dest_lat: float = Field(..., ge=-90.0, le=90.0)
    dest_lon: float = Field(..., ge=-180.0, le=180.0)
    mileage_km_per_l: float = Field(4.0, ge=1.0, le=30.0)
    cargo_item: str = Field("General Commercial Freight", min_length=2, max_length=120)
    cargo_weight_tons: float = Field(10.0, ge=0.0, le=200.0)
    traffic_level: float = Field(4.5, ge=1.0, le=10.0)
    weather_severity: float = Field(0.2, ge=0.0, le=1.0)
    dispatch_note: str = Field(
        "Follow shortest highway corridor and maintain eco-cruise speed.",
        max_length=300,
    )


class TripStatusUpdateRequest(BaseModel):
    new_status: Literal["Assigned", "In_Progress", "Completed", "Hold"]
    distance_travelled_km: Optional[float] = Field(None, ge=0.0, le=50_000.0)
    fuel_consumed_l: Optional[float] = Field(None, ge=0.0, le=20_000.0)


class ReportIssueRequest(BaseModel):
    subsystem: Literal["Engine", "Tires", "Brakes", "Battery"]
    severity: Literal["Warning", "Critical"]
    issue_description: str = Field(..., min_length=3, max_length=400)
    mark_unfit: bool = True


# ---------------------------------------------------
# EXPLICIT PYDANTIC RESPONSE SCHEMAS
# ---------------------------------------------------

class CityOut(BaseModel):
    name: str
    lat: float
    lon: float


class PublicVehicleOut(BaseModel):
    id: int
    reg_no: str
    model: str
    vehicle_type: str = "Heavy Truck"
    fuel_capacity_l: float
    current_fuel_pct: float
    odometer_km: float
    engine_status: str
    engine_temp_c: float
    tire_status: str
    tire_psi: float
    brake_status: str
    battery_status: str
    overall_health: str
    lat: float
    lon: float
    operational_status: str
    issue_report: str = ""
    assigned_driver: Optional[str] = None
    ml_risk: Optional[VehicleRiskOut] = None


class VehicleOut(PublicVehicleOut):
    issue_reported_by: str = ""
    assigned_driver_id: Optional[int] = None


class TripOut(BaseModel):
    id: int
    driver_id: int
    vehicle_id: int
    origin_name: str
    origin_lat: float
    origin_lon: float
    dest_name: str
    dest_lat: float
    dest_lon: float
    shortest_distance_km: float
    estimated_fuel_l: float
    distance_travelled_km: float
    fuel_consumed_l: float
    trip_status: str
    cargo_item: str = ""
    cargo_weight_tons: float = 0.0
    dispatch_note: str = ""
    created_at: Optional[str] = None
    driver_name: Optional[str] = None
    driver_safety_score: Optional[float] = None
    vehicle_reg_no: Optional[str] = None
    vehicle_model: Optional[str] = None


class AlertOut(BaseModel):
    id: int
    vehicle_id: int
    driver_id: Optional[int] = None
    issue_type: str
    description: str
    status: str
    created_at: Optional[str] = None
    vehicle_reg_no: Optional[str] = None
    vehicle_model: Optional[str] = None
    driver_name: Optional[str] = None


class SafeDriverOut(BaseModel):
    id: int
    username: str
    email: str
    role: str
    phone: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    license_no: Optional[str] = None
    license_type: Optional[str] = None
    license_expiry: Optional[str] = None
    experience_years: Optional[int] = 0
    safety_score: Optional[float] = 90.0
    approval_status: str
    assigned_vehicle_id: Optional[int] = None
    requested_vehicle_no: Optional[str] = ""
    created_at: Optional[str] = None
    assigned_reg_no: Optional[str] = None
    assigned_model: Optional[str] = None
    assigned_vehicle_health: Optional[str] = None


class OverviewStatsOut(BaseModel):
    total_vehicles: int
    fit_count: int
    active_trips: int
    open_alerts_count: int


class OverviewResponse(BaseModel):
    vehicles: List[PublicVehicleOut]
    dataset_summary: Dict[str, Any]
    cities: List[CityOut]
    stats: OverviewStatsOut


class SearchModuleOut(BaseModel):
    key: str
    path: str
    label: str
    icon: str


class SearchResponse(BaseModel):
    modules: List[SearchModuleOut]
    vehicles: List[PublicVehicleOut]
    trips: List[TripOut]
    drivers: List[SafeDriverOut]


class OwnerKpisOut(BaseModel):
    total_vehicles: int
    fit_units: int
    active_count: int
    idle_count: int
    maintenance_count: int
    pending_drivers: int
    open_alerts: int
    total_alerts: int


class OwnerDashboardResponse(BaseModel):
    vehicles: List[VehicleOut]
    drivers: List[SafeDriverOut]
    trips: List[TripOut]
    alerts: List[AlertOut]
    open_alerts: List[AlertOut]
    cities: List[CityOut]
    kpis: OwnerKpisOut


class WaypointOut(BaseModel):
    name: str
    lat: float
    lon: float


class RoutePlanOut(BaseModel):
    shortest_distance_km: float
    estimated_fuel_l: float
    estimated_duration_hrs: float
    waypoints: List[WaypointOut]
    corridor_mode: str
    ml_prediction: Optional[TripMLPredictionOut] = None


class CreateVehicleResponse(BaseModel):
    vehicle: VehicleOut


class UpdateHealthResponse(BaseModel):
    ok: bool
    vehicle: VehicleOut


class OkResponse(BaseModel):
    ok: bool


class DispatchTripResponse(BaseModel):
    trip: TripOut
    route_plan: RoutePlanOut


class TelemetrySummaryOut(BaseModel):
    total_trips: int
    total_distance_km: float
    total_fuel_l: float
    fuel_efficiency_km_l: float


class LicenseStatusOut(BaseModel):
    days_left_label: str
    accent: str
    warning_msg: Optional[str] = None


class DriverDashboardResponse(BaseModel):
    driver: SafeDriverOut
    assigned_vehicle: Optional[VehicleOut] = None
    active_trip: Optional[TripOut] = None
    route_info: Optional[RoutePlanOut] = None
    telemetry_summary: TelemetrySummaryOut
    trips: List[TripOut]
    vehicle_alerts: List[AlertOut]
    blockers: List[str]
    is_ready: bool
    license_status: LicenseStatusOut


class ReportIssueResponse(BaseModel):
    alert: AlertOut


def _cities_payload() -> List[Dict[str, Any]]:
    return [{"name": k, "lat": v[0], "lon": v[1]} for k, v in INDIAN_CITIES.items()]


def _sanitize_public_vehicle(v: Dict[str, Any], authenticated: bool) -> Dict[str, Any]:
    out = {k: val for k, val in v.items() if k not in ("assigned_driver_id", "issue_reported_by")}
    if not authenticated:
        out["assigned_driver"] = "Assigned" if v.get("assigned_driver") else None
    return out


def _attach_vehicle_ml(vehicles: List[Dict[str, Any]], open_alerts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    alert_counts: Dict[int, int] = {}
    for a in open_alerts:
        vid = int(a["vehicle_id"])
        alert_counts[vid] = alert_counts.get(vid, 0) + 1
    enriched = []
    for v in vehicles:
        item = dict(v)
        item["ml_risk"] = predict_vehicle_risk(item, alert_counts.get(int(item["id"]), 0))
        enriched.append(item)
    return enriched


def _route_with_ml(
    origin_name: str,
    origin_lat: float,
    origin_lon: float,
    dest_name: str,
    dest_lat: float,
    dest_lon: float,
    mileage_km_per_l: float = 4.0,
    cargo_weight_tons: float = 10.0,
    driver_safety_score: float = 92.0,
    traffic_level: float = 4.5,
    weather_severity: float = 0.2,
    vehicle_health_risk_pct: float = 15.0,
) -> Dict[str, Any]:
    plan = compute_optimal_route(
        origin_name=origin_name,
        origin_lat=origin_lat,
        origin_lon=origin_lon,
        dest_name=dest_name,
        dest_lat=dest_lat,
        dest_lon=dest_lon,
        mileage_km_per_l=mileage_km_per_l,
    )
    plan["ml_prediction"] = predict_trip_analytics(
        shortest_distance_km=float(plan["shortest_distance_km"]),
        mileage_km_per_l=mileage_km_per_l,
        cargo_weight_tons=cargo_weight_tons,
        driver_safety_score=driver_safety_score,
        traffic_level=traffic_level,
        weather_severity=weather_severity,
        vehicle_health_risk_pct=vehicle_health_risk_pct,
    )
    return plan


@router.get("/overview", response_model=OverviewResponse)
def get_public_overview(user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    vehicles = list_vehicles()
    trips = list_trips()
    open_alerts = list_maintenance_alerts(status="Open")
    ds_summary = get_active_dataset_summary()
    is_auth = user is not None
    enriched = _attach_vehicle_ml(vehicles, open_alerts)
    return {
        "vehicles": [_sanitize_public_vehicle(v, authenticated=is_auth) for v in enriched],
        "dataset_summary": ds_summary,
        "cities": _cities_payload(),
        "stats": {
            "total_vehicles": len(vehicles),
            "fit_count": sum(1 for v in vehicles if v["overall_health"] == "Fit"),
            "active_trips": sum(1 for t in trips if t["trip_status"] in ("Assigned", "In_Progress")),
            "open_alerts_count": len(open_alerts),
        },
    }


@router.get("/search", response_model=SearchResponse)
def global_search(
    q: str = Query("", max_length=80),
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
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

    if not user:
        return {
            "modules": matched_modules,
            "vehicles": [],
            "trips": [],
            "drivers": [],
        }

    all_vehicles = list_vehicles()
    if user["role"] == "driver":
        assigned_id = user.get("assigned_vehicle_id")
        scoped_vehicles = [v for v in all_vehicles if v["id"] == assigned_id]
        scoped_trips = list_trips(driver_id=user["id"])
    else:
        scoped_vehicles = all_vehicles
        scoped_trips = list_trips()

    matched_vehicles = [
        _sanitize_public_vehicle(v, authenticated=True)
        for v in scoped_vehicles
        if query in v["reg_no"].lower()
        or query in v["model"].lower()
        or query in v.get("vehicle_type", "").lower()
        or query in v["overall_health"].lower()
        or query in v["operational_status"].lower()
    ][:6]

    matched_trips = [
        t for t in scoped_trips
        if query in t["origin_name"].lower()
        or query in t["dest_name"].lower()
        or query in t.get("vehicle_reg_no", "").lower()
        or query in (t.get("cargo_item") or "").lower()
        or query in t.get("trip_status", "").lower()
    ][:5]

    matched_drivers = []
    if user["role"] == "owner":
        matched_drivers = [
            {k: val for k, val in d.items() if k != "password_hash"}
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


@router.get("/owner/dashboard", response_model=OwnerDashboardResponse)
def get_owner_dashboard(_=Depends(require_owner)):
    vehicles = list_vehicles()
    drivers = [{k: v for k, v in d.items() if k != "password_hash"} for d in list_drivers()]
    trips = list_trips()
    alerts = list_maintenance_alerts()
    open_alerts = [a for a in alerts if a["status"] == "Open"]
    enriched_vehicles = _attach_vehicle_ml(vehicles, open_alerts)
    return {
        "vehicles": enriched_vehicles,
        "drivers": drivers,
        "trips": trips,
        "alerts": alerts,
        "open_alerts": open_alerts,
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


@router.post("/owner/vehicles", response_model=CreateVehicleResponse)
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


@router.put("/owner/vehicles/{vehicle_id}/health", response_model=UpdateHealthResponse)
def owner_update_vehicle_health(
    vehicle_id: int = ApiPath(..., ge=1),
    payload: VehicleHealthRequest = ...,
    _=Depends(require_owner),
):
    if not get_vehicle_by_id(vehicle_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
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
    updated = get_vehicle_by_id(vehicle_id)
    if updated:
        open_alerts = list_maintenance_alerts(status="Open", vehicle_id=vehicle_id)
        updated["ml_risk"] = predict_vehicle_risk(updated, len(open_alerts))
    return {"ok": True, "vehicle": updated}


@router.post("/owner/alerts/{alert_id}/resolve", response_model=OkResponse)
def owner_resolve_alert(
    alert_id: int = ApiPath(..., ge=1),
    mark_vehicle_fit: bool = True,
    _=Depends(require_owner),
):
    if not get_alert_by_id(alert_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance alert not found.")
    resolve_maintenance_alert(alert_id, mark_vehicle_fit=mark_vehicle_fit)
    return {"ok": True}


@router.post("/owner/drivers/{driver_id}/approval", response_model=OkResponse)
def owner_driver_approval(
    driver_id: int = ApiPath(..., ge=1),
    payload: DriverApprovalRequest = ...,
    _=Depends(require_owner),
):
    target_user = get_user_by_id(driver_id)
    if not target_user or target_user.get("role") != "driver":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver account not found.")
    if payload.assigned_vehicle_id is not None and not get_vehicle_by_id(payload.assigned_vehicle_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assigned vehicle not found.")

    if payload.action == "approve":
        update_driver_approval(driver_id, "approved", payload.assigned_vehicle_id)
    elif payload.action == "assign":
        assign_vehicle_to_driver(driver_id, payload.assigned_vehicle_id)
    else:
        update_driver_approval(driver_id, "rejected", None)
    return {"ok": True}


@router.post("/owner/route-preview", response_model=RoutePlanOut)
def owner_route_preview(payload: RoutePreviewRequest, _=Depends(require_owner)):
    safety = 92.0
    if payload.driver_id:
        drv = get_user_by_id(payload.driver_id)
        if drv:
            safety = float(drv.get("safety_score") or 92.0)

    veh_risk_pct = 15.0
    if payload.vehicle_id:
        veh = get_vehicle_by_id(payload.vehicle_id)
        if veh:
            open_cnt = len(list_maintenance_alerts(status="Open", vehicle_id=payload.vehicle_id))
            veh_risk_pct = float(predict_vehicle_risk(veh, open_cnt)["risk_score_pct"])

    return _route_with_ml(
        origin_name=payload.origin_name,
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        dest_name=payload.dest_name,
        dest_lat=payload.dest_lat,
        dest_lon=payload.dest_lon,
        mileage_km_per_l=payload.mileage_km_per_l,
        cargo_weight_tons=payload.cargo_weight_tons,
        driver_safety_score=safety,
        traffic_level=payload.traffic_level,
        weather_severity=payload.weather_severity,
        vehicle_health_risk_pct=veh_risk_pct,
    )


@router.post("/owner/trips", response_model=DispatchTripResponse)
def owner_dispatch_trip(payload: DispatchTripRequest, _=Depends(require_owner)):
    target_driver = get_user_by_id(payload.driver_id)
    if not target_driver or target_driver.get("role") != "driver":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found.")
    if target_driver.get("approval_status") != "approved":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Driver must be approved before dispatch.")
    target_vehicle = get_vehicle_by_id(payload.vehicle_id)
    if not target_vehicle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    if target_vehicle.get("overall_health") != "Fit":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot dispatch an Unfit vehicle.")

    open_cnt = len(list_maintenance_alerts(status="Open", vehicle_id=payload.vehicle_id))
    veh_risk_pct = float(predict_vehicle_risk(target_vehicle, open_cnt)["risk_score_pct"])
    route_plan = _route_with_ml(
        origin_name=payload.origin_name,
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        dest_name=payload.dest_name,
        dest_lat=payload.dest_lat,
        dest_lon=payload.dest_lon,
        mileage_km_per_l=payload.mileage_km_per_l,
        cargo_weight_tons=payload.cargo_weight_tons,
        driver_safety_score=float(target_driver.get("safety_score") or 92.0),
        traffic_level=payload.traffic_level,
        weather_severity=payload.weather_severity,
        vehicle_health_risk_pct=veh_risk_pct,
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


@router.put("/trips/{trip_id}/status", response_model=OkResponse)
def update_trip_status_endpoint(
    trip_id: int = ApiPath(..., ge=1),
    payload: TripStatusUpdateRequest = ...,
    user: Dict[str, Any] = Depends(get_current_user),
):
    trip = get_trip_by_id(trip_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found.")
    if user["role"] == "driver" and trip["driver_id"] != user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your assigned trip.")
    if user["role"] not in ("owner", "driver"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized role.")

    dist_done = payload.distance_travelled_km
    fuel_done = payload.fuel_consumed_l
    if payload.new_status == "Completed":
        if dist_done is None:
            dist_done = trip["shortest_distance_km"]
        if fuel_done is None:
            fuel_done = trip["estimated_fuel_l"]

    update_trip_status(trip_id, payload.new_status, dist_done, fuel_done)
    return {"ok": True}


@router.get("/driver/dashboard", response_model=DriverDashboardResponse)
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

    vehicle_alerts = (
        list_maintenance_alerts(vehicle_id=assigned_vehicle["id"])
        if assigned_vehicle
        else []
    )
    if assigned_vehicle:
        open_cnt = sum(1 for a in vehicle_alerts if a.get("status") == "Open")
        assigned_vehicle["ml_risk"] = predict_vehicle_risk(assigned_vehicle, open_cnt)

    route_info = None
    if active_trip:
        veh_risk_pct = float(assigned_vehicle["ml_risk"]["risk_score_pct"]) if assigned_vehicle and assigned_vehicle.get("ml_risk") else 15.0
        route_info = _route_with_ml(
            active_trip["origin_name"],
            active_trip["origin_lat"],
            active_trip["origin_lon"],
            active_trip["dest_name"],
            active_trip["dest_lat"],
            active_trip["dest_lon"],
            cargo_weight_tons=float(active_trip.get("cargo_weight_tons") or 10.0),
            driver_safety_score=float(driver.get("safety_score") or 92.0),
            vehicle_health_risk_pct=veh_risk_pct,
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


@router.post("/driver/report-issue", response_model=ReportIssueResponse)
def driver_report_issue(payload: ReportIssueRequest, driver: Dict[str, Any] = Depends(require_driver)):
    if not driver.get("assigned_vehicle_id"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Issue reporting unlocks once a vehicle is assigned to your profile.",
        )
    if not get_vehicle_by_id(driver["assigned_vehicle_id"]):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned vehicle no longer exists.",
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
