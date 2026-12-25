import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestClassifier
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_CSV_PATH = PROJECT_ROOT / "data" / "dynamic_supply_chain_logistics_dataset.csv"
MODELS_DIR = PROJECT_ROOT / "backend" / "models"
BUNDLE_PATH = MODELS_DIR / "fleet_ml_bundle.joblib"
BUNDLE_VERSION = 1

logger = logging.getLogger("fleet_os.ml")
_LOCK = threading.Lock()
_CACHED_BUNDLE: Optional[Dict[str, Any]] = None

_SEVERITY_MAP = {"Healthy": 0, "Warning": 1, "Critical": 2}


def _train_csv_risk_model() -> Dict[str, Any]:
    """Train RandomForestClassifier on the supply-chain dataset's risk_classification target."""
    if DEFAULT_CSV_PATH.exists():
        df = pd.read_csv(DEFAULT_CSV_PATH)
    else:
        rng = np.random.default_rng(42)
        n = 1500
        disrupt = rng.uniform(0.0, 1.0, n)
        df = pd.DataFrame({
            "traffic_congestion_level": rng.uniform(0.0, 10.0, n),
            "weather_condition_severity": rng.uniform(0.0, 1.0, n),
            "route_risk_level": rng.uniform(0.0, 10.0, n),
            "driver_behavior_score": rng.uniform(0.1, 1.0, n),
            "fatigue_monitoring_score": rng.uniform(0.0, 1.0, n),
            "disruption_likelihood_score": disrupt,
            "delay_probability": np.clip(disrupt * 0.7 + rng.normal(0, 0.1, n), 0.0, 1.0),
            "risk_classification": np.where(disrupt >= 0.7, "High Risk", np.where(disrupt >= 0.35, "Moderate Risk", "Low Risk")),
        })

    feature_cols = [
        "traffic_congestion_level",
        "weather_condition_severity",
        "route_risk_level",
        "driver_behavior_score",
        "fatigue_monitoring_score",
        "disruption_likelihood_score",
        "delay_probability",
    ]
    clean = df[feature_cols + ["risk_classification"]].dropna()
    X = clean[feature_cols].to_numpy(dtype=float)
    y = clean["risk_classification"].astype(str).to_numpy()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    clf = RandomForestClassifier(
        n_estimators=70,
        max_depth=10,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    clf.fit(X_train, y_train)
    acc = float(accuracy_score(y_test, clf.predict(X_test)))

    return {
        "model": clf,
        "features": feature_cols,
        "metrics": {
            "name": "Dispatch Risk Classifier (RandomForestClassifier)",
            "training_rows": int(len(clean)),
            "test_accuracy": round(acc, 4),
            "classes": [str(c) for c in clf.classes_],
        },
    }


def _train_route_eta_fuel_models() -> Dict[str, Any]:
    """
    Train HistGradientBoostingRegressor models for trip delay hours and fuel burn factor
    across commercial highway corridor profiles.
    """
    rng = np.random.default_rng(42)
    n = 3600

    distance_km = rng.uniform(40.0, 1500.0, n)
    cargo_tons = rng.uniform(0.5, 42.0, n)
    traffic = rng.uniform(1.0, 10.0, n)
    weather = rng.uniform(0.0, 1.0, n)
    safety = rng.uniform(60.0, 100.0, n)
    mileage = rng.uniform(2.5, 7.0, n)

    X = np.column_stack([distance_km, cargo_tons, traffic, weather, safety, mileage])

    # Physically grounded highway delay hours (noise-robust regression target)
    base_hrs = distance_km / 58.0
    traffic_delay = base_hrs * (0.045 * np.maximum(traffic - 3.0, 0.0))
    weather_delay = base_hrs * (0.38 * (weather ** 1.35))
    load_delay = base_hrs * (0.0045 * np.maximum(cargo_tons - 12.0, 0.0))
    safety_penalty = base_hrs * (0.005 * np.maximum(88.0 - safety, 0.0))
    delay_hours = np.clip(
        traffic_delay + weather_delay + load_delay + safety_penalty + rng.normal(0.0, 0.08, n),
        0.0,
        18.0,
    )

    # Fuel burn multiplier relative to baseline (distance / mileage)
    fuel_multiplier = np.clip(
        1.0
        + 0.011 * np.maximum(cargo_tons - 8.0, 0.0)
        + 0.028 * np.maximum(traffic - 4.0, 0.0)
        + 0.16 * weather
        + 0.004 * np.maximum(90.0 - safety, 0.0)
        + rng.normal(0.0, 0.015, n),
        0.88,
        1.85,
    )

    X_tr, X_te, yd_tr, yd_te, yf_tr, yf_te = train_test_split(
        X, delay_hours, fuel_multiplier, test_size=0.2, random_state=42
    )

    delay_reg = HistGradientBoostingRegressor(max_iter=120, max_depth=6, random_state=42)
    delay_reg.fit(X_tr, yd_tr)
    delay_pred = delay_reg.predict(X_te)

    fuel_reg = HistGradientBoostingRegressor(max_iter=120, max_depth=6, random_state=42)
    fuel_reg.fit(X_tr, yf_tr)
    fuel_pred = fuel_reg.predict(X_te)

    return {
        "delay_model": delay_reg,
        "fuel_model": fuel_reg,
        "metrics": {
            "name": "Route ETA Delay & Fuel Predictors (HistGradientBoostingRegressor)",
            "training_rows": int(n),
            "eta_delay_r2": round(float(r2_score(yd_te, delay_pred)), 4),
            "eta_delay_mae_hrs": round(float(mean_absolute_error(yd_te, delay_pred)), 4),
            "fuel_mult_r2": round(float(r2_score(yf_te, fuel_pred)), 4),
            "fuel_mult_mae": round(float(mean_absolute_error(yf_te, fuel_pred)), 4),
        },
    }


def _train_vehicle_breakdown_model() -> Dict[str, Any]:
    """
    Train RandomForestClassifier + HistGradientBoostingRegressor to predict
    3D Digital Twin breakdown risk tier, probability %, and remaining service days.
    """
    rng = np.random.default_rng(42)
    n = 4000

    engine_temp = rng.uniform(74.0, 118.0, n)
    tire_psi = rng.uniform(62.0, 125.0, n)
    odometer_km = rng.uniform(4000.0, 220000.0, n)
    fuel_pct = rng.uniform(8.0, 100.0, n)
    eng_sev = rng.choice([0, 1, 2], size=n, p=[0.66, 0.22, 0.12])
    tire_sev = rng.choice([0, 1, 2], size=n, p=[0.66, 0.22, 0.12])
    brk_sev = rng.choice([0, 1, 2], size=n, p=[0.68, 0.22, 0.10])
    bat_sev = rng.choice([0, 1, 2], size=n, p=[0.70, 0.20, 0.10])
    open_alerts = rng.choice([0, 1, 2, 3], size=n, p=[0.62, 0.24, 0.10, 0.04])

    # Latent engineering stress score (0..100)
    stress = (
        np.maximum(engine_temp - 89.0, 0.0) * 1.9
        + np.maximum(94.0 - tire_psi, 0.0) * 1.55
        + np.maximum(tire_psi - 118.0, 0.0) * 1.1
        + (odometer_km / 220000.0) * 18.0
        + np.maximum(25.0 - fuel_pct, 0.0) * 0.4
        + eng_sev * 17.5
        + tire_sev * 16.0
        + brk_sev * 18.0
        + bat_sev * 13.5
        + open_alerts * 12.0
        + rng.normal(0.0, 3.2, n)
    )
    stress = np.clip(stress, 2.0, 99.5)

    # Risk tier: 0=Low, 1=Moderate, 2=High, 3=Critical
    y_tier = np.where(
        stress >= 68.0,
        3,
        np.where(stress >= 44.0, 2, np.where(stress >= 22.0, 1, 0)),
    )
    service_days = np.clip(np.round(95.0 - stress * 0.92 + rng.normal(0, 2.5, n)), 1.0, 90.0)

    X = np.column_stack([
        engine_temp,
        tire_psi,
        odometer_km,
        fuel_pct,
        eng_sev,
        tire_sev,
        brk_sev,
        bat_sev,
        open_alerts,
    ])

    X_tr, X_te, yt_tr, yt_te, ys_tr, ys_te, yd_tr, yd_te = train_test_split(
        X, y_tier, stress, service_days, test_size=0.2, random_state=42, stratify=y_tier
    )

    clf = RandomForestClassifier(n_estimators=100, max_depth=9, random_state=42, n_jobs=-1)
    clf.fit(X_tr, yt_tr)
    tier_acc = float(accuracy_score(yt_te, clf.predict(X_te)))

    stress_reg = HistGradientBoostingRegressor(max_iter=120, max_depth=6, random_state=42)
    stress_reg.fit(X_tr, ys_tr)
    stress_r2 = float(r2_score(ys_te, stress_reg.predict(X_te)))

    days_reg = HistGradientBoostingRegressor(max_iter=100, max_depth=6, random_state=42)
    days_reg.fit(X_tr, yd_tr)

    return {
        "tier_clf": clf,
        "risk_reg": stress_reg,
        "days_reg": days_reg,
        "metrics": {
            "name": "3D Twin Breakdown Risk Predictor (RandomForest + HistGradientBoosting)",
            "training_rows": int(n),
            "tier_accuracy": round(tier_acc, 4),
            "risk_score_r2": round(stress_r2, 4),
        },
    }


def _build_and_save_bundle() -> Dict[str, Any]:
    bundle = {
        "version": BUNDLE_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "csv_risk": _train_csv_risk_model(),
        "route": _train_route_eta_fuel_models(),
        "vehicle": _train_vehicle_breakdown_model(),
    }
    try:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, BUNDLE_PATH, compress=3)
    except Exception:
        logger.exception("Failed saving joblib ML bundle; continuing with in-memory models.")
    return bundle


