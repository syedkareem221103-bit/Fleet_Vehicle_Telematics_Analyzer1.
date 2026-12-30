import hashlib
import hmac
import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import DEMO_MODE


DB_PATH = Path(__file__).resolve().parent.parent.parent / "database" / "fleet.db"
_PBKDF2_ITERATIONS = 600_000


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection with row factory enabled."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 (600k iterations) with a random 16-byte salt."""
    salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against current or legacy PBKDF2-HMAC-SHA256 formats."""
    if not stored_hash or "$" not in stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) == 4 and parts[0] == "pbkdf2_sha256":
        try:
            iterations = int(parts[1])
            salt, expected_digest = parts[2], parts[3]
        except ValueError:
            return False
    elif len(parts) == 2:
        iterations = 120_000
        salt, expected_digest = parts[0], parts[1]
    else:
        return False
    computed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(computed, expected_digest)


def init_db() -> None:
    """Initialize SQLite schema and auto-seed demo records on first run."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reg_no TEXT UNIQUE NOT NULL,
                model TEXT NOT NULL,
                vehicle_type TEXT NOT NULL DEFAULT 'Heavy Truck',
                fuel_capacity_l REAL DEFAULT 350.0,
                current_fuel_pct REAL DEFAULT 85.0,
                odometer_km REAL DEFAULT 0.0,
                engine_status TEXT NOT NULL DEFAULT 'Healthy'
                    CHECK(engine_status IN ('Healthy', 'Warning', 'Critical')),
                engine_temp_c REAL DEFAULT 86.0,
                tire_status TEXT NOT NULL DEFAULT 'Healthy'
                    CHECK(tire_status IN ('Healthy', 'Warning', 'Critical')),
                tire_psi REAL DEFAULT 105.0,
                brake_status TEXT NOT NULL DEFAULT 'Healthy'
                    CHECK(brake_status IN ('Healthy', 'Warning', 'Critical')),
                battery_status TEXT NOT NULL DEFAULT 'Healthy'
                    CHECK(battery_status IN ('Healthy', 'Warning', 'Critical')),
                overall_health TEXT NOT NULL DEFAULT 'Fit'
                    CHECK(overall_health IN ('Fit', 'Unfit')),
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                operational_status TEXT NOT NULL DEFAULT 'Idle'
                    CHECK(operational_status IN ('Active', 'Idle', 'Maintenance')),
                issue_report TEXT DEFAULT '',
                issue_reported_by TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('owner', 'driver')),
                phone TEXT,
                country TEXT DEFAULT 'India',
                state TEXT DEFAULT 'Karnataka',
                license_no TEXT,
                license_type TEXT CHECK(license_type IN ('LMV', 'HMV') OR license_type IS NULL),
                license_expiry TEXT,
                experience_years INTEGER DEFAULT 0,
                safety_score REAL DEFAULT 92.0,
                approval_status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(approval_status IN ('pending', 'approved', 'rejected')),
                assigned_vehicle_id INTEGER,
                requested_vehicle_no TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(assigned_vehicle_id) REFERENCES vehicles(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS trips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                driver_id INTEGER NOT NULL,
                vehicle_id INTEGER NOT NULL,
                origin_name TEXT NOT NULL,
                origin_lat REAL NOT NULL,
                origin_lon REAL NOT NULL,
                dest_name TEXT NOT NULL,
                dest_lat REAL NOT NULL,
                dest_lon REAL NOT NULL,
                shortest_distance_km REAL NOT NULL,
                estimated_fuel_l REAL NOT NULL,
                distance_travelled_km REAL DEFAULT 0.0,
                fuel_consumed_l REAL DEFAULT 0.0,
                trip_status TEXT NOT NULL DEFAULT 'Assigned'
                    CHECK(trip_status IN ('Assigned', 'In_Progress', 'Completed', 'Hold')),
                cargo_item TEXT DEFAULT '',
                cargo_weight_tons REAL DEFAULT 0.0,
                dispatch_note TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(driver_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY(vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS maintenance_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id INTEGER NOT NULL,
                driver_id INTEGER,
                issue_type TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open'
                    CHECK(status IN ('Open', 'Resolved')),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE,
                FOREIGN KEY(driver_id) REFERENCES users(id) ON DELETE SET NULL
            );
            """
        )

        # Ensure optional upgrade columns exist if an older DB was present
        user_cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "requested_vehicle_no" not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN requested_vehicle_no TEXT DEFAULT ''")

        veh_cols = {r["name"] for r in conn.execute("PRAGMA table_info(vehicles)").fetchall()}
        if "vehicle_type" not in veh_cols:
            conn.execute("ALTER TABLE vehicles ADD COLUMN vehicle_type TEXT NOT NULL DEFAULT 'Heavy Truck'")
        if "issue_report" not in veh_cols:
            conn.execute("ALTER TABLE vehicles ADD COLUMN issue_report TEXT DEFAULT ''")
        if "issue_reported_by" not in veh_cols:
            conn.execute("ALTER TABLE vehicles ADD COLUMN issue_reported_by TEXT DEFAULT ''")

        trip_cols = {r["name"] for r in conn.execute("PRAGMA table_info(trips)").fetchall()}
        if "cargo_item" not in trip_cols:
            conn.execute("ALTER TABLE trips ADD COLUMN cargo_item TEXT DEFAULT ''")
        if "cargo_weight_tons" not in trip_cols:
            conn.execute("ALTER TABLE trips ADD COLUMN cargo_weight_tons REAL DEFAULT 0.0")

        # Backfill existing seeded trips with realistic cargo manifests if empty
        empty_cargo_rows = conn.execute(
            "SELECT id, dispatch_note FROM trips WHERE cargo_item IS NULL OR cargo_item = ''"
        ).fetchall()
        for tr in empty_cargo_rows:
            note_l = (tr["dispatch_note"] or "").lower()
            if "cold-chain" in note_l:
                c_item, c_wt = "Cold-Chain Pharmaceuticals & Vaccines", 12.5
            elif "flatbed" in note_l or "industrial" in note_l:
                c_item, c_wt = "Industrial Steel Coils & CNC Machinery", 21.0
            elif "e-commerce" in note_l or "box" in note_l:
                c_item, c_wt = "E-Commerce Fulfillment Parcels", 9.4
            elif "ev" in note_l or "coastal" in note_l:
                c_item, c_wt = "Lithium-Ion Battery Packs & Inverters", 6.2
            elif "electronics" in note_l:
                c_item, c_wt = "Consumer Electronics & Server Racks", 11.8
            else:
                c_item, c_wt = "FMCG Consumer Goods & Packaged Freight", 14.0
            conn.execute(
                "UPDATE trips SET cargo_item = ?, cargo_weight_tons = ? WHERE id = ?",
                (c_item, c_wt, tr["id"]),
            )

        if DEMO_MODE:
            user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            veh_count = conn.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
            if user_count == 0 or veh_count < 10:
                _seed_demo_data(conn)


def _seed_demo_data(conn: sqlite3.Connection) -> None:
    """Seed 1 Owner, 5 Drivers, 10 diverse Vehicles (all types/states), 6 Trips, and 4 Maintenance Alerts."""
    vehicles_seed = [
        (
            "KA-09-AB-1234",
            "Tata Prima 5530.S",
            "Heavy Truck",
            350.0,
            88.0,
            42810.0,
            "Healthy",
            84.5,
            "Healthy",
            108.0,
            "Healthy",
            "Healthy",
            "Fit",
            12.5218,
            76.8951,
            "Active",
            "",
            "",
        ),
        (
            "KA-01-CD-5678",
            "Ashok Leyland 4825",
            "Container Carrier",
            400.0,
            64.0,
            67450.0,
            "Warning",
            97.2,
            "Healthy",
            102.0,
            "Healthy",
            "Healthy",
            "Fit",
            12.9716,
            77.5946,
            "Idle",
            "",
            "",
        ),
        (
            "KA-51-EF-9012",
            "BharatBenz 5228TT",
            "Refrigerated Truck",
            380.0,
            31.0,
            91220.0,
            "Healthy",
            88.0,
            "Critical",
            74.0,
            "Warning",
            "Healthy",
            "Unfit",
            12.2958,
            76.6394,
            "Maintenance",
            "Rear axle tire pressure drop (74 PSI) detected during yard check",
            "Yard Telemetry",
        ),
        (
            "MH-12-GH-3456",
            "Volvo FH16 Globetrotter",
            "Flatbed Trailer",
            450.0,
            79.0,
            35900.0,
            "Healthy",
            83.0,
            "Healthy",
            110.0,
            "Healthy",
            "Healthy",
            "Fit",
            18.5204,
            73.8567,
            "Active",
            "",
            "",
        ),
        (
            "TN-09-IJ-7890",
            "Eicher Pro 6048",
            "Box Truck",
            320.0,
            72.0,
            54120.0,
            "Healthy",
            86.0,
            "Healthy",
            104.0,
            "Warning",
            "Healthy",
            "Fit",
            13.0827,
            80.2707,
            "Active",
            "Front brake pad wear sensor triggered early warning",
            "karthik_iyer",
        ),
        (
            "TS-07-KL-2345",
            "Mahindra Blazo X 49",
            "Tanker Truck",
            360.0,
            91.0,
            28640.0,
            "Healthy",
            81.5,
            "Healthy",
            106.0,
            "Healthy",
            "Healthy",
            "Fit",
            17.3850,
            78.4867,
            "Idle",
            "",
            "",
        ),
        (
            "KA-19-MN-6789",
            "Tata Ace EV",
            "EV Delivery Van",
            120.0,
            84.0,
            14320.0,
            "Healthy",
            79.0,
            "Healthy",
            95.0,
            "Healthy",
            "Healthy",
            "Fit",
            12.9141,
            74.8560,
            "Active",
            "",
            "",
        ),
        (
            "KL-07-OP-1122",
            "Force Traveller Delivery",
            "Cargo Van",
            90.0,
            58.0,
            49800.0,
            "Healthy",
            85.0,
            "Healthy",
            92.0,
            "Healthy",
            "Warning",
            "Fit",
            9.9312,
            76.2673,
            "Idle",
            "",
            "",
        ),
        (
            "KA-25-QR-3344",
            "Isuzu D-Max S-Cab",
            "Pickup Utility",
            76.0,
            94.0,
            19450.0,
            "Healthy",
            82.0,
            "Healthy",
            88.0,
            "Healthy",
            "Healthy",
            "Fit",
            15.3647,
            75.1240,
            "Idle",
            "",
            "",
        ),
        (
            "MH-04-ST-5566",
            "Tata Ultra T.7",
            "Mini Truck",
            160.0,
            22.0,
            118500.0,
            "Critical",
            104.5,
            "Warning",
            84.0,
            "Healthy",
            "Critical",
            "Unfit",
            19.0760,
            72.8777,
            "Maintenance",
            "Coolant overheat (104.5C) and 24V battery voltage drop",
            "Yard Telemetry",
        ),
    ]

    conn.executemany(
        """
        INSERT OR IGNORE INTO vehicles (
            reg_no, model, vehicle_type, fuel_capacity_l, current_fuel_pct, odometer_km,
            engine_status, engine_temp_c, tire_status, tire_psi,
            brake_status, battery_status, overall_health,
            lat, lon, operational_status, issue_report, issue_reported_by
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        vehicles_seed,
    )

    # Set vehicle_type for previously seeded 3 vehicles if upgrading in place
    for row_seed in vehicles_seed[:3]:
        conn.execute(
            "UPDATE vehicles SET vehicle_type = ? WHERE reg_no = ?",
            (row_seed[2], row_seed[0]),
        )

    def _vid(reg: str) -> int:
        return conn.execute("SELECT id FROM vehicles WHERE reg_no = ?", (reg,)).fetchone()["id"]

    v1_id = _vid("KA-09-AB-1234")
    v2_id = _vid("KA-01-CD-5678")
    v3_id = _vid("KA-51-EF-9012")
    v4_id = _vid("MH-12-GH-3456")
    v5_id = _vid("TN-09-IJ-7890")
    v6_id = _vid("TS-07-KL-2345")
    v7_id = _vid("KA-19-MN-6789")
    v10_id = _vid("MH-04-ST-5566")

    soon_expiry = (date.today() + timedelta(days=18)).isoformat()

    users_seed = [
        (
            "owner_command",
            "owner@fleetos.in",
            hash_password("owner123"),
            "owner",
            "+91-98450-10001",
            "India",
            "Karnataka",
            None,
            None,
            None,
            12,
            100.0,
            "approved",
            None,
            "",
        ),
        (
            "arjun_rao",
            "arjun@fleetos.in",
            hash_password("driver123"),
            "driver",
            "+91-99001-22334",
            "India",
            "Karnataka",
            "KA09-20190045123",
            "HMV",
            "2029-08-15",
            7,
            94.5,
            "approved",
            v1_id,
            "KA-09-AB-1234",
        ),
        (
            "priya_nair",
            "priya@fleetos.in",
            hash_password("driver123"),
            "driver",
            "+91-98802-55667",
            "India",
            "Karnataka",
            "KA01-20210088901",
            "HMV",
            "2028-11-30",
            4,
            91.0,
            "pending",
            None,
            "KA-01-CD-5678",
        ),
        (
            "rohan_deshmukh",
            "rohan@fleetos.in",
            hash_password("driver123"),
            "driver",
            "+91-98220-44556",
            "India",
            "Maharashtra",
            "MH12-20180077112",
            "HMV",
            "2030-03-20",
            9,
            96.2,
            "approved",
            v4_id,
            "MH-12-GH-3456",
        ),
        (
            "karthik_iyer",
            "karthik@fleetos.in",
            hash_password("driver123"),
            "driver",
            "+91-98401-66778",
            "India",
            "Tamil Nadu",
            "TN09-20200033445",
            "LMV",
            soon_expiry,
            5,
            88.5,
            "approved",
            v5_id,
            "TN-09-IJ-7890",
        ),
        (
            "farhan_ali",
            "farhan@fleetos.in",
            hash_password("driver123"),
            "driver",
            "+91-97412-88990",
            "India",
            "Karnataka",
            "KA19-20220055110",
            "LMV",
            "2031-01-12",
            3,
            92.8,
            "approved",
            v7_id,
            "KA-19-MN-6789",
        ),
        (
            "vikram_sharma",
            "vikram@fleetos.in",
            hash_password("driver123"),
            "driver",
            "+91-98490-77112",
            "India",
            "Telangana",
            "TS07-20200064210",
            "HMV",
            "2030-06-30",
            8,
            95.4,
            "approved",
            v6_id,
            "TS-07-KL-2345",
        ),
        (
            "deepak_patel",
            "deepak@fleetos.in",
            hash_password("driver123"),
            "driver",
            "+91-98250-33445",
            "India",
            "Karnataka",
            "KA51-20210099112",
            "HMV",
            "2029-05-15",
            5,
            87.2,
            "approved",
            v3_id,
            "KA-51-EF-9012",
        ),
    ]

    conn.executemany(
        """
        INSERT OR IGNORE INTO users (
            username, email, password_hash, role, phone, country, state,
            license_no, license_type, license_expiry, experience_years,
            safety_score, approval_status, assigned_vehicle_id, requested_vehicle_no
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        users_seed,
    )

    def _uid(uname: str) -> int:
        return conn.execute("SELECT id FROM users WHERE username = ?", (uname,)).fetchone()["id"]

    d1_id = _uid("arjun_rao")
    d3_id = _uid("rohan_deshmukh")
    d4_id = _uid("karthik_iyer")
    d5_id = _uid("farhan_ali")
    d6_id = _uid("vikram_sharma")
    d7_id = _uid("deepak_patel")

    existing_trips = conn.execute("SELECT COUNT(*) FROM trips").fetchone()[0]
    if existing_trips < 8:
        trips_seed = [
            (
                d1_id,
                v1_id,
                "Mysuru",
                12.2958,
                76.6394,
                "Bengaluru",
                12.9716,
                77.5946,
                144.8,
                36.2,
                0.0,
                0.0,
                "Assigned",
                "Priority cold-chain cargo via NH-275 Express Corridor.",
            ),
            (
                d3_id,
                v4_id,
                "Pune",
                18.5204,
                73.8567,
                "Mumbai",
                19.0760,
                72.8777,
                149.0,
                37.25,
                84.0,
                21.0,
                "In_Progress",
                "Heavy industrial flatbed haul via Mumbai-Pune Expressway.",
            ),
            (
                d4_id,
                v5_id,
                "Chennai",
                13.0827,
                80.2707,
                "Bengaluru",
                12.9716,
                77.5946,
                346.5,
                86.6,
                190.0,
                48.2,
                "In_Progress",
                "E-commerce hub box cargo — monitor brake wear alert.",
            ),
            (
                d5_id,
                v7_id,
                "Mangaluru",
                12.9141,
                74.8560,
                "Kochi",
                9.9312,
                76.2673,
                420.0,
                70.0,
                110.0,
                18.5,
                "Hold",
                "EV coastal corridor hold for fast-charge top-up.",
            ),
            (
                d1_id,
                v1_id,
                "Bengaluru",
                12.9716,
                77.5946,
                "Chennai",
                13.0827,
                80.2707,
                346.5,
                86.6,
                349.2,
                84.5,
                "Completed",
                "Delivered electronics consignment ahead of SLA.",
            ),
            (
                d1_id,
                v2_id,
                "Mysuru",
                12.2958,
                76.6394,
                "Hyderabad",
                17.3850,
                78.4867,
                712.4,
                178.1,
                718.0,
                181.4,
                "Completed",
                "Long-haul interstate logistics run completed.",
            ),
            (
                d6_id,
                v6_id,
                "Hyderabad",
                17.3850,
                78.4867,
                "Nagpur",
                21.1458,
                79.0882,
                501.0,
                125.25,
                0.0,
                0.0,
                "Assigned",
                "Dispatched tanker load cleared for NH-44 express run.",
            ),
            (
                d7_id,
                v3_id,
                "Mysuru",
                12.2958,
                76.6394,
                "Mangaluru",
                12.9141,
                74.8560,
                255.0,
                63.75,
                0.0,
                0.0,
                "Assigned",
                "Cold-chain dairy consignment — hold until rear tire PSI fault is cleared.",
            ),
        ]
        # Only insert missing rows if partially seeded
        start_idx = min(existing_trips, len(trips_seed))
        if existing_trips == 0:
            rows_to_insert = trips_seed
        else:
            # Keep original 3 if present, add remaining diverse statuses
            rows_to_insert = [t for t in trips_seed if t[12] in ("In_Progress", "Hold")]

        if rows_to_insert:
            conn.executemany(
                """
                INSERT INTO trips (
                    driver_id, vehicle_id, origin_name, origin_lat, origin_lon,
                    dest_name, dest_lat, dest_lon, shortest_distance_km,
                    estimated_fuel_l, distance_travelled_km, fuel_consumed_l,
                    trip_status, dispatch_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows_to_insert,
            )

    existing_alerts = conn.execute("SELECT COUNT(*) FROM maintenance_alerts").fetchone()[0]
    if existing_alerts < 4:
        alerts_seed = [
            (
                v3_id,
                d1_id,
                "Tires (Critical)",
                "Rear axle tire pressure drop (74 PSI) detected during yard check",
                "Open",
            ),
            (
                v10_id,
                None,
                "Engine (Critical)",
                "Coolant overheat (104.5°C) and 24V battery bus voltage sag",
                "Open",
            ),
            (
                v5_id,
                d4_id,
                "Brakes (Warning)",
                "Front brake pad wear sensor triggered early warning",
                "Open",
            ),
            (
                v2_id,
                d1_id,
                "Battery (Warning)",
                "Alternator ripple check completed and battery terminals serviced",
                "Resolved",
            ),
        ]
        to_add = alerts_seed if existing_alerts == 0 else alerts_seed[1:]
        conn.executemany(
            """
            INSERT INTO maintenance_alerts (vehicle_id, driver_id, issue_type, description, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            to_add,
        )


def _rows_to_dicts(rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
    return [dict(r) for r in rows]


def _strip_password(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    if not row:
        return None
    data = dict(row)
    data.pop("password_hash", None)
    return data


# ---------------------------------------------------
# USER QUERIES & MUTATIONS
# ---------------------------------------------------

def authenticate_user(identifier: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate user by username or email and return sanitized user dict if valid."""
    init_db()
    clean_id = identifier.strip()
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT * FROM users
            WHERE lower(username) = lower(?) OR lower(email) = lower(?)
            LIMIT 1
            """,
            (clean_id, clean_id),
        ).fetchone()
    if not row:
        return None
    if verify_password(password, row["password_hash"]):
        return _strip_password(row)
    return None


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _strip_password(row)


def get_demo_user(mode: str) -> Optional[Dict[str, Any]]:
    """
    Return a seeded demo user when DEMO_MODE is enabled.
    mode: 'owner' | 'driver' | 'driver_approved' | 'driver_pending'
    """
    if not DEMO_MODE:
        return None
    init_db()
    with get_connection() as conn:
        if mode == "owner":
            row = conn.execute(
                "SELECT * FROM users WHERE role = 'owner' ORDER BY id ASC LIMIT 1"
            ).fetchone()
        elif mode == "driver_pending":
            row = conn.execute(
                """
                SELECT * FROM users
                WHERE role = 'driver' AND approval_status = 'pending'
                ORDER BY id ASC LIMIT 1
                """
            ).fetchone()
            if not row:
                row = conn.execute(
                    "SELECT * FROM users WHERE role = 'driver' ORDER BY id DESC LIMIT 1"
                ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT * FROM users
                WHERE role = 'driver' AND approval_status = 'approved'
                ORDER BY id ASC LIMIT 1
                """
            ).fetchone()
            if not row:
                row = conn.execute(
                    "SELECT * FROM users WHERE role = 'driver' ORDER BY id ASC LIMIT 1"
                ).fetchone()
    return _strip_password(row)


def create_driver_signup(
    username: str,
    email: str,
    password: str,
    phone: str,
    country: str,
    state: str,
    license_no: str,
    license_type: str,
    license_expiry: str,
    experience_years: int,
    requested_vehicle_no: str = "",
) -> Dict[str, Any]:
    """Register a new driver account with approval_status = 'pending'."""
    init_db()
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE lower(username)=lower(?) OR lower(email)=lower(?)",
            (username.strip(), email.strip()),
        ).fetchone()
        if existing:
            raise ValueError("A user with that username or email already exists.")

        cur = conn.execute(
            """
            INSERT INTO users (
                username, email, password_hash, role, phone, country, state,
                license_no, license_type, license_expiry, experience_years,
                safety_score, approval_status, assigned_vehicle_id, requested_vehicle_no
            ) VALUES (?, ?, ?, 'driver', ?, ?, ?, ?, ?, ?, ?, 90.0, 'pending', NULL, ?)
            """,
            (
                username.strip(),
                email.strip(),
                hash_password(password),
                phone.strip(),
                country.strip(),
                state.strip(),
                license_no.strip().upper(),
                license_type,
                license_expiry,
                int(experience_years),
                requested_vehicle_no.strip().upper(),
            ),
        )
        new_id = cur.lastrowid
        row = conn.execute("SELECT * FROM users WHERE id = ?", (new_id,)).fetchone()
    return _strip_password(row) or {}


def create_owner_signup(
    username: str,
    email: str,
    password: str,
    phone: str,
    country: str,
    state: str,
    fleet_name: str = "",
) -> Dict[str, Any]:
    """Register a new fleet owner account."""
    init_db()
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE lower(username)=lower(?) OR lower(email)=lower(?)",
            (username.strip(), email.strip()),
        ).fetchone()
        if existing:
            raise ValueError("A user with that username or email already exists.")

        cur = conn.execute(
            """
            INSERT INTO users (
                username, email, password_hash, role, phone, country, state,
                license_no, license_type, license_expiry, experience_years,
                safety_score, approval_status, assigned_vehicle_id, requested_vehicle_no
            ) VALUES (?, ?, ?, 'owner', ?, ?, ?, NULL, NULL, NULL, 0, 100.0, 'approved', NULL, ?)
            """,
            (
                username.strip(),
                email.strip(),
                hash_password(password),
                phone.strip(),
                country.strip(),
                state.strip(),
                fleet_name.strip(),
            ),
        )
        new_id = cur.lastrowid
        row = conn.execute("SELECT * FROM users WHERE id = ?", (new_id,)).fetchone()
    return _strip_password(row) or {}


def update_user_profile(
    user_id: int,
    username: str,
    email: str,
    phone: str,
    country: str,
    state: str,
    fleet_name: Optional[str] = None,
    license_no: Optional[str] = None,
    license_type: Optional[str] = None,
    license_expiry: Optional[str] = None,
    experience_years: Optional[int] = None,
    requested_vehicle_no: Optional[str] = None,
    current_password: Optional[str] = None,
    new_password: Optional[str] = None,
) -> Dict[str, Any]:
    """Update editable profile details (and optionally password) for an authenticated owner or driver."""
    init_db()
    clean_uname = username.strip()
    clean_email = email.strip()
    clean_phone = phone.strip()
    clean_country = country.strip()
    clean_state = state.strip()

    with get_connection() as conn:
        current = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not current:
            raise ValueError("Account not found.")

        dup = conn.execute(
            "SELECT id FROM users WHERE id != ? AND (lower(username) = lower(?) OR lower(email) = lower(?))",
            (user_id, clean_uname, clean_email),
        ).fetchone()
        if dup:
            raise ValueError("That username or email is already in use by another account.")

        pw_hash = current["password_hash"]
        if new_password:
            if not current_password or not verify_password(current_password, pw_hash):
                raise ValueError("Current password is incorrect.")
            pw_hash = hash_password(new_password)

        if current["role"] == "owner":
            new_fleet = (
                fleet_name.strip()
                if fleet_name is not None
                else (current["requested_vehicle_no"] or "")
            )
            conn.execute(
                """
                UPDATE users
                SET username = ?, email = ?, phone = ?, country = ?, state = ?,
                    requested_vehicle_no = ?, password_hash = ?
                WHERE id = ? AND role = 'owner'
                """,
                (
                    clean_uname,
                    clean_email,
                    clean_phone,
                    clean_country,
                    clean_state,
                    new_fleet,
                    pw_hash,
                    user_id,
                ),
            )
        else:
            if license_no is not None and len(license_no.strip()) < 3:
                raise ValueError("License number must be at least 3 characters.")
            new_lic_no = (
                license_no.strip().upper()
                if license_no is not None
                else (current["license_no"] or "")
            )
            new_lic_type = (
                license_type
                if license_type in ("HMV", "LMV")
                else (current["license_type"] or "HMV")
            )
            new_lic_exp = (
                license_expiry.strip()
                if license_expiry is not None
                else (current["license_expiry"] or "")
            )
            new_exp_yrs = (
                int(experience_years)
                if experience_years is not None
                else int(current["experience_years"] or 0)
            )
            new_req_veh = (
                requested_vehicle_no.strip().upper()
                if requested_vehicle_no is not None
                else (current["requested_vehicle_no"] or "")
            )
            conn.execute(
                """
                UPDATE users
                SET username = ?, email = ?, phone = ?, country = ?, state = ?,
                    license_no = ?, license_type = ?, license_expiry = ?,
                    experience_years = ?, requested_vehicle_no = ?, password_hash = ?
                WHERE id = ? AND role = 'driver'
                """,
                (
                    clean_uname,
                    clean_email,
                    clean_phone,
                    clean_country,
                    clean_state,
                    new_lic_no,
                    new_lic_type,
                    new_lic_exp,
                    new_exp_yrs,
                    new_req_veh,
                    pw_hash,
                    user_id,
                ),
            )

        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _strip_password(updated) or {}


def list_drivers() -> List[Dict[str, Any]]:
    """List all driver accounts (without password_hash) joined with assigned vehicle reg_no."""
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT u.id, u.username, u.email, u.role, u.phone, u.country, u.state,
                   u.license_no, u.license_type, u.license_expiry, u.experience_years,
                   u.safety_score, u.approval_status, u.assigned_vehicle_id,
                   u.requested_vehicle_no, u.created_at,
                   v.reg_no AS assigned_reg_no, v.model AS assigned_model,
                   v.overall_health AS assigned_vehicle_health
            FROM users u
            LEFT JOIN vehicles v ON u.assigned_vehicle_id = v.id
            WHERE u.role = 'driver'
            ORDER BY
                CASE u.approval_status
                    WHEN 'pending' THEN 0
                    WHEN 'approved' THEN 1
                    ELSE 2
                END,
                u.id DESC
            """
        ).fetchall()
    return _rows_to_dicts(rows)


def update_driver_approval(
    driver_id: int,
    approval_status: str,
    assigned_vehicle_id: Optional[int] = None,
) -> None:
    """Update driver approval status and optionally assign a vehicle."""
    init_db()
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE users
            SET approval_status = ?, assigned_vehicle_id = ?
            WHERE id = ? AND role = 'driver'
            """,
            (approval_status, assigned_vehicle_id, driver_id),
        )


