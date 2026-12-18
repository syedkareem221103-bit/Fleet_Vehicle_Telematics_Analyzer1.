import io
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import streamlit as st


DEFAULT_DATASET_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "dynamic_supply_chain_logistics_dataset.csv"
)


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


def guess_column_mapping(columns: List[str]) -> Dict[str, Optional[str]]:
    """Auto-detect canonical telemetry column names from an arbitrary CSV header."""
    lower_map = {c.strip().lower(): c for c in columns}

    def pick(candidates: List[str]) -> Optional[str]:
        for cand in candidates:
            if cand in lower_map:
                return lower_map[cand]
        for low, orig in lower_map.items():
            if any(cand in low for cand in candidates):
                return orig
        return None

    return {
        "timestamp": pick(["timestamp", "time", "datetime", "date"]),
        "lat": pick(["vehicle_gps_latitude", "latitude", "lat", "gps_lat"]),
        "lon": pick(["vehicle_gps_longitude", "longitude", "lon", "lng", "gps_lon"]),
        "fuel": pick(["fuel_consumption_rate", "fuel", "fuel_rate", "fuel_l", "fuel_used"]),
        "speed": pick(["speed_kmh", "speed", "velocity"]),
        "vehicle_id": pick(["vehicle_id", "truck_id", "unit_id", "reg_no"]),
        "behavior": pick(["driver_behavior_score", "behavior_score", "driver_score"]),
        "risk": pick(["risk_score", "route_risk_level", "disruption_likelihood_score", "risk"]),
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
    df = pd.read_csv(file_path)

    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )

    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(
            df["timestamp"],
            errors="coerce"
        )

    if "risk_score" not in df.columns:
        if "route_risk_level" in df.columns:
            df["risk_score"] = df["route_risk_level"]
        elif "disruption_likelihood_score" in df.columns:
            df["risk_score"] = df["disruption_likelihood_score"] * 10.0

    return df


# ---------------------------------------------------
# CREATE VEHICLE IDs
# ---------------------------------------------------

def generate_vehicle_ids(df, total_vehicles=25):
    """Generate synthetic vehicle IDs if Vehicle_ID is not already present."""
    if "Vehicle_ID" not in df.columns:
        df["Vehicle_ID"] = (
            "TRUCK_" + ((df.index % total_vehicles) + 1).astype(str)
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


@st.cache_data(show_spinner="Processing custom telemetry CSV...")
def process_custom_csv_bytes(csv_bytes: bytes, col_map_tuple: tuple) -> pd.DataFrame:
    """Cached custom CSV preprocessing keyed by bytes + column mapping."""
    raw_df = pd.read_csv(io.BytesIO(csv_bytes))
    col_map = dict(col_map_tuple)
    normalized = apply_schema_mapping(raw_df, col_map)
    return run_pipeline_on_df(normalized)


def render_telemetry_source_selector() -> pd.DataFrame:
    """
    Render sidebar Custom CSV Upload + Interactive Schema Mapper and return
    the active preprocessed telemetry DataFrame.
    """
    with st.sidebar:
        st.markdown("### 📂 Telemetry Data Source")
        uploaded = st.file_uploader(
            "Upload Custom GPS CSV (Optional)",
            type=["csv"],
            key="telemetry_csv_uploader",
            help="Map any CSV with Timestamp, Lat, Lon, Fuel, and optional Speed / Vehicle ID.",
        )

        if uploaded is not None:
            st.session_state["custom_csv_bytes"] = uploaded.getvalue()
            st.session_state["custom_csv_name"] = uploaded.name

        if st.session_state.get("custom_csv_bytes"):
            raw_preview = pd.read_csv(io.BytesIO(st.session_state["custom_csv_bytes"]), nrows=5)
            cols = list(raw_preview.columns)
            guessed = guess_column_mapping(cols)
            opt_cols = ["(None / Auto)"] + cols

            def default_idx(val: Optional[str]) -> int:
                return opt_cols.index(val) if val in opt_cols else 0

            with st.expander(
                f"🧭 Schema Mapper ({st.session_state.get('custom_csv_name', 'Custom CSV')})",
                expanded=True,
            ):
                ts_col = st.selectbox("Timestamp Column", opt_cols, index=default_idx(guessed["timestamp"]))
                lat_col = st.selectbox("Latitude Column *", cols, index=max(0, cols.index(guessed["lat"])) if guessed["lat"] in cols else 0)
                lon_col = st.selectbox("Longitude Column *", cols, index=max(0, cols.index(guessed["lon"])) if guessed["lon"] in cols else min(1, len(cols) - 1))
                fuel_col = st.selectbox("Fuel Rate Column", opt_cols, index=default_idx(guessed["fuel"]))
                spd_col = st.selectbox("Speed Column (Optional)", opt_cols, index=default_idx(guessed["speed"]))
                vid_col = st.selectbox("Vehicle ID Column (Optional)", opt_cols, index=default_idx(guessed["vehicle_id"]))

                if st.button("Reset to Default Dataset", use_container_width=True):
                    st.session_state.pop("custom_csv_bytes", None)
                    st.session_state.pop("custom_csv_name", None)
                    st.rerun()

            col_map = {
                "timestamp": None if ts_col == "(None / Auto)" else ts_col,
                "lat": lat_col,
                "lon": lon_col,
                "fuel": None if fuel_col == "(None / Auto)" else fuel_col,
                "speed": None if spd_col == "(None / Auto)" else spd_col,
                "vehicle_id": None if vid_col == "(None / Auto)" else vid_col,
                "behavior": guessed["behavior"],
                "risk": guessed["risk"],
            }
            try:
                return process_custom_csv_bytes(
                    st.session_state["custom_csv_bytes"],
                    tuple(sorted((k, v or "") for k, v in col_map.items())),
                )
            except Exception as exc:
                st.error(f"Could not parse custom CSV with current mapping: {exc}")
                return get_cached_telemetry()

    return get_cached_telemetry()


if __name__ == "__main__":
    dataset = preprocess_data(DEFAULT_DATASET_PATH)
    print(dataset.head())
    print("\nDataset Shape:", dataset.shape)