def ensure_ml_bundle(force_retrain: bool = False) -> Dict[str, Any]:
    """Load persisted scikit-learn ML bundle or train + persist cleanly on first run."""
    global _CACHED_BUNDLE
    with _LOCK:
        if not force_retrain and _CACHED_BUNDLE is not None:
            return _CACHED_BUNDLE

        if not force_retrain and BUNDLE_PATH.exists():
            try:
                loaded = joblib.load(BUNDLE_PATH)
                if isinstance(loaded, dict) and loaded.get("version") == BUNDLE_VERSION:
                    _CACHED_BUNDLE = loaded
                    return _CACHED_BUNDLE
            except Exception:
                logger.warning("Existing ML bundle could not be loaded; retraining.")

        _CACHED_BUNDLE = _build_and_save_bundle()
        return _CACHED_BUNDLE


def get_ml_status() -> Dict[str, Any]:
    """Return model training status, holdout validation metrics, and artifact state."""
    bundle = ensure_ml_bundle()
    return {
        "ready": True,
        "bundle_version": bundle["version"],
        "trained_at": bundle["trained_at"],
        "persisted_artifact": BUNDLE_PATH.exists(),
        "models": [
            bundle["vehicle"]["metrics"],
            bundle["route"]["metrics"],
            bundle["csv_risk"]["metrics"],
        ],
    }


