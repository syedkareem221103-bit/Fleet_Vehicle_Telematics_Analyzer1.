import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest

from backend.core.preprocessing import haversine_km_vectorized


# ---------------------------------------------------
# FLEET KPIs
# ---------------------------------------------------

def fleet_kpis(df):

    """
    Generate overall fleet KPIs.
    """

    total_vehicles = df["Vehicle_ID"].nunique()

    total_distance = round(
        df["Distance_KM"].sum(),
        2
    )

    average_speed = round(
        df["Speed_KMH"].mean(),
        2
    )

    total_fuel = round(
        df["fuel_consumption_rate"].sum(),
        2
    )

    total_idling = int(
        df["Is_Idling"].sum()
    )

    return {
        "Total_Vehicles": total_vehicles,
        "Total_Distance": total_distance,
        "Average_Speed": average_speed,
        "Total_Fuel": total_fuel,
        "Total_Idling": total_idling
    }


# ---------------------------------------------------
# VEHICLE SUMMARY
# ---------------------------------------------------

def vehicle_summary(df):

    """
    Vehicle level analytics.
    """

    summary = (
        df.groupby("Vehicle_ID")
        .agg(
            Total_Distance=(
                "Distance_KM",
                "sum"
            ),
            Average_Speed=(
                "Speed_KMH",
                "mean"
            ),
            Fuel_Used=(
                "fuel_consumption_rate",
                "sum"
            ),
            Idling_Events=(
                "Is_Idling",
                "sum"
            )
        )
        .reset_index()
    )

    return summary


# ---------------------------------------------------
# DRIVER SCORECARD
# ---------------------------------------------------

def driver_scorecard(df):

    """
    Driver ranking analysis.
    """

    driver_df = (
        df.groupby("Vehicle_ID")
        .agg(
            Total_Distance=(
                "Distance_KM",
                "sum"
            ),
            Fuel_Usage=(
                "fuel_consumption_rate",
                "sum"
            ),
            Driver_Behavior=(
                "driver_behavior_score",
                "mean"
            ),
            Risk_Score=(
                "risk_score",
                "mean"
            )
        )
        .reset_index()
    )

    driver_df["Fuel_Efficiency"] = (
        100 -
        (
            driver_df["Fuel_Usage"]
            /
            driver_df["Fuel_Usage"].max()
        ) * 100
    )

    driver_df["Safety_Score"] = (
        100 -
        (
            driver_df["Risk_Score"]
            /
            driver_df["Risk_Score"].max()
        ) * 100
    )

    driver_df["Performance_Score"] = (
          driver_df["Driver_Behavior"] * 0.40
        + driver_df["Fuel_Efficiency"] * 0.30
        + driver_df["Safety_Score"] * 0.30
    )

    driver_df["Rank"] = (
        driver_df["Performance_Score"]
        .rank(
            ascending=False,
            method="dense"
        )
        .astype(int)
    )

    driver_df = driver_df.sort_values(
        "Performance_Score",
        ascending=False
    )

    return driver_df


# ---------------------------------------------------
# IDLING ANALYSIS
# ---------------------------------------------------

def idling_analysis(df):

    """
    Analyze idling behavior.
    """

    idle_df = (
        df.groupby("Vehicle_ID")
        .agg(
            Total_Idling=(
                "Is_Idling",
                "sum"
            ),
            Fuel_Wasted=(
                "Fuel_Wasted",
                "sum"
            ),
            Avg_Speed=(
                "Speed_KMH",
                "mean"
            )
        )
        .reset_index()
    )

    idle_df = idle_df.sort_values(
        "Fuel_Wasted",
        ascending=False
    )

    return idle_df


# ---------------------------------------------------
# ROUTE EFFICIENCY
# ---------------------------------------------------

def route_efficiency(df):

    """
    Route efficiency metrics.
    """

    route_df = (
        df.groupby("Vehicle_ID")
        .agg(
            Total_Distance=(
                "Distance_KM",
                "sum"
            ),
            Fuel_Used=(
                "fuel_consumption_rate",
                "sum"
            ),
            Avg_Speed=(
                "Speed_KMH",
                "mean"
            )
        )
        .reset_index()
    )

    route_df["Route_Efficiency"] = (
        route_df["Total_Distance"]
        /
        (
            route_df["Fuel_Used"]
            + 1
        )
    ) * 100

    route_df = route_df.sort_values(
        "Route_Efficiency",
        ascending=False
    )

    return route_df


