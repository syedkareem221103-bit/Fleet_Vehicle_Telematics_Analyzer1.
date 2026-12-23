import io
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import streamlit as st


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_DATASET_PATH = DATA_DIR / "dynamic_supply_chain_logistics_dataset.csv"
CUSTOM_DATASETS_DIR = DATA_DIR / "datasets"
REGISTRY_PATH = CUSTOM_DATASETS_DIR / ".registry.json"

DEFAULT_DATASET_ID = "__default__"
DEMO_INDIAN_FILENAME = "indian_corridor_fleet_telemetry.csv"

_TELEMATICS_HEADER_TOKENS = {
    "fuel",
    "speed",
    "kmh",
    "mph",
    "vehicle",
    "truck",
    "odometer",
    "idling",
    "idle",
    "trip",
    "eta",
    "cargo",
    "logistics",
    "fleet",
    "gps",
    "driver",
    "route",
    "brake",
    "tire",
    "engine",
    "battery",
}


def read_csv_flexible(source: Any, **kwargs) -> pd.DataFrame:
    """Read CSV bytes or file path cleanly with UTF-8 / UTF-8-SIG / Latin-1 fallback."""
    encodings = ("utf-8", "utf-8-sig", "latin1")
    last_err: Optional[Exception] = None
    for enc in encodings:
        try:
            if isinstance(source, (bytes, bytearray)):
                return pd.read_csv(io.BytesIO(source), encoding=enc, **kwargs)
            return pd.read_csv(source, encoding=enc, **kwargs)
        except UnicodeDecodeError as err:
            last_err = err
            continue
    if last_err:
        raise last_err
    return pd.read_csv(source, **kwargs)


