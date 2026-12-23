import base64
import html
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
import pydeck as pdk
import streamlit as st


DARK_MAP_STYLE = "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json"
_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
FAVICON_PATH = str(_ASSETS_DIR / "favicon.png")

_LIGHT_ACCENT_MAP = {
    "#00F5D4": "#0284C7",
    "#38BDF8": "#0066FF",
    "#0EA5E9": "#0284C7",
    "#FFB703": "#D97706",
    "#FF0055": "#E11D48",
    "#FF3B5C": "#E11D48",
    "#7B2CBF": "#6D28D9",
}


def _contrast_accent(hex_color: str) -> str:
    return _LIGHT_ACCENT_MAP.get(hex_color.upper(), hex_color)


@st.cache_data
def _read_logo_b64(path_str: str, mtime: int) -> str:
    b64 = base64.b64encode(Path(path_str).read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def get_logo_data_uri() -> str:
    """Return base64 data URI for the high-DPI transparent stacked PNG logo."""
    for fname in ("logo_sm.png", "logo.png"):
        p = _ASSETS_DIR / fname
        if p.exists():
            return _read_logo_b64(str(p), int(p.stat().st_mtime))
    return ""


def get_navbar_logo_data_uri() -> str:
    """Return base64 data URI for the crisp horizontal navbar PNG lockup."""
    for fname in ("logo_nav.png", "logo_sm.png", "logo.png"):
        p = _ASSETS_DIR / fname
        if p.exists():
            return _read_logo_b64(str(p), int(p.stat().st_mtime))
    return ""


def inject_spatial_css(show_sidebar: bool = False) -> None:
    """Inject Arctic Pearl & Royal Blue Telematics CSS matching the custom PNG logo."""
    sidebar_css = (
        """
        header[data-testid="stHeader"] {
            position: fixed !important;
            top: 8px !important;
            left: 0 !important;
            right: 0 !important;
            height: 64px !important;
            min-height: 64px !important;
            background: transparent !important;
            border-bottom: none !important;
            pointer-events: none !important;
            z-index: 1000002 !important;
        }
        [data-testid="stToolbar"] {
            position: relative !important;
            width: 100% !important;
            height: 64px !important;
            display: flex !important;
            align-items: center !important;
            pointer-events: none !important;
        }
        [data-testid="stToolbar"] > div {
            width: 100% !important;
            height: 64px !important;
            display: flex !important;
            align-items: center !important;
            pointer-events: none !important;
        }
        [data-testid="stToolbar"] > div > div:last-child {
            margin-left: auto !important;
            margin-right: 2.5rem !important;
            display: flex !important;
            align-items: center !important;
            gap: 6px !important;
            pointer-events: auto !important;
        }
        [data-testid="stAppDeployButton"],
        [data-testid="stMainMenu"],
        [data-testid="stToolbarActions"],
        [data-testid="stExpandSidebarButton"] {
            pointer-events: auto !important;
        }
        [data-testid="stAppDeployButton"] button {
            height: 36px !important;
            min-height: 36px !important;
            padding: 0 14px !important;
            border-radius: 999px !important;
            background: #F8FAFC !important;
            border: 1.5px solid #0284C7 !important;
            color: #0F172A !important;
            font-weight: 700 !important;
        }
        [data-testid="stAppDeployButton"] button:hover {
            background: #E0F2FE !important;
            color: #0369A1 !important;
        }
        [data-testid="stMainMenu"] button {
            height: 36px !important;
            min-height: 36px !important;
            width: 36px !important;
            border-radius: 999px !important;
            background: #F8FAFC !important;
            border: 1px solid #CBD5E1 !important;
            color: #0F172A !important;
        }
        [data-testid="stMainMenu"] button:hover {
            border-color: #0284C7 !important;
            background: #E0F2FE !important;
        }
        [data-testid="stExpandSidebarButton"] {
            margin-left: 0.65rem !important;
        }
        [data-testid="stDecoration"] {
            display: none !important;
        }
        .block-container {
            padding-top: 5.5rem !important;
            padding-bottom: 1.5rem !important;
        }
        .st-key-sticky_top_navbar {
            left: 3.4rem !important;
            right: 1.75rem !important;
            top: 8px !important;
            z-index: 1000000 !important;
        }
        body:has(section[data-testid="stSidebar"][aria-expanded="true"]) .st-key-sticky_top_navbar {
            left: 22.0rem !important;
            right: 1.75rem !important;
        }
        """
        if show_sidebar
        else """
        header[data-testid="stHeader"],
        [data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        section[data-testid="stSidebar"],
        [data-testid="stSidebar"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] {
            display: none !important;
        }
        .block-container {
            padding-top: 5.5rem !important;
            padding-bottom: 1.5rem !important;
            padding-left: 1.75rem !important;
            padding-right: 1.75rem !important;
            max-width: 100% !important;
        }
        """
    )

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700;800&display=swap');

        :root {{
            --bg-arctic: #F1F6FC;
            --card-surface: rgba(255, 255, 255, 0.94);
            --border-sky: rgba(2, 132, 199, 0.22);
            --royal-blue: #0066FF;
            --ocean-blue: #0284C7;
            --solar-amber: #D97706;
            --crimson-pulse: #E11D48;
            --ink-primary: #0F172A;
            --ink-muted: #475569;
        }}

        .stApp {{
            background-color: #F1F6FC;
            background-image:
                radial-gradient(circle at 12% 8%, rgba(2, 132, 199, 0.08) 0%, transparent 38%),
                radial-gradient(circle at 88% 15%, rgba(0, 102, 255, 0.06) 0%, transparent 40%),
                linear-gradient(rgba(2, 132, 199, 0.04) 1px, transparent 1px),
                linear-gradient(90deg, rgba(2, 132, 199, 0.04) 1px, transparent 1px);
            background-size: 100% 100%, 100% 100%, 36px 36px, 36px 36px;
            color: #0F172A;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}

        [data-testid="stSidebarNav"] {{
            display: none !important;
        }}

        /* Fixed Crisp Arctic Top Navbar */
        .st-key-sticky_top_navbar {{
            position: fixed !important;
            top: 8px !important;
            left: 1.75rem !important;
            right: 1.75rem !important;
            width: auto !important;
            z-index: 1000000 !important;
            pointer-events: auto !important;
            background: rgba(255, 255, 255, 0.94) !important;
            backdrop-filter: blur(18px) !important;
            -webkit-backdrop-filter: blur(18px) !important;
            border: 1px solid rgba(2, 132, 199, 0.22) !important;
            border-radius: 14px !important;
            padding: 7px 14px !important;
            box-shadow: 0 8px 26px rgba(15, 23, 42, 0.09) !important;
        }}

        {sidebar_css}

        .st-key-sticky_top_navbar [data-testid="stHorizontalBlock"] {{
            align-items: center !important;
        }}

        .st-key-sticky_top_navbar [data-testid="stElementContainer"],
        .st-key-sticky_top_navbar [data-testid="stMarkdownContainer"],
        .st-key-sticky_top_navbar [data-testid="stMarkdownContainer"] p {{
            margin: 0 !important;
            padding: 0 !important;
            line-height: 1 !important;
        }}

        .st-key-sticky_top_navbar button,
        .st-key-sticky_top_navbar [data-testid="stPageLink-NavLink"] {{
            height: 40px !important;
            min-height: 40px !important;
            padding: 0 10px !important;
            white-space: nowrap !important;
            border-radius: 9px !important;
            background: #F8FAFC !important;
            border: 1px solid #CBD5E1 !important;
            color: #0F172A !important;
            font-weight: 600 !important;
            font-size: 0.85rem !important;
            transition: border-color 0.18s ease, background 0.18s ease, color 0.18s ease !important;
        }}

        .st-key-sticky_top_navbar button:hover,
        .st-key-sticky_top_navbar [data-testid="stPageLink-NavLink"]:hover {{
            border-color: #0284C7 !important;
            background: #E0F2FE !important;
            color: #0369A1 !important;
        }}

        .nav-logo-wrap {{
            display: flex;
            align-items: center;
            justify-content: flex-start;
            height: 48px;
            margin: 0;
            padding: 0;
        }}

        .nav-logo-img {{
            display: block;
            height: 46px;
            width: auto;
            max-width: 100%;
            object-fit: contain;
            background: transparent;
            transition: transform 0.2s ease;
        }}

        .nav-logo-img:hover {{
            transform: scale(1.03);
        }}

        .search-results-panel {{
            background: rgba(255, 255, 255, 0.96);
            backdrop-filter: blur(18px);
            border: 1px solid rgba(2, 132, 199, 0.30);
            border-radius: 12px;
            padding: 12px 16px;
            margin: 6px 0 14px 0;
            box-shadow: 0 10px 28px rgba(15, 23, 42, 0.10);
            color: #0F172A;
        }}

        section[data-testid="stSidebar"] {{
            background: #FFFFFF;
            border-right: 1px solid rgba(2, 132, 199, 0.16);
        }}

        section[data-testid="stSidebar"] .stButton > button {{
            border-radius: 10px;
            border: 1px solid rgba(2, 132, 199, 0.28);
            font-weight: 600;
            font-size: 0.84rem;
        }}

        section[data-testid="stSidebar"] [data-testid="stFileUploader"] section {{
            border-radius: 10px;
            border: 1px dashed rgba(2, 132, 199, 0.35);
            background: #F8FAFC;
        }}

        h1, h2, h3, .cyber-title {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
            letter-spacing: -0.015em;
            font-weight: 700;
            color: #0F172A !important;
        }}

        .mono-font {{
            font-family: 'JetBrains Mono', monospace;
        }}

        /* Crisp White Glass KPI Card */
        .spatial-perspective {{
            perspective: 1000px;
        }}

        .spatial-card {{
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            border: 1px solid rgba(2, 132, 199, 0.20);
            border-radius: 14px;
            padding: 14px 16px 8px 16px;
            box-shadow: 0 6px 20px rgba(15, 23, 42, 0.06);
            transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1),
                        border-color 0.24s ease,
                        box-shadow 0.24s ease;
            transform-style: preserve-3d;
        }}

        .spatial-card:hover {{
            transform: rotateX(3deg) rotateY(-3deg) translateY(-3px);
            border-color: #0284C7;
            box-shadow: 0 12px 28px rgba(2, 132, 199, 0.14);
        }}

        .kpi-header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 6px;
            margin-bottom: 6px;
        }}

        .kpi-label {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.70rem;
            text-transform: uppercase;
            letter-spacing: 0.09em;
            color: #475569;
            font-weight: 700;
        }}

        .kpi-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            display: inline-block;
            flex-shrink: 0;
        }}

        .kpi-value {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.60rem;
            font-weight: 800;
            color: #0F172A;
            line-height: 1.1;
        }}

        .kpi-delta {{
            font-size: 0.76rem;
            margin-top: 4px;
            color: #475569;
            font-weight: 500;
        }}

        .hero-shell {{
            background: rgba(255, 255, 255, 0.94);
            backdrop-filter: blur(18px);
            border: 1px solid rgba(2, 132, 199, 0.22);
            border-left: 4px solid #0066FF;
            border-radius: 14px;
            padding: 18px 22px;
            margin-bottom: 16px;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
        }}

        .hero-badge {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 6px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            color: #0369A1;
            background: rgba(2, 132, 199, 0.10);
            border: 1px solid rgba(2, 132, 199, 0.28);
            margin-bottom: 8px;
        }}

        .shield-banner {{
            border-radius: 14px;
            padding: 18px 22px;
            margin: 8px 0 16px 0;
            backdrop-filter: blur(16px);
        }}

        .shield-ready {{
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.10), #FFFFFF);
            border: 1.5px solid #059669;
            box-shadow: 0 8px 24px rgba(5, 150, 105, 0.10);
        }}

        .shield-hold {{
            background: linear-gradient(135deg, rgba(225, 29, 72, 0.09), #FFFFFF);
            border: 1.5px solid #E11D48;
            box-shadow: 0 8px 24px rgba(225, 29, 72, 0.10);
        }}

        .tactical-alert-bar {{
            background: linear-gradient(90deg, rgba(225, 29, 72, 0.09) 0%, #FFFFFF 100%);
            border: 1px solid rgba(225, 29, 72, 0.35);
            border-left: 4px solid #E11D48;
            border-radius: 12px;
            padding: 10px 14px;
            margin-bottom: 8px;
            color: #0F172A;
        }}

        .corridor-strip {{
            background: #FFFFFF;
            border: 1px solid rgba(2, 132, 199, 0.22);
            border-radius: 12px;
            padding: 12px 16px;
            margin-top: 10px;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
        }}

        /* Crisp Light Footer with High-Contrast Custom PNG Logo */
        .fleet-footer-wrap {{
            margin-top: 34px;
            background: linear-gradient(180deg, #FFFFFF 0%, #EAF2FB 100%);
            border-top: 2px solid #0284C7;
            border-radius: 14px 14px 0 0;
            padding: 28px 26px 18px 26px;
            box-shadow: 0 -6px 24px rgba(15, 23, 42, 0.06);
        }}

        .fleet-footer-grid {{
            display: grid;
            grid-template-columns: 1.45fr 1fr 1fr 1.15fr;
            gap: 28px;
            align-items: start;
        }}

        .footer-col-title {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.12em;
            color: #0F172A;
            margin-bottom: 12px;
            text-transform: uppercase;
        }}

        .footer-link-list {{
            list-style: none;
            margin: 0;
            padding: 0;
        }}

        .footer-link-list li {{
            font-size: 0.85rem;
            color: #475569;
            margin-bottom: 7px;
            font-weight: 500;
            transition: color 0.15s ease;
        }}

        .footer-link-list li:hover {{
            color: #0066FF;
        }}

        .footer-chip {{
            display: inline-block;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #0369A1;
            background: rgba(2, 132, 199, 0.08);
            border: 1px solid rgba(2, 132, 199, 0.25);
            border-radius: 6px;
            padding: 4px 10px;
            margin-top: 10px;
        }}

        .footer-status-pill {{
            display: inline-flex;
            align-items: center;
            gap: 7px;
            margin-top: 10px;
            padding: 5px 12px;
            border-radius: 999px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.69rem;
            font-weight: 700;
            color: #065F46;
            background: rgba(16, 185, 129, 0.12);
            border: 1px solid rgba(5, 150, 105, 0.35);
        }}

        .footer-bottom-bar {{
            margin-top: 22px;
            padding-top: 14px;
            border-top: 1px solid rgba(15, 23, 42, 0.12);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            font-size: 0.75rem;
            color: #475569;
        }}

        /* Streamlit native component polish */
        div[data-testid="stMetric"] {{
            background: #FFFFFF;
            border: 1px solid rgba(2, 132, 199, 0.20);
            border-radius: 12px;
            padding: 12px 14px;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
        }}

        div[data-testid="stTabs"] button[role="tab"] {{
            background: rgba(255, 255, 255, 0.75);
            border: 1px solid #CBD5E1;
            border-radius: 8px 8px 0 0;
            color: #475569;
            font-weight: 600;
        }}

        div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
            border-color: #0284C7;
            color: #0369A1;
            background: #E0F2FE;
        }}

        .stButton > button[kind="primary"] {{
            background: linear-gradient(90deg, #0284C7 0%, #0066FF 100%);
            color: #FFFFFF;
            font-weight: 700;
            border: none;
            box-shadow: 0 4px 14px rgba(2, 132, 199, 0.25);
        }}

        .stButton > button[kind="primary"]:hover {{
            filter: brightness(1.06);
            box-shadow: 0 6px 20px rgba(0, 102, 255, 0.35);
        }}

        .glass-section {{
            background: #FFFFFF;
            border: 1px solid rgba(2, 132, 199, 0.20);
            border-radius: 12px;
            padding: 14px 16px;
            margin-bottom: 12px;
            color: #0F172A;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
        }}

        /* Mobile & Tablet Responsiveness */
        @media (max-width: 960px) {{
            .fleet-footer-grid {{
                grid-template-columns: repeat(2, 1fr);
                gap: 20px;
            }}
            .st-key-sticky_top_navbar {{
                left: 0.75rem !important;
                right: 0.75rem !important;
                top: 6px !important;
            }}
            [data-testid="stToolbar"] > div > div:last-child {{
                margin-right: 1.2rem !important;
            }}
            [data-testid="stExpandSidebarButton"] {{
                margin-left: 0.35rem !important;
            }}
            .block-container {{
                padding-top: 9.2rem !important;
            }}
            .st-key-sticky_top_navbar [data-testid="stHorizontalBlock"] {{
                flex-wrap: wrap !important;
                gap: 6px !important;
            }}
            .st-key-sticky_top_navbar [data-testid="stColumn"] {{
                min-width: 115px !important;
                flex: 1 1 auto !important;
            }}
            .st-key-sticky_top_navbar [data-testid="stColumn"]:nth-child(4) {{
                display: none !important;
            }}
        }}

        @media (max-width: 640px) {{
            .block-container {{
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
                padding-top: 9.8rem !important;
            }}
            .st-key-sticky_top_navbar {{
                padding: 6px 8px !important;
            }}
            .nav-logo-wrap {{
                height: 46px;
            }}
            .nav-logo-img {{
                height: 46px;
            }}
            .hero-shell {{
                padding: 14px 14px;
            }}
            .hero-shell h1 {{
                font-size: 1.22rem !important;
            }}
            .kpi-value {{
                font-size: 1.25rem;
            }}
            .fleet-footer-grid {{
                grid-template-columns: 1fr;
                gap: 18px;
            }}
            .footer-bottom-bar {{
                flex-direction: column;
                align-items: flex-start;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero_banner(title: str, subtitle: str, badge_text: str = "TACTICAL FLEET HUD v3.1") -> None:
    """Render an Arctic Pearl glass hero banner."""
    st.markdown(
        f"""
        <div class="hero-shell">
            <div class="hero-badge">{html.escape(badge_text)}</div>
            <h1 style="margin:0; font-size:1.68rem; color:#0F172A;">{html.escape(title)}</h1>
            <p style="margin:5px 0 0 0; color:#475569; font-size:0.93rem;">{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_footer(gps_pings: str = "32,065") -> None:
    """Render the footer on a crisp white/sky gradient so the custom PNG logo is razor-sharp."""
    logo_uri = get_logo_data_uri()
    logo_img_html = (
        f'<img src="{logo_uri}" alt="Fleet Vehicle Telematics Analyzer" '
        f'style="height:92px; width:auto; object-fit:contain; background:transparent; margin-bottom:10px;" />'
        if logo_uri
        else '<div style="font-weight:800; color:#0284C7; font-size:1.1rem; margin-bottom:8px;">FleetOS</div>'
    )

    st.markdown(
        f"""
        <footer class="fleet-footer-wrap">
            <div class="fleet-footer-grid">
                <div>
                    {logo_img_html}
                    <div style="font-family:'JetBrains Mono', monospace; font-size:0.72rem; letter-spacing:0.10em; color:#0284C7; font-weight:800;">
                        3D SPATIAL FLEET COMMAND CENTER
                    </div>
                    <p style="margin:8px 0 10px 0; font-size:0.84rem; color:#475569; line-height:1.5;">
                        Next-generation telemetry intelligence, 3D digital twin diagnostics, and algorithmic dispatch.
                    </p>
                    <div style="display:flex; gap:10px; font-size:0.88rem; color:#475569;">
                        <span>⌘</span><span>&gt;_</span><span>◎</span><span>🌐</span>
                    </div>
                    <div class="footer-chip">VVIET RESEARCH • DEPT OF CSE</div>
                </div>
                <div>
                    <div class="footer-col-title">Tactical Command</div>
                    <ul class="footer-link-list">
                        <li>Command HUD</li>
                        <li>Live 3D Fleet Radar</li>
                        <li>3D Vehicle Digital Twin</li>
                        <li>Dijkstra Route Dispatcher</li>
                        <li>Driver Readiness Portal</li>
                    </ul>
                </div>
                <div>
                    <div class="footer-col-title">Telematics Analytics</div>
                    <ul class="footer-link-list">
                        <li>Idling &amp; Financial Loss</li>
                        <li>Driver Scorecard</li>
                        <li>Route Efficiency</li>
                        <li>Anomaly Detection</li>
                        <li>Fleet Observatory</li>
                    </ul>
                </div>
                <div>
                    <div class="footer-col-title">Platform Resources</div>
                    <ul class="footer-link-list">
                        <li>Documentation</li>
                        <li>API Reference</li>
                        <li>Telemetry Schema</li>
                        <li>Hardware Integration</li>
                        <li>Academic Project Archive</li>
                    </ul>
                    <div class="footer-status-pill">
                        <span style="width:7px; height:7px; border-radius:50%; background:#059669; box-shadow:0 0 6px #059669;"></span>
                        ALL SYSTEMS OPERATIONAL • SQLite3 LIVE
                    </div>
                </div>
            </div>
            <div class="footer-bottom-bar">
                <div>© 2025–2026 Vidya Vikas Institute of Engineering &amp; Technology • Department of Computer Science, Mysuru</div>
                <div>Developed by Team Kareem • Academic Project 2025–2026</div>
                <div style="font-family:'JetBrains Mono', monospace;">LATENCY: 0.19s • BUILD: v3.8-SPATIAL • DATA: {html.escape(str(gps_pings))} GPS PINGS</div>
            </div>
        </footer>
        """,
        unsafe_allow_html=True,
    )


def _hex_to_rgba_str(hex_color: str, alpha: float = 0.14) -> str:
    clean = hex_color.lstrip("#")
    if len(clean) == 6:
        r, g, b = int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16)
        return f"rgba({r}, {g}, {b}, {alpha})"
    return f"rgba(2, 132, 199, {alpha})"


def _build_sparkline_fig(values: List[float], accent: str) -> go.Figure:
    fig = go.Figure(
        go.Scatter(
            x=list(range(len(values))),
            y=values,
            mode="lines",
            line=dict(color=accent, width=2.2, shape="spline"),
            fill="tozeroy",
            fillcolor=_hex_to_rgba_str(accent, 0.14),
            hoverinfo="skip",
        )
    )
    fig.update_layout(
        height=44,
        margin=dict(l=0, r=0, t=2, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False, fixedrange=True),
        yaxis=dict(visible=False, fixedrange=True),
        showlegend=False,
    )
    return fig


def render_kpi_deck(cards: List[Dict[str, Any]]) -> None:
    """Render Arctic Glass KPI cards with high-contrast status dots and Plotly mini-sparklines."""
    cols = st.columns(len(cards))
    for idx, (col, card) in enumerate(zip(cols, cards)):
        accent = _contrast_accent(card.get("accent", "#0284C7"))
        dot_color = _contrast_accent(card.get("status_dot", accent))
        delta = card.get("delta", "")
        spark = card.get("spark")
        if not spark:
            spark = [3, 4, 4, 6, 5, 7, 8]

        with col:
            st.markdown(
                f"""
                <div class="spatial-perspective">
                    <div class="spatial-card" style="border-color: {_hex_to_rgba_str(accent, 0.28)};">
                        <div class="kpi-header">
                            <div class="kpi-label">{html.escape(card['label'])}</div>
                            <span class="kpi-dot" style="background:{dot_color}; box-shadow:0 0 6px {dot_color};"></span>
                        </div>
                        <div class="kpi-value" style="color:{accent};">{html.escape(str(card['value']))}</div>
                        <div class="kpi-delta">{html.escape(delta)}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                _build_sparkline_fig(spark, accent),
                use_container_width=True,
                config={"displayModeBar": False, "staticPlot": True},
                key=f"kpi_spark_{idx}_{card['label']}",
            )


def render_trip_progress_bar(trip: Dict[str, Any]) -> None:
    """Render a crisp Origin ━━●━━▶ Destination corridor progress indicator."""
    origin = html.escape(str(trip.get("origin_name", "Origin")))
    dest = html.escape(str(trip.get("dest_name", "Destination")))
    reg_no = html.escape(str(trip.get("vehicle_reg_no", "UNIT")))
    driver_name = html.escape(str(trip.get("driver_name", "Pilot")))
    status = str(trip.get("trip_status", "Assigned"))
    dist_km = float(trip.get("shortest_distance_km", 0.0))
    fuel_l = float(trip.get("estimated_fuel_l", 0.0))

    if status == "Completed":
        pct = 100
        badge_col = "#059669"
    elif status == "In_Progress":
        pct = 58
        badge_col = "#0284C7"
    elif status == "Hold":
        pct = 25
        badge_col = "#E11D48"
    else:
        pct = 14
        badge_col = "#D97706"

    st.markdown(
        f"""
        <div class="corridor-strip">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
                <div style="font-family:'JetBrains Mono', monospace; font-size:0.80rem; color:#0F172A; font-weight:700;">
                    <span style="color:#0284C7;">●</span> {reg_no} &nbsp;|&nbsp; {driver_name}
                </div>
                <div style="font-family:'JetBrains Mono', monospace; font-size:0.74rem; color:{badge_col}; font-weight:700;">
                    [{status.upper()}] • {dist_km:.1f} km • {fuel_l:.1f} L Budget
                </div>
            </div>
            <div style="display:flex; align-items:center; gap:10px;">
                <span style="font-family:'JetBrains Mono', monospace; font-size:0.76rem; color:#0284C7; font-weight:700; white-space:nowrap;">
                    {origin}
                </span>
                <div style="position:relative; flex:1; height:6px; background:#E2E8F0; border-radius:999px;">
                    <div style="width:{pct}%; height:100%; background:linear-gradient(90deg, #0284C7, #0066FF); border-radius:999px;"></div>
                    <div style="
                        position:absolute; top:50%; left:{pct}%;
                        transform:translate(-50%, -50%);
                        width:13px; height:13px; border-radius:50%;
                        background:#0066FF; border:2px solid #FFFFFF;
                        box-shadow:0 0 8px rgba(0, 102, 255, 0.55);
                    "></div>
                </div>
                <span style="font-family:'JetBrains Mono', monospace; font-size:0.76rem; color:#0066FF; font-weight:700; white-space:nowrap;">
                    ▶ {dest}
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_readiness_shield(
    is_ready: bool,
    headline: str,
    summary: str,
    details: List[str],
) -> None:
    """Render the Pre-Trip Readiness Shield banner."""
    cls = "shield-ready" if is_ready else "shield-hold"
    accent = "#059669" if is_ready else "#E11D48"
    status_chip = "READY TO GO (VERIFIED)" if is_ready else "NOT READY / HOLD"
    bullets = "".join(
        f"<li style='margin:4px 0; color:#334155;'>{html.escape(item)}</li>"
        for item in details
    )
    st.markdown(
        f"""
        <div class="shield-banner {cls}">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                <div>
                    <div style="font-family:'JetBrains Mono', monospace; font-size:0.74rem; letter-spacing:0.12em; font-weight:700; color:{accent};">
                        PRE-TRIP READINESS SHIELD
                    </div>
                    <h2 style="margin:4px 0 2px 0; font-size:1.45rem; color:#0F172A;">{html.escape(headline)}</h2>
                    <div style="color:#475569; font-size:0.92rem;">{html.escape(summary)}</div>
                </div>
                <div style="
                    padding:7px 14px;
                    border-radius:8px;
                    border:1.5px solid {accent};
                    color:{accent};
                    font-family:'JetBrains Mono', monospace;
                    font-weight:700;
                    font-size:0.78rem;
                    background:#FFFFFF;
                ">{status_chip}</div>
            </div>
            <ul style="margin:10px 0 0 18px; padding:0;">{bullets}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_plotly_cyber_theme(fig: Any) -> Any:
    """Apply crisp Arctic Light transparent styling to Plotly figures."""
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(255, 255, 255, 0.90)",
        plot_bgcolor="rgba(248, 250, 252, 0.95)",
        font=dict(color="#0F172A", family="Inter, sans-serif"),
        margin=dict(l=24, r=24, t=48, b=24),
    )
    return fig


def _status_rgba(status: str, overall_health: str) -> List[int]:
    if overall_health == "Unfit" or status == "Maintenance":
        return [255, 0, 85, 220]
    if status == "Active":
        return [0, 245, 212, 225]
    return [255, 183, 3, 220]


def render_fleet_radar_3d(
    vehicles: List[Dict[str, Any]],
    trips: Optional[List[Dict[str, Any]]] = None,
    height: int = 440,
) -> None:
    """Render a PyDeck 3D Fleet Radar Map with ColumnLayer vehicles and ArcLayer active trips."""
    if not vehicles:
        st.info("No vehicles registered to display on 3D Radar.")
        return

    veh_rows = []
    for v in vehicles:
        veh_rows.append(
            {
                "reg_no": v["reg_no"],
                "model": v["model"],
                "vehicle_type": v.get("vehicle_type", "Heavy Truck"),
                "driver": v.get("assigned_driver") or "Unassigned",
                "status": v["operational_status"],
                "health": v["overall_health"],
                "fuel_pct": float(v["current_fuel_pct"]),
                "elevation": max(float(v["current_fuel_pct"]) * 550.0, 8000.0),
                "lat": float(v["lat"]),
                "lon": float(v["lon"]),
                "color": _status_rgba(v["operational_status"], v["overall_health"]),
            }
        )

    veh_df = pd.DataFrame(veh_rows)

    layers = [
        pdk.Layer(
            "ScatterplotLayer",
            data=veh_df,
            get_position=["lon", "lat"],
            get_color="color",
            get_radius=18000,
            opacity=0.25,
            pickable=False,
        ),
        pdk.Layer(
            "ColumnLayer",
            data=veh_df,
            get_position=["lon", "lat"],
            get_elevation="elevation",
            elevation_scale=1,
            radius=9000,
            get_fill_color="color",
            pickable=True,
            auto_highlight=True,
        ),
    ]

    if trips:
        active_trips = [
            t for t in trips if t.get("trip_status") in ("Assigned", "In_Progress")
        ]
        if active_trips:
            arc_df = pd.DataFrame(
                [
                    {
                        "origin": t["origin_name"],
                        "dest": t["dest_name"],
                        "reg_no": t.get("vehicle_reg_no", ""),
                        "driver": t.get("driver_name", ""),
                        "distance_km": t["shortest_distance_km"],
                        "o_lon": float(t["origin_lon"]),
                        "o_lat": float(t["origin_lat"]),
                        "d_lon": float(t["dest_lon"]),
                        "d_lat": float(t["dest_lat"]),
                    }
                    for t in active_trips
                ]
            )
            layers.append(
                pdk.Layer(
                    "ArcLayer",
                    data=arc_df,
                    get_source_position=["o_lon", "o_lat"],
                    get_target_position=["d_lon", "d_lat"],
                    get_source_color=[0, 245, 212, 235],
                    get_target_color=[14, 165, 233, 235],
                    get_width=5,
                    great_circle=True,
                    pickable=True,
                )
            )

    view_state = pdk.ViewState(
        latitude=float(veh_df["lat"].mean()),
        longitude=float(veh_df["lon"].mean()),
        zoom=5.2,
        pitch=48,
        bearing=12,
    )

    deck = pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        map_style=DARK_MAP_STYLE,
        height=height,
        tooltip={
            "html": (
                "<b>{reg_no}</b> ({model} • {vehicle_type})<br/>"
                "Driver: {driver}<br/>"
                "Status: {status} | Health: {health}<br/>"
                "Fuel: {fuel_pct}%"
            ),
            "style": {
                "backgroundColor": "#0F172A",
                "color": "#F8FAFC",
                "border": "1px solid #0284C7",
            },
        },
    )
    st.pydeck_chart(deck, use_container_width=True)


def render_route_arc_3d(
    origin_name: str,
    origin_lat: float,
    origin_lon: float,
    dest_name: str,
    dest_lat: float,
    dest_lon: float,
    waypoints: Optional[List[Dict[str, Any]]] = None,
    distance_km: float = 0.0,
    estimated_fuel_l: float = 0.0,
    height: int = 360,
) -> None:
    """Render a PyDeck 3D parabolic ArcLayer and waypoint beacons for a planned/active route."""
    arc_df = pd.DataFrame(
        [
            {
                "origin": origin_name,
                "dest": dest_name,
                "distance_km": distance_km,
                "fuel_l": estimated_fuel_l,
                "o_lon": float(origin_lon),
                "o_lat": float(origin_lat),
                "d_lon": float(dest_lon),
                "d_lat": float(dest_lat),
            }
        ]
    )

    beacons_df = pd.DataFrame(
        [
            {
                "name": f"Origin: {origin_name}",
                "lat": float(origin_lat),
                "lon": float(origin_lon),
                "elevation": 35000,
                "color": [0, 245, 212, 235],
            },
            {
                "name": f"Destination: {dest_name}",
                "lat": float(dest_lat),
                "lon": float(dest_lon),
                "elevation": 42000,
                "color": [14, 165, 233, 235],
            },
        ]
    )

    layers = [
        pdk.Layer(
            "ColumnLayer",
            data=beacons_df,
            get_position=["lon", "lat"],
            get_elevation="elevation",
            radius=8000,
            get_fill_color="color",
            pickable=True,
        ),
        pdk.Layer(
            "ArcLayer",
            data=arc_df,
            get_source_position=["o_lon", "o_lat"],
            get_target_position=["d_lon", "d_lat"],
            get_source_color=[0, 245, 212, 245],
            get_target_color=[14, 165, 233, 245],
            get_width=6,
            great_circle=True,
            pickable=True,
        ),
    ]

    if waypoints and len(waypoints) >= 2:
        path_coords = [[float(w["lon"]), float(w["lat"])] for w in waypoints]
        path_df = pd.DataFrame([{"path": path_coords, "name": f"{origin_name} -> {dest_name}"}])
        layers.append(
            pdk.Layer(
                "PathLayer",
                data=path_df,
                get_path="path",
                get_color=[0, 245, 212, 160],
                width_min_pixels=3,
            )
        )

    mid_lat = (float(origin_lat) + float(dest_lat)) / 2.0
    mid_lon = (float(origin_lon) + float(dest_lon)) / 2.0
    zoom_level = 5.3 if distance_km > 450 else 6.4

    deck = pdk.Deck(
        layers=layers,
        initial_view_state=pdk.ViewState(
            latitude=mid_lat,
            longitude=mid_lon,
            zoom=zoom_level,
            pitch=50,
            bearing=10,
        ),
        map_style=DARK_MAP_STYLE,
        height=height,
        tooltip={
            "html": "<b>{name}</b>",
            "style": {
                "backgroundColor": "#0F172A",
                "color": "#F8FAFC",
                "border": "1px solid #0284C7",
            },
        },
    )
    st.pydeck_chart(deck, use_container_width=True)


def render_telemetry_columns_3d(
    df: pd.DataFrame,
    value_col: str,
    label: str,
    color_rgb: Optional[List[int]] = None,
    max_rows: int = 800,
) -> None:
    """Render a PyDeck 3D ColumnLayer over GPS telemetry points."""
    if df.empty:
        st.info("No GPS coordinates available for 3D telemetry visualization.")
        return

    sample_df = df.dropna(subset=["vehicle_gps_latitude", "vehicle_gps_longitude"]).copy()
    if len(sample_df) > max_rows:
        sample_df = sample_df.sample(max_rows, random_state=42)

    vals = sample_df[value_col].astype(float).clip(lower=0.1)
    max_val = float(vals.max()) or 1.0
    sample_df["elevation"] = (vals / max_val) * 280000.0 + 15000.0
    sample_df["metric_val"] = vals.round(2)

    fill_color = color_rgb or [2, 132, 199, 210]

    layer = pdk.Layer(
        "ColumnLayer",
        data=sample_df,
        get_position=["vehicle_gps_longitude", "vehicle_gps_latitude"],
        get_elevation="elevation",
        radius=35000,
        get_fill_color=fill_color,
        pickable=True,
        auto_highlight=True,
    )

    view_state = pdk.ViewState(
        latitude=float(sample_df["vehicle_gps_latitude"].mean()),
        longitude=float(sample_df["vehicle_gps_longitude"].mean()),
        zoom=2.4,
        pitch=45,
        bearing=0,
    )

    deck = pdk.Deck(
        layers=[layer],
        initial_view_state=view_state,
        map_style=DARK_MAP_STYLE,
        tooltip={
            "html": f"<b>{{Vehicle_ID}}</b><br/>{html.escape(label)}: {{metric_val}}",
            "style": {
                "backgroundColor": "#0F172A",
                "color": "#F8FAFC",
                "border": "1px solid #0284C7",
            },
        },
    )
    st.pydeck_chart(deck, use_container_width=True)
