import logging
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.config import MAX_CSV_UPLOAD_BYTES
from backend.core.analytics import (
    cluster_idling_hotspots,
    compute_route_detour_ratios,
    detect_fuel_anomalies,
)
from backend.core.generic_analytics import (
    build_dynamic_kpis,
    detect_generic_anomalies,
    profile_dataframe,
)
from backend.core.preprocessing import (
    DEFAULT_DATASET_ID,
    _load_registry,
    _needs_schema_mapper,
    delete_dataset,
    get_active_dataset_id,
    get_cached_generic_df,
    get_dataset_mode_info,
    guess_column_mapping,
    list_available_datasets,
    load_telematics_for_entry,
    read_csv_flexible,
    save_uploaded_dataset,
    set_active_dataset_id,
    set_dataset_column_mapping,
    set_dataset_mode_override,
)
from backend.limiter import limiter


router = APIRouter(prefix="/api/datasets", tags=["Datasets & Analytics"])
logger = logging.getLogger("fleet_os.datasets")

_ALLOWED_CSV_CONTENT_TYPES = {
    "text/csv",
    "application/csv",
    "application/vnd.ms-excel",
    "text/plain",
    "application/octet-stream",
    "",
}


def _validate_dataset_id_safe(dataset_id: str) -> str:
    clean = (dataset_id or "").strip()
    if not clean or len(clean) > 160 or ".." in clean or "/" in clean or "\\" in clean or "\x00" in clean:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid dataset identifier.")
    return clean


class SelectDatasetRequest(BaseModel):
    dataset_id: str = Field(..., min_length=1, max_length=160)


class ModeOverrideRequest(BaseModel):
    mode: Literal["auto", "telematics", "generic"]


class MappingRequest(BaseModel):
    col_map: Dict[str, Optional[str]] = Field(..., max_length=16)


class CustomChartRequest(BaseModel):
    chart_type: Literal["Bar", "Line", "Scatter", "Pie", "Box", "Histogram"] = "Bar"
    x_col: str = Field(..., min_length=1, max_length=120)
    y_col: str = Field("Record Count", min_length=1, max_length=120)
    agg_mode: Literal["Sum", "Mean", "Median", "Max", "Count", "Raw Points"] = "Sum"
    color_col: str = Field("None", min_length=1, max_length=120)
    cat1_col: Optional[str] = Field(None, max_length=120)
    cat1_val: Optional[str] = Field(None, max_length=120)
    cat2_col: Optional[str] = Field(None, max_length=120)
    cat2_val: Optional[str] = Field(None, max_length=120)
    num_min: Optional[float] = None
    num_max: Optional[float] = None
    date_start: Optional[str] = Field(None, max_length=32)
    date_end: Optional[str] = Field(None, max_length=32)


class DatasetModeInfoOut(BaseModel):
    mode: str
    auto_mode: str
    override: str
    has_geo: bool
    lat_col: Optional[str] = None
    lon_col: Optional[str] = None
    col_map: Dict[str, Optional[str]] = {}
    reason: str


class DatasetItemOut(BaseModel):
    id: str
    name: str
    label: str
    short_label: str
    size_str: str
    is_default: bool
    deletable: bool
    mode_info: DatasetModeInfoOut


class DatasetCatalogResponse(BaseModel):
    datasets: List[DatasetItemOut]
    active_dataset_id: str
    active_dataset: Optional[DatasetItemOut] = None


class UploadDatasetResponse(DatasetCatalogResponse):
    uploaded_mode: str
    message: str


class DeleteDatasetResponse(DatasetCatalogResponse):
    message: str


class SchemaPreviewResponse(BaseModel):
    columns: List[str]
    needs_mapper: bool
    saved_map: Optional[Dict[str, Optional[str]]] = None
    guessed_map: Dict[str, Optional[str]]
    active_map: Dict[str, Optional[str]]


class MappingOkResponse(BaseModel):
    ok: bool
    catalog: DatasetCatalogResponse


