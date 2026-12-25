import json
import logging
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from backend.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    LLM_PROVIDER,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OPENAI_API_KEY,
    OPENAI_MODEL,
)
from backend.core.analytics import (
    cluster_idling_hotspots,
    compute_route_detour_ratios,
    detect_fuel_anomalies,
)
from backend.core.db_manager import (
    get_active_trip_for_driver,
    get_driver_telemetry_summary,
    get_vehicle_by_id,
    list_drivers,
    list_maintenance_alerts,
    list_trips,
    list_vehicles,
)
from backend.core.generic_analytics import (
    build_dynamic_kpis,
    detect_generic_anomalies,
    profile_dataframe,
)
from backend.core.ml_engine import predict_vehicle_risk
from backend.core.preprocessing import (
    get_active_dataset_id,
    get_cached_generic_df,
    get_dataset_mode_info,
    list_available_datasets,
    load_telematics_for_entry,
)


logger = logging.getLogger("fleet_os.ai")


def _probe_ollama() -> bool:
    try:
        req = urllib.request.Request(f"{OLLAMA_BASE_URL}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=0.6) as resp:
            return resp.status == 200
    except Exception:
        return False


def get_active_ai_provider() -> Dict[str, Any]:
    """Resolve active LLM engine without exposing secret API key values."""
    pref = LLM_PROVIDER
    if pref == "local":
        return {"provider": "local", "label": "Local Grounded Fleet AI + SKLearn"}
    if pref == "gemini":
        if GEMINI_API_KEY:
            return {"provider": "gemini", "label": f"Google Gemini ({GEMINI_MODEL})"}
        return {"provider": "local", "label": "Local Grounded Fleet AI (Gemini key unset)"}
    if pref == "openai":
        if OPENAI_API_KEY:
            return {"provider": "openai", "label": f"OpenAI ({OPENAI_MODEL})"}
        return {"provider": "local", "label": "Local Grounded Fleet AI (OpenAI key unset)"}
    if pref == "ollama":
        if _probe_ollama():
            return {"provider": "ollama", "label": f"Local Ollama ({OLLAMA_MODEL})"}
        return {"provider": "local", "label": "Local Grounded Fleet AI (Ollama offline)"}

    # auto resolution
    if GEMINI_API_KEY:
        return {"provider": "gemini", "label": f"Google Gemini ({GEMINI_MODEL})"}
    if OPENAI_API_KEY:
        return {"provider": "openai", "label": f"OpenAI ({OPENAI_MODEL})"}
    if _probe_ollama():
        return {"provider": "ollama", "label": f"Local Ollama ({OLLAMA_MODEL})"}
    return {"provider": "local", "label": "Local Grounded Fleet AI + SKLearn"}


def _http_post_json(url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout: int = 15) -> Dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _call_external_llm(
    provider: str,
    system_prompt: str,
    messages: List[Dict[str, str]],
) -> Optional[str]:
    """Call configured Gemini, OpenAI, or Ollama REST endpoint safely."""
    try:
        if provider == "gemini" and GEMINI_API_KEY:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
            contents = []
            for m in messages[-6:]:
                role = "model" if m.get("role") == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": str(m.get("content", ""))[:1200]}]})
            data = _http_post_json(
                url,
                {
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": contents,
                    "generationConfig": {"temperature": 0.3, "maxOutputTokens": 700},
                },
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": GEMINI_API_KEY,
                },
            )
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "\n".join(p.get("text", "") for p in parts if p.get("text"))
                return text.strip() or None

        elif provider == "openai" and OPENAI_API_KEY:
            url = "https://api.openai.com/v1/chat/completions"
            msgs = [{"role": "system", "content": system_prompt}]
            for m in messages[-6:]:
                r = "assistant" if m.get("role") == "assistant" else "user"
                msgs.append({"role": r, "content": str(m.get("content", ""))[:1200]})
            data = _http_post_json(
                url,
                {
                    "model": OPENAI_MODEL,
                    "messages": msgs,
                    "temperature": 0.3,
                    "max_tokens": 700,
                },
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                },
            )
            choices = data.get("choices") or []
            if choices:
                return (choices[0].get("message", {}).get("content") or "").strip() or None

        elif provider == "ollama":
            url = f"{OLLAMA_BASE_URL}/api/chat"
            msgs = [{"role": "system", "content": system_prompt}]
            for m in messages[-6:]:
                r = "assistant" if m.get("role") == "assistant" else "user"
                msgs.append({"role": r, "content": str(m.get("content", ""))[:1200]})
            data = _http_post_json(
                url,
                {"model": OLLAMA_MODEL, "messages": msgs, "stream": False},
                headers={"Content-Type": "application/json"},
                timeout=20,
            )
            msg = data.get("message") or {}
            return (msg.get("content") or "").strip() or None
    except Exception:
        logger.warning("External LLM request failed (%s); falling back to Local Grounded AI.", provider)
        return None
    return None