def assign_vehicle_to_driver(driver_id: int, vehicle_id: Optional[int]) -> None:
    """Assign or unassign a vehicle to an approved driver."""
    init_db()
    with get_connection() as conn:
        conn.execute(
            "UPDATE users SET assigned_vehicle_id = ? WHERE id = ? AND role = 'driver'",
            (vehicle_id, driver_id),
        )


# ---------------------------------------------------
# VEHICLE QUERIES & MUTATIONS
# ---------------------------------------------------

def list_vehicles() -> List[Dict[str, Any]]:
    """List all vehicles along with assigned driver username if any."""
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT v.*, u.username AS assigned_driver, u.id AS assigned_driver_id
            FROM vehicles v
            LEFT JOIN users u ON u.assigned_vehicle_id = v.id AND u.role = 'driver'
            ORDER BY v.id ASC
            """
        ).fetchall()
    return _rows_to_dicts(rows)


def get_vehicle_by_id(vehicle_id: int) -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
    return dict(row) if row else None


def create_vehicle(
    reg_no: str,
    model: str,
    fuel_capacity_l: float,
    current_fuel_pct: float,
    odometer_km: float,
    lat: float,
    lon: float,
    vehicle_type: str = "Heavy Truck",
    engine_status: str = "Healthy",
    engine_temp_c: float = 85.0,
    tire_status: str = "Healthy",
    tire_psi: float = 105.0,
    brake_status: str = "Healthy",
    battery_status: str = "Healthy",
    overall_health: str = "Fit",
    operational_status: str = "Idle",
) -> Dict[str, Any]:
    """Register a new fleet vehicle."""
    init_db()
    clean_reg = reg_no.strip().upper()
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM vehicles WHERE upper(reg_no) = ?", (clean_reg,)
        ).fetchone()
        if existing:
            raise ValueError(f"Vehicle '{clean_reg}' already exists.")
        cur = conn.execute(
            """
            INSERT INTO vehicles (
                reg_no, model, vehicle_type, fuel_capacity_l, current_fuel_pct, odometer_km,
                engine_status, engine_temp_c, tire_status, tire_psi,
                brake_status, battery_status, overall_health,
                lat, lon, operational_status, issue_report, issue_reported_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '')
            """,
            (
                clean_reg,
                model.strip(),
                vehicle_type.strip() or "Heavy Truck",
                float(fuel_capacity_l),
                float(current_fuel_pct),
                float(odometer_km),
                engine_status,
                float(engine_temp_c),
                tire_status,
                float(tire_psi),
                brake_status,
                battery_status,
                overall_health,
                float(lat),
                float(lon),
                operational_status,
            ),
        )
        row = conn.execute(
            "SELECT * FROM vehicles WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return dict(row)


def update_vehicle_health(
    vehicle_id: int,
    engine_status: str,
    engine_temp_c: float,
    tire_status: str,
    tire_psi: float,
    brake_status: str,
    battery_status: str,
    current_fuel_pct: float,
    odometer_km: float,
    overall_health: str,
    operational_status: str,
    clear_issue: bool = False,
) -> None:
    """Update a vehicle's subsystem diagnostics, fuel, and readiness."""
    init_db()
    with get_connection() as conn:
        if clear_issue:
            conn.execute(
                """
                UPDATE vehicles
                SET engine_status = ?, engine_temp_c = ?, tire_status = ?, tire_psi = ?,
                    brake_status = ?, battery_status = ?, current_fuel_pct = ?,
                    odometer_km = ?, overall_health = ?, operational_status = ?,
                    issue_report = '', issue_reported_by = ''
                WHERE id = ?
                """,
                (
                    engine_status,
                    float(engine_temp_c),
                    tire_status,
                    float(tire_psi),
                    brake_status,
                    battery_status,
                    float(current_fuel_pct),
                    float(odometer_km),
                    overall_health,
                    operational_status,
                    vehicle_id,
                ),
            )
            conn.execute(
                "UPDATE maintenance_alerts SET status = 'Resolved' WHERE vehicle_id = ? AND status = 'Open'",
                (vehicle_id,),
            )
        else:
            conn.execute(
                """
                UPDATE vehicles
                SET engine_status = ?, engine_temp_c = ?, tire_status = ?, tire_psi = ?,
                    brake_status = ?, battery_status = ?, current_fuel_pct = ?,
                    odometer_km = ?, overall_health = ?, operational_status = ?
                WHERE id = ?
                """,
                (
                    engine_status,
                    float(engine_temp_c),
                    tire_status,
                    float(tire_psi),
                    brake_status,
                    battery_status,
                    float(current_fuel_pct),
                    float(odometer_km),
                    overall_health,
                    operational_status,
                    vehicle_id,
                ),
            )