def predict_vehicle_risk(vehicle: Dict[str, Any], open_alert_count: int = 0) -> Dict[str, Any]:
    """Predict breakdown probability, risk tier, service window, and top drivers for a vehicle."""
    bundle = ensure_ml_bundle()
    vm = bundle["vehicle"]

    eng_temp = float(vehicle.get("engine_temp_c") or 85.0)
    tire_psi = float(vehicle.get("tire_psi") or 105.0)
    odo_km = float(vehicle.get("odometer_km") or 20000.0)
    fuel_pct = float(vehicle.get("current_fuel_pct") or 80.0)
    eng_sev = _SEVERITY_MAP.get(str(vehicle.get("engine_status", "Healthy")), 0)
    tire_sev = _SEVERITY_MAP.get(str(vehicle.get("tire_status", "Healthy")), 0)
    brk_sev = _SEVERITY_MAP.get(str(vehicle.get("brake_status", "Healthy")), 0)
    bat_sev = _SEVERITY_MAP.get(str(vehicle.get("battery_status", "Healthy")), 0)
    alerts_n = int(max(0, open_alert_count))

    X = np.array([[
        eng_temp,
        tire_psi,
        odo_km,
        fuel_pct,
        eng_sev,
        tire_sev,
        brk_sev,
        bat_sev,
        alerts_n,
    ]], dtype=float)

    risk_pct = float(np.clip(vm["risk_reg"].predict(X)[0], 2.0, 99.5))
    tier_idx = int(vm["tier_clf"].predict(X)[0])
    tier_probs = vm["tier_clf"].predict_proba(X)[0]
    days_left = int(max(1, round(float(vm["days_reg"].predict(X)[0]))))

    tier_labels = ["Low", "Moderate", "High", "Critical"]
    risk_tier = tier_labels[tier_idx] if 0 <= tier_idx < len(tier_labels) else "Moderate"

    # Keep overall_health == 'Unfit' aligned with elevated advisory
    if vehicle.get("overall_health") == "Unfit" and risk_pct < 65.0:
        risk_pct = max(risk_pct, 68.0)
        if tier_idx < 2:
            risk_tier = "High"

    drivers: List[str] = []
    if eng_temp > 92.0 or eng_sev > 0:
        drivers.append(f"Engine temp {eng_temp:.1f}°C ({vehicle.get('engine_status', 'Healthy')})")
    if tire_psi < 90.0 or tire_psi > 118.0 or tire_sev > 0:
        drivers.append(f"Tire pressure {tire_psi:.0f} PSI ({vehicle.get('tire_status', 'Healthy')})")
    if brk_sev > 0:
        drivers.append(f"Brake subsystem {vehicle.get('brake_status')}")
    if bat_sev > 0:
        drivers.append(f"Battery bus {vehicle.get('battery_status')}")
    if odo_km >= 75000.0:
        drivers.append(f"High odometer ({odo_km:,.0f} km)")
    if alerts_n > 0:
        drivers.append(f"{alerts_n} open maintenance alert(s)")
    if fuel_pct <= 25.0:
        drivers.append(f"Low fuel reserve ({fuel_pct:.0f}%)")
    if not drivers:
        drivers.append("All sensors operating within nominal highway band")

    if risk_tier in ("Critical", "High"):
        recommendation = f"Hold dispatch & service immediately: {drivers[0]}."
        accent = "#E11D48" if risk_tier == "Critical" else "#D97706"
    elif risk_tier == "Moderate":
        recommendation = f"Schedule preventive inspection within {days_left} days ({drivers[0]})."
        accent = "#D97706"
    else:
        recommendation = f"Cleared for normal corridor duty; next preventive check in ~{days_left} days."
        accent = "#059669"

    return {
        "risk_score_pct": round(risk_pct, 1),
        "risk_tier": risk_tier,
        "confidence_pct": round(float(np.max(tier_probs) * 100.0), 1),
        "predicted_service_days": days_left,
        "top_drivers": drivers[:3],
        "recommendation": recommendation,
        "accent": accent,
        "model_name": "RandomForest + HistGradientBoosting (Offline SKLearn)",
    }