# ---------------------------------------------------
# ROUTE ANOMALIES
# ---------------------------------------------------

def route_anomalies(
    route_df,
    threshold=10
):

    """
    Detect unusual route distances.
    """

    avg_distance = (
        route_df["Total_Distance"]
        .mean()
    )

    route_df["Anomaly"] = np.where(
        route_df["Total_Distance"]
        >
        (
            avg_distance +
            threshold
        ),
        "High",
        "Normal"
    )

    return route_df


# ---------------------------------------------------
# FUEL ANALYTICS
# ---------------------------------------------------

def fuel_analytics(df):

    """
    Fuel consumption metrics.
    """

    fuel_df = (
        df.groupby("Vehicle_ID")
        .agg(
            Fuel_Used=(
                "fuel_consumption_rate",
                "sum"
            ),
            Avg_Fuel_Consumption=(
                "fuel_consumption_rate",
                "mean"
            )
        )
        .reset_index()
    )

    fuel_df = fuel_df.sort_values(
        "Fuel_Used",
        ascending=False
    )

    return fuel_df


# ---------------------------------------------------
# RISK ANALYTICS
# ---------------------------------------------------

def risk_analytics(df):

    """
    Risk score analytics.
    """

    risk_df = (
        df.groupby("Vehicle_ID")
        .agg(
            Avg_Risk=(
                "risk_score",
                "mean"
            ),
            Max_Risk=(
                "risk_score",
                "max"
            ),
            Min_Risk=(
                "risk_score",
                "min"
            )
        )
        .reset_index()
    )

    return risk_df


# ---------------------------------------------------
# TOP PERFORMERS
# ---------------------------------------------------

def top_performers(
    driver_df,
    top_n=10
):

    """
    Best performing drivers.
    """

    return driver_df.head(top_n)


# ---------------------------------------------------
# LOW PERFORMERS
# ---------------------------------------------------

def low_performers(
    driver_df,
    count=5
):

    """
    Lowest performing drivers.
    """

    return driver_df.tail(count)


# ---------------------------------------------------
# HOTSPOT LOCATIONS
# ---------------------------------------------------

def idling_hotspots(df):

    """
    Extract GPS locations
    where idling occurred.
    """

    hotspots = df[
        df["Is_Idling"] == True
    ]

    return hotspots[
        [
            "Vehicle_ID",
            "vehicle_gps_latitude",
            "vehicle_gps_longitude",
            "Fuel_Wasted"
        ]
    ]


# ---------------------------------------------------
# EXECUTIVE SUMMARY
# ---------------------------------------------------

def executive_summary(df):

    """
    Generate dashboard summary.
    """

    fleet = fleet_kpis(df)

    return {
        "Fleet_Size":
            fleet["Total_Vehicles"],

        "Distance":
            fleet["Total_Distance"],

        "Fuel":
            fleet["Total_Fuel"],

        "Average_Speed":
            fleet["Average_Speed"],

        "Idling":
            fleet["Total_Idling"]
    }


# ---------------------------------------------------
# AI INSIGHTS
# ---------------------------------------------------

def ai_insights(df):

    """
    Generate rule-based insights.
    """

    insights = []

    avg_speed = df["Speed_KMH"].mean()

    total_idle = df["Is_Idling"].sum()

    total_fuel = (
        df["fuel_consumption_rate"]
        .sum()
    )

    if avg_speed < 20:

        insights.append(
            "Low fleet speed detected."
        )

    if total_idle > 100:

        insights.append(
            "Excessive idling observed."
        )

    if total_fuel > 1000:

        insights.append(
            "High fuel consumption detected."
        )

    if len(insights) == 0:

        insights.append(
            "Fleet operating efficiently."
        )

    return insights


# ---------------------------------------------------
# EXPORT REPORT
# ---------------------------------------------------

