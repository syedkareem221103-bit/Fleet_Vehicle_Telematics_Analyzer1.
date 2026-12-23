import html
import numpy as np
import pandas as pd
import plotly.express as px
import pydeck as pdk
import streamlit as st

from utils.auth import _safe_switch_page, render_top_navbar
from utils.generic_analytics import (
    build_dynamic_kpis,
    detect_generic_anomalies,
    profile_dataframe,
)
from utils.preprocessing import render_generic_source_selector
from utils.ui_3d import (
    DARK_MAP_STYLE,
    FAVICON_PATH,
    apply_plotly_cyber_theme,
    inject_spatial_css,
    render_hero_banner,
    render_kpi_deck,
)


st.set_page_config(
    page_title="Universal Dataset Explorer",
    page_icon=FAVICON_PATH,
    layout="wide",
)

inject_spatial_css(show_sidebar=True)
render_top_navbar(active_page="explorer", show_deploy_slot=True)

raw_df, meta = render_generic_source_selector()
entry = meta["entry"]
mode_info = meta["mode_info"]

profile = profile_dataframe(raw_df)
clean_df = profile["df"]
numeric_cols = profile["numeric_cols"]
metric_candidates = profile["metric_candidates"]
categorical_cols = profile["categorical_cols"]
datetime_cols = profile["datetime_cols"]
primary_num = profile["primary_numeric"]
secondary_num = profile["secondary_numeric"]
primary_cat = profile["primary_cat"]
secondary_cat = profile["secondary_cat"]
time_col = profile["time_trend_col"]
geo_pair = profile["geo_pair"]

render_hero_banner(
    title=f"Dataset Explorer // {entry['name']}",
    subtitle=(
        f"Auto-Detected Domain: {profile['domain_label']} • "
        f"{len(clean_df):,} records × {len(clean_df.columns)} columns • "
        "Dynamic KPIs, custom charts, correlations, and statistical anomaly detection."
    ),
    badge_text=f"{profile['domain_label'].upper()} // DYNAMIC STUDIO",
)

if mode_info["mode"] == "telematics":
    st.info(
        f"**🚛 Telematics CSV Selected (`{entry['name']}`)** — Inspect raw distributions below or jump straight to a Fleet Telematics module:"
    )
    q1, q2, q3, q4 = st.columns(4)
    with q1:
        if st.button("⛽ Idling Analysis", use_container_width=True, key="exp_jump_idle"):
            _safe_switch_page("pages/3_Idling_Analysis.py")
    with q2:
        if st.button("🏆 Driver Scorecard", use_container_width=True, key="exp_jump_score"):
            _safe_switch_page("pages/4_Driver_Scorecard.py")
    with q3:
        if st.button("🛣️ Route Efficiency", use_container_width=True, key="exp_jump_route"):
            _safe_switch_page("pages/5_Route_Efficiency.py")
    with q4:
        if st.button("📊 Fleet Overview", use_container_width=True, key="exp_jump_fleet"):
            _safe_switch_page("pages/6_Fleet_Overview.py")

# ---------------------------------------------------
# SIDEBAR DYNAMIC FILTERS (ADAPTED TO ACTIVE CSV)
# ---------------------------------------------------
with st.sidebar:
    st.markdown("---")
    st.header("🎛️ Dynamic Dataset Filters")

filtered_df = clean_df.copy()

filter_cat_candidates = [
    c for c in categorical_cols if 2 <= filtered_df[c].nunique(dropna=True) <= 100
][:2]

for idx, cat_col in enumerate(filter_cat_candidates):
    opts = sorted(filtered_df[cat_col].dropna().astype(str).unique().tolist())
    chosen = st.sidebar.selectbox(
        f"Filter by {cat_col}",
        options=["All"] + opts,
        key=f"exp_filter_cat_{entry['id']}_{cat_col}_{idx}",
    )
    if chosen != "All":
        filtered_df = filtered_df[filtered_df[cat_col].astype(str) == chosen]