# ---------------------------------------------------
# MAINTENANCE ALERTS QUERIES & MUTATIONS
# ---------------------------------------------------

def create_maintenance_alert(
    vehicle_id: int,
    driver_id: Optional[int],
    issue_type: str,
    description: str,
) -> Dict[str, Any]:
    """Create a persistent maintenance alert row."""
    init_db()
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO maintenance_alerts (vehicle_id, driver_id, issue_type, description, status)
            VALUES (?, ?, ?, ?, 'Open')
            """,
            (vehicle_id, driver_id, issue_type.strip(), description.strip()),
        )
        row = conn.execute(
            "SELECT * FROM maintenance_alerts WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return dict(row)


def get_alert_by_id(alert_id: int) -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM maintenance_alerts WHERE id = ?", (alert_id,)
        ).fetchone()
    return dict(row) if row else None


def list_maintenance_alerts(
    status: Optional[str] = None,
    vehicle_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """List maintenance alerts joined with vehicle reg_no and driver username."""
    init_db()
    base_select = """
        SELECT m.*, v.reg_no AS vehicle_reg_no, v.model AS vehicle_model,
               COALESCE(u.username, 'Yard Telemetry') AS driver_name
        FROM maintenance_alerts m
        JOIN vehicles v ON m.vehicle_id = v.id
        LEFT JOIN users u ON m.driver_id = u.id
    """
    order_clause = " ORDER BY CASE m.status WHEN 'Open' THEN 0 ELSE 1 END, m.id DESC"
    with get_connection() as conn:
        if status and vehicle_id is not None:
            rows = conn.execute(
                base_select + " WHERE m.status = ? AND m.vehicle_id = ?" + order_clause,
                (status, vehicle_id),
            ).fetchall()
        elif status:
            rows = conn.execute(
                base_select + " WHERE m.status = ?" + order_clause,
                (status,),
            ).fetchall()
        elif vehicle_id is not None:
            rows = conn.execute(
                base_select + " WHERE m.vehicle_id = ?" + order_clause,
                (vehicle_id,),
            ).fetchall()
        else:
            rows = conn.execute(base_select + order_clause).fetchall()
    return _rows_to_dicts(rows)


def resolve_maintenance_alert(alert_id: int, mark_vehicle_fit: bool = False) -> None:
    """Mark a maintenance alert Resolved and optionally restore vehicle fitness."""
    init_db()
    with get_connection() as conn:
        alert = conn.execute(
            "SELECT * FROM maintenance_alerts WHERE id = ?", (alert_id,)
        ).fetchone()
        if not alert:
            return
        conn.execute(
            "UPDATE maintenance_alerts SET status = 'Resolved' WHERE id = ?",
            (alert_id,),
        )
        open_remaining = conn.execute(
            "SELECT COUNT(*) FROM maintenance_alerts WHERE vehicle_id = ? AND status = 'Open'",
            (alert["vehicle_id"],),
        ).fetchone()[0]

        if open_remaining == 0:
            if mark_vehicle_fit:
                conn.execute(
                    """
                    UPDATE vehicles
                    SET engine_status = 'Healthy', tire_status = 'Healthy',
                        brake_status = 'Healthy', battery_status = 'Healthy',
                        overall_health = 'Fit', operational_status = 'Idle',
                        issue_report = '', issue_reported_by = ''
                    WHERE id = ?
                    """,
                    (alert["vehicle_id"],),
                )
            else:
                conn.execute(
                    "UPDATE vehicles SET issue_report = '', issue_reported_by = '' WHERE id = ?",
                    (alert["vehicle_id"],),
                )


def report_vehicle_issue(
    vehicle_id: int,
    subsystem: str,
    severity: str,
    issue_description: str,
    reported_by: str,
    mark_unfit: bool = True,
    driver_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Allow a driver to flag a vehicle issue, create a maintenance_alerts record, and alert the owner."""
    init_db()
    health_val = "Unfit" if mark_unfit else "Fit"
    op_val = "Maintenance" if mark_unfit else "Idle"
    issue_summary = f"[{subsystem} - {severity}] {issue_description.strip()}"

    update_queries = {
        "Engine": """
            UPDATE vehicles
            SET engine_status = ?, overall_health = ?, operational_status = ?,
                issue_report = ?, issue_reported_by = ?
            WHERE id = ?
        """,
        "Tires": """
            UPDATE vehicles
            SET tire_status = ?, overall_health = ?, operational_status = ?,
                issue_report = ?, issue_reported_by = ?
            WHERE id = ?
        """,
        "Brakes": """
            UPDATE vehicles
            SET brake_status = ?, overall_health = ?, operational_status = ?,
                issue_report = ?, issue_reported_by = ?
            WHERE id = ?
        """,
        "Battery": """
            UPDATE vehicles
            SET battery_status = ?, overall_health = ?, operational_status = ?,
                issue_report = ?, issue_reported_by = ?
            WHERE id = ?
        """,
    }
    update_sql = update_queries.get(subsystem, update_queries["Engine"])

    with get_connection() as conn:
        conn.execute(
            update_sql,
            (
                severity,
                health_val,
                op_val,
                issue_summary,
                reported_by,
                vehicle_id,
            ),
        )
        if driver_id is None:
            u_row = conn.execute(
                "SELECT id FROM users WHERE username = ? LIMIT 1", (reported_by,)
            ).fetchone()
            driver_id = u_row["id"] if u_row else None

        cur = conn.execute(
            """
            INSERT INTO maintenance_alerts (vehicle_id, driver_id, issue_type, description, status)
            VALUES (?, ?, ?, ?, 'Open')
            """,
            (vehicle_id, driver_id, f"{subsystem} ({severity})", issue_description.strip()),
        )
        alert_row = conn.execute(
            "SELECT * FROM maintenance_alerts WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return dict(alert_row)


# ---------------------------------------------------
# TRIP QUERIES & MUTATIONS
# ---------------------------------------------------

def get_trip_by_id(trip_id: int) -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT t.*, u.username AS driver_name, u.safety_score AS driver_safety_score,
                   v.reg_no AS vehicle_reg_no, v.model AS vehicle_model
            FROM trips t
            JOIN users u ON t.driver_id = u.id
            JOIN vehicles v ON t.vehicle_id = v.id
            WHERE t.id = ?
            """,
            (trip_id,),
        ).fetchone()
    return dict(row) if row else None


def list_trips(driver_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """List trips joined with driver username and vehicle reg_no."""
    init_db()
    base_sql = """
        SELECT t.*, u.username AS driver_name, u.safety_score AS driver_safety_score,
               v.reg_no AS vehicle_reg_no, v.model AS vehicle_model
        FROM trips t
        JOIN users u ON t.driver_id = u.id
        JOIN vehicles v ON t.vehicle_id = v.id
    """
    with get_connection() as conn:
        if driver_id is not None:
            rows = conn.execute(
                base_sql + " WHERE t.driver_id = ? ORDER BY t.id DESC",
                (driver_id,),
            ).fetchall()
        else:
            rows = conn.execute(base_sql + " ORDER BY t.id DESC").fetchall()
    return _rows_to_dicts(rows)


def get_active_trip_for_driver(driver_id: int) -> Optional[Dict[str, Any]]:
    """Return the latest Assigned or In_Progress trip for a driver."""
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT t.*, v.reg_no AS vehicle_reg_no, v.model AS vehicle_model
            FROM trips t
            JOIN vehicles v ON t.vehicle_id = v.id
            WHERE t.driver_id = ? AND t.trip_status IN ('Assigned', 'In_Progress')
            ORDER BY t.id DESC
            LIMIT 1
            """,
            (driver_id,),
        ).fetchone()
    return dict(row) if row else None