def _build_dataset_snapshot() -> Dict[str, Any]:
    datasets = {d["id"]: d for d in list_available_datasets()}
    entry = datasets.get(get_active_dataset_id())
    if not entry:
        return {"available": False}

    mode_info = get_dataset_mode_info(entry)
    mtime_ns = entry["path"].stat().st_mtime_ns if entry["path"].exists() else 0
    raw_df = get_cached_generic_df(str(entry["path"]), mtime_ns)
    profile = profile_dataframe(raw_df)
    clean_df = profile["df"]
    kpis = build_dynamic_kpis(clean_df, profile) if not clean_df.empty else []

    p_num = profile["primary_numeric"]
    p_cat = profile["primary_cat"]
    top_categories = []
    if not clean_df.empty and p_cat and p_cat in clean_df.columns:
        if p_num and p_num in clean_df.columns:
            agg = (
                clean_df.groupby(clean_df[p_cat].fillna("Missing").astype(str))[p_num]
                .agg(["sum", "mean", "count"])
                .sort_values("sum", ascending=False)
                .head(5)
            )
            for idx, r in agg.iterrows():
                top_categories.append({
                    "category": str(idx),
                    "sum": round(float(r["sum"]), 2),
                    "mean": round(float(r["mean"]), 2),
                    "count": int(r["count"]),
                })
        else:
            vc = clean_df[p_cat].fillna("Missing").astype(str).value_counts().head(5)
            for idx, cnt in vc.items():
                top_categories.append({"category": str(idx), "count": int(cnt)})

    scan_cols = profile["metric_candidates"][:5] or profile["numeric_cols"][:5]
    anomalies = (
        detect_generic_anomalies(clean_df, scan_cols)
        if (not clean_df.empty and scan_cols and len(clean_df) >= 8)
        else pd.DataFrame()
    )

    corr_highlights = []
    cor_cols = [c for c in profile["metric_candidates"][:6] if c in clean_df.columns and clean_df[c].nunique(dropna=True) > 1]
    if len(cor_cols) >= 2 and not clean_df.empty:
        corr = clean_df[cor_cols].corr(numeric_only=True)
        for i in range(len(corr.columns)):
            for j in range(i + 1, len(corr.columns)):
                val = corr.iloc[i, j]
                if pd.notna(val) and abs(float(val)) >= 0.35:
                    corr_highlights.append({
                        "col_a": str(corr.columns[i]),
                        "col_b": str(corr.columns[j]),
                        "corr": round(float(val), 2),
                    })
        corr_highlights.sort(key=lambda x: abs(x["corr"]), reverse=True)

    telematics_summary = None
    if mode_info["mode"] == "telematics":
        try:
            tdf = load_telematics_for_entry(entry)
            if not tdf.empty:
                hotspots = cluster_idling_hotspots(tdf, n_clusters=5)
                fuel_anom = detect_fuel_anomalies(tdf)
                detour = compute_route_detour_ratios(tdf)
                telematics_summary = {
                    "tracked_units": int(tdf["Vehicle_ID"].nunique()),
                    "total_distance_km": round(float(tdf["Distance_KM"].sum()), 1),
                    "avg_speed_kmh": round(float(tdf["Speed_KMH"].mean()), 1),
                    "idling_events": int(tdf["Is_Idling"].sum()),
                    "fuel_wasted_l": round(float(tdf["Fuel_Wasted"].sum()), 1),
                    "top_hotspot": hotspots.iloc[0].to_dict() if not hotspots.empty else None,
                    "fuel_anomalies_count": int(len(fuel_anom)),
                    "avg_detour_ratio": round(float(detour["Detour_Ratio"].mean()), 2) if not detour.empty else 1.0,
                }
        except Exception:
            telematics_summary = None

    return {
        "available": True,
        "dataset_id": entry["id"],
        "name": entry["name"],
        "mode": mode_info["mode"],
        "domain_label": profile["domain_label"],
        "rows": int(len(clean_df)),
        "cols": int(len(clean_df.columns)),
        "kpis": kpis,
        "primary_numeric": str(p_num) if p_num else None,
        "primary_cat": str(p_cat) if p_cat else None,
        "top_categories": top_categories,
        "outliers_count": int(len(anomalies)),
        "scan_cols": [str(c) for c in scan_cols],
        "corr_highlights": corr_highlights[:4],
        "telematics": telematics_summary,
    }