def _clean_scalar(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        if math.isnan(val) or math.isinf(val):
            return None
        return float(val)
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    if isinstance(val, pd.Timestamp):
        return None if pd.isna(val) else val.isoformat(sep=" ")
    if pd.isna(val):
        return None
    return val


def _df_to_records(df: pd.DataFrame, max_rows: Optional[int] = None) -> List[Dict[str, Any]]:
    sub = df.head(max_rows) if max_rows is not None else df
    rows: List[Dict[str, Any]] = []
    cols = [str(c) for c in sub.columns]
    for raw_row in sub.itertuples(index=False, name=None):
        rows.append({col: _clean_scalar(val) for col, val in zip(cols, raw_row)})
    return rows


def _catalog_payload() -> Dict[str, Any]:
    datasets = list_available_datasets()
    active_id = get_active_dataset_id()
    items = []
    active_item = None
    for d in datasets:
        m_info = get_dataset_mode_info(d)
        item = {
            "id": d["id"],
            "name": d["name"],
            "label": d["label"],
            "short_label": d["short_label"],
            "size_str": d["size_str"],
            "is_default": d["is_default"],
            "deletable": d["deletable"],
            "mode_info": m_info,
        }
        items.append(item)
        if d["id"] == active_id:
            active_item = item

    return {
        "datasets": items,
        "active_dataset_id": active_id,
        "active_dataset": active_item or (items[0] if items else None),
    }


def _resolve_active_telematics_or_guard() -> Dict[str, Any]:
    datasets = {d["id"]: d for d in list_available_datasets()}
    active_id = get_active_dataset_id()
    entry = datasets.get(active_id)
    if not entry:
        raise HTTPException(status_code=404, detail="No active dataset available.")
    mode_info = get_dataset_mode_info(entry)
    if mode_info["mode"] == "generic":
        return {
            "guarded": True,
            "entry": {
                "id": entry["id"],
                "name": entry["name"],
                "reason": mode_info["reason"],
            },
            "df": None,
        }
    try:
        df = load_telematics_for_entry(entry)
        if df.empty:
            return {
                "guarded": True,
                "entry": {
                    "id": entry["id"],
                    "name": entry["name"],
                    "reason": "Selected CSV produced 0 valid numeric GPS rows.",
                },
                "df": None,
            }
        return {"guarded": False, "entry": entry, "df": df}
    except Exception:
        logger.exception("Failed loading telemetry dataset %s", entry.get("id"))
        return {
            "guarded": True,
            "entry": {
                "id": entry["id"],
                "name": entry["name"],
                "reason": "Could not parse telemetry schema for this CSV. Opened safeguard.",
            },
            "df": None,
        }


@router.get("", response_model=DatasetCatalogResponse)
def get_datasets_catalog():
    return _catalog_payload()


@router.post("/select", response_model=DatasetCatalogResponse)
def select_dataset(payload: SelectDatasetRequest):
    ds_id = _validate_dataset_id_safe(payload.dataset_id)
    valid_ids = {d["id"] for d in list_available_datasets()}
    if ds_id not in valid_ids:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    set_active_dataset_id(ds_id)
    return _catalog_payload()


@router.post("/upload", response_model=UploadDatasetResponse)
@limiter.limit("10/minute")
async def upload_dataset(request: Request, file: UploadFile = File(...)):
    orig_name = Path(file.filename or "").name
    if Path(orig_name).suffix.lower() != ".csv":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv dataset files are accepted.",
        )
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type not in _ALLOWED_CSV_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported media type; please upload a valid CSV file.",
        )

    chunks = []
    total_size = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_CSV_UPLOAD_BYTES:
            max_mb = MAX_CSV_UPLOAD_BYTES // (1024 * 1024)
            raise HTTPException(
                status_code=413,
                detail=f"CSV file exceeds the {max_mb} MB upload limit.",
            )
        chunks.append(chunk)
    content = b"".join(chunks)

    try:
        saved = save_uploaded_dataset(orig_name or "uploaded.csv", content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception:
        logger.exception("Unexpected error parsing uploaded CSV")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not parse the uploaded CSV file. Please check encoding and formatting.",
        )

    cat = _catalog_payload()
    cat["uploaded_mode"] = saved["mode_info"]["mode"]
    cat["message"] = f"Added & activated {saved['name']} ({saved['mode_info']['mode']} mode)."
    return cat


