# src/storage.py
import sqlite3
import os
from datetime import datetime, timezone

class Storage:
    def __init__(self, db_path="./data/aqi_data.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS aqi_data (
                id INTEGER PRIMARY KEY,
                region TEXT,
                location TEXT,
                timestamp_utc TEXT,
                fetched_at_utc TEXT,
                latency_ms INTEGER,
                measurements_json TEXT,
                aqi INTEGER
            );
        """)
        conn.commit()
        conn.close()

    def insert(self, region, location, timestamp_utc, fetched_at_utc, latency_ms, measurements_dict, aqi):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("""
            INSERT INTO aqi_data (region, location, timestamp_utc, fetched_at_utc, latency_ms, measurements_json, aqi)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            region,
            location,
            timestamp_utc,
            fetched_at_utc,
            latency_ms,
            json.dumps(measurements_dict),
            aqi
        ))
        conn.commit()
        conn.close()

import json