def dispatch_trip(
    driver_id: int,
    vehicle_id: int,
    origin_name: str,
    origin_lat: float,
    origin_lon: float,
    dest_name: str,
    dest_lat: float,
    dest_lon: float,
    shortest_distance_km: float,
    estimated_fuel_l: float,
    dispatch_note: str = "",
    cargo_item: str = "General Commercial Freight",
    cargo_weight_tons: float = 0.0,
) -> Dict[str, Any]:
    """Create a new Assigned trip with cargo manifest, assign vehicle to driver, and set vehicle Active."""
    init_db()
    clean_cargo = (cargo_item or "").strip() or "General Commercial Freight"
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO trips (
                driver_id, vehicle_id, origin_name, origin_lat, origin_lon,
                dest_name, dest_lat, dest_lon, shortest_distance_km,
                estimated_fuel_l, distance_travelled_km, fuel_consumed_l,
                trip_status, cargo_item, cargo_weight_tons, dispatch_note
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0, 0.0, 'Assigned', ?, ?, ?)
            """,
            (
                driver_id,
                vehicle_id,
                origin_name,
                float(origin_lat),
                float(origin_lon),
                dest_name,
                float(dest_lat),
                float(dest_lon),
                float(shortest_distance_km),
                float(estimated_fuel_l),
                clean_cargo,
                float(cargo_weight_tons or 0.0),
                dispatch_note.strip(),
            ),
        )
        conn.execute(
            "UPDATE users SET assigned_vehicle_id = ? WHERE id = ?",
            (vehicle_id, driver_id),
        )
        conn.execute(
            """
            UPDATE vehicles
            SET operational_status = 'Active', lat = ?, lon = ?
            WHERE id = ?
            """,
            (float(origin_lat), float(origin_lon), vehicle_id),
        )
        row = conn.execute("SELECT * FROM trips WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def update_trip_status(
    trip_id: int,
    new_status: str,
    distance_travelled_km: Optional[float] = None,
    fuel_consumed_l: Optional[float] = None,
) -> None:
    """Update trip status and optional telemetry completion metrics."""
    init_db()
    with get_connection() as conn:
        trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
        if not trip:
            return

        dist_val = (
            float(distance_travelled_km)
            if distance_travelled_km is not None
            else trip["distance_travelled_km"]
        )
        fuel_val = (
            float(fuel_consumed_l)
            if fuel_consumed_l is not None
            else trip["fuel_consumed_l"]
        )

        conn.execute(
            """
            UPDATE trips
            SET trip_status = ?, distance_travelled_km = ?, fuel_consumed_l = ?
            WHERE id = ?
            """,
            (new_status, dist_val, fuel_val, trip_id),
        )

        if new_status == "Completed":
            conn.execute(
                """
                UPDATE vehicles
                SET operational_status = 'Idle',
                    lat = ?,
                    lon = ?,
                    odometer_km = odometer_km + ?
                WHERE id = ?
                """,
                (trip["dest_lat"], trip["dest_lon"], dist_val, trip["vehicle_id"]),
            )
        elif new_status == "In_Progress":
            conn.execute(
                "UPDATE vehicles SET operational_status = 'Active' WHERE id = ?",
                (trip["vehicle_id"],),
            )
        elif new_status == "Hold":
            conn.execute(
                "UPDATE vehicles SET operational_status = 'Idle' WHERE id = ?",
                (trip["vehicle_id"],),
            )


def get_driver_telemetry_summary(driver_id: int) -> Dict[str, float]:
    """Compute aggregated distance, fuel consumed, efficiency, and trip count for a driver."""
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_trips,
                COALESCE(SUM(distance_travelled_km), 0.0) AS total_distance_km,
                COALESCE(SUM(fuel_consumed_l), 0.0) AS total_fuel_l
            FROM trips
            WHERE driver_id = ?
            """,
            (driver_id,),
        ).fetchone()
    dist = float(row["total_distance_km"])
    fuel = float(row["total_fuel_l"])
    efficiency = round(dist / fuel, 2) if fuel > 0 else 0.0
    return {
        "total_trips": int(row["total_trips"]),
        "total_distance_km": round(dist, 2),
        "total_fuel_l": round(fuel, 2),
        "fuel_efficiency_km_l": efficiency,
    }