@router.delete("/{dataset_id:path}", response_model=DeleteDatasetResponse)
def remove_dataset(dataset_id: str):
    ds_id = _validate_dataset_id_safe(dataset_id)
    ok, msg, new_active = delete_dataset(ds_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    cat = _catalog_payload()
    cat["message"] = msg
    cat["active_dataset_id"] = new_active
    return cat


@router.post("/{dataset_id:path}/mode", response_model=DatasetCatalogResponse)
def update_dataset_mode(dataset_id: str, payload: ModeOverrideRequest):
    ds_id = _validate_dataset_id_safe(dataset_id)
    valid_ids = {d["id"] for d in list_available_datasets()}
    if ds_id not in valid_ids:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    set_dataset_mode_override(ds_id, payload.mode)
    return _catalog_payload()


@router.get("/schema-preview/{dataset_id:path}", response_model=SchemaPreviewResponse)
def get_schema_preview(dataset_id: str):
    ds_id = _validate_dataset_id_safe(dataset_id)
    datasets = {d["id"]: d for d in list_available_datasets()}
    entry = datasets.get(ds_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    try:
        preview = read_csv_flexible(entry["path"], nrows=5)
    except Exception:
        raise HTTPException(status_code=400, detail="Unable to read CSV schema preview.")
    cols = [str(c) for c in preview.columns]
    reg = _load_registry()
    saved_map = reg.get("mappings", {}).get(ds_id)
    guessed = guess_column_mapping(cols)
    return {
        "columns": cols,
        "needs_mapper": _needs_schema_mapper(cols),
        "saved_map": saved_map,
        "guessed_map": guessed,
        "active_map": saved_map or guessed,
    }


@router.post("/{dataset_id:path}/mapping", response_model=MappingOkResponse)
def update_dataset_mapping(dataset_id: str, payload: MappingRequest):
    ds_id = _validate_dataset_id_safe(dataset_id)
    datasets = {d["id"]: d for d in list_available_datasets()}
    if ds_id not in datasets:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    set_dataset_column_mapping(ds_id, payload.col_map)
    return {"ok": True, "catalog": _catalog_payload()}


@router.get("/analytics/idling")
def analytics_idling(
    vehicle: str = Query("All Vehicles"),
    fuel_threshold: float = Query(0.5, ge=0.05, le=10.0),
    speed_limit: float = Query(5.0, ge=0.0, le=30.0),
    currency: str = Query("₹"),
    fuel_cost: float = Query(95.0, ge=1.0, le=500.0),
):
    res = _resolve_active_telematics_or_guard()
    if res["guarded"]:
        return {"guarded": True, "dataset": res["entry"]}

    df: pd.DataFrame = res["df"]
    vehicles = sorted(df["Vehicle_ID"].unique().tolist())

    fdf = df[df["Vehicle_ID"] == vehicle].copy() if vehicle != "All Vehicles" else df.copy()
    fdf["Is_Idling"] = (fdf["Speed_KMH"] <= speed_limit) & (fdf["fuel_consumption_rate"] > fuel_threshold)
    fdf["Idle_Minutes"] = np.where(
        fdf["Is_Idling"],
        np.where(fdf["Time_Delta_Minutes"] > 0, fdf["Time_Delta_Minutes"], 1.0),
        0.0,
    )
    fdf["Idle_Tier"] = np.where(
        ~fdf["Is_Idling"],
        "Moving",
        np.where(
            fdf["Idle_Minutes"] < 3.0,
            "Short Stop (<3 min)",
            np.where(
                fdf["Idle_Minutes"] <= 5.0,
                "Moderate Stop (3-5 min)",
                "Excessive Idling (>5 min)",
            ),
        ),
    )
    fdf["Fuel_Wasted"] = np.where(fdf["Is_Idling"], fdf["fuel_consumption_rate"], 0.0)
    fdf["Financial_Loss"] = (fdf["Fuel_Wasted"] * fuel_cost).round(2)

    idle_locations = fdf[fdf["Is_Idling"]].copy()
    total_idling = int(fdf["Is_Idling"].sum())
    short_stops = int((fdf["Idle_Tier"] == "Short Stop (<3 min)").sum())
    excessive_stops = int((fdf["Idle_Tier"] == "Excessive Idling (>5 min)").sum())
    total_fuel_wasted = round(float(fdf["Fuel_Wasted"].sum()), 2)
    total_loss = round(total_fuel_wasted * fuel_cost, 2)

    hotspots = cluster_idling_hotspots(fdf, fuel_cost_per_l=fuel_cost, n_clusters=8)

    if len(idle_locations) > 0:
        tier_counts = (
            idle_locations.groupby("Idle_Tier")
            .agg(Events=("Is_Idling", "count"), Fuel_Wasted_L=("Fuel_Wasted", "sum"))
            .reset_index()
        )
        tier_counts["Fuel_Wasted_L"] = tier_counts["Fuel_Wasted_L"].round(2)
        tier_counts["Financial_Loss"] = (tier_counts["Fuel_Wasted_L"] * fuel_cost).round(2)
    else:
        tier_counts = pd.DataFrame(columns=["Idle_Tier", "Events", "Fuel_Wasted_L", "Financial_Loss"])

    ranking = (
        fdf.groupby("Vehicle_ID")
        .agg(
            Total_Fuel_Wasted=("Fuel_Wasted", "sum"),
            Financial_Loss=("Financial_Loss", "sum"),
            Total_Idling_Events=("Is_Idling", "sum"),
            Avg_Speed=("Speed_KMH", "mean"),
        )
        .reset_index()
        .sort_values("Total_Fuel_Wasted", ascending=False)
    )
    for col in ("Total_Fuel_Wasted", "Financial_Loss", "Avg_Speed"):
        ranking[col] = ranking[col].round(2)

    map_points_df = idle_locations.dropna(subset=["vehicle_gps_latitude", "vehicle_gps_longitude"])
    if len(map_points_df) > 650:
        map_points_df = map_points_df.sample(650, random_state=42)

    timeline_df = idle_locations.sort_values("timestamp")
    if len(timeline_df) > 400:
        timeline_df = timeline_df.sample(400, random_state=42).sort_values("timestamp")

    anomalies = detect_fuel_anomalies(fdf, fuel_cost_per_l=fuel_cost)
    anomaly_impact = round(float(anomalies["Est_Financial_Impact"].sum()), 2) if not anomalies.empty else 0.0

    return {
        "guarded": False,
        "dataset_name": res["entry"]["name"],
        "vehicles": vehicles,
        "kpis": {
            "total_idling_events": total_idling,
            "short_stops": short_stops,
            "excessive_stops": excessive_stops,
            "total_fuel_wasted": total_fuel_wasted,
            "total_financial_loss": total_loss,
            "currency": currency,
            "fuel_cost": fuel_cost,
        },
        "map_points": _df_to_records(
            map_points_df[["Vehicle_ID", "vehicle_gps_latitude", "vehicle_gps_longitude", "Fuel_Wasted", "Idle_Tier"]]
        ) if not map_points_df.empty else [],
        "hotspot_clusters": _df_to_records(hotspots),
        "tier_breakdown": _df_to_records(tier_counts),
        "vehicle_ranking": _df_to_records(ranking),
        "timeline_events": _df_to_records(
            timeline_df[["Vehicle_ID", "timestamp", "fuel_consumption_rate", "Idle_Tier"]]
        ) if not timeline_df.empty else [],
        "anomalies": _df_to_records(anomalies, max_rows=50),
        "anomalies_count": int(len(anomalies)),
        "anomalies_impact": anomaly_impact,
    }


@router.get("/analytics/scorecard")
def analytics_scorecard(
    driver: str = Query("All Drivers"),
    currency: str = Query("₹"),
    fuel_cost: float = Query(95.0, ge=1.0, le=500.0),
):
    res = _resolve_active_telematics_or_guard()
    if res["guarded"]:
        return {"guarded": True, "dataset": res["entry"]}

    df: pd.DataFrame = res["df"]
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

    max_speed = float(driver_df["Avg_Speed"].max() or 1.0)
    max_fuel = float(driver_df["Fuel_Usage"].max() or 1.0)
    max_risk = float(driver_df["Risk_Raw"].max() or 1.0)

    driver_df["Driver_Behavior"] = ((driver_df["Avg_Speed"] / max_speed) * 100.0).round(2)
    driver_df["Risk_Score"] = ((driver_df["Fuel_Usage"] / max_fuel) * 100.0).round(2)
    driver_df["Fuel_Efficiency_Score"] = (100.0 - (driver_df["Fuel_Usage"] / max_fuel) * 100.0).round(2)
    driver_df["Safety_Score"] = (100.0 - (driver_df["Risk_Raw"] / max_risk) * 100.0).round(2)
    driver_df["Fuel_Spend"] = (driver_df["Fuel_Usage"] * fuel_cost).round(2)
    driver_df["Performance_Score"] = (
        driver_df["Driver_Behavior"] * 0.40
        + driver_df["Fuel_Efficiency_Score"] * 0.30
        + driver_df["Safety_Score"] * 0.30
    ).round(2)
    driver_df["Rank"] = driver_df["Performance_Score"].rank(ascending=False, method="dense").astype(int)
    driver_df = driver_df.sort_values("Performance_Score", ascending=False).reset_index(drop=True)
    driver_df["Fuel_Usage"] = driver_df["Fuel_Usage"].round(2)

    display_df = driver_df[driver_df["Vehicle_ID"] == driver] if driver != "All Drivers" else driver_df
    best_row = driver_df.iloc[0]
    worst_row = driver_df.iloc[-1]

    return {
        "guarded": False,
        "dataset_name": res["entry"]["name"],
        "drivers": driver_df["Vehicle_ID"].tolist(),
        "currency": currency,
        "kpis": {
            "top_performer": str(best_row["Vehicle_ID"]),
            "top_score": round(float(best_row["Performance_Score"]), 1),
            "avg_score": round(float(driver_df["Performance_Score"].mean()), 2),
            "drivers_evaluated": int(len(driver_df)),
            "avg_safety": round(float(driver_df["Safety_Score"].mean()), 2),
            "avg_fuel_efficiency": round(float(driver_df["Fuel_Efficiency_Score"].mean()), 2),
            "total_spend": round(float(driver_df["Fuel_Spend"].sum()), 0),
        },
        "leaderboard": _df_to_records(display_df),
        "all_drivers": _df_to_records(driver_df),
        "top_10": _df_to_records(driver_df.head(10)),
        "bottom_5": _df_to_records(driver_df.tail(5)),
        "best_driver": _df_to_records(driver_df.head(1))[0],
        "worst_driver": _df_to_records(driver_df.tail(1))[0],
    }


@router.get("/analytics/routes")
def analytics_routes(
    vehicle: str = Query("All Vehicles"),
    deviation_threshold: float = Query(10.0, ge=1.0, le=100.0),
    currency: str = Query("₹"),
    fuel_cost: float = Query(95.0, ge=1.0, le=500.0),
):
    res = _resolve_active_telematics_or_guard()
    if res["guarded"]:
        return {"guarded": True, "dataset": res["entry"]}

    df: pd.DataFrame = res["df"]
    vehicles = sorted(df["Vehicle_ID"].unique().tolist())
    fdf = df[df["Vehicle_ID"] == vehicle].copy() if vehicle != "All Vehicles" else df.copy()

    route_summary = (
        fdf.groupby("Vehicle_ID")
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
    avg_dist = float(route_summary["Total_Distance"].mean() or 0.0)
    route_summary["Route_Deviation"] = np.where(
        route_summary["Total_Distance"] > (avg_dist + deviation_threshold),
        "High",
        "Normal",
    )
    for col in ("Total_Distance", "Avg_Speed", "Fuel_Used"):
        route_summary[col] = route_summary[col].round(2)

    detour_df = compute_route_detour_ratios(fdf, fuel_cost_per_l=fuel_cost)
    avg_detour = round(float(detour_df["Detour_Ratio"].mean()), 2) if not detour_df.empty else 1.0
    detour_cost_total = round(float(detour_df["Detour_Fuel_Cost"].sum()), 2) if not detour_df.empty else 0.0

    map_points_df = fdf.dropna(subset=["vehicle_gps_latitude", "vehicle_gps_longitude"])
    if len(map_points_df) > 650:
        map_points_df = map_points_df.sample(650, random_state=42)

    timeline = fdf.groupby(fdf["timestamp"].dt.date)["Distance_KM"].sum().reset_index()
    timeline.columns = ["Date", "Distance_KM"]
    timeline["Date"] = timeline["Date"].astype(str)
    timeline["Distance_KM"] = timeline["Distance_KM"].round(2)

    sorted_eff = route_summary.sort_values("Route_Efficiency", ascending=False)
    return {
        "guarded": False,
        "dataset_name": res["entry"]["name"],
        "vehicles": vehicles,
        "currency": currency,
        "kpis": {
            "total_distance": round(float(fdf["Distance_KM"].sum()), 2),
            "avg_detour": avg_detour,
            "detour_cost_total": detour_cost_total,
            "avg_efficiency": round(float(route_summary["Route_Efficiency"].mean()), 2),
            "avg_speed": round(float(fdf["Speed_KMH"].mean()), 2),
            "fuel_used": round(float(fdf["fuel_consumption_rate"].sum()), 2),
        },
        "map_points": _df_to_records(
            map_points_df[["Vehicle_ID", "vehicle_gps_latitude", "vehicle_gps_longitude", "Distance_KM"]]
        ) if not map_points_df.empty else [],
        "detour_table": _df_to_records(detour_df),
        "distance_ranking": _df_to_records(route_summary.sort_values("Total_Distance", ascending=False)),
        "deviations": _df_to_records(route_summary[route_summary["Route_Deviation"] == "High"]),
        "timeline": _df_to_records(timeline),
        "top_vehicle": _df_to_records(sorted_eff.head(1))[0] if len(sorted_eff) else None,
        "bottom_vehicle": _df_to_records(sorted_eff.tail(1))[0] if len(sorted_eff) else None,
    }


@router.get("/analytics/overview")
def analytics_overview(
    vehicle: str = Query("All Vehicles"),
    currency: str = Query("₹"),
    fuel_cost: float = Query(95.0, ge=1.0, le=500.0),
):
    res = _resolve_active_telematics_or_guard()
    if res["guarded"]:
        return {"guarded": True, "dataset": res["entry"]}

    df: pd.DataFrame = res["df"]
    vehicles = sorted(df["Vehicle_ID"].unique().tolist())
    fdf = df[df["Vehicle_ID"] == vehicle] if vehicle != "All Vehicles" else df

    total_vehicles = int(df["Vehicle_ID"].nunique())
    total_distance = round(float(fdf["Distance_KM"].sum()), 2)
    avg_speed = round(float(fdf["Speed_KMH"].mean()), 2)
    fuel_used = round(float(fdf["fuel_consumption_rate"].sum()), 2)
    fuel_spend = round(fuel_used * fuel_cost, 2)
    anomalies = detect_fuel_anomalies(fdf, fuel_cost_per_l=fuel_cost)

    map_points_df = fdf.dropna(subset=["vehicle_gps_latitude", "vehicle_gps_longitude"])
    if len(map_points_df) > 650:
        map_points_df = map_points_df.sample(650, random_state=42)

    vehicle_counts = df["Vehicle_ID"].value_counts().reset_index()
    vehicle_counts.columns = ["Vehicle", "Records"]

    distance_df = df.groupby("Vehicle_ID")["Distance_KM"].sum().round(2).reset_index()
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
    for col in ("Avg_Speed", "Fuel_Usage", "Driver_Score"):
        driver_rank[col] = driver_rank[col].round(3)

    risk_values = (
        df["risk_score"].dropna().astype(float).head(2500).round(3).tolist()
        if "risk_score" in df.columns
        else []
    )

    return {
        "guarded": False,
        "dataset_name": res["entry"]["name"],
        "vehicles": vehicles,
        "currency": currency,
        "kpis": {
            "tracked_vehicles": total_vehicles,
            "telemetry_pings": int(len(fdf)),
            "total_distance": total_distance,
            "fuel_spend": fuel_spend,
            "fuel_used": fuel_used,
            "anomalies_count": int(len(anomalies)),
            "avg_speed": avg_speed,
        },
        "map_points": _df_to_records(
            map_points_df[["Vehicle_ID", "vehicle_gps_latitude", "vehicle_gps_longitude", "fuel_consumption_rate"]]
        ) if not map_points_df.empty else [],
        "vehicle_counts": _df_to_records(vehicle_counts),
        "distance_by_vehicle": _df_to_records(distance_df),
        "anomalies": _df_to_records(anomalies, max_rows=50),
        "driver_ranking": _df_to_records(driver_rank),
        "risk_values": risk_values,
    }


def _apply_explorer_filters(
    clean_df: pd.DataFrame,
    profile: Dict[str, Any],
    cat1_col: Optional[str] = None,
    cat1_val: Optional[str] = None,
    cat2_col: Optional[str] = None,
    cat2_val: Optional[str] = None,
    num_min: Optional[float] = None,
    num_max: Optional[float] = None,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
) -> pd.DataFrame:
    fdf = clean_df.copy()
    if cat1_col and cat1_val and cat1_val != "All" and cat1_col in fdf.columns:
        fdf = fdf[fdf[cat1_col].astype(str) == cat1_val]
    if cat2_col and cat2_val and cat2_val != "All" and cat2_col in fdf.columns:
        fdf = fdf[fdf[cat2_col].astype(str) == cat2_val]

    datetime_cols = profile["datetime_cols"]
    if datetime_cols and (date_start or date_end):
        dt_col = datetime_cols[0]
        if date_start:
            s_d = pd.to_datetime(date_start, errors="coerce")
            if not pd.isna(s_d):
                fdf = fdf[(fdf[dt_col] >= s_d) | fdf[dt_col].isna()]
        if date_end:
            e_d = pd.to_datetime(date_end, errors="coerce")
            if not pd.isna(e_d):
                fdf = fdf[(fdf[dt_col] <= e_d + pd.Timedelta(days=1)) | fdf[dt_col].isna()]

    p_num = profile["primary_numeric"]
    if p_num and p_num in fdf.columns and (num_min is not None or num_max is not None):
        vals = pd.to_numeric(fdf[p_num], errors="coerce")
        if num_min is not None:
            fdf = fdf[(vals >= num_min) | vals.isna()]
        if num_max is not None:
            fdf = fdf[(vals <= num_max) | vals.isna()]
    return fdf


@router.get("/explorer")
def explorer_overview(
    cat1_val: Optional[str] = Query(None),
    cat2_val: Optional[str] = Query(None),
    num_min: Optional[float] = Query(None),
    num_max: Optional[float] = Query(None),
    date_start: Optional[str] = Query(None),
    date_end: Optional[str] = Query(None),
):
    datasets = {d["id"]: d for d in list_available_datasets()}
    active_id = get_active_dataset_id()
    entry = datasets.get(active_id)
    if not entry:
        raise HTTPException(status_code=404, detail="No active dataset found.")

    mode_info = get_dataset_mode_info(entry)
    mtime_ns = entry["path"].stat().st_mtime_ns if entry["path"].exists() else 0
    raw_df = get_cached_generic_df(str(entry["path"]), mtime_ns)
    profile = profile_dataframe(raw_df)
    clean_df = profile["df"]

    filter_cats = [
        c for c in profile["categorical_cols"]
        if 2 <= clean_df[c].nunique(dropna=True) <= 100
    ][:2]
    filter_options = [
        {
            "column": str(c),
            "options": sorted(clean_df[c].dropna().astype(str).unique().tolist()),
        }
        for c in filter_cats
    ]

    p_num = profile["primary_numeric"]
    num_bounds = None
    if p_num and p_num in clean_df.columns:
        s_num = pd.to_numeric(clean_df[p_num], errors="coerce").dropna()
        if len(s_num) > 1 and float(s_num.min()) < float(s_num.max()):
            num_bounds = {"column": str(p_num), "min": float(s_num.min()), "max": float(s_num.max())}

    date_bounds = None
    if profile["datetime_cols"]:
        dt_col = profile["datetime_cols"][0]
        v_dt = clean_df[dt_col].dropna()
        if len(v_dt) > 0 and v_dt.min().date() < v_dt.max().date():
            date_bounds = {
                "column": str(dt_col),
                "min": v_dt.min().strftime("%Y-%m-%d"),
                "max": v_dt.max().strftime("%Y-%m-%d"),
            }

    fdf = _apply_explorer_filters(
        clean_df,
        profile,
        cat1_col=filter_cats[0] if len(filter_cats) > 0 else None,
        cat1_val=cat1_val,
        cat2_col=filter_cats[1] if len(filter_cats) > 1 else None,
        cat2_val=cat2_val,
        num_min=num_min,
        num_max=num_max,
        date_start=date_start,
        date_end=date_end,
    )

    kpis = build_dynamic_kpis(fdf, profile) if not fdf.empty else []

    # Build 2x2 Auto Insights Data
    primary_cat = profile["primary_cat"]
    secondary_cat = profile["secondary_cat"]
    secondary_num = profile["secondary_numeric"]
    time_col = profile["time_trend_col"]

    chart1 = None
    if not fdf.empty and primary_cat and primary_cat in fdf.columns:
        w = fdf.copy()
        w[primary_cat] = w[primary_cat].fillna("Missing").astype(str)
        if p_num and p_num in w.columns:
            agg_df = (
                w.groupby(primary_cat, dropna=False)
                .agg(Metric_Total=(p_num, "sum"), Records=(primary_cat, "count"), Metric_Avg=(p_num, "mean"))
                .reset_index()
                .sort_values("Metric_Total", ascending=False)
                .head(15)
            )
            chart1 = {
                "kind": "bar_metric",
                "title": f"Top {primary_cat} by {p_num}",
                "x_key": str(primary_cat),
                "y_key": "Metric_Total",
                "color_key": "Metric_Avg",
                "records": _df_to_records(agg_df),
            }
        else:
            vc_df = w[primary_cat].value_counts().head(15).reset_index()
            vc_df.columns = [str(primary_cat), "Count"]
            chart1 = {
                "kind": "bar_count",
                "title": f"Top {primary_cat} Breakdown",
                "x_key": str(primary_cat),
                "y_key": "Count",
                "records": _df_to_records(vc_df),
            }
    elif not fdf.empty and profile["numeric_cols"]:
        hcol = p_num or profile["numeric_cols"][0]
        chart1 = {
            "kind": "histogram",
            "title": f"Distribution of {hcol}",
            "x_key": str(hcol),
            "values": [_clean_scalar(v) for v in fdf[hcol].dropna().head(2500).tolist()],
        }

    chart2 = None
    if not fdf.empty and time_col and time_col in fdf.columns and p_num and p_num in fdf.columns:
        tdf = fdf[[time_col, p_num]].dropna().copy()
        if pd.api.types.is_datetime64_any_dtype(tdf[time_col]):
            tdf["_Period"] = (
                tdf[time_col].dt.year.astype(str)
                if tdf[time_col].dt.year.nunique() >= 2
                else tdf[time_col].dt.to_period("M").astype(str)
            )
        else:
            tdf["_Period"] = tdf[time_col].astype(str)
        tagg = (
            tdf.groupby("_Period", sort=True)
            .agg(Metric_Total=(p_num, "sum"), Records=(p_num, "count"))
            .reset_index()
        )
        chart2 = {
            "kind": "line_trend",
            "title": f"{p_num} Trend Over {time_col}",
            "x_key": "_Period",
            "y_key": "Metric_Total",
            "records": _df_to_records(tagg),
        }
    elif not fdf.empty and p_num and p_num in fdf.columns:
        chart2 = {
            "kind": "histogram",
            "title": f"{p_num} Value Distribution",
            "x_key": str(p_num),
            "values": [_clean_scalar(v) for v in fdf[p_num].dropna().head(2500).tolist()],
        }

    chart3 = None
    pie_cat = secondary_cat or primary_cat
    if not fdf.empty and pie_cat and pie_cat in fdf.columns:
        vcp = fdf[pie_cat].fillna("Missing").astype(str).value_counts().head(10).reset_index()
        vcp.columns = [str(pie_cat), "Records"]
        chart3 = {
            "kind": "donut",
            "title": f"Composition by {pie_cat} (Top 10)",
            "name_key": str(pie_cat),
            "value_key": "Records",
            "records": _df_to_records(vcp),
        }
    elif not fdf.empty and secondary_num and secondary_num in fdf.columns:
        chart3 = {
            "kind": "histogram",
            "title": f"Distribution of {secondary_num}",
            "x_key": str(secondary_num),
            "values": [_clean_scalar(v) for v in fdf[secondary_num].dropna().head(2500).tolist()],
        }

    chart4 = None
    corr_candidates = [
        c for c in profile["metric_candidates"]
        if c in fdf.columns and fdf[c].nunique(dropna=True) > 1
    ]
    if not fdf.empty and len(corr_candidates) >= 2:
        corr = fdf[corr_candidates[:8]].corr(numeric_only=True).round(2)
        chart4 = {
            "kind": "heatmap",
            "title": "Numeric Feature Correlation Matrix",
            "labels": [str(c) for c in corr.columns],
            "matrix": [[_clean_scalar(v) for v in row] for row in corr.values],
        }
    elif not fdf.empty and primary_cat and p_num and primary_cat in fdf.columns and p_num in fdf.columns:
        top_cats = fdf[primary_cat].astype(str).value_counts().head(10).index
        bdf = fdf[fdf[primary_cat].astype(str).isin(top_cats)]
        chart4 = {
            "kind": "box",
            "title": f"{p_num} Spread Across Top {primary_cat}",
            "x_key": str(primary_cat),
            "y_key": str(p_num),
            "groups": [
                {
                    "name": str(cat_val),
                    "values": [_clean_scalar(v) for v in grp[p_num].dropna().tolist()],
                }
                for cat_val, grp in bdf.groupby(primary_cat)
            ],
        }

    # Optional Geo map
    geo_points = []
    if profile["geo_pair"] and not fdf.empty:
        lat_col, lon_col = profile["geo_pair"]
        gdf = fdf.dropna(subset=[lat_col, lon_col]).head(700)
        label_col = str(primary_cat or fdf.columns[0])
        for _, row in gdf.iterrows():
            geo_points.append(
                {
                    "lat": _clean_scalar(row[lat_col]),
                    "lon": _clean_scalar(row[lon_col]),
                    "label": str(row.get(label_col, "")),
                    "metric": _clean_scalar(row[p_num]) if p_num and p_num in gdf.columns else 1,
                    "metric_name": str(p_num or "Point"),
                }
            )

    scan_cols = profile["metric_candidates"][:5] or profile["numeric_cols"][:5]
    anomalies = detect_generic_anomalies(fdf, scan_cols) if (not fdf.empty and scan_cols and len(fdf) >= 8) else pd.DataFrame()

    if profile["numeric_cols"] and not fdf.empty:
        stats_df = fdf[profile["numeric_cols"]].describe().T.round(2).reset_index()
        stats_df = stats_df.rename(columns={"index": "Column"})
    elif not fdf.empty:
        stats_df = fdf.describe(include="all").T.reset_index().rename(columns={"index": "Column"})
    else:
        stats_df = pd.DataFrame()

    return {
        "entry": {
            "id": entry["id"],
            "name": entry["name"],
            "mode_info": mode_info,
        },
        "domain_label": profile["domain_label"],
        "row_count": int(len(clean_df)),
        "filtered_count": int(len(fdf)),
        "col_count": int(len(clean_df.columns)),
        "columns": [str(c) for c in clean_df.columns],
        "numeric_cols": [str(c) for c in profile["numeric_cols"]],
        "categorical_cols": [str(c) for c in profile["categorical_cols"]],
        "primary_numeric": str(p_num) if p_num else None,
        "primary_cat": str(primary_cat) if primary_cat else None,
        "secondary_cat": str(secondary_cat) if secondary_cat else None,
        "time_col": str(time_col) if time_col else None,
        "filter_options": filter_options,
        "num_bounds": num_bounds,
        "date_bounds": date_bounds,
        "kpis": kpis,
        "charts": {
            "chart1": chart1,
            "chart2": chart2,
            "chart3": chart3,
            "chart4": chart4,
        },
        "geo_pair": [str(profile["geo_pair"][0]), str(profile["geo_pair"][1])] if profile["geo_pair"] else None,
        "geo_points": geo_points,
        "scan_cols": [str(c) for c in scan_cols],
        "anomalies": _df_to_records(anomalies, max_rows=30),
        "anomalies_count": int(len(anomalies)),
        "column_summary": _df_to_records(profile["column_summary"]),
        "stats_summary": _df_to_records(stats_df),
        "preview_rows": _df_to_records(fdf, max_rows=250),
    }


@router.post("/explorer/custom-chart")
def explorer_custom_chart(payload: CustomChartRequest):
    datasets = {d["id"]: d for d in list_available_datasets()}
    active_id = get_active_dataset_id()
    entry = datasets.get(active_id)
    if not entry:
        raise HTTPException(status_code=404, detail="No active dataset.")

    mtime_ns = entry["path"].stat().st_mtime_ns if entry["path"].exists() else 0
    raw_df = get_cached_generic_df(str(entry["path"]), mtime_ns)
    profile = profile_dataframe(raw_df)
    clean_df = profile["df"]

    filter_cats = [
        c for c in profile["categorical_cols"]
        if 2 <= clean_df[c].nunique(dropna=True) <= 100
    ][:2]
    fdf = _apply_explorer_filters(
        clean_df,
        profile,
        cat1_col=filter_cats[0] if len(filter_cats) > 0 else None,
        cat1_val=payload.cat1_val,
        cat2_col=filter_cats[1] if len(filter_cats) > 1 else None,
        cat2_val=payload.cat2_val,
        num_min=payload.num_min,
        num_max=payload.num_max,
        date_start=payload.date_start,
        date_end=payload.date_end,
    )
    if fdf.empty:
        return {"empty": True, "traces": [], "layout": {"title": "No matching data"}}

    x_col = payload.x_col
    y_col = payload.y_col
    c_col = None if payload.color_col == "None" else payload.color_col
    ctype = payload.chart_type
    agg = payload.agg_mode

    if ctype == "Histogram":
        target = y_col if y_col != "Record Count" else x_col
        traces = []
        if c_col and c_col in fdf.columns:
            for k, grp in fdf.groupby(c_col):
                traces.append({
                    "type": "histogram",
                    "name": str(k),
                    "x": [_clean_scalar(v) for v in grp[target].dropna().head(2000).tolist()],
                })
        else:
            traces.append({
                "type": "histogram",
                "name": target,
                "x": [_clean_scalar(v) for v in fdf[target].dropna().head(2500).tolist()],
            })
        return {"empty": False, "traces": traces, "title": f"Histogram — {target}", "x_title": target, "y_title": "Count"}

    if ctype == "Pie":
        if y_col == "Record Count":
            pdf = fdf[x_col].fillna("Missing").astype(str).value_counts().head(12).reset_index()
            pdf.columns = [x_col, "Value"]
            title = f"Record Count by {x_col}"
        else:
            fn = "mean" if agg == "Mean" else ("max" if agg == "Max" else "sum")
            pdf = fdf.groupby(x_col, dropna=False)[y_col].agg(fn).reset_index().sort_values(y_col, ascending=False).head(12)
            pdf = pdf.rename(columns={y_col: "Value"})
            title = f"{agg} of {y_col} by {x_col}"
        return {
            "empty": False,
            "traces": [{
                "type": "pie",
                "hole": 0.35,
                "labels": [str(v) for v in pdf[x_col].tolist()],
                "values": [_clean_scalar(v) for v in pdf["Value"].tolist()],
            }],
            "title": title,
        }

    if ctype == "Box":
        y_box = y_col if y_col != "Record Count" else (profile["primary_numeric"] or x_col)
        top_x = fdf[x_col].astype(str).value_counts().head(12).index
        sub = fdf[fdf[x_col].astype(str).isin(top_x)]
        traces = [{
            "type": "box",
            "name": str(k),
            "y": [_clean_scalar(v) for v in grp[y_box].dropna().tolist()],
        } for k, grp in sub.groupby(x_col)]
        return {"empty": False, "traces": traces, "title": f"Box Spread — {y_box} by {x_col}", "x_title": x_col, "y_title": y_box}

    if ctype == "Scatter" or agg == "Raw Points":
        y_sc = y_col if y_col != "Record Count" else (profile["primary_numeric"] or x_col)
        sub = fdf.head(400)
        mode = "lines+markers" if ctype == "Line" else "markers"
        plot_type = "bar" if ctype == "Bar" else "scatter"
        traces = []
        if c_col and c_col in sub.columns:
            for k, grp in sub.groupby(c_col):
                t: Dict[str, Any] = {
                    "type": plot_type,
                    "name": str(k),
                    "x": [_clean_scalar(v) for v in grp[x_col].tolist()],
                    "y": [_clean_scalar(v) for v in grp[y_sc].tolist()],
                }
                if plot_type == "scatter":
                    t["mode"] = mode
                traces.append(t)
        else:
            t = {
                "type": plot_type,
                "name": y_sc,
                "x": [_clean_scalar(v) for v in sub[x_col].tolist()],
                "y": [_clean_scalar(v) for v in sub[y_sc].tolist()],
            }
            if plot_type == "scatter":
                t["mode"] = mode
            traces.append(t)
        return {"empty": False, "traces": traces, "title": f"{y_sc} vs {x_col}", "x_title": x_col, "y_title": y_sc}

    group_cols = [x_col] + ([c_col] if c_col and c_col != x_col else [])
    if y_col == "Record Count" or agg == "Count":
        pdf = fdf.groupby(group_cols, dropna=False).size().reset_index(name="Metric")
        y_title = "Record Count"
    else:
        fn = {"Sum": "sum", "Mean": "mean", "Median": "median", "Max": "max"}.get(agg, "sum")
        pdf = fdf.groupby(group_cols, dropna=False)[y_col].agg(fn).reset_index().rename(columns={y_col: "Metric"})
        y_title = f"{agg}({y_col})"

    traces = []
    is_line = ctype == "Line"
    if c_col and c_col != x_col and c_col in pdf.columns:
        for k, grp in pdf.groupby(c_col):
            g_sorted = grp.sort_values(x_col) if is_line else grp.sort_values("Metric", ascending=False).head(25)
            tr: Dict[str, Any] = {
                "type": "scatter" if is_line else "bar",
                "name": str(k),
                "x": [str(_clean_scalar(v)) for v in g_sorted[x_col].tolist()],
                "y": [_clean_scalar(v) for v in g_sorted["Metric"].tolist()],
            }
            if is_line:
                tr["mode"] = "lines+markers"
            traces.append(tr)
    else:
        g_sorted = pdf.sort_values(x_col) if is_line else pdf.sort_values("Metric", ascending=False).head(30)
        tr = {
            "type": "scatter" if is_line else "bar",
            "name": y_title,
            "x": [str(_clean_scalar(v)) for v in g_sorted[x_col].tolist()],
            "y": [_clean_scalar(v) for v in g_sorted["Metric"].tolist()],
        }
        if is_line:
            tr["mode"] = "lines+markers"
        traces.append(tr)

    return {
        "empty": False,
        "traces": traces,
        "title": f"{y_title} {'Over' if is_line else 'by'} {x_col}",
        "x_title": x_col,
        "y_title": y_title,
    }


@router.get("/explorer/download")
def explorer_download():
    datasets = {d["id"]: d for d in list_available_datasets()}
    entry = datasets.get(get_active_dataset_id())
    if not entry:
        raise HTTPException(status_code=404, detail="No active dataset.")
    mtime_ns = entry["path"].stat().st_mtime_ns if entry["path"].exists() else 0
    df = get_cached_generic_df(str(entry["path"]), mtime_ns)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    safe_dl = re.sub(r"[^A-Za-z0-9._-]+", "_", f"export_{entry['name']}")
    return StreamingResponse(
        iter([csv_bytes]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{safe_dl}"'},
    )