if datetime_cols:
    dt_col = datetime_cols[0]
    valid_dates = filtered_df[dt_col].dropna()
    if len(valid_dates) > 0:
        min_d = valid_dates.min().date()
        max_d = valid_dates.max().date()
        if min_d < max_d:
            picked_range = st.sidebar.date_input(
                f"{dt_col} Range",
                value=(min_d, max_d),
                min_value=min_d,
                max_value=max_d,
                key=f"exp_filter_dt_{entry['id']}_{dt_col}",
            )
            if isinstance(picked_range, tuple) and len(picked_range) == 2:
                start_d, end_d = picked_range
                mask = filtered_df[dt_col].dt.date.between(start_d, end_d)
                filtered_df = filtered_df[mask | filtered_df[dt_col].isna()]

if primary_num and primary_num in filtered_df.columns:
    s_num = pd.to_numeric(filtered_df[primary_num], errors="coerce").dropna()
    if len(s_num) > 1 and float(s_num.min()) < float(s_num.max()):
        lo_v = float(s_num.min())
        hi_v = float(s_num.max())
        sel_lo, sel_hi = st.sidebar.slider(
            f"{primary_num} Range",
            min_value=lo_v,
            max_value=hi_v,
            value=(lo_v, hi_v),
            key=f"exp_filter_num_{entry['id']}_{primary_num}",
        )
        num_vals = pd.to_numeric(filtered_df[primary_num], errors="coerce")
        filtered_df = filtered_df[num_vals.between(sel_lo, sel_hi) | num_vals.isna()]

if filtered_df.empty:
    st.warning("No rows match the current sidebar filters. Adjust or clear a filter to view analytics.")
    st.stop()

# ---------------------------------------------------
# DYNAMIC KPI DECK
# ---------------------------------------------------
render_kpi_deck(build_dynamic_kpis(filtered_df, profile))
st.markdown("<br/>", unsafe_allow_html=True)

# ---------------------------------------------------
# AUTO-GENERATED INSIGHTS (2x2 GRID)
# ---------------------------------------------------
st.subheader("📈 Automated Dataset Insights")
c1, c2 = st.columns(2)

with c1:
    if primary_cat and primary_cat in filtered_df.columns:
        work_cat = filtered_df.copy()
        work_cat[primary_cat] = work_cat[primary_cat].fillna("Missing").astype(str)
        if primary_num and primary_num in work_cat.columns:
            agg_df = (
                work_cat.groupby(primary_cat, dropna=False)
                .agg(
                    Metric_Total=(primary_num, "sum"),
                    Records=(primary_cat, "count"),
                    Metric_Avg=(primary_num, "mean"),
                )
                .reset_index()
                .sort_values("Metric_Total", ascending=False)
                .head(15)
            )
            fig_c1 = apply_plotly_cyber_theme(
                px.bar(
                    agg_df,
                    x=primary_cat,
                    y="Metric_Total",
                    color="Metric_Avg",
                    text="Records",
                    title=f"Top {primary_cat} by {primary_num} (Sum & Record Count)",
                    labels={"Metric_Total": f"Total {primary_num}", "Metric_Avg": f"Avg {primary_num}"},
                )
            )
        else:
            vc_df = work_cat[primary_cat].value_counts().head(15).reset_index()
            vc_df.columns = [primary_cat, "Count"]
            fig_c1 = apply_plotly_cyber_theme(
                px.bar(
                    vc_df,
                    x=primary_cat,
                    y="Count",
                    color="Count",
                    title=f"Top {primary_cat} Breakdown",
                )
            )
        st.plotly_chart(fig_c1, use_container_width=True)
    elif numeric_cols:
        hist_col = primary_num or numeric_cols[0]
        fig_c1 = apply_plotly_cyber_theme(
            px.histogram(filtered_df, x=hist_col, nbins=30, title=f"Distribution of {hist_col}")
        )
        st.plotly_chart(fig_c1, use_container_width=True)
    else:
        st.info("No categorical or numeric columns available for ranking chart.")

