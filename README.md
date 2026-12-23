# 🛸 Fleet Vehicle Telematics Analyzer // 3D Spatial Fleet Command OS

### Separated Full-Stack Architecture: FastAPI + SQLite3 (`backend/`) & React + Vite + Three.js (`frontend/`)

---

## 📌 Project Overview

**Fleet Vehicle Telematics Analyzer (3D Spatial Fleet Command OS)** combines persistent role-based fleet management, interactive Three.js 3D Vehicle Digital Twins, dark-mode corridor maps, historical telematics ML analytics, and a Universal Dynamic CSV Explorer.

Key capabilities:
- **Role-Based Persistent Fleet Operations**: Authenticated **Owner Command Center** and **Driver Cockpit** backed by SQLite (`database/fleet.db`), PBKDF2-SHA256 salted password hashing, and HMAC-SHA256 Bearer tokens.
- **3D Vehicle Digital Twins**: Interactive Three.js WebGL truck models dynamically color-coded by live subsystem health (`Engine`, `Tires`, `Brakes`, `Battery`, `Chassis`) with angled leader-line HUD callouts, `1x / 2x Surge` telemetry stream, and `Isometric / Side / Top` camera presets.
- **Geospatial Maps & Dijkstra Dispatch**: Interactive dark-mode Leaflet corridor & radar maps paired with Dijkstra NH-corridor shortest-path dispatch and fuel estimation.
- **High-Speed Telematics & Anomaly Intelligence**: Vectorized NumPy Haversine preprocessing, Idling hotspot KMeans clustering, IsolationForest fuel spike detection, Driver Scorecard, and Route Detour Ratio analytics.
- **Smart CSV Classifier & Universal Dataset Explorer**: Automatically detects Telematics CSVs vs. General Tabular CSVs (sports, finance, sales, etc.), generating dynamic KPIs, automated insight charts, custom chart builder, correlation matrices, and statistical outliers without forcing truck formulas onto non-vehicle data.

---

## 🏗️ Project Architecture

```text
Mini_project/
│
├── backend/                               # Python FastAPI REST & ML Backend
│   ├── main.py                            # FastAPI entrypoint, CORS, /assets mount, lifespan DB init
│   ├── auth_utils.py                      # HMAC-SHA256 token creation/verification & role guards
│   ├── requirements.txt
│   ├── core/
│   │   ├── db_manager.py                  # SQLite schema, PBKDF2 auth & 10-vehicle seeding
│   │   ├── routing.py                     # Dijkstra NH-corridor & Geodesic routing engine
│   │   ├── preprocessing.py               # Dataset switcher, delete, schema classifier & Haversine
│   │   ├── analytics.py                   # KMeans hotspots, IsolationForest & Detour Ratio math
│   │   └── generic_analytics.py           # Dynamic tabular CSV profiler, KPIs & outlier scanner
│   └── routers/
│       ├── auth.py                        # /api/auth/* (Owner/Driver login, signup, demo, session)
│       ├── fleet.py                       # /api/fleet/* (Owner HUD, Driver Cockpit, alerts, trips)
│       └── datasets.py                    # /api/datasets/* (Switcher, upload, delete, ML analytics & Explorer)
│
├── frontend/                              # React + Vite SPA Frontend (Arctic Pearl & Royal Blue UI)
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js                     # Proxies /api and /assets to FastAPI (:8000)
│   ├── public/assets/                     # Custom PNG logos & favicon
│   └── src/
│       ├── App.jsx & main.jsx             # BrowserRouter + AuthProvider + DatasetProvider
│       ├── index.css                      # Sticky navbar, spatial glass cards & mobile layout CSS
│       ├── api/client.js                  # REST & multipart upload client
│       ├── context/                       # AuthContext & DatasetContext
│       ├── components/                    # TopNavbar, DatasetSidebar, VehicleDigitalTwin3D, FleetMap, PlotlyChart, KpiDeck, Footer
│       └── pages/                         # LandingPortal, OwnerDashboard, DriverDashboard, IdlingAnalysis, DriverScorecard, RouteEfficiency, FleetOverview, DatasetExplorer
│
├── data/                                  # Persistent CSV datasets & datasets/.registry.json
├── database/                              # Persistent SQLite database (fleet.db)
├── assets/                                # Brand PNG logos & favicon
└── legacy_streamlit/                      # Archived original Streamlit app (app.py, pages/, utils/)
```

---

## 🔑 Demo Credentials (Auto-Seeded)

One-click demo buttons are built directly into **🔑 Sign In** in the top navbar.

| Role | Email / Username | Password | Status / Notes |
|---|---|---|---|
| **Owner** | `owner@fleetos.in` / `owner_command` | `owner123` | Full Owner Command Center access |
| **Driver (Approved)** | `arjun@fleetos.in` / `arjun_rao` | `driver123` | Assigned `KA-09-AB-1234` + Active Trip (`READY TO GO`) |
| **Driver (Pending)** | `priya@fleetos.in` / `priya_nair` | `driver123` | Pending Owner approval (`NOT READY / HOLD`) |

---

## ⚙️ Running the Application (`backend/` + `frontend/`)

Open **two terminal windows** in the project root (`/Users/syednizam/Mini_project`):

### Terminal 1 — Start the FastAPI Backend (`http://localhost:8000`)
```zsh
./venv/bin/python -m uvicorn backend.main:app --reload --port 8000
```

### Terminal 2 — Start the React Vite Frontend (`http://localhost:5173`)
```zsh
npm --prefix frontend run dev
```

Then open **`http://localhost:5173`** in your browser. Vite proxies `/api/*` and `/assets/*` automatically to the FastAPI backend.

---

## 🛠️ Technology Stack

| Layer | Technology |
|---|---|
| **Backend API** | Python 3.10, FastAPI, Pydantic, Uvicorn |
| **Database & Auth** | SQLite3, PBKDF2-SHA256 password hashing, HMAC-SHA256 tokens |
| **ML & Data Processing** | Pandas, NumPy (vectorized Haversine), Scikit-Learn (`KMeans`, `IsolationForest`) |
| **Frontend UI & State** | React 18, Vite 6, React Router v7, Context API |
| **3D & Geospatial** | Three.js (WebGL 3D Vehicle Digital Twin), Leaflet (CartoDB DarkMatter Maps) |
| **Charts** | Plotly.js (`plotly.js-dist-min`) |

---

## 👨‍💻 Project Team

**Project Title:** Fleet Vehicle Telematics Analyzer (3D Spatial Fleet Command OS)

**Team Members:**
1. Kareem Sab
2. Syeda Fariha Fathima
3. Naveeka Lohith
4. Prajwal A S

**Project Guide:** Dr Somashekhar BM  
**Department:** Computer Science  
**Institution:** Vidya Vikas Institute of Engineering and Technology, Mysore  
**Academic Year:** 2025–2026