def predict_trip_analytics(
    shortest_distance_km: float,
    mileage_km_per_l: float = 4.0,
    cargo_weight_tons: float = 10.0,
    driver_safety_score: float = 92.0,
    traffic_level: float = 5.0,
    weather_severity: float = 0.25,
    route_risk_level: float = 4.5,
    vehicle_health_risk_pct: float = 15.0,
) -> Dict[str, Any]:
    """
    Combine trained scikit-learn models (ETA delay, fuel burn multiplier, and CSV risk classifier)
    with Dijkstra corridor distance to forecast trip fuel, ETA variance, and pre-trip risk.
    """
    bundle = ensure_ml_bundle()
    rm = bundle["route"]
    cm = bundle["csv_risk"]

    dist = max(0.0, float(shortest_distance_km))
    mileage = max(1.0, float(mileage_km_per_l))
    cargo = max(0.0, float(cargo_weight_tons))
    traffic = float(np.clip(traffic_level, 1.0, 10.0))
    weather = float(np.clip(weather_severity, 0.0, 1.0))
    safety = float(np.clip(driver_safety_score, 40.0, 100.0))
    r_risk = float(np.clip(route_risk_level, 0.0, 10.0))

    X_route = np.array([[dist, cargo, traffic, weather, safety, mileage]], dtype=float)
    pred_delay_hrs = float(np.clip(rm["delay_model"].predict(X_route)[0], 0.0, 18.0))
    pred_fuel_mult = float(np.clip(rm["fuel_model"].predict(X_route)[0], 0.88, 1.90))

    base_fuel_l = round(dist / mileage, 2)
    ml_fuel_l = round(base_fuel_l * pred_fuel_mult, 2)
    fuel_delta_pct = round((pred_fuel_mult - 1.0) * 100.0, 1)

    base_eta_hrs = round(dist / 58.0, 2) if dist > 0 else 0.0
    adjusted_eta_hrs = round(base_eta_hrs + pred_delay_hrs, 2)

    # Derive operational disruption signal for CSV-trained RandomForestClassifier
    behavior_norm = float(np.clip(safety / 100.0, 0.1, 1.0))
    fatigue_score = float(np.clip((100.0 - safety) / 45.0 + min(dist / 2500.0, 0.4), 0.05, 0.95))
    disruption_signal = float(
        np.clip(
            0.12
            + 0.032 * (traffic - 1.0)
            + 0.34 * weather
            + 0.008 * max(cargo - 10.0, 0.0)
            + (vehicle_health_risk_pct / 220.0)
            + 0.015 * max(88.0 - safety, 0.0),
            0.05,
            0.98,
        )
    )
    delay_prob = float(
        np.clip(
            0.10 + 0.055 * (traffic - 1.0) + 0.42 * weather + 0.006 * max(cargo - 12.0, 0.0),
            0.04,
            0.97,
        )
    )

    X_csv = np.array([[
        traffic,
        weather,
        r_risk,
        behavior_norm,
        fatigue_score,
        disruption_signal,
        delay_prob,
    ]], dtype=float)
    risk_clf = cm["model"]
    risk_label = str(risk_clf.predict(X_csv)[0])
    risk_probs = risk_clf.predict_proba(X_csv)[0]
    risk_conf = round(float(np.max(risk_probs) * 100.0), 1)

    factors: List[str] = []
    if cargo >= 18.0:
        factors.append(f"Heavy payload ({cargo:.1f} t)")
    if traffic >= 6.5:
        factors.append(f"High traffic congestion ({traffic:.1f}/10)")
    if weather >= 0.5:
        factors.append(f"Adverse weather severity ({weather:.0%})")
    if vehicle_health_risk_pct >= 45.0:
        factors.append(f"Elevated unit wear risk ({vehicle_health_risk_pct:.0f}%)")
    if safety < 85.0:
        factors.append(f"Driver safety score ({safety:.1f}/100)")
    if not factors:
        factors.append("Favorable highway corridor & balanced payload")

    if risk_label == "High Risk":
        advisory = f"High dispatch risk: {'; '.join(factors)}. Allocate +{pred_delay_hrs:.1f}h buffer & extra fuel."
    elif risk_label == "Moderate Risk":
        advisory = f"Moderate corridor variance: {'; '.join(factors)}. Monitor ETA drift."
    else:
        advisory = f"Optimal dispatch window: {factors[0]}."

    return {
        "base_fuel_l": base_fuel_l,
        "ml_predicted_fuel_l": ml_fuel_l,
        "fuel_delta_pct": fuel_delta_pct,
        "base_eta_hours": base_eta_hrs,
        "predicted_delay_hours": round(pred_delay_hrs, 2),
        "adjusted_eta_hours": adjusted_eta_hrs,
        "delay_probability_pct": round(delay_prob * 100.0, 1),
        "dispatch_risk_level": risk_label,
        "risk_confidence_pct": risk_conf,
        "contributing_factors": factors,
        "safety_advisory": advisory,
        "model_name": "RandomForest + HistGradientBoosting (Offline SKLearn)",
    }