def _build_role_scoped_fleet_context(user: Optional[Dict[str, Any]]) -> Tuple[str, Dict[str, Any]]:
    """Build strictly BOLA-safe live fleet + ML context tailored to caller's role."""
    if user and user.get("role") == "owner":
        vehicles = list_vehicles()
        drivers = list_drivers()
        trips = list_trips()
        open_alerts = list_maintenance_alerts(status="Open")

        open_by_vid: Dict[int, int] = {}
        for a in open_alerts:
            open_by_vid[a["vehicle_id"]] = open_by_vid.get(a["vehicle_id"], 0) + 1

        ranked_units = []
        for v in vehicles:
            ml = predict_vehicle_risk(v, open_by_vid.get(v["id"], 0))
            ranked_units.append({
                "reg_no": v["reg_no"],
                "vehicle_type": v.get("vehicle_type"),
                "overall_health": v["overall_health"],
                "operational_status": v["operational_status"],
                "fuel_pct": v["current_fuel_pct"],
                "engine_temp_c": v["engine_temp_c"],
                "tire_psi": v["tire_psi"],
                "risk_score_pct": ml["risk_score_pct"],
                "risk_tier": ml["risk_tier"],
                "top_drivers": ml["top_drivers"],
                "recommendation": ml["recommendation"],
            })
        ranked_units.sort(key=lambda x: x["risk_score_pct"], reverse=True)

        pending_drivers = [d["username"] for d in drivers if d["approval_status"] == "pending"]
        active_trips = [
            {
                "id": t["id"],
                "driver": t.get("driver_name"),
                "vehicle": t.get("vehicle_reg_no"),
                "route": f"{t['origin_name']} -> {t['dest_name']}",
                "status": t["trip_status"],
                "cargo": t.get("cargo_item"),
                "weight_tons": t.get("cargo_weight_tons"),
                "distance_km": t["shortest_distance_km"],
                "fuel_l": t["estimated_fuel_l"],
            }
            for t in trips if t["trip_status"] in ("Assigned", "In_Progress", "Hold")
        ]
        return "owner", {
            "role": "owner",
            "commander": user["username"],
            "fleet_counts": {
                "total_vehicles": len(vehicles),
                "fit": sum(1 for v in vehicles if v["overall_health"] == "Fit"),
                "unfit": sum(1 for v in vehicles if v["overall_health"] != "Fit"),
                "open_alerts": len(open_alerts),
                "pending_drivers": len(pending_drivers),
            },
            "highest_risk_vehicles": ranked_units[:5],
            "open_alerts": [
                {"id": a["id"], "vehicle": a.get("vehicle_reg_no"), "issue": a["issue_type"], "desc": a["description"]}
                for a in open_alerts[:5]
            ],
            "pending_drivers": pending_drivers[:5],
            "active_trips": active_trips[:5],
        }

    if user and user.get("role") == "driver":
        veh = get_vehicle_by_id(user["assigned_vehicle_id"]) if user.get("assigned_vehicle_id") else None
        open_veh_alerts = list_maintenance_alerts(status="Open", vehicle_id=veh["id"]) if veh else []
        ml = predict_vehicle_risk(veh, len(open_veh_alerts)) if veh else None
        active_trip = get_active_trip_for_driver(user["id"])
        tel = get_driver_telemetry_summary(user["id"])
        return "driver", {
            "role": "driver",
            "pilot": user["username"],
            "approval_status": user["approval_status"],
            "safety_score": user.get("safety_score"),
            "license_expiry": user.get("license_expiry"),
            "assigned_vehicle": {
                "reg_no": veh["reg_no"],
                "model": veh["model"],
                "overall_health": veh["overall_health"],
                "fuel_pct": veh["current_fuel_pct"],
                "engine_temp_c": veh["engine_temp_c"],
                "tire_psi": veh["tire_psi"],
                "ml_risk": ml,
            } if veh else None,
            "active_trip": {
                "route": f"{active_trip['origin_name']} -> {active_trip['dest_name']}",
                "status": active_trip["trip_status"],
                "cargo": active_trip.get("cargo_item"),
                "weight_tons": active_trip.get("cargo_weight_tons"),
                "distance_km": active_trip["shortest_distance_km"],
                "fuel_budget_l": active_trip["estimated_fuel_l"],
            } if active_trip else None,
            "telemetry_summary": tel,
        }

    # Public sanitized snapshot
    vehicles = list_vehicles()
    trips = list_trips()
    open_alerts = list_maintenance_alerts(status="Open")
    return "public", {
        "role": "public",
        "fleet_summary": {
            "total_vehicles": len(vehicles),
            "fit_units": sum(1 for v in vehicles if v["overall_health"] == "Fit"),
            "active_corridors": sum(1 for t in trips if t["trip_status"] in ("Assigned", "In_Progress")),
            "open_alerts": len(open_alerts),
        },
    }