with c2:
    if time_col and time_col in filtered_df.columns and primary_num and primary_num in filtered_df.columns:
        trend_df = filtered_df[[time_col, primary_num]].dropna().copy()
        if pd.api.types.is_datetime64_any_dtype(trend_df[time_col]):
            if trend_df[time_col].dt.year.nunique() >= 2:
                trend_df["_Period"] = trend_df[time_col].dt.year.astype(str)
            else:
                trend_df["_Period"] = trend_df[time_col].dt.to_period("M").astype(str)
        else:
            trend_df["_Period"] = trend_df[time_col].astype(str)

        t_agg = (
            trend_df.groupby("_Period", sort=True)
            .agg(Metric_Total=(primary_num, "sum"), Records=(primary_num, "count"))
            .reset_index()
        )
        fig_c2 = apply_plotly_cyber_theme(
            px.line(
                t_agg,
                x="_Period",
                y="Metric_Total",
                markers=True,
                hover_data=["Records"],
                title=f"{primary_num} Trend Over {time_col}",
                labels={"_Period": str(time_col), "Metric_Total": f"Total {primary_num}"},
            )
        )
        st.plotly_chart(fig_c2, use_container_width=True)
    elif primary_num and primary_num in filtered_df.columns:
        fig_c2 = apply_plotly_cyber_theme(
            px.histogram(
                filtered_df,
                x=primary_num,
                nbins=min(30, max(8, len(filtered_df) // 3)),
                title=f"{primary_num} Value Distribution",
            )
        )
        st.plotly_chart(fig_c2, use_container_width=True)
    elif secondary_cat and secondary_cat in filtered_df.columns:
        vc2 = filtered_df[secondary_cat].fillna("Missing").astype(str).value_counts().head(10).reset_index()
        vc2.columns = [secondary_cat, "Count"]
        fig_c2 = apply_plotly_cyber_theme(
            px.pie(vc2, names=secondary_cat, values="Count", title=f"{secondary_cat} Share")
        )
        st.plotly_chart(fig_c2, use_container_width=True)
    else:
        st.info("No numeric or time columns detected for trend analysis.")

c3, c4 = st.columns(2)
with c3:
    pie_cat = secondary_cat or primary_cat
    if pie_cat and pie_cat in filtered_df.columns:
        vc_pie = filtered_df[pie_cat].fillna("Missing").astype(str).value_counts().head(10).reset_index()
        vc_pie.columns = [pie_cat, "Records"]
        fig_c3 = apply_plotly_cyber_theme(
            px.pie(
                vc_pie,
                names=pie_cat,
                values="Records",
                hole=0.42,
                title=f"Composition by {pie_cat} (Top 10)",
            )
        )
        st.plotly_chart(fig_c3, use_container_width=True)
    elif secondary_num and secondary_num in filtered_df.columns:
        fig_c3 = apply_plotly_cyber_theme(
            px.histogram(filtered_df, x=secondary_num, nbins=25, title=f"Distribution of {secondary_num}")
        )
        st.plotly_chart(fig_c3, use_container_width=True)

with c4:
    corr_candidates = [c for c in metric_candidates if filtered_df[c].nunique(dropna=True) > 1]
    if len(corr_candidates) >= 2:
        corr_matrix = filtered_df[corr_candidates[:8]].corr(numeric_only=True).round(2)
        fig_c4 = apply_plotly_cyber_theme(
            px.imshow(
                corr_matrix,
                text_auto=True,
                aspect="auto",
                color_continuous_scale="Blues",
                title="Numeric Feature Correlation Matrix",
            )
        )
        st.plotly_chart(fig_c4, use_container_width=True)
    elif primary_cat and primary_num and primary_cat in filtered_df.columns and primary_num in filtered_df.columns:
        top_cats = filtered_df[primary_cat].astype(str).value_counts().head(10).index
        box_df = filtered_df[filtered_df[primary_cat].astype(str).isin(top_cats)]
        fig_c4 = apply_plotly_cyber_theme(
            px.box(
                box_df,
                x=primary_cat,
                y=primary_num,
                color=primary_cat,
                title=f"{primary_num} Spread Across Top {primary_cat}",
            )
        )
        st.plotly_chart(fig_c4, use_container_width=True)

# ---------------------------------------------------
# INTERACTIVE CUSTOM CHART BUILDER
# ---------------------------------------------------
st.markdown("---")
st.subheader("🎨 Interactive Custom Chart Builder")
all_cols = list(filtered_df.columns)
b1, b2, b3, b4, b5 = st.columns([1.0, 1.3, 1.3, 1.1, 1.2])

with b1:
    chart_type = st.selectbox(
        "Chart Type",
        ["Bar", "Line", "Scatter", "Box", "Pie", "Histogram"],
        key=f"exp_builder_type_{entry['id']}",
    )
with b2:
    default_x = primary_cat or time_col or all_cols[0]
    x_col = st.selectbox(
        "X-Axis / Group By",
        all_cols,
        index=all_cols.index(default_x) if default_x in all_cols else 0,
        key=f"exp_builder_x_{entry['id']}",
    )
with b3:
    y_options = ["Record Count"] + numeric_cols
    default_y = primary_num if primary_num in y_options else "Record Count"
    y_col = st.selectbox(
        "Y-Axis / Metric",
        y_options,
        index=y_options.index(default_y),
        key=f"exp_builder_y_{entry['id']}",
    )
with b4:
    agg_mode = st.selectbox(
        "Aggregation",
        ["Sum", "Mean", "Median", "Max", "Count", "Raw Points"],
        index=0,
        key=f"exp_builder_agg_{entry['id']}",
    )
with b5:
    color_options = ["None"] + categorical_cols + numeric_cols[:3]
    color_options = list(dict.fromkeys(color_options))
    default_color = secondary_cat if secondary_cat in color_options and secondary_cat != x_col else "None"
    color_col = st.selectbox(
        "Color / Breakdown",
        color_options,
        index=color_options.index(default_color) if default_color in color_options else 0,
        key=f"exp_builder_color_{entry['id']}",
    )

color_arg = None if color_col == "None" else color_col
custom_fig = None

if chart_type == "Histogram":
    target_col = y_col if y_col != "Record Count" else x_col
    custom_fig = px.histogram(
        filtered_df,
        x=target_col,
        color=color_arg,
        nbins=30,
        title=f"Histogram — {target_col}",
    )
elif chart_type == "Pie":
    if y_col == "Record Count":
        pie_df = filtered_df[x_col].fillna("Missing").astype(str).value_counts().head(12).reset_index()
        pie_df.columns = [x_col, "Count"]
        custom_fig = px.pie(pie_df, names=x_col, values="Count", title=f"Record Count by {x_col}")
    else:
        fn = "mean" if agg_mode == "Mean" else ("max" if agg_mode == "Max" else "sum")
        pie_df = (
            filtered_df.groupby(x_col, dropna=False)[y_col]
            .agg(fn)
            .reset_index()
            .sort_values(y_col, ascending=False)
            .head(12)
        )
        custom_fig = px.pie(pie_df, names=x_col, values=y_col, title=f"{agg_mode} of {y_col} by {x_col}")
elif chart_type == "Box":
    y_box = y_col if y_col != "Record Count" else (primary_num or x_col)
    custom_fig = px.box(
        filtered_df,
        x=x_col,
        y=y_box,
        color=color_arg,
        title=f"Box Distribution — {y_box} by {x_col}",
    )
elif chart_type == "Scatter" or agg_mode == "Raw Points":
    y_scat = y_col if y_col != "Record Count" else (primary_num or x_col)
    if chart_type == "Line":
        custom_fig = px.line(
            filtered_df.sort_values(x_col),
            x=x_col,
            y=y_scat,
            color=color_arg,
            markers=True,
            title=f"{y_scat} vs {x_col}",
        )
    elif chart_type == "Bar":
        custom_fig = px.bar(
            filtered_df.head(100),
            x=x_col,
            y=y_scat,
            color=color_arg,
            title=f"{y_scat} by {x_col} (Top 100 Rows)",
        )
    else:
        custom_fig = px.scatter(
            filtered_df,
            x=x_col,
            y=y_scat,
            color=color_arg,
            title=f"{y_scat} vs {x_col}",
        )
else:
    group_cols = [x_col] + ([color_arg] if color_arg and color_arg != x_col else [])
    if y_col == "Record Count" or agg_mode == "Count":
        plot_df = filtered_df.groupby(group_cols, dropna=False).size().reset_index(name="Record_Count")
        y_plot = "Record_Count"
    else:
        agg_fn = {"Sum": "sum", "Mean": "mean", "Median": "median", "Max": "max"}[agg_mode]
        plot_df = filtered_df.groupby(group_cols, dropna=False)[y_col].agg(agg_fn).reset_index()
        y_plot = y_col

    if chart_type == "Line":
        plot_df = plot_df.sort_values(x_col)
        custom_fig = px.line(
            plot_df,
            x=x_col,
            y=y_plot,
            color=color_arg if color_arg != x_col else None,
            markers=True,
            title=f"{agg_mode}({y_col}) Over {x_col}",
        )
    else:
        plot_df = plot_df.sort_values(y_plot, ascending=False).head(30)
        custom_fig = px.bar(
            plot_df,
            x=x_col,
            y=y_plot,
            color=color_arg if color_arg != x_col else y_plot,
            title=f"{agg_mode}({y_col}) by {x_col}",
        )

if custom_fig is not None:
    st.plotly_chart(apply_plotly_cyber_theme(custom_fig), use_container_width=True)

# ---------------------------------------------------
# OPTIONAL 3D GEO MAP (ONLY IF REAL LAT/LON EXIST)
# ---------------------------------------------------
if geo_pair:
    lat_col, lon_col = geo_pair
    st.subheader(f"🗺️ 3D Spatial Distribution ({lat_col}, {lon_col})")
    geo_df = filtered_df.dropna(subset=[lat_col, lon_col]).copy()
    geo_df["_lat"] = pd.to_numeric(geo_df[lat_col], errors="coerce")
    geo_df["_lon"] = pd.to_numeric(geo_df[lon_col], errors="coerce")
    geo_df = geo_df.dropna(subset=["_lat", "_lon"]).head(1000)

    if not geo_df.empty:
        if primary_num and primary_num in geo_df.columns:
            vals = pd.to_numeric(geo_df[primary_num], errors="coerce").fillna(1.0).clip(lower=0.1)
            geo_df["_elev"] = (vals / (float(vals.max()) or 1.0)) * 220000.0 + 15000.0
            geo_df["_tip_val"] = vals.round(2).astype(str)
            metric_label = primary_num
        else:
            geo_df["_elev"] = 60000.0
            geo_df["_tip_val"] = "1"
            metric_label = "Point"

        label_src = primary_cat if primary_cat and primary_cat in geo_df.columns else geo_df.columns[0]
        geo_df["_tip_name"] = geo_df[label_src].astype(str)

        layer = pdk.Layer(
            "ColumnLayer",
            data=geo_df,
            get_position=["_lon", "_lat"],
            get_elevation="_elev",
            radius=28000,
            get_fill_color=[2, 132, 199, 215],
            pickable=True,
            auto_highlight=True,
        )
        deck = pdk.Deck(
            layers=[layer],
            initial_view_state=pdk.ViewState(
                latitude=float(geo_df["_lat"].mean()),
                longitude=float(geo_df["_lon"].mean()),
                zoom=3.2,
                pitch=42,
            ),
            map_style=DARK_MAP_STYLE,
            tooltip={
                "html": f"<b>{{_tip_name}}</b><br/>{html.escape(metric_label)}: {{_tip_val}}",
                "style": {
                    "backgroundColor": "#0F172A",
                    "color": "#F8FAFC",
                    "border": "1px solid #0284C7",
                },
            },
        )
        st.pydeck_chart(deck, use_container_width=True)

# ---------------------------------------------------
# OUTLIER DETECTION + PROFILE + DATA EXPORT
# ---------------------------------------------------
st.markdown("---")
st.subheader("🚨 Statistical Outlier & Peak Record Scanner")
scan_cols = metric_candidates[:5] or numeric_cols[:5]
if scan_cols and len(filtered_df) >= 8:
    anomalies = detect_generic_anomalies(filtered_df, scan_cols)
    if not anomalies.empty:
        st.info(
            f"Highlighted **{len(anomalies)}** standout / outlier records across `{', '.join(scan_cols)}` (IsolationForest + Z-Score)."
        )
        st.dataframe(anomalies.head(30), use_container_width=True, hide_index=True)
    else:
        st.success("No extreme statistical outliers detected across numeric columns.")
else:
    st.caption("Requires at least 8 rows and 1 numeric column for statistical outlier scanning.")

t_prof, t_stats, t_data = st.tabs(["🧬 Column Schema Profile", "📊 Summary Statistics", "📋 Explore & Download Data"])
with t_prof:
    st.dataframe(profile["column_summary"], use_container_width=True, hide_index=True)
with t_stats:
    if numeric_cols:
        st.dataframe(filtered_df[numeric_cols].describe().T.round(2), use_container_width=True)
    else:
        st.dataframe(filtered_df.describe(include="all").T, use_container_width=True)
with t_data:
    st.dataframe(filtered_df, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ Download Filtered Dataset CSV",
        data=filtered_df.to_csv(index=False).encode("utf-8"),
        file_name=f"filtered_{entry['name']}",
        mime="text/csv",
        key=f"exp_download_{entry['id']}",
    )
