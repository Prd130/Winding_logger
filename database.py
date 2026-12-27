"""
database.py - all SQLite work for Winding Logger (mobile version).

Same ideas as your desktop database.py:
  * one function per job (save, read all, search, get one, update, delete)
  * named placeholders (:customer_name) so the order of values can never go wrong
  * row_factory = sqlite3.Row so we read columns by NAME

The one big difference on a phone:
  The app folder on Android is read-only, so the database file must live in the
  app's private data folder. main.py tells us that path by calling init_db(path).
"""

import sqlite3

DB_NAME = "winding.db"      # replaced by init_db() with the real full path

# Every column the form can edit (everything except id and report_date).
EDITABLE_COLUMNS = [
    "customer_name", "customer_phone", "motor_category", "motor_type",
    "motor_make", "motor_rating", "motor_slots", "slot_size", "core_length",
    "turns", "wire_gauge", "capacitor", "starting_coils", "running_coils",
    "starting_wire_gauge", "running_wire_gauge", "charges", "notes",
]

# Columns the search box looks in (text columns a person would type).
SEARCH_COLUMNS = [
    "customer_name", "customer_phone", "motor_category", "motor_type",
    "motor_make", "motor_rating", "motor_slots", "wire_gauge", "capacitor",
    "notes",
]


def init_db(path):
    """Remember where the database file lives, then make sure the table exists."""
    global DB_NAME
    DB_NAME = path
    setup_database()


def _connect():
    """Open the database with rows readable by column name."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def setup_database():
    conn = _connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            report_date         TEXT,
            customer_name       TEXT NOT NULL,
            customer_phone      TEXT,
            motor_category      TEXT,
            motor_type          TEXT,
            motor_make          TEXT,
            motor_rating        TEXT,
            motor_slots         TEXT,
            slot_size           TEXT,
            core_length         TEXT,
            turns               INTEGER,
            wire_gauge          TEXT,
            capacitor           TEXT,
            starting_coils      INTEGER,
            running_coils       INTEGER,
            starting_wire_gauge TEXT,
            running_wire_gauge  TEXT,
            charges             REAL,
            notes               TEXT
        )
    """)
    conn.commit()
    conn.close()


def save_report(data):
    """INSERT a new report. Returns the new report number (id)."""
    columns = ["report_date"] + EDITABLE_COLUMNS
    # Builds "report_date, customer_name, ..." and ":report_date, :customer_name, ..."
    column_list = ", ".join(columns)
    placeholder_list = ", ".join(":" + c for c in columns)

    conn = _connect()
    cursor = conn.execute(
        f"INSERT INTO reports ({column_list}) VALUES ({placeholder_list})",
        data,
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return new_id


def update_report(report_id, data):
    """UPDATE one report. report_date is never changed. Returns rows changed (0 or 1)."""
    params = dict(data)          # copy, so we don't change the caller's dictionary
    params["id"] = report_id
    set_list = ", ".join(f"{c} = :{c}" for c in EDITABLE_COLUMNS)

    conn = _connect()
    cursor = conn.execute(
        f"UPDATE reports SET {set_list} WHERE id = :id",
        params,
    )
    conn.commit()
    changed = cursor.rowcount
    conn.close()
    return changed


def get_all_reports():
    conn = _connect()
    rows = conn.execute("SELECT * FROM reports ORDER BY id DESC").fetchall()
    conn.close()
    return rows


def search_reports(term):
    pattern = f"%{term}%"
    where = " OR ".join(f"{c} LIKE ?" for c in SEARCH_COLUMNS)

    conn = _connect()
    rows = conn.execute(
        f"SELECT * FROM reports WHERE {where} ORDER BY id DESC",
        (pattern,) * len(SEARCH_COLUMNS),
    ).fetchall()
    conn.close()
    return rows


def get_report(report_id):
    conn = _connect()
    row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    conn.close()
    return row


def delete_report(report_id):
    conn = _connect()
    cursor = conn.execute("DELETE FROM reports WHERE id = ?", (report_id,))
    conn.commit()
    deleted = cursor.rowcount
    conn.close()
    return deleted
