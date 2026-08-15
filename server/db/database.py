import sqlite3
import os
from pathlib import Path

# Use a relative path from this script to the data dir
DB_PATH = Path(__file__).parent.parent / "data" / "dronai.db"

def get_connection():
    os.makedirs(DB_PATH.parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # Flights Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Flights (
        flight_id TEXT PRIMARY KEY,
        date REAL,
        location TEXT
    )
    """)
    
    # Assets Table (Physical Crop Locations)
    # Lifecycle Status: NEW, ACTIVE, UNDER_MONITORING, RECOVERING, RESOLVED, ARCHIVED
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Assets (
        asset_id TEXT PRIMARY KEY,
        lat REAL,
        lon REAL,
        created_at REAL,
        status TEXT
    )
    """)
    
    # Observations Table (One per flight per asset)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Observations (
        observation_id TEXT PRIMARY KEY,
        asset_id TEXT,
        flight_id TEXT,
        severity REAL,
        confidence REAL,
        gps_std REAL,
        frame TEXT,
        FOREIGN KEY(asset_id) REFERENCES Assets(asset_id),
        FOREIGN KEY(flight_id) REFERENCES Flights(flight_id)
    )
    """)
    
    # Operations Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Operations (
        operation_id TEXT PRIMARY KEY,
        date REAL,
        location TEXT,
        purpose TEXT,
        status TEXT
    )
    """)
    
    # Missions Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Missions (
        mission_id TEXT PRIMARY KEY,
        operation_id TEXT,
        date REAL,
        status TEXT,
        FOREIGN KEY(operation_id) REFERENCES Operations(operation_id)
    )
    """)
    
    # MissionTargets Table
    # Actions: hover_capture, multispectral_scan, thermal_capture, return_home
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS MissionTargets (
        mission_target_id TEXT PRIMARY KEY,
        asset_id TEXT,
        mission_id TEXT,
        priority REAL,
        hover_time INTEGER,
        altitude REAL,
        action TEXT,
        reason_for_visit TEXT,
        FOREIGN KEY(asset_id) REFERENCES Assets(asset_id),
        FOREIGN KEY(mission_id) REFERENCES Missions(mission_id)
    )
    """)
    
    # Mission Executions
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS MissionExecutions (
        execution_id TEXT PRIMARY KEY,
        mission_id TEXT,
        execution_time REAL,
        pilot TEXT,
        battery_used REAL,
        status TEXT,
        weather TEXT,
        wind_speed REAL,
        notes TEXT,
        FOREIGN KEY(mission_id) REFERENCES Missions(mission_id)
    )
    """)
    
    conn.commit()
    conn.close()

# Initialize on import
init_db()