def haversine_km_vectorized(lat1, lon1, lat2, lon2):
    """Vectorized Haversine distance in kilometers using NumPy."""
    r_earth_km = 6371.0088

    lat1_rad = np.radians(lat1)
    lon1_rad = np.radians(lon1)
    lat2_rad = np.radians(lat2)
    lon2_rad = np.radians(lon2)

    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad

    a = (
        np.sin(dlat / 2.0) ** 2
        + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    return r_earth_km * c


def _tokenize_col_name(col_name: str) -> List[str]:
    return [t for t in re.split(r"[^a-z0-9]+", col_name.strip().lower()) if t]


def guess_column_mapping(columns: List[str]) -> Dict[str, Optional[str]]:
    """
    Auto-detect canonical telemetry column names using exact + token-boundary
    matching (avoiding substring false positives like 'lat' in 'cumulative').
    """
    lower_map = {c.strip().lower().replace(" ", "_"): c for c in columns}
    tokens_map = {c: set(_tokenize_col_name(c)) for c in columns}

    def pick(
        exact_priority: List[str],
        token_matches: Optional[List[str]] = None,
        long_substrings: Optional[List[str]] = None,
    ) -> Optional[str]:
        for cand in exact_priority:
            if cand in lower_map:
                return lower_map[cand]
        if token_matches:
            for col in columns:
                if any(tok in tokens_map[col] for tok in token_matches):
                    return col
        if long_substrings:
            for low, orig in lower_map.items():
                if any(sub in low for sub in long_substrings):
                    return orig
        return None

    return {
        "timestamp": pick(
            ["timestamp", "datetime", "created_at", "date", "time", "ts"],
            token_matches=["timestamp", "datetime", "date", "time", "ts"],
            long_substrings=["timestamp", "datetime"],
        ),
        "lat": pick(
            ["vehicle_gps_latitude", "gps_latitude", "latitude", "gps_lat", "lat"],
            token_matches=["latitude", "lat"],
            long_substrings=["latitude", "gps_lat"],
        ),
        "lon": pick(
            ["vehicle_gps_longitude", "gps_longitude", "longitude", "gps_lon", "gps_lng", "lon", "lng"],
            token_matches=["longitude", "lon", "lng"],
            long_substrings=["longitude", "gps_lon", "gps_lng"],
        ),
        "fuel": pick(
            ["fuel_consumption_rate", "fuel_used", "fuel_rate", "fuel_l", "fuel"],
            token_matches=["fuel"],
            long_substrings=["fuel"],
        ),
        "speed": pick(
            ["speed_kmh", "speed", "velocity", "spd"],
            token_matches=["speed", "velocity", "spd", "kmh"],
            long_substrings=["speed", "velocity"],
        ),
        "vehicle_id": pick(
            ["vehicle_id", "truck_id", "unit_id", "reg_no", "vehicle", "truck", "unit"],
            token_matches=["vehicle", "truck", "reg"],
            long_substrings=["vehicle_id", "truck_id", "unit_id", "reg_no"],
        ),
        "behavior": pick(
            ["driver_behavior_score", "behavior_score", "driver_score"],
            long_substrings=["behavior_score", "driver_behavior"],
        ),
        "risk": pick(
            ["risk_score", "route_risk_level", "disruption_likelihood_score", "risk"],
            token_matches=["risk"],
            long_substrings=["risk_score", "route_risk", "disruption_likelihood"],
        ),
    }


def _validate_geo_pair(df: pd.DataFrame, lat_col: Optional[str], lon_col: Optional[str]) -> bool:
    """Return True if candidate lat/lon columns actually contain valid numeric GPS coordinates."""
    if not lat_col or not lon_col or lat_col not in df.columns or lon_col not in df.columns:
        return False
    if lat_col == lon_col:
        return False

    lat_s = pd.to_numeric(df[lat_col], errors="coerce").dropna()
    lon_s = pd.to_numeric(df[lon_col], errors="coerce").dropna()
    if len(lat_s) == 0 or len(lon_s) == 0:
        return False

    total_rows = max(len(df), 1)
    if (len(lat_s) / total_rows) < 0.6 or (len(lon_s) / total_rows) < 0.6:
        return False

    lat_ok = ((lat_s >= -90.0) & (lat_s <= 90.0)).mean() >= 0.85
    lon_ok = ((lon_s >= -180.0) & (lon_s <= 180.0)).mean() >= 0.85
    return bool(lat_ok and lon_ok)


def classify_csv_domain(sample_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Inspect columns & values to distinguish Vehicle/GPS Telematics CSVs
    from General Tabular CSVs (e.g., sports, finance, retail, HR).
    """
    cols = [str(c) for c in sample_df.columns if not str(c).startswith("Unnamed:")]
    if not cols:
        cols = [str(c) for c in sample_df.columns]

    col_map = guess_column_mapping(cols)
    has_geo = _validate_geo_pair(sample_df, col_map.get("lat"), col_map.get("lon"))

    header_tokens = set()
    for c in cols:
        header_tokens.update(_tokenize_col_name(c))

    telematics_signals = 0
    for key in ("fuel", "speed", "vehicle_id", "behavior", "risk"):
        if col_map.get(key):
            telematics_signals += 1
    telematics_hits = len(header_tokens.intersection(_TELEMATICS_HEADER_TOKENS))

    if has_geo and (telematics_signals >= 1 or telematics_hits >= 2):
        mode = "telematics"
        reason = (
            f"Detected valid GPS coordinates ({col_map['lat']}, {col_map['lon']}) "
            f"with fleet telematics signals."
        )
    elif has_geo:
        mode = "generic"
        reason = (
            f"Detected coordinates ({col_map['lat']}, {col_map['lon']}) without fleet/fuel metrics "
            f"— opening in General Explorer with 3D Geo Map."
        )
    else:
        mode = "generic"
        reason = (
            f"No GPS latitude/longitude coordinates found across {len(cols)} columns "
            f"({', '.join(cols[:4])}{'...' if len(cols) > 4 else ''})."
        )

    return {
        "mode": mode,
        "has_geo": has_geo,
        "lat_col": col_map["lat"] if has_geo else None,
        "lon_col": col_map["lon"] if has_geo else None,
        "col_map": col_map,
        "reason": reason,
    }


def apply_schema_mapping(raw_df: pd.DataFrame, col_map: Dict[str, Optional[str]]) -> pd.DataFrame:
    """Normalize arbitrary uploaded CSV columns into the canonical telemetry schema."""
    df = raw_df.copy()
    rename_dict = {}

    if col_map.get("timestamp") and col_map["timestamp"] in df.columns:
        rename_dict[col_map["timestamp"]] = "timestamp"
    if col_map.get("lat") and col_map["lat"] in df.columns:
        rename_dict[col_map["lat"]] = "vehicle_gps_latitude"
    if col_map.get("lon") and col_map["lon"] in df.columns:
        rename_dict[col_map["lon"]] = "vehicle_gps_longitude"
    if col_map.get("fuel") and col_map["fuel"] in df.columns:
        rename_dict[col_map["fuel"]] = "fuel_consumption_rate"
    if col_map.get("speed") and col_map["speed"] in df.columns:
        rename_dict[col_map["speed"]] = "Speed_KMH_Raw"
    if col_map.get("vehicle_id") and col_map["vehicle_id"] in df.columns:
        rename_dict[col_map["vehicle_id"]] = "Vehicle_ID"
    if col_map.get("behavior") and col_map["behavior"] in df.columns:
        rename_dict[col_map["behavior"]] = "driver_behavior_score"
    if col_map.get("risk") and col_map["risk"] in df.columns:
        rename_dict[col_map["risk"]] = "risk_score"

    df = df.rename(columns=rename_dict)

    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        if df["timestamp"].isna().all():
            df["timestamp"] = pd.date_range("2026-01-01", periods=len(df), freq="5min")
    else:
        df["timestamp"] = pd.date_range("2026-01-01", periods=len(df), freq="5min")

    df["vehicle_gps_latitude"] = pd.to_numeric(df["vehicle_gps_latitude"], errors="coerce")
    df["vehicle_gps_longitude"] = pd.to_numeric(df["vehicle_gps_longitude"], errors="coerce")
    df["fuel_consumption_rate"] = pd.to_numeric(
        df.get("fuel_consumption_rate", pd.Series(0.0, index=df.index)),
        errors="coerce",
    ).fillna(0.0)

    if "driver_behavior_score" not in df.columns:
        df["driver_behavior_score"] = 85.0
    else:
        df["driver_behavior_score"] = pd.to_numeric(
            df["driver_behavior_score"], errors="coerce"
        ).fillna(85.0)

    if "risk_score" not in df.columns:
        df["risk_score"] = 3.0
    else:
        df["risk_score"] = pd.to_numeric(df["risk_score"], errors="coerce").fillna(3.0)

    return df.dropna(subset=["vehicle_gps_latitude", "vehicle_gps_longitude"]).reset_index(drop=True)


# ---------------------------------------------------
# LOAD DATA
# ---------------------------------------------------

def load_data(file_path):
    """Load logistics dataset and perform basic cleaning."""
    df = read_csv_flexible(file_path)

    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )

    if "vehicle_id" in df.columns:
        df = df.rename(columns={"vehicle_id": "Vehicle_ID"})
    elif "reg_no" in df.columns:
        df = df.rename(columns={"reg_no": "Vehicle_ID"})

    if "speed_kmh" in df.columns:
        df = df.rename(columns={"speed_kmh": "Speed_KMH_Raw"})
    elif "speed" in df.columns:
        df = df.rename(columns={"speed": "Speed_KMH_Raw"})

    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(
            df["timestamp"],
            errors="coerce"
        )
        if df["timestamp"].isna().all():
            df["timestamp"] = pd.date_range("2026-01-01", periods=len(df), freq="5min")
    else:
        df["timestamp"] = pd.date_range("2026-01-01", periods=len(df), freq="5min")

    if "risk_score" not in df.columns:
        if "route_risk_level" in df.columns:
            df["risk_score"] = df["route_risk_level"]
        elif "disruption_likelihood_score" in df.columns:
            df["risk_score"] = df["disruption_likelihood_score"] * 10.0
        else:
            df["risk_score"] = 3.0

    if "driver_behavior_score" not in df.columns:
        df["driver_behavior_score"] = 85.0

    return df


# ---------------------------------------------------
# CREATE VEHICLE IDs
# ---------------------------------------------------

def generate_vehicle_ids(df, total_vehicles=25):
    """Generate synthetic vehicle IDs if Vehicle_ID is not already present."""
    if "Vehicle_ID" not in df.columns:
        cap = total_vehicles if len(df) >= 250 else max(1, min(total_vehicles, len(df) // 10 or 1))
        df["Vehicle_ID"] = (
            "TRUCK_" + ((df.index % cap) + 1).astype(str)
        )
    else:
        df["Vehicle_ID"] = df["Vehicle_ID"].astype(str)
    return df


# ---------------------------------------------------
# SORT DATA
# ---------------------------------------------------

def sort_data(df):
    """Sort by vehicle and timestamp."""
    return df.sort_values(["Vehicle_ID", "timestamp"]).reset_index(drop=True)


# ---------------------------------------------------
# TIME DELTA
# ---------------------------------------------------

def calculate_time_delta(df):
    """Calculate time difference in hours and minutes between GPS pings."""
    df["Time_Delta_Hours"] = (
        df.groupby("Vehicle_ID")["timestamp"]
        .diff()
        .dt.total_seconds()
        / 3600.0
    )
    df["Time_Delta_Minutes"] = (df["Time_Delta_Hours"] * 60.0).fillna(0.0)
    return df


# ---------------------------------------------------
# PREVIOUS COORDINATES
# ---------------------------------------------------

def create_previous_coordinates(df):
    """Create previous GPS locations per vehicle."""
    df["Prev_Lat"] = df.groupby("Vehicle_ID")["vehicle_gps_latitude"].shift(1)
    df["Prev_Lon"] = df.groupby("Vehicle_ID")["vehicle_gps_longitude"].shift(1)
    return df


# ---------------------------------------------------
# DISTANCE CALCULATION (VECTORIZED NUMPY HAVERSINE)
# ---------------------------------------------------

def calculate_distance(df):
    """Calculate distance travelled (KM) between consecutive GPS points using vectorized Haversine."""
    valid = (
        df["Prev_Lat"].notna()
        & df["Prev_Lon"].notna()
        & df["vehicle_gps_latitude"].notna()
        & df["vehicle_gps_longitude"].notna()
    )

    distances = np.zeros(len(df), dtype=float)
    if valid.any():
        distances[valid] = haversine_km_vectorized(
            df.loc[valid, "Prev_Lat"].to_numpy(dtype=float),
            df.loc[valid, "Prev_Lon"].to_numpy(dtype=float),
            df.loc[valid, "vehicle_gps_latitude"].to_numpy(dtype=float),
            df.loc[valid, "vehicle_gps_longitude"].to_numpy(dtype=float),
        )

    df["Distance_KM"] = distances
    return df


# ---------------------------------------------------
# SPEED CALCULATION
# ---------------------------------------------------

def calculate_speed(df):
    """Estimate vehicle speed in KM/H (or preserve uploaded Speed column if provided)."""
    if "Speed_KMH_Raw" in df.columns:
        raw_speed = pd.to_numeric(df["Speed_KMH_Raw"], errors="coerce")
        with np.errstate(divide="ignore", invalid="ignore"):
            calc_speed = pd.Series(
                df["Distance_KM"] / df["Time_Delta_Hours"], index=df.index
            ).replace([np.inf, -np.inf], 0).fillna(0)
        df["Speed_KMH"] = raw_speed.fillna(calc_speed).fillna(0.0)
    else:
        with np.errstate(divide="ignore", invalid="ignore"):
            speed = df["Distance_KM"] / df["Time_Delta_Hours"]

        df["Speed_KMH"] = (
            pd.Series(speed, index=df.index)
            .replace([np.inf, -np.inf], 0)
            .fillna(0)
        )
    return df


# ---------------------------------------------------
# IDLING DETECTION
# ---------------------------------------------------

def detect_idling(df, speed_threshold=5, fuel_threshold=0.5):
    """Detect idling vehicles and classify stop durations (<3 min vs >5 min)."""
    df["Is_Idling"] = (
        (df["Speed_KMH"] <= speed_threshold)
        & (df["fuel_consumption_rate"] > fuel_threshold)
    )
    idle_mins = np.where(
        df["Is_Idling"],
        np.where(df["Time_Delta_Minutes"] > 0, df["Time_Delta_Minutes"], 1.0),
        0.0,
    )
    df["Idle_Minutes"] = idle_mins
    df["Idle_Tier"] = np.where(
        ~df["Is_Idling"],
        "Moving",
        np.where(
            df["Idle_Minutes"] < 3.0,
            "Short Stop (<3 min)",
            np.where(
                df["Idle_Minutes"] <= 5.0,
                "Moderate Stop (3-5 min)",
                "Excessive Idling (>5 min)",
            ),
        ),
    )
    return df


# ---------------------------------------------------
# FUEL WASTE
# ---------------------------------------------------

def calculate_fuel_waste(df):
    """Calculate wasted fuel during idling."""
    df["Fuel_Wasted"] = np.where(
        df["Is_Idling"],
        df["fuel_consumption_rate"],
        0.0
    )
    return df


# ---------------------------------------------------
# ROUTE EFFICIENCY
# ---------------------------------------------------

def calculate_route_efficiency(df):
    """Vehicle route efficiency score."""
    route_df = (
        df.groupby("Vehicle_ID")
        .agg(
            Total_Distance=("Distance_KM", "sum"),
            Fuel_Used=("fuel_consumption_rate", "sum"),
        )
        .reset_index()
    )

    route_df["Route_Efficiency"] = (
        route_df["Total_Distance"] / (route_df["Fuel_Used"] + 1)
    ) * 100

    return route_df


# ---------------------------------------------------
# DRIVER SCORE
# ---------------------------------------------------

def calculate_driver_score(df):
    """Generate driver scorecard."""
    score_df = (
        df.groupby("Vehicle_ID")
        .agg(
            Distance=("Distance_KM", "sum"),
            Fuel_Usage=("fuel_consumption_rate", "sum"),
            Driver_Behavior=("driver_behavior_score", "mean"),
            Risk_Score=("risk_score", "mean"),
        )
        .reset_index()
    )

    max_fuel = score_df["Fuel_Usage"].max() or 1.0
    max_risk = score_df["Risk_Score"].max() or 1.0

    score_df["Fuel_Efficiency"] = 100 - (score_df["Fuel_Usage"] / max_fuel) * 100
    score_df["Safety_Score"] = 100 - (score_df["Risk_Score"] / max_risk) * 100

    score_df["Performance_Score"] = (
        score_df["Driver_Behavior"] * 0.4
        + score_df["Fuel_Efficiency"] * 0.3
        + score_df["Safety_Score"] * 0.3
    )

    return score_df


# ---------------------------------------------------
# COMPLETE PIPELINE
# ---------------------------------------------------

def run_pipeline_on_df(df: pd.DataFrame) -> pd.DataFrame:
    """Run vectorized telematics pipeline on an already-loaded DataFrame."""
    df = generate_vehicle_ids(df)
    df = sort_data(df)
    df = calculate_time_delta(df)
    df = create_previous_coordinates(df)
    df = calculate_distance(df)
    df = calculate_speed(df)
    df = detect_idling(df)
    df = calculate_fuel_waste(df)
    return df


def preprocess_data(file_path=None):
    """Complete preprocessing pipeline from CSV path."""
    path = Path(file_path) if file_path else DEFAULT_DATASET_PATH
    df = load_data(path)
    return run_pipeline_on_df(df)


@st.cache_data(show_spinner="Computing vectorized telemetry analytics...")
def get_cached_telemetry(file_path=str(DEFAULT_DATASET_PATH)):
    """Cached telemetry loader for default dataset."""
    return preprocess_data(file_path)


@st.cache_data(show_spinner="Computing vectorized telemetry analytics...")
def get_cached_telemetry_for_file(
    file_path: str,
    mtime_ns: int = 0,
    col_map_tuple: tuple = (),
) -> pd.DataFrame:
    """Cached telemetry loader keyed by file path, modified timestamp, and column mapping."""
    if col_map_tuple:
        raw_df = read_csv_flexible(file_path)
        normalized = apply_schema_mapping(raw_df, dict(col_map_tuple))
        return run_pipeline_on_df(normalized)
    return preprocess_data(file_path)


@st.cache_data(show_spinner="Loading dataset...")
def get_cached_generic_df(file_path: str, mtime_ns: int = 0) -> pd.DataFrame:
    """Cached raw CSV loader for the Universal Dataset Explorer (drops Unnamed index artifacts)."""
    df = read_csv_flexible(file_path)
    unnamed_cols = [c for c in df.columns if str(c).startswith("Unnamed:") and len(df.columns) > 1]
    if unnamed_cols:
        df = df.drop(columns=unnamed_cols)
    return df


@st.cache_data(show_spinner="Processing custom telemetry CSV...")
def process_custom_csv_bytes(csv_bytes: bytes, col_map_tuple: tuple) -> pd.DataFrame:
    """Cached custom CSV preprocessing keyed by bytes + column mapping."""
    raw_df = read_csv_flexible(csv_bytes)
    col_map = dict(col_map_tuple)
    normalized = apply_schema_mapping(raw_df, col_map)
    return run_pipeline_on_df(normalized)


# ---------------------------------------------------
# PERSISTENT MULTI-DATASET LIBRARY & REGISTRY
# ---------------------------------------------------

def _load_registry() -> Dict[str, Any]:
    """Load persistent dataset library state from disk."""
    CUSTOM_DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    if REGISTRY_PATH.exists():
        try:
            data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("active_dataset_id", DEFAULT_DATASET_ID)
                data.setdefault("indian_sample_seeded", False)
                data.setdefault("mappings", {})
                data.setdefault("modes", {})
                return data
        except Exception:
            pass
    return {
        "active_dataset_id": DEFAULT_DATASET_ID,
        "indian_sample_seeded": False,
        "mappings": {},
        "modes": {},
    }


def _save_registry(reg: Dict[str, Any]) -> None:
    """Persist dataset library state cleanly to disk."""
    CUSTOM_DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY_PATH.write_text(json.dumps(reg, indent=2), encoding="utf-8")


def _generate_indian_corridor_sample_csv(target_path: Path) -> None:
    """Create a realistic secondary Indian corridor fleet telemetry CSV once on initial run."""
    corridors = [
        ("KA-09-AB-1234", (12.2958, 76.6394), (12.9716, 77.5946), 0.92, 2.2),
        ("KA-01-CD-5678", (12.9716, 77.5946), (13.0827, 80.2707), 0.85, 3.8),
        ("KA-51-EF-9012", (12.2958, 76.6394), (12.9141, 74.8560), 0.72, 6.4),
        ("MH-12-GH-3456", (18.5204, 73.8567), (19.0760, 72.8777), 0.90, 2.5),
        ("TN-09-IJ-7890", (13.0827, 80.2707), (11.0168, 76.9558), 0.83, 4.1),
        ("TS-07-KL-2345", (17.3850, 78.4867), (21.1458, 79.0882), 0.88, 3.1),
        ("KA-19-MN-6789", (12.9141, 74.8560), (15.3647, 75.1240), 0.94, 1.9),
        ("KL-07-OP-1122", (9.9312, 76.2673), (11.0168, 76.9558), 0.86, 3.4),
        ("KA-25-QR-3344", (15.3647, 75.1240), (12.9716, 77.5946), 0.91, 2.3),
        ("MH-04-ST-5566", (19.0760, 72.8777), (18.5204, 73.8567), 0.68, 7.2),
    ]
    rng = np.random.default_rng(42)
    base_ts = pd.Timestamp("2026-02-01 06:00:00")
    rows: List[Dict[str, Any]] = []

    for veh_idx, (vid, (lat0, lon0), (lat1, lon1), beh_base, risk_base) in enumerate(corridors):
        steps = 60
        ts = base_ts + pd.Timedelta(hours=veh_idx * 2)
        for i in range(steps):
            frac = i / (steps - 1)
            detour_lat = 0.04 * np.sin(frac * np.pi * 2.0 + veh_idx)
            detour_lon = 0.04 * np.cos(frac * np.pi * 2.0)

            is_idle_block = (14 <= i <= 18) or (37 <= i <= 40)
            is_short_stop = (26 <= i <= 27)
            if is_idle_block:
                dt_min = 6.0 if i > 14 and i > 37 else 2.0
                lat = lat0 + (lat1 - lat0) * (14 / (steps - 1) if i <= 18 else 37 / (steps - 1))
                lon = lon0 + (lon1 - lon0) * (14 / (steps - 1) if i <= 18 else 37 / (steps - 1))
                fuel = float(round(2.4 + rng.uniform(0.4, 1.4), 3))
            elif is_short_stop:
                dt_min = 2.0
                lat = lat0 + (lat1 - lat0) * (26 / (steps - 1))
                lon = lon0 + (lon1 - lon0) * (26 / (steps - 1))
                fuel = float(round(1.6 + rng.uniform(0.2, 0.7), 3))
            else:
                dt_min = 8.0
                lat = lat0 + (lat1 - lat0) * frac + detour_lat
                lon = lon0 + (lon1 - lon0) * frac + detour_lon
                fuel = float(round(5.5 + rng.uniform(0.5, 4.5), 3))

            if (veh_idx in (2, 4, 9)) and i in (30, 50):
                fuel = float(round(rng.uniform(26.0, 34.0), 3))

            ts = ts + pd.Timedelta(minutes=dt_min)
            rows.append(
                {
                    "timestamp": ts.isoformat(sep=" "),
                    "Vehicle_ID": vid,
                    "vehicle_gps_latitude": round(float(lat), 6),
                    "vehicle_gps_longitude": round(float(lon), 6),
                    "fuel_consumption_rate": fuel,
                    "driver_behavior_score": round(float(np.clip(beh_base + rng.uniform(-0.08, 0.06), 0.1, 1.0)), 3),
                    "risk_score": round(float(np.clip(risk_base + rng.uniform(-0.8, 1.2), 0.5, 10.0)), 3),
                }
            )

    pd.DataFrame(rows).to_csv(target_path, index=False)


def ensure_demo_secondary_dataset() -> None:
    """Seed the Indian corridor sample dataset once if not yet seeded."""
    reg = _load_registry()
    if not reg.get("indian_sample_seeded", False):
        target = CUSTOM_DATASETS_DIR / DEMO_INDIAN_FILENAME
        if not target.exists():
            _generate_indian_corridor_sample_csv(target)
        reg["indian_sample_seeded"] = True
        _save_registry(reg)


def _format_file_size(path: Path) -> str:
    try:
        size_b = path.stat().st_size
    except OSError:
        return ""
    if size_b >= 1024 * 1024:
        return f"{size_b / (1024 * 1024):.1f} MB"
    if size_b >= 1024:
        return f"{size_b / 1024:.1f} KB"
    return f"{size_b} B"


def list_available_datasets() -> List[Dict[str, Any]]:
    """Return all built-in, custom uploaded, and data/ folder CSV datasets."""
    ensure_demo_secondary_dataset()
    datasets: List[Dict[str, Any]] = []

    if DEFAULT_DATASET_PATH.exists():
        datasets.append(
            {
                "id": DEFAULT_DATASET_ID,
                "name": DEFAULT_DATASET_PATH.name,
                "label": f"📦 {DEFAULT_DATASET_PATH.name} (Default)",
                "short_label": "Logistics Default",
                "path": DEFAULT_DATASET_PATH,
                "size_str": _format_file_size(DEFAULT_DATASET_PATH),
                "is_default": True,
                "deletable": False,
            }
        )

    if CUSTOM_DATASETS_DIR.exists():
        for csv_path in sorted(CUSTOM_DATASETS_DIR.glob("*.csv"), key=lambda p: p.name.lower()):
            if csv_path.name.startswith("."):
                continue
            icon = "🚛" if csv_path.name == DEMO_INDIAN_FILENAME else "📄"
            datasets.append(
                {
                    "id": f"custom::{csv_path.name}",
                    "name": csv_path.name,
                    "label": f"{icon} {csv_path.name}",
                    "short_label": csv_path.stem.replace("_", " ").title(),
                    "path": csv_path,
                    "size_str": _format_file_size(csv_path),
                    "is_default": False,
                    "deletable": True,
                }
            )

    if DATA_DIR.exists():
        for csv_path in sorted(DATA_DIR.glob("*.csv"), key=lambda p: p.name.lower()):
            if csv_path.name == DEFAULT_DATASET_PATH.name or csv_path.name.startswith("."):
                continue
            datasets.append(
                {
                    "id": f"data::{csv_path.name}",
                    "name": csv_path.name,
                    "label": f"📁 {csv_path.name}",
                    "short_label": csv_path.stem.replace("_", " ").title(),
                    "path": csv_path,
                    "size_str": _format_file_size(csv_path),
                    "is_default": False,
                    "deletable": True,
                }
            )

    return datasets


def get_active_dataset_id() -> str:
    """Resolve and validate the active dataset ID across pages and reruns."""
    datasets = list_available_datasets()
    valid_ids = [d["id"] for d in datasets]
    if not valid_ids:
        return DEFAULT_DATASET_ID

    reg = _load_registry()
    candidate = st.session_state.get("active_dataset_id") or reg.get("active_dataset_id")
    if candidate in valid_ids:
        st.session_state["active_dataset_id"] = candidate
        return candidate

    fallback = DEFAULT_DATASET_ID if DEFAULT_DATASET_ID in valid_ids else valid_ids[0]
    st.session_state["active_dataset_id"] = fallback
    if reg.get("active_dataset_id") != fallback:
        reg["active_dataset_id"] = fallback
        _save_registry(reg)
    return fallback


def set_active_dataset_id(dataset_id: str) -> str:
    """Persist the active dataset ID in session state and on disk."""
    datasets = list_available_datasets()
    valid_ids = [d["id"] for d in datasets]
    chosen = dataset_id if dataset_id in valid_ids else (valid_ids[0] if valid_ids else DEFAULT_DATASET_ID)

    st.session_state["active_dataset_id"] = chosen
    reg = _load_registry()
    reg["active_dataset_id"] = chosen
    _save_registry(reg)
    return chosen


def get_dataset_mode_info(entry: Dict[str, Any]) -> Dict[str, Any]:
    """Resolve dataset mode ('telematics' or 'generic'), honoring manual override or auto-detection."""
    if entry.get("is_default"):
        return {
            "mode": "telematics",
            "auto_mode": "telematics",
            "override": "auto",
            "has_geo": True,
            "lat_col": "vehicle_gps_latitude",
            "lon_col": "vehicle_gps_longitude",
            "col_map": {},
            "reason": "Default fleet supply-chain telemetry dataset.",
        }

    reg = _load_registry()
    override = reg.get("modes", {}).get(entry["id"], "auto")
    try:
        sample = read_csv_flexible(entry["path"], nrows=200)
        classification = classify_csv_domain(sample)
    except Exception as exc:
        return {
            "mode": "generic",
            "auto_mode": "generic",
            "override": override,
            "has_geo": False,
            "lat_col": None,
            "lon_col": None,
            "col_map": {},
            "reason": f"Could not inspect CSV cleanly: {exc}",
        }

    auto_mode = classification["mode"]
    effective_mode = override if override in ("telematics", "generic") else auto_mode
    return {
        **classification,
        "mode": effective_mode,
        "auto_mode": auto_mode,
        "override": override,
    }


def set_dataset_mode_override(dataset_id: str, mode_choice: str) -> None:
    """Persist user override ('auto', 'telematics', or 'generic') for a dataset."""
    reg = _load_registry()
    modes = reg.get("modes", {})
    if mode_choice == "auto":
        modes.pop(dataset_id, None)
    else:
        modes[dataset_id] = mode_choice
    reg["modes"] = modes
    _save_registry(reg)


def save_uploaded_dataset(filename: str, csv_bytes: bytes) -> Dict[str, Any]:
    """Validate and save an uploaded CSV into data/datasets/, classify it, and activate it."""
    raw_name = Path(filename or "uploaded_dataset.csv").name
    stem = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(raw_name).stem).strip("._") or "uploaded_dataset"
    safe_name = f"{stem}.csv"

    preview_df = read_csv_flexible(csv_bytes, nrows=200)
    if preview_df.empty or len(preview_df.columns) < 2:
        raise ValueError("Uploaded CSV must contain at least 2 columns and 1 data row.")

    CUSTOM_DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    target = CUSTOM_DATASETS_DIR / safe_name
    target.write_bytes(csv_bytes)

    dataset_id = f"custom::{safe_name}"
    reg = _load_registry()
    reg.get("modes", {}).pop(dataset_id, None)
    reg.get("mappings", {}).pop(dataset_id, None)
    _save_registry(reg)

    set_active_dataset_id(dataset_id)

    entries = {d["id"]: d for d in list_available_datasets()}
    entry = dict(entries[dataset_id])
    entry["mode_info"] = get_dataset_mode_info(entry)
    return entry


def delete_dataset(dataset_id: str) -> Tuple[bool, str]:
    """Delete a non-default CSV dataset from disk and fall back cleanly."""
    datasets = {d["id"]: d for d in list_available_datasets()}
    entry = datasets.get(dataset_id)
    if not entry:
        return False, "Dataset not found."
    if not entry["deletable"]:
        return False, "Built-in fallback dataset is protected and cannot be deleted."

    path: Path = entry["path"]
    try:
        path.unlink(missing_ok=True)
    except Exception as exc:
        return False, f"Failed to delete '{entry['name']}': {exc}"

    reg = _load_registry()
    for map_key in ("mappings", "modes"):
        bucket = reg.get(map_key, {})
        if dataset_id in bucket:
            bucket.pop(dataset_id, None)
            reg[map_key] = bucket

    remaining = list_available_datasets()
    fallback_id = DEFAULT_DATASET_ID if any(d["id"] == DEFAULT_DATASET_ID for d in remaining) else (
        remaining[0]["id"] if remaining else DEFAULT_DATASET_ID
    )
    if reg.get("active_dataset_id") == dataset_id or st.session_state.get("active_dataset_id") == dataset_id:
        reg["active_dataset_id"] = fallback_id
        st.session_state["active_dataset_id"] = fallback_id

    _save_registry(reg)
    st.session_state["telemetry_uploader_nonce"] = st.session_state.get("telemetry_uploader_nonce", 0) + 1
    st.session_state["dataset_selector_nonce"] = st.session_state.get("dataset_selector_nonce", 0) + 1
    return True, f"Deleted dataset '{entry['name']}'."


def _needs_schema_mapper(columns: List[str]) -> bool:
    """Return True if a CSV lacks canonical latitude/longitude/fuel column names."""
    norm = {c.strip().lower().replace(" ", "_") for c in columns}
    required = {"vehicle_gps_latitude", "vehicle_gps_longitude", "fuel_consumption_rate"}
    return not required.issubset(norm)


def _load_dataset_entry_df(entry: Dict[str, Any], col_map: Optional[Dict[str, Optional[str]]] = None) -> pd.DataFrame:
    """Load and preprocess a telematics dataset entry using cached execution."""
    path: Path = entry["path"]
    mtime_ns = path.stat().st_mtime_ns if path.exists() else 0
    if col_map:
        col_tuple = tuple(sorted((k, v or "") for k, v in col_map.items()))
        return get_cached_telemetry_for_file(str(path), mtime_ns, col_tuple)

    preview = read_csv_flexible(path, nrows=3)
    cols = list(preview.columns)
    if _needs_schema_mapper(cols):
        guessed = guess_column_mapping(cols)
        if guessed.get("lat") and guessed.get("lon"):
            col_tuple = tuple(sorted((k, v or "") for k, v in guessed.items()))
            return get_cached_telemetry_for_file(str(path), mtime_ns, col_tuple)
    return get_cached_telemetry_for_file(str(path), mtime_ns, ())


def get_active_telemetry() -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Return the active telematics DataFrame and catalog entry (falls back to default if generic/invalid)."""
    datasets = {d["id"]: d for d in list_available_datasets()}
    active_id = get_active_dataset_id()
    entry = datasets.get(active_id)
    if not entry:
        df = get_cached_telemetry()
        return df, {
            "id": DEFAULT_DATASET_ID,
            "name": DEFAULT_DATASET_PATH.name,
            "short_label": "Logistics Default",
            "is_default": True,
            "deletable": False,
        }

    mode_info = get_dataset_mode_info(entry)
    if mode_info["mode"] != "telematics":
        fallback = get_cached_telemetry()
        return fallback, datasets.get(DEFAULT_DATASET_ID, entry)

    reg = _load_registry()
    saved_map = reg.get("mappings", {}).get(active_id)
    try:
        df = _load_dataset_entry_df(entry, saved_map)
        if df.empty:
            raise ValueError("Dataset produced 0 valid GPS rows.")
        return df, entry
    except Exception:
        fallback = get_cached_telemetry()
        return fallback, datasets.get(DEFAULT_DATASET_ID, entry)


def get_active_dataset_summary() -> Dict[str, Any]:
    """Return mode-aware summary metrics for the Home Portal KPI deck and Footer."""
    datasets = {d["id"]: d for d in list_available_datasets()}
    active_id = get_active_dataset_id()
    entry = datasets.get(active_id)
    if not entry:
        df = get_cached_telemetry()
        return {
            "mode": "telematics",
            "card_label": "Historical GPS Pings",
            "rows_str": f"{len(df):,}",
            "delta_str": f"{df['Vehicle_ID'].nunique()} Tracked Units • Logistics Default",
        }

    mode_info = get_dataset_mode_info(entry)
    if mode_info["mode"] == "generic":
        mtime_ns = entry["path"].stat().st_mtime_ns if entry["path"].exists() else 0
        raw_df = get_cached_generic_df(str(entry["path"]), mtime_ns)
        return {
            "mode": "generic",
            "card_label": "Active CSV Records",
            "rows_str": f"{len(raw_df):,}",
            "delta_str": f"{len(raw_df.columns)} Columns • {entry['short_label']}",
        }

    df, used_entry = get_active_telemetry()
    return {
        "mode": "telematics",
        "card_label": "Historical GPS Pings",
        "rows_str": f"{len(df):,}",
        "delta_str": f"{df['Vehicle_ID'].nunique()} Tracked Units • {used_entry['short_label']}",
    }


def _safe_switch_to_page(page_path: str) -> None:
    try:
        st.switch_page(page_path)
    except Exception:
        st.rerun()


def _render_sidebar_dataset_controls(current_view: str = "telematics") -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Render unified sidebar Dataset Switcher, Mode Badge, Delete action,
    and Upload CSV dropzone across Telematics & Explorer pages.
    """
    with st.sidebar:
        st.markdown("### 📂 Dataset & Telemetry Source")

        flash = st.session_state.pop("dataset_flash_msg", None)
        if flash:
            kind, msg = flash
            if kind == "success":
                st.success(msg)
            elif kind == "info":
                st.info(msg)
            else:
                st.warning(msg)

        datasets = list_available_datasets()
        catalog = {d["id"]: d for d in datasets}
        active_id = get_active_dataset_id()
        sel_nonce = st.session_state.get("dataset_selector_nonce", 0)

        if datasets:
            ids = [d["id"] for d in datasets]
            idx = ids.index(active_id) if active_id in ids else 0
            chosen_id = st.selectbox(
                "Change / Select Dataset",
                options=ids,
                index=idx,
                format_func=lambda did: catalog[did]["label"],
                key=f"telemetry_dataset_select_{sel_nonce}",
                help="Switch active CSV dataset across all views.",
            )
            if chosen_id != active_id:
                set_active_dataset_id(chosen_id)
                chosen_entry = catalog.get(chosen_id)
                chosen_mode = get_dataset_mode_info(chosen_entry)["mode"] if chosen_entry else "telematics"
                if chosen_mode == "generic" and current_view != "explorer":
                    st.session_state["dataset_flash_msg"] = (
                        "info",
                        f"Switched to `{chosen_entry['name']}` in **General Dataset Explorer**.",
                    )
                    _safe_switch_to_page("pages/7_Dataset_Explorer.py")
                st.rerun()

        active_entry = catalog.get(active_id) or datasets[0]
        mode_info = get_dataset_mode_info(active_entry)

        mode_pill = (
            "🚛 Telematics Mode"
            if mode_info["mode"] == "telematics"
            else ("🗺️ Geo Tabular Mode" if mode_info.get("has_geo") else "📊 General CSV Mode")
        )
        badge_note = "Protected Default" if active_entry["is_default"] else "Removable"
        st.caption(
            f"**{mode_pill}** • `{active_entry['name']}`  \n"
            f"{active_entry['size_str']} • {badge_note}"
        )

        if active_entry["deletable"]:
            if st.button(
                "🗑️ Delete Selected Dataset",
                key=f"delete_ds_btn_{sel_nonce}",
                use_container_width=True,
            ):
                ok, msg = delete_dataset(active_id)
                st.session_state["dataset_flash_msg"] = ("success" if ok else "warning", msg)
                st.rerun()
        else:
            st.button(
                "🔒 Default Dataset (Protected)",
                key=f"delete_ds_disabled_{sel_nonce}",
                disabled=True,
                use_container_width=True,
                help="Switch to any custom or uploaded dataset above to delete it.",
            )

        upl_nonce = st.session_state.get("telemetry_uploader_nonce", 0)
        uploaded = st.file_uploader(
            "Upload / Add CSV Dataset",
            type=["csv"],
            key=f"telemetry_csv_uploader_{upl_nonce}",
            help="Upload ANY CSV: GPS telematics routes straight to fleet analytics; general CSVs open in Dataset Explorer.",
        )

        if uploaded is not None:
            try:
                saved_entry = save_uploaded_dataset(uploaded.name, uploaded.getvalue())
                st.session_state["telemetry_uploader_nonce"] = upl_nonce + 1
                st.session_state["dataset_selector_nonce"] = sel_nonce + 1
                saved_mode = saved_entry["mode_info"]["mode"]
                if saved_mode == "generic" and current_view != "explorer":
                    st.session_state["dataset_flash_msg"] = (
                        "info",
                        f"Added `{saved_entry['name']}` — detected general tabular CSV, opened **Dataset Explorer**.",
                    )
                    _safe_switch_to_page("pages/7_Dataset_Explorer.py")
                else:
                    st.session_state["dataset_flash_msg"] = (
                        "success",
                        f"Added & activated `{saved_entry['name']}` ({saved_mode.title()} Mode).",
                    )
                    st.rerun()
            except Exception as exc:
                st.error(f"Could not save uploaded CSV: {exc}")

        if not active_entry["is_default"]:
            with st.expander("⚙️ Dataset Mode Override", expanded=False):
                opts = ["auto", "telematics", "generic"]
                labels = {
                    "auto": f"Auto-Detect ({mode_info['auto_mode'].title()})",
                    "telematics": "🚛 Force Telematics Mode",
                    "generic": "📊 Force General CSV Explorer",
                }
                curr_ovr = mode_info.get("override", "auto")
                new_ovr = st.selectbox(
                    "Analysis Mode",
                    options=opts,
                    index=opts.index(curr_ovr) if curr_ovr in opts else 0,
                    format_func=lambda k: labels[k],
                    key=f"mode_override_{active_entry['id']}_{sel_nonce}",
                )
                if new_ovr != curr_ovr:
                    set_dataset_mode_override(active_entry["id"], new_ovr)
                    updated_mode = get_dataset_mode_info(active_entry)["mode"]
                    if updated_mode == "generic" and current_view != "explorer":
                        _safe_switch_to_page("pages/7_Dataset_Explorer.py")
                    st.rerun()

    return active_entry, mode_info


def render_generic_source_selector() -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Render sidebar dataset manager for the Universal Dataset Explorer and return raw DataFrame + metadata."""
    active_entry, mode_info = _render_sidebar_dataset_controls(current_view="explorer")
    mtime_ns = active_entry["path"].stat().st_mtime_ns if active_entry["path"].exists() else 0
    raw_df = get_cached_generic_df(str(active_entry["path"]), mtime_ns)
    return raw_df, {"entry": active_entry, "mode_info": mode_info}


def render_telemetry_source_selector() -> pd.DataFrame:
    """
    Render sidebar Dataset Switcher, Delete Dataset action, Custom CSV Upload,
    and Schema Mapper; return the active preprocessed telematics DataFrame.
    If a General (non-telematics) CSV is active, guard cleanly and route to
    Dataset Explorer instead of running truck formulas on non-vehicle data.
    """
    active_entry, mode_info = _render_sidebar_dataset_controls(current_view="telematics")

    if mode_info["mode"] == "generic":
        st.warning(
            f"**📊 General Tabular Dataset Active: `{active_entry['name']}`**  \n"
            f"{mode_info['reason']}  \n"
            "Vehicle idling, driver scorecard, and fuel route formulas were paused so non-vehicle data is not distorted as truck telemetry."
        )
        c_exp, c_def, _ = st.columns([1.4, 1.4, 1.2])
        with c_exp:
            if st.button("🔬 Open Universal Dataset Explorer", type="primary", use_container_width=True, key="guard_open_explorer"):
                _safe_switch_to_page("pages/7_Dataset_Explorer.py")
        with c_def:
            if st.button("🚛 Switch to Default Telematics Dataset", use_container_width=True, key="guard_switch_default"):
                set_active_dataset_id(DEFAULT_DATASET_ID)
                st.session_state["dataset_selector_nonce"] = st.session_state.get("dataset_selector_nonce", 0) + 1
                st.rerun()
        st.stop()

    with st.sidebar:
        if not active_entry["is_default"]:
            try:
                raw_preview = read_csv_flexible(active_entry["path"], nrows=5)
                cols = list(raw_preview.columns)
            except Exception as exc:
                st.error(f"Unable to read `{active_entry['name']}`: {exc}")
                return get_cached_telemetry()

            reg = _load_registry()
            saved_map = reg.get("mappings", {}).get(active_entry["id"])
            guessed = guess_column_mapping(cols)
            active_guess = saved_map or guessed
            needs_mapper = _needs_schema_mapper(cols)
            missing_coords = not (active_guess.get("lat") and active_guess.get("lon"))

            if needs_mapper or saved_map is not None:
                opt_cols = ["(None / Auto)"] + cols

                def default_idx(val: Optional[str]) -> int:
                    return opt_cols.index(val) if val in opt_cols else 0

                with st.expander(
                    f"🧭 Schema Mapper ({active_entry['name']})",
                    expanded=missing_coords,
                ):
                    ts_col = st.selectbox(
                        "Timestamp Column",
                        opt_cols,
                        index=default_idx(active_guess.get("timestamp")),
                        key=f"map_ts_{active_entry['id']}",
                    )
                    lat_col = st.selectbox(
                        "Latitude Column *",
                        cols,
                        index=max(0, cols.index(active_guess["lat"])) if active_guess.get("lat") in cols else 0,
                        key=f"map_lat_{active_entry['id']}",
                    )
                    lon_col = st.selectbox(
                        "Longitude Column *",
                        cols,
                        index=max(0, cols.index(active_guess["lon"])) if active_guess.get("lon") in cols else min(1, len(cols) - 1),
                        key=f"map_lon_{active_entry['id']}",
                    )
                    fuel_col = st.selectbox(
                        "Fuel Rate Column",
                        opt_cols,
                        index=default_idx(active_guess.get("fuel")),
                        key=f"map_fuel_{active_entry['id']}",
                    )
                    spd_col = st.selectbox(
                        "Speed Column (Optional)",
                        opt_cols,
                        index=default_idx(active_guess.get("speed")),
                        key=f"map_spd_{active_entry['id']}",
                    )
                    vid_col = st.selectbox(
                        "Vehicle ID Column (Optional)",
                        opt_cols,
                        index=default_idx(active_guess.get("vehicle_id")),
                        key=f"map_vid_{active_entry['id']}",
                    )

                    col_map = {
                        "timestamp": None if ts_col == "(None / Auto)" else ts_col,
                        "lat": lat_col,
                        "lon": lon_col,
                        "fuel": None if fuel_col == "(None / Auto)" else fuel_col,
                        "speed": None if spd_col == "(None / Auto)" else spd_col,
                        "vehicle_id": None if vid_col == "(None / Auto)" else vid_col,
                        "behavior": active_guess.get("behavior") or guessed.get("behavior"),
                        "risk": active_guess.get("risk") or guessed.get("risk"),
                    }
                    if col_map != saved_map:
                        reg["mappings"][active_entry["id"]] = col_map
                        _save_registry(reg)

                    try:
                        mapped_df = _load_dataset_entry_df(active_entry, col_map)
                        if mapped_df.empty:
                            st.warning("Mapped CSV produced 0 valid numeric GPS rows. Verify Latitude/Longitude columns or switch to Dataset Explorer mode.")
                            st.stop()
                        return mapped_df
                    except Exception as exc:
                        st.error(f"Could not parse dataset with current mapping: {exc}")
                        st.stop()

    try:
        loaded_df = _load_dataset_entry_df(active_entry)
        if loaded_df.empty:
            st.warning("Selected CSV produced 0 valid numeric GPS rows. Switch mode to **General CSV Explorer** to analyze it cleanly.")
            st.stop()
        return loaded_df
    except Exception as exc:
        st.error(f"Failed to load `{active_entry['name']}`: {exc}")
        st.stop()


if __name__ == "__main__":
    dataset = preprocess_data(DEFAULT_DATASET_PATH)
