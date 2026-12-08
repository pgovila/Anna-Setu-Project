"""
SQLite Telemetry Store for Anna-Setu Track B IoT Kiosks.
Provides persistent storage shared between api_server.py (FastAPI ingestion)
and streamlit_app.py (live dashboard feed).
"""

import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "telemetry.db")


def _get_conn(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS iot_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            station_id TEXT NOT NULL,
            supervisor_id TEXT DEFAULT '',
            event_type TEXT NOT NULL,
            food_item TEXT DEFAULT '',
            weight_kg REAL DEFAULT 0.0,
            servings INTEGER DEFAULT 0,
            surface_temp_c REAL DEFAULT 0.0,
            status TEXT DEFAULT '',
            badge TEXT DEFAULT '',
            water_litres REAL DEFAULT 0.0,
            co2e_grams REAL DEFAULT 0.0,
            dry_biomass_grams REAL DEFAULT 0.0
        )
        """
    )
    conn.commit()
    return conn


def log_iot_event(event: Dict[str, Any], db_path: str = DEFAULT_DB_PATH) -> str:
    """Insert a Track B kiosk or surplus telemetry event into SQLite and return its event_id."""
    conn = _get_conn(db_path)
    try:
        cur = conn.execute("SELECT COUNT(*) FROM iot_events")
        count = int(cur.fetchone()[0]) + 1
        event_id = event.get("event_id") or f"EVT-{count:04d}"
        ts = event.get("timestamp") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO iot_events (
                event_id, timestamp, station_id, supervisor_id, event_type,
                food_item, weight_kg, servings, surface_temp_c, status, badge,
                water_litres, co2e_grams, dry_biomass_grams
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                ts,
                str(event.get("station_id", "KIOSK-01")),
                str(event.get("supervisor_id", "")),
                str(event.get("event_type", "tray_return")),
                str(event.get("food_item", "")),
                float(event.get("weight_kg", 0.0)),
                int(event.get("servings", 0)),
                float(event.get("surface_temp_c", 0.0)),
                str(event.get("status", "")),
                str(event.get("badge", "")),
                float(event.get("water_litres", 0.0)),
                float(event.get("co2e_grams", 0.0)),
                float(event.get("dry_biomass_grams", 0.0)),
            ),
        )
        conn.commit()
        return event_id
    finally:
        conn.close()


def fetch_recent_iot_events(limit: int = 25, db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    """Fetch the most recent Track B telemetry records."""
    conn = _get_conn(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM iot_events ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def clear_iot_events(db_path: str = DEFAULT_DB_PATH) -> None:
    """Clear telemetry table rows (used in testing or kiosk reset)."""
    conn = _get_conn(db_path)
    try:
        conn.execute("DELETE FROM iot_events")
        conn.commit()
    finally:
        conn.close()
