"""FleetGuard SQLite veri katmanı: araç durumları ve alarmlar."""

import os
import sqlite3
from contextlib import contextmanager


def _db_path() -> str:
    # Varsayılan olarak proje kökünde fleetguard.db kullanılır.
    # Testler bu ortam değişkenini değiştirerek geçici bir veritabanı kullanabilir.
    return os.environ.get("FLEETGUARD_DB", "fleetguard.db")


#Bağlantı açıp kapatan yardımcı
@contextmanager
def get_connection():
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


#Tabloları oluştur
def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS vehicle_status (
                machine_id     INTEGER PRIMARY KEY,
                last_seen      TEXT    NOT NULL,
                health_score   INTEGER NOT NULL,
                failure_prob   REAL    NOT NULL,
                component      TEXT    NOT NULL,
                priority_score INTEGER NOT NULL,
                expected_cost  INTEGER NOT NULL,
                level          TEXT    NOT NULL,
                history_count  INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alarms (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                machine_id     INTEGER NOT NULL,
                ts             TEXT    NOT NULL,
                level          TEXT    NOT NULL,
                component      TEXT    NOT NULL,
                failure_prob   REAL    NOT NULL,
                priority_score INTEGER NOT NULL,
                expected_cost  INTEGER NOT NULL
            )
            """
        )
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(vehicle_status)")}
        if "history_count" not in columns:
            conn.execute("ALTER TABLE vehicle_status ADD COLUMN history_count INTEGER NOT NULL DEFAULT 0")


def reset_prediction_status() -> None:
    """Bellekteki geçmiş sıfırlandığında eski tahminleri hazır göstermeyin."""
    with get_connection() as conn:
        conn.execute(
            """UPDATE vehicle_status SET history_count = 0, health_score = 100,
               failure_prob = 0, component = 'none', priority_score = 0,
               expected_cost = 0, level = 'green'"""
        )


#Araç durumunu kaydet ya da güncelle
def upsert_status(status: dict) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO vehicle_status
                (machine_id, last_seen, health_score, failure_prob,
                 component, priority_score, expected_cost, level, history_count)
            VALUES
                (:machine_id, :last_seen, :health_score, :failure_prob,
                 :component, :priority_score, :expected_cost, :level, :history_count)
            ON CONFLICT(machine_id) DO UPDATE SET
                last_seen      = excluded.last_seen,
                health_score   = excluded.health_score,
                failure_prob   = excluded.failure_prob,
                component      = excluded.component,
                priority_score = excluded.priority_score,
                expected_cost  = excluded.expected_cost,
                level          = excluded.level,
                history_count  = excluded.history_count
            """,
            status,
        )


#Alarm ekle
def insert_alarm(status: dict) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO alarms
                (machine_id, ts, level, component,
                 failure_prob, priority_score, expected_cost)
            VALUES
                (:machine_id, :last_seen, :level, :component,
                 :failure_prob, :priority_score, :expected_cost)
            """,
            status,
        )


#Okuma fonksiyonları
def get_vehicles() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM vehicle_status ORDER BY priority_score DESC, machine_id"
        ).fetchall()
    return [dict(row) for row in rows]


def get_alarms(limit: int = 20) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM alarms ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


#Testler için temizleme
def reset() -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM vehicle_status")
        conn.execute("DELETE FROM alarms")