def export_summary(df):

    """
    Export analytics report.
    """

    report = {
        "Total Vehicles":
            df["Vehicle_ID"].nunique(),

        "Total Distance":
            round(
                df["Distance_KM"].sum(),
                2
            ),

        "Total Fuel":
            round(
                df["fuel_consumption_rate"].sum(),
                2
            ),

        "Average Speed":
            round(
                df["Speed_KMH"].mean(),
                2
            ),

        "Idling Events":
            int(
                df["Is_Idling"].sum()
            )
    }

    return pd.DataFrame(
        report.items(),
        columns=["Metric", "Value"]
    )


# ---------------------------------------------------
# RECURRING IDLING HOTSPOT CLUSTERING
# ---------------------------------------------------

def cluster_idling_hotspots(
    df: pd.DataFrame,
    fuel_cost_per_l: float = 95.0,
    n_clusters: int = 8,
) -> pd.DataFrame:
    """
    Cluster idling GPS events into top recurring hotspot zones using KMeans
    and compute fuel + financial loss per hotspot.
    """
    idle_df = df[df["Is_Idling"] == True].dropna(
        subset=["vehicle_gps_latitude", "vehicle_gps_longitude"]
    ).copy()

    if len(idle_df) == 0:
        return pd.DataFrame(
            columns=[
                "Hotspot_Zone",
                "Center_Lat",
                "Center_Lon",
                "Idling_Events",
                "Idle_Minutes",
                "Fuel_Wasted_L",
                "Financial_Loss",
            ]
        )

    k = min(n_clusters, len(idle_df))
    if k >= 2:
        coords = idle_df[["vehicle_gps_latitude", "vehicle_gps_longitude"]].to_numpy()
        km = KMeans(n_clusters=k, n_init=10, random_state=42)
        idle_df["Cluster_ID"] = km.fit_predict(coords)
    else:
        idle_df["Cluster_ID"] = 0

    idle_mins_col = "Idle_Minutes" if "Idle_Minutes" in idle_df.columns else "Time_Delta_Hours"
    grouped = (
        idle_df.groupby("Cluster_ID")
        .agg(
            Center_Lat=("vehicle_gps_latitude", "mean"),
            Center_Lon=("vehicle_gps_longitude", "mean"),
            Idling_Events=("Is_Idling", "sum"),
            Idle_Minutes=(idle_mins_col, "sum"),
            Fuel_Wasted_L=("Fuel_Wasted", "sum"),
        )
        .reset_index()
    )
    if idle_mins_col == "Time_Delta_Hours":
        grouped["Idle_Minutes"] = grouped["Idle_Minutes"] * 60.0

    grouped["Hotspot_Zone"] = grouped["Cluster_ID"].apply(lambda c: f"ZONE-{int(c) + 1:02d}")
    grouped["Financial_Loss"] = (grouped["Fuel_Wasted_L"] * float(fuel_cost_per_l)).round(2)
    grouped["Center_Lat"] = grouped["Center_Lat"].round(4)
    grouped["Center_Lon"] = grouped["Center_Lon"].round(4)
    grouped["Idle_Minutes"] = grouped["Idle_Minutes"].round(1)
    grouped["Fuel_Wasted_L"] = grouped["Fuel_Wasted_L"].round(2)

    return (
        grouped[
            [
                "Hotspot_Zone",
                "Center_Lat",
                "Center_Lon",
                "Idling_Events",
                "Idle_Minutes",
                "Fuel_Wasted_L",
                "Financial_Loss",
            ]
        ]
        .sort_values("Fuel_Wasted_L", ascending=False)
        .reset_index(drop=True)
    )


# ---------------------------------------------------
# FUEL ANOMALY DETECTION (ISOLATION FOREST + Z-SCORE)
# ---------------------------------------------------

