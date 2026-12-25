from typing import List, Literal, Optional

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from backend.core.ml_engine import get_ml_status, predict_trip_analytics, predict_vehicle_risk
from backend.limiter import limiter


router = APIRouter(prefix="/api/ml", tags=["Machine Learning"])


class VehicleMLInput(BaseModel):
    engine_status: Literal["Healthy", "Warning", "Critical"] = "Healthy"
    engine_temp_c: float = Field(85.0, ge=20.0, le=160.0)
    tire_status: Literal["Healthy", "Warning", "Critical"] = "Healthy"
    tire_psi: float = Field(105.0, ge=10.0, le=180.0)
    brake_status: Literal["Healthy", "Warning", "Critical"] = "Healthy"
    battery_status: Literal["Healthy", "Warning", "Critical"] = "Healthy"
    current_fuel_pct: float = Field(80.0, ge=0.0, le=100.0)
    odometer_km: float = Field(35000.0, ge=0.0, le=5_000_000.0)
    overall_health: Literal["Fit", "Unfit"] = "Fit"
    open_alert_count: int = Field(0, ge=0, le=20)


class VehicleRiskOut(BaseModel):
    risk_score_pct: float
    risk_tier: str
    confidence_pct: float
    predicted_service_days: int
    top_drivers: List[str]
    recommendation: str
    accent: str
    model_name: str


class RouteMLInput(BaseModel):
    shortest_distance_km: float = Field(..., ge=0.0, le=10_000.0)
    mileage_km_per_l: float = Field(4.0, ge=1.0, le=30.0)
    cargo_weight_tons: float = Field(10.0, ge=0.0, le=200.0)
    driver_safety_score: float = Field(92.0, ge=40.0, le=100.0)
    traffic_level: float = Field(5.0, ge=1.0, le=10.0)
    weather_severity: float = Field(0.2, ge=0.0, le=1.0)
    route_risk_level: float = Field(4.5, ge=0.0, le=10.0)
    vehicle_health_risk_pct: float = Field(15.0, ge=0.0, le=100.0)


class TripMLPredictionOut(BaseModel):
    base_fuel_l: float
    ml_predicted_fuel_l: float
    fuel_delta_pct: float
    base_eta_hours: float
    predicted_delay_hours: float
    adjusted_eta_hours: float
    delay_probability_pct: float
    dispatch_risk_level: str
    risk_confidence_pct: float
    contributing_factors: List[str]
    safety_advisory: str
    model_name: str


class MLModelMetricsOut(BaseModel):
    name: str
    training_rows: int
    tier_accuracy: Optional[float] = None
    risk_score_r2: Optional[float] = None
    eta_delay_r2: Optional[float] = None
    eta_delay_mae_hrs: Optional[float] = None
    fuel_mult_r2: Optional[float] = None
    fuel_mult_mae: Optional[float] = None
    test_accuracy: Optional[float] = None
    classes: Optional[List[str]] = None


class MLStatusResponse(BaseModel):
    ready: bool
    bundle_version: int
    trained_at: str
    persisted_artifact: bool
    models: List[MLModelMetricsOut]


@router.get("/status", response_model=MLStatusResponse)
def ml_status():
    return get_ml_status()


@router.post("/predict-vehicle", response_model=VehicleRiskOut)
@limiter.limit("40/minute")
def ml_predict_vehicle(request: Request, payload: VehicleMLInput):
    return predict_vehicle_risk(
        payload.model_dump(),
        open_alert_count=payload.open_alert_count,
    )


@router.post("/predict-route", response_model=TripMLPredictionOut)
@limiter.limit("40/minute")
def ml_predict_route(request: Request, payload: RouteMLInput):
    return predict_trip_analytics(
        shortest_distance_km=payload.shortest_distance_km,
        mileage_km_per_l=payload.mileage_km_per_l,
        cargo_weight_tons=payload.cargo_weight_tons,
        driver_safety_score=payload.driver_safety_score,
        traffic_level=payload.traffic_level,
        weather_severity=payload.weather_severity,
        route_risk_level=payload.route_risk_level,
        vehicle_health_risk_pct=payload.vehicle_health_risk_pct,
    )