def generate_csv_ai_insights() -> Dict[str, Any]:
    """Generate dynamic natural-language insights tailored to the active dataset."""
    snap = _build_dataset_snapshot()
    if not snap.get("available"):
        return {
            "dataset_name": "None",
            "domain_label": "No Dataset",
            "engine": "local",
            "engine_label": "Local Grounded Fleet AI",
            "executive_summary": "No active CSV dataset found.",
            "key_findings": [],
            "recommendations": [],
            "suggested_questions": [],
        }

    prov = get_active_ai_provider()
    used_provider = prov["provider"]
    used_label = prov["label"]

    if used_provider != "local":
        sys_prompt = (
            "You are a concise, precise Senior Data & Fleet Analytics AI. "
            "Given the JSON summary of the active CSV dataset below, return valid JSON ONLY "
            "(no markdown fences) with keys: executive_summary (string), "
            "key_findings (array of 3-4 short strings citing exact numbers), "
            "recommendations (array of 2-3 short actionable strings), "
            "suggested_questions (array of 3 short follow-up questions)."
        )
        raw = _call_external_llm(
            used_provider,
            sys_prompt,
            [{"role": "user", "content": json.dumps(snap)}],
        )
        if raw:
            try:
                cleaned = raw.strip()
                if cleaned.startswith("```"):
                    cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
                parsed = json.loads(cleaned)
                if isinstance(parsed, dict) and parsed.get("executive_summary"):
                    return {
                        "dataset_name": snap["name"],
                        "domain_label": snap["domain_label"],
                        "engine": used_provider,
                        "engine_label": used_label,
                        "executive_summary": str(parsed["executive_summary"]),
                        "key_findings": [str(x) for x in parsed.get("key_findings", [])[:5]],
                        "recommendations": [str(x) for x in parsed.get("recommendations", [])[:4]],
                        "suggested_questions": [str(x) for x in parsed.get("suggested_questions", [])[:4]],
                    }
            except Exception:
                logger.warning("LLM CSV insights JSON parse fallback triggered.")
        used_provider = "local"
        used_label = "Local Grounded Fleet AI (Fallback)"

    # Local grounded quantitative insights synthesizer
    findings: List[str] = []
    recs: List[str] = []
    questions: List[str] = []

    kpi_text = ", ".join(f"{k['label']}: {k['value']}" for k in snap.get("kpis", [])[:3])
    if snap.get("mode") == "telematics" and snap.get("telematics"):
        tm = snap["telematics"]
        exec_sum = (
            f"{snap['name']} is operating in Telematics Mode with {tm['tracked_units']} tracked units "
            f"covering {tm['total_distance_km']:,.1f} km at {tm['avg_speed_kmh']} km/h average speed."
        )
        findings.append(f"Idling telemetry captured {tm['idling_events']} stop/idle events wasting {tm['fuel_wasted_l']:,.1f} L of fuel.")
        if tm.get("top_hotspot"):
            hs = tm["top_hotspot"]
            findings.append(f"Highest idling cluster is {hs['Hotspot_Zone']} ({hs['Idling_Events']} events, {hs['Fuel_Wasted_L']} L wasted).")
        findings.append(f"IsolationForest flagged {tm['fuel_anomalies_count']} fuel spike anomalies; fleet average detour ratio is {tm['avg_detour_ratio']}x.")
        recs.append("Coach drivers on top idling zone stops exceeding 5 minutes to cut fuel waste directly.")
        recs.append("Inspect stationary high-burn anomalies for fuel siphoning or faulty injectors.")
        questions = [
            "Which vehicles have the highest ML breakdown risk?",
            "Summarize idling waste hotspots in this dataset",
            "What do the fuel anomaly flags indicate?",
        ]
    else:
        exec_sum = (
            f"{snap['name']} ({snap['domain_label']}) contains {snap['rows']:,} records across "
            f"{snap['cols']} columns. Headline metrics — {kpi_text}."
        )
        if snap.get("top_categories"):
            tc0 = snap["top_categories"][0]
            if "sum" in tc0 and snap.get("primary_numeric"):
                findings.append(
                    f"Leading {snap['primary_cat']} segment is '{tc0['category']}' with {tc0['sum']:,.2f} total {snap['primary_numeric']} ({tc0['count']} records, avg {tc0['mean']:,.2f})."
                )
            else:
                findings.append(f"Most frequent {snap['primary_cat']} value is '{tc0['category']}' ({tc0['count']} records).")
        if snap.get("corr_highlights"):
            ch = snap["corr_highlights"][0]
            findings.append(f"Strongest numeric relationship: {ch['col_a']} ↔ {ch['col_b']} (r = {ch['corr']}).")
        findings.append(
            f"IsolationForest + Z-score outlier scan flagged {snap['outliers_count']} statistical peak/anomaly records across {', '.join(snap['scan_cols'][:3]) or 'numeric fields'}."
        )
        recs.append(f"Filter by top {snap['primary_cat'] or 'category'} segments in the sidebar to inspect subgroup variance.")
        recs.append("Review flagged outlier records below to separate exceptional peaks from data-entry errors.")
        questions = [
            f"Which {snap['primary_cat'] or 'segment'} leads {snap['primary_numeric'] or 'records'} in {snap['name']}?",
            "Summarize key correlations and outliers in this dataset",
            "What fleet insights can you summarize right now?",
        ]

    return {
        "dataset_name": snap["name"],
        "domain_label": snap["domain_label"],
        "engine": used_provider,
        "engine_label": used_label,
        "executive_summary": exec_sum,
        "key_findings": findings,
        "recommendations": recs,
        "suggested_questions": questions,
    }