def detect_fuel_anomalies(
    df: pd.DataFrame,
    fuel_cost_per_l: float = 95.0,
    contamination: float = 0.02,
) -> pd.DataFrame:
    """
    Flag abnormal fuel spikes (potential fuel theft or engine faults) using
    IsolationForest combined with fuel rate Z-score filtering.
    """
    if len(df) < 10:
        return pd.DataFrame()

    work = df.copy()
    fuel_series = work["fuel_consumption_rate"].astype(float)
    mean_fuel = float(fuel_series.mean())
    std_fuel = float(fuel_series.std()) or 1.0
    work["Fuel_ZScore"] = ((fuel_series - mean_fuel) / std_fuel).round(2)

    features = work[["fuel_consumption_rate", "Speed_KMH", "Distance_KM"]].fillna(0.0)
    iso = IsolationForest(contamination=contamination, random_state=42)
    preds = iso.fit_predict(features)

    # Focus on positive fuel spikes (anomalous high consumption)
    is_spike = (preds == -1) & (work["Fuel_ZScore"] >= 1.5)
    anomalies = work[is_spike].copy()
    if anomalies.empty:
        return pd.DataFrame()

    anomalies["Excess_Fuel_L"] = (
        anomalies["fuel_consumption_rate"] - mean_fuel
    ).clip(lower=0.0).round(2)
    anomalies["Est_Financial_Impact"] = (
        anomalies["Excess_Fuel_L"] * float(fuel_cost_per_l)
    ).round(2)
    anomalies["Anomaly_Reason"] = np.where(
        anomalies["Speed_KMH"] <= 5.0,
        "Potential Fuel Theft / Stationary Spike",
        "Engine Fault / Abnormal High-Burn Spike",
    )

    cols = [
        "Vehicle_ID",
        "timestamp",
        "Speed_KMH",
        "Distance_KM",
        "fuel_consumption_rate",
        "Fuel_ZScore",
        "Excess_Fuel_L",
        "Est_Financial_Impact",
        "Anomaly_Reason",
    ]
    available_cols = [c for c in cols if c in anomalies.columns]
    return (
        anomalies[available_cols]
        .sort_values("Fuel_ZScore", ascending=False)
        .reset_index(drop=True)
    )


# ---------------------------------------------------
# ROUTE DETOUR RATIO (ACTUAL / STRAIGHT-LINE)
# ---------------------------------------------------

def compute_route_detour_ratios(
    df: pd.DataFrame,
    fuel_cost_per_l: float = 95.0,
) -> pd.DataFrame:
    """
    Compute per-vehicle Actual Distance vs Straight-Line Distance and
    Detour Ratio (Actual / Straight-Line).
    """
    if df.empty:
        return pd.DataFrame()

    ordered = df.sort_values(["Vehicle_ID", "timestamp"])
    grouped = ordered.groupby("Vehicle_ID")

    summary = grouped.agg(
        Actual_Distance_KM=("Distance_KM", "sum"),
        Fuel_Used_L=("fuel_consumption_rate", "sum"),
        First_Lat=("vehicle_gps_latitude", "first"),
        First_Lon=("vehicle_gps_longitude", "first"),
        Last_Lat=("vehicle_gps_latitude", "last"),
        Last_Lon=("vehicle_gps_longitude", "last"),
    ).reset_index()

    summary["Straight_Line_KM"] = haversine_km_vectorized(
        summary["First_Lat"].to_numpy(dtype=float),
        summary["First_Lon"].to_numpy(dtype=float),
        summary["Last_Lat"].to_numpy(dtype=float),
        summary["Last_Lon"].to_numpy(dtype=float),
    )

    summary["Detour_Ratio"] = np.where(
        summary["Straight_Line_KM"] > 1.0,
        summary["Actual_Distance_KM"] / summary["Straight_Line_KM"],
        1.0,
    )
    summary["Excess_Detour_KM"] = (
        summary["Actual_Distance_KM"] - summary["Straight_Line_KM"]
    ).clip(lower=0.0)

    avg_burn_per_km = np.where(
        summary["Actual_Distance_KM"] > 0,
        summary["Fuel_Used_L"] / summary["Actual_Distance_KM"],
        0.0,
    )
    summary["Detour_Fuel_Cost"] = (
        summary["Excess_Detour_KM"] * avg_burn_per_km * float(fuel_cost_per_l)
    ).round(2)

    for col in ("Actual_Distance_KM", "Straight_Line_KM", "Detour_Ratio", "Excess_Detour_KM", "Fuel_Used_L"):
        summary[col] = summary[col].round(2)

    return (
        summary[
            [
                "Vehicle_ID",
                "Actual_Distance_KM",
                "Straight_Line_KM",
                "Detour_Ratio",
                "Excess_Detour_KM",
                "Detour_Fuel_Cost",
            ]
        ]
        .sort_values("Detour_Ratio", ascending=False)
        .reset_index(drop=True)
    )
