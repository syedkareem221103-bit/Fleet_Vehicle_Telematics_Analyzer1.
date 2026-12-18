# 🛸 Fleet Vehicle Telematics Analyzer // 3D Spatial Fleet Command OS

### Transforming Raw GPS Telemetry into a Role-Based 3D Spatial Fleet Management System

---

## 📌 Project Overview

**Fleet Vehicle Telematics Analyzer (3D Spatial Fleet Command OS)** is a Python, Streamlit, SQLite, Three.js, and PyDeck-powered fleet operations and telematics analytics platform.

It combines:
- **Role-Based Persistent Fleet Operations**: Authenticated **Owner Command Center** and **Driver Cockpit** backed by SQLite (`database/fleet.db`) and PBKDF2-SHA256 salted password hashing.
- **3D Vehicle Digital Twins**: Interactive, auto-rotating & mouse-draggable Three.js WebGL truck models dynamically color-coded by live subsystem health (`Engine`, `Tires`, `Brakes`, `Battery`, `Chassis`).
- **3D Spatial Geospatial Maps**: Dark-mode PyDeck `ColumnLayer` and `ArcLayer` visualizations for live fleet radar, dispatched corridors, and idling hotspots.
- **High-Speed Telematics & Anomaly Intelligence**: Vectorized NumPy Haversine preprocessing (`< 0.5s` for 32,000+ rows), Custom CSV Schema Mapper, Fuel Financial Loss modeling, KMeans Idling Hotspot Clustering, IsolationForest Fuel Spike Detection, and Route Detour Ratio analytics.

---

## 🏗️ System Architecture

```text
Fleet_Vehicle_Telematics_Analyzer/
│
├── app.py                               # 3D Spatial Landing, Auth Portal & Role Router
├── requirements.txt
├── README.md
│
├── database/
│   ├── db_manager.py                    # SQLite schema, PBKDF2 auth & auto-seeding
│   └── fleet.db                         # Auto-generated persistent SQLite database
│
├── pages/
│   ├── 1_Owner_Dashboard.py             # Owner Command Center (Radar, Health, Approvals, Dispatch)
│   ├── 2_Driver_Dashboard.py            # Driver Cockpit (Readiness Shield, 3D Twin, Issue Reporter)
│   ├── 3_Idling_Analysis.py             # Stop Duration Tiers, Hotspot Clusters & Financial Loss
│   ├── 4_Driver_Scorecard.py            # Safety, Eco-Driving & Fuel Spend Leaderboard
│   ├── 5_Route_Efficiency.py            # Route Detour Ratio (Actual / Straight-Line) & Efficiency
│   └── 6_Fleet_Overview.py              # Historical Observatory & IsolationForest Fuel Anomalies
│
├── utils/
│   ├── auth.py                          # Session state, demo logins & role guards
│   ├── ui_3d.py                         # Cyber-Holographic 3D CSS & PyDeck 3D maps
│   ├── twin_3d.py                       # Three.js WebGL 3D Vehicle Digital Twin component
│   ├── routing.py                       # Dijkstra NH-corridor & Geodesic shortest-path engine
│   ├── preprocessing.py                 # Vectorized NumPy Haversine + Custom CSV Schema Mapper
│   ├── analytics.py                     # KMeans hotspot clustering, IsolationForest & Detour math
│   └── maps.py                          # Legacy Plotly/Streamlit map helpers
│
└── data/
    └── dynamic_supply_chain_logistics_dataset.csv
```

```text
[Sign In / Driver Sign Up] ──▶ SQLite (users, vehicles, trips, maintenance_alerts)
          │
          ├──▶ Owner Role ──▶ 1_Owner_Dashboard.py
          │                    ├── Live 3D Fleet Radar (PyDeck)
          │                    ├── 3D Vehicle Health Manager & Alert Resolution
          │                    ├── Driver Verification & Vehicle Assignment
          │                    └── Dijkstra Shortest-Path Trip Dispatcher
          │
          └──▶ Driver Role ─▶ 2_Driver_Dashboard.py
                               ├── Pre-Trip Readiness Shield (READY TO GO / HOLD)
                               ├── 3D Vehicle Digital Twin & Maintenance Issue Reporter
                               ├── License Expiry Countdown & Telemetry KPIs
                               └── 3D Shortest-Path Navigation Arc
```

---

## 🔑 Demo Credentials (Auto-Seeded on First Run)

One-click demo buttons are also built directly into the Sign In portal on `app.py`.

| Role | Email / Username | Password | Status / Notes |
|---|---|---|---|
| **Owner** | `owner@fleetos.in` / `owner_command` | `owner123` | Full Owner Command Center access |
| **Driver (Approved)** | `arjun@fleetos.in` / `arjun_rao` | `driver123` | Assigned `KA-09-AB-1234` + Active Trip (`READY TO GO`) |
| **Driver (Pending)** | `priya@fleetos.in` / `priya_nair` | `driver123` | Pending Owner approval (`NOT READY / HOLD`) |

---

## ⚙️ Installation & Run Commands

### 1. Create & Activate Virtual Environment (Optional)

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows:**
```powershell
python -m venv venv
venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the Application

```bash
./venv/bin/python -m streamlit run app.py
```
*(Or simply `streamlit run app.py` if your virtual environment is active.)*

The app will open in your browser at `http://localhost:8501`.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| **Python & Streamlit** | Multi-page role-based web application |
| **SQLite3 & PBKDF2-SHA256** | Persistent database (`users`, `vehicles`, `trips`, `maintenance_alerts`) & auth |
| **Three.js (WebGL)** | Interactive 3D holographic Vehicle Digital Twin |
| **PyDeck** | Dark-mode 3D geospatial `ArcLayer` and `ColumnLayer` maps |
| **NumPy & Pandas** | Vectorized Haversine distance & high-speed telemetry processing |
| **Scikit-Learn** | `KMeans` idling hotspot clustering & `IsolationForest` fuel spike anomalies |
| **Plotly** | Interactive cyber-themed charts & radar scorecards |

---

## 👨‍💻 Project Team

**Project Title:** Fleet Vehicle Telematics Analyzer (3D Spatial Fleet Command OS)

**Team Members:**
1. Kareem Sab
2. Syeda Fariha Fathima
3. Naveeka Lohith
4. Prajwal A S

**Project Guide:** Sri Sateesha Ambesange  
**Department:** Computer Science  
**Institution:** Vidya Vikas Institute of Engineering and Technology, Mysore  
**Academic Year:** 2025–2026