def _local_grounded_chat(
    question: str,
    scope: str,
    fleet_ctx: Dict[str, Any],
    ds_snap: Dict[str, Any],
) -> Tuple[str, List[str]]:
    q = question.lower()
    lines: List[str] = []

    if scope == "owner":
        counts = fleet_ctx["fleet_counts"]
        risks = fleet_ctx["highest_risk_vehicles"]
        alerts = fleet_ctx["open_alerts"]
        pending = fleet_ctx["pending_drivers"]
        trips = fleet_ctx["active_trips"]

        if any(k in q for k in ("risk", "health", "fail", "breakdown", "unfit", "twin", "maintenance", "alert")):
            lines.append(
                f"Fleet Health Summary: {counts['fit']}/{counts['total_vehicles']} units Fit, "
                f"{counts['unfit']} Unfit, and {counts['open_alerts']} open maintenance alerts."
            )
            if risks:
                lines.append("Top ML Breakdown Risk Units (scikit-learn):")
                for u in risks[:3]:
                    lines.append(
                        f"- {u['reg_no']} ({u['vehicle_type']}): {u['risk_score_pct']}% [{u['risk_tier']}] — {u['recommendation']}"
                    )
            if alerts:
                lines.append("Active Alerts:")
                for a in alerts[:3]:
                    lines.append(f"- Alert #{a['id']} ({a['vehicle']}): {a['issue']} — {a['desc']}")
        elif any(k in q for k in ("driver", "pending", "approv", "verify")):
            if pending:
                lines.append(f"Pending Driver Verifications ({len(pending)}): {', '.join(pending)}.")
                lines.append("Open Control Dock → Driver Approvals to verify license expiry and assign a Fit unit.")
            else:
                lines.append("All registered drivers are currently processed (0 pending approvals).")
        elif any(k in q for k in ("trip", "dispatch", "cargo", "route", "corridor")):
            if trips:
                lines.append(f"Active / Hold Corridors ({len(trips)}):")
                for t in trips[:4]:
                    lines.append(
                        f"- Trip #{t['id']} [{t['status']}]: {t['vehicle']} ({t['driver']}) {t['route']} • {t['distance_km']} km • Cargo: {t['cargo']} ({t['weight_tons']} t)"
                    )
            else:
                lines.append("No active or held trips right now. Use Route Dispatcher to assign cargo & compute Dijkstra + ML fuel/ETA.")
        elif any(k in q for k in ("csv", "dataset", "outlier", "chart", "data", "virat", "idling")) and ds_snap.get("available"):
            ins = generate_csv_ai_insights()
            lines.append(ins["executive_summary"])
            lines.extend(f"- {f}" for f in ins["key_findings"])
        else:
            top_u = risks[0] if risks else None
            lines.append(
                f"Commander Brief ({fleet_ctx['commander']}): {counts['fit']}/{counts['total_vehicles']} Fit units, "
                f"{counts['open_alerts']} open alerts, {counts['pending_drivers']} pending drivers, and {len(trips)} active/hold trips."
            )
            if top_u:
                lines.append(
                    f"Highest ML Risk Unit: {top_u['reg_no']} at {top_u['risk_score_pct']}% ({top_u['risk_tier']}) — {top_u['recommendation']}"
                )
            if ds_snap.get("available"):
                lines.append(f"Active Dataset: {ds_snap['name']} ({ds_snap['domain_label']}, {ds_snap['rows']:,} rows).")

        suggestions = [
            "Which vehicles have the highest ML breakdown risk?",
            "Summarize active cargo dispatches & open alerts",
            "Analyze the active CSV dataset trends",
        ]
        return "\n".join(lines), suggestions

    if scope == "driver":
        veh = fleet_ctx.get("assigned_vehicle")
        trip = fleet_ctx.get("active_trip")
        tel = fleet_ctx.get("telemetry_summary", {})
        if any(k in q for k in ("ready", "go", "hold", "trip", "cargo", "route", "brief")):
            if fleet_ctx["approval_status"] == "approved" and veh and veh["overall_health"] == "Fit" and trip:
                lines.append(
                    f"READY TO GO: Pilot {fleet_ctx['pilot']} cleared on {veh['reg_no']} ({veh['model']}) for {trip['route']} ({trip['distance_km']} km, {trip['fuel_budget_l']} L budget)."
                )
                lines.append(f"Assigned Cargo: {trip['cargo'] or 'General Freight'} ({trip['weight_tons']} Tons).")
            else:
                lines.append(
                    f"NOT READY / HOLD: Approval is '{fleet_ctx['approval_status']}', "
                    f"vehicle is {veh['reg_no'] + ' [' + veh['overall_health'] + ']' if veh else 'unassigned'}, "
                    f"active trip is {'present' if trip else 'none'}."
                )
        if veh and veh.get("ml_risk"):
            ml = veh["ml_risk"]
            lines.append(
                f"Assigned Unit ML Risk ({veh['reg_no']}): {ml['risk_score_pct']}% [{ml['risk_tier']}] — {ml['recommendation']}"
            )
        if not lines:
            lines.append(
                f"Pilot {fleet_ctx['pilot']} | Safety Score: {fleet_ctx.get('safety_score')} | "
                f"Total Logged: {tel.get('total_distance_km', 0)} km across {tel.get('total_trips', 0)} trips."
            )
        suggestions = [
            "Am I cleared Ready to Go & what is my cargo?",
            "What is my vehicle's ML breakdown risk score?",
            "Summarize my license and telemetry metrics",
        ]
        return "\n".join(lines), suggestions

    # public scope
    if ds_snap.get("available"):
        ins = generate_csv_ai_insights()
        lines.append(ins["executive_summary"])
        lines.extend(f"- {f}" for f in ins["key_findings"][:3])
    fs = fleet_ctx.get("fleet_summary", {})
    lines.append(
        f"Public Fleet Status: {fs.get('fit_units', 0)}/{fs.get('total_vehicles', 0)} Fit units, "
        f"{fs.get('active_corridors', 0)} active corridors, {fs.get('open_alerts', 0)} open alerts."
    )
    suggestions = [
        "Summarize the active CSV dataset",
        "How many fleet units are Fit for dispatch?",
        "What statistical anomalies exist in the dataset?",
    ]
    return "\n".join(lines), suggestions


def chat_with_copilot(
    question: str,
    history: Optional[List[Dict[str, str]]] = None,
    user: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Answer user prompt grounded in role-scoped live DB telemetry, ML scores, and active CSV stats."""
    scope, fleet_ctx = _build_role_scoped_fleet_context(user)
    ds_snap = _build_dataset_snapshot()

    prov = get_active_ai_provider()
    used_provider = prov["provider"]
    used_label = prov["label"]

    msgs = list(history or [])
    msgs.append({"role": "user", "content": question})

    if used_provider != "local":
        system_prompt = (
            "You are FleetOS Copilot, an expert fleet operations, predictive maintenance, and data analytics assistant. "
            "Answer concisely and accurately using ONLY the grounded JSON context provided below. Never invent numbers "
            "or leak internal system internals. Context:\n"
            + json.dumps({"fleet_context": fleet_ctx, "active_dataset": ds_snap}, default=str)
        )
        llm_reply = _call_external_llm(used_provider, system_prompt, msgs)
        if llm_reply:
            _, suggestions = _local_grounded_chat(question, scope, fleet_ctx, ds_snap)
            return {
                "answer": llm_reply,
                "engine": used_provider,
                "engine_label": used_label,
                "context_scope": scope,
                "suggested_prompts": suggestions,
            }
        used_provider = "local"
        used_label = "Local Grounded Fleet AI (Fallback)"

    answer, suggestions = _local_grounded_chat(question, scope, fleet_ctx, ds_snap)
    return {
        "answer": answer,
        "engine": used_provider,
        "engine_label": used_label,
        "context_scope": scope,
        "suggested_prompts": suggestions,
    }
