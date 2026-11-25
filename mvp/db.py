"""Warstwa danych MVP przychodni: SQLite bez zewnętrznych bibliotek.

Encje odpowiadają sekcji "Minimalny model danych" w mvp.tex.
Status "Zarezerwowane" nie jest zapisywany w tabeli equipment -- wynika
z aktywnej rezerwacji w danym momencie.
"""

import hashlib
import os
import secrets
import sqlite3
from datetime import date as date_cls
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("CLINIC_DB", os.path.join(BASE_DIR, "przychodnia.db"))

SLOT_MINUTES = 30

SCHEMA = """
CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    specialization TEXT NOT NULL,
    work_start TEXT NOT NULL DEFAULT '08:00',
    work_end TEXT NOT NULL DEFAULT '16:00'
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    login TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('rejestracja', 'lekarz', 'admin')),
    doctor_id INTEGER REFERENCES doctors(id)
);

CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    pesel TEXT NOT NULL UNIQUE,
    phone TEXT
);

CREATE TABLE IF NOT EXISTS visits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id INTEGER NOT NULL REFERENCES doctors(id),
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    date TEXT NOT NULL,
    time TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'zaplanowana'
        CHECK (status IN ('zaplanowana', 'odbyta', 'anulowana')),
    UNIQUE (doctor_id, date, time)
);

CREATE TABLE IF NOT EXISTS equipment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Dostępne'
        CHECK (status IN ('Dostępne', 'Uszkodzone'))
);

CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id INTEGER NOT NULL REFERENCES equipment(id),
    visit_id INTEGER NOT NULL REFERENCES visits(id) ON DELETE CASCADE,
    start_at TEXT NOT NULL,
    end_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_visits_doctor_day
    ON visits (doctor_id, date, time);
CREATE INDEX IF NOT EXISTS idx_reservations_equipment_time
    ON reservations (equipment_id, start_at, end_at);
"""


# --- połączenie i inicjalizacja -------------------------------------------

def connect(path=None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path=None, seed=True):
    conn = connect(path)
    try:
        conn.executescript(SCHEMA)
        if seed and conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            _seed(conn)
        conn.commit()
    finally:
        conn.close()


# --- hasła i logowanie ----------------------------------------------------

def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000
    ).hex()
    return f"{salt}${digest}"


def check_password(password, stored):
    try:
        salt, _ = stored.split("$", 1)
    except (AttributeError, ValueError):
        return False
    return secrets.compare_digest(hash_password(password, salt), stored)


def authenticate(conn, login, password):
    row = conn.execute(
        "SELECT id, login, role, doctor_id, password FROM users WHERE login = ?",
        (login,),
    ).fetchone()
    if row is None or not check_password(password, row["password"]):
        return None
    return {
        "id": row["id"],
        "login": row["login"],
        "role": row["role"],
        "doctor_id": row["doctor_id"],
    }


# --- lekarze i terminy ----------------------------------------------------

def list_doctors(conn):
    return conn.execute(
        "SELECT * FROM doctors ORDER BY last_name, first_name"
    ).fetchall()


def slot_times(start, end):
    fmt = "%H:%M"
    current = datetime.strptime(start, fmt)
    stop = datetime.strptime(end, fmt)
    times = []
    while current < stop:
        times.append(current.strftime(fmt))
        current += timedelta(minutes=SLOT_MINUTES)
    return times


def slot_bounds(day, time):
    start = datetime.strptime(f"{day} {time}", "%Y-%m-%d %H:%M")
    return start, start + timedelta(minutes=SLOT_MINUTES)


def slot_range(day, time):
    start, end = slot_bounds(day, time)
    return _fmt(start), _fmt(end)


def parse_day(day):
    try:
        return datetime.strptime(day, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValueError("Nieprawidłowa data (oczekiwano RRRR-MM-DD).")


def free_slots(conn, doctor_id, day, now=None):
    parsed = parse_day(day)
    doctor = conn.execute(
        "SELECT * FROM doctors WHERE id = ?", (doctor_id,)
    ).fetchone()
    if doctor is None:
        raise ValueError("Nie znaleziono lekarza.")
    taken = {
        row["time"]
        for row in conn.execute(
            "SELECT time FROM visits WHERE doctor_id = ? AND date = ? "
            "AND status != 'anulowana'",
            (doctor_id, day),
        )
    }
    now = now or datetime.now()
    slots = []
    for time in slot_times(doctor["work_start"], doctor["work_end"]):
        if time in taken:
            continue
        if parsed == now.date() and slot_bounds(day, time)[0] < now:
            continue
        slots.append(time)
    return slots


def visits_for_day(conn, doctor_id, day):
    rows = conn.execute(
        """
        SELECT v.*, p.first_name, p.last_name, p.pesel
        FROM visits v
        JOIN patients p ON p.id = v.patient_id
        WHERE v.doctor_id = ? AND v.date = ?
        ORDER BY v.time
        """,
        (doctor_id, day),
    ).fetchall()
    visits = []
    for row in rows:
        equipment = [
            item["name"]
            for item in conn.execute(
                """
                SELECT e.name
                FROM reservations r
                JOIN equipment e ON e.id = r.equipment_id
                WHERE r.visit_id = ?
                ORDER BY e.name
                """,
                (row["id"],),
            )
        ]
        visit = dict(row)
        visit["equipment"] = equipment
        visits.append(visit)
    return visits


# --- pacjenci -------------------------------------------------------------

def search_patients(conn, query):
    if not query:
        return conn.execute(
            "SELECT * FROM patients ORDER BY last_name, first_name"
        ).fetchall()
    like = f"%{query}%"
    return conn.execute(
        """
        SELECT * FROM patients
        WHERE first_name LIKE ? OR last_name LIKE ? OR pesel LIKE ?
        ORDER BY last_name, first_name
        """,
        (like, like, like),
    ).fetchall()


def add_patient(conn, first_name, last_name, pesel, phone=""):
    first_name = (first_name or "").strip()
    last_name = (last_name or "").strip()
    pesel = (pesel or "").strip()
    phone = (phone or "").strip()
    if not first_name or not last_name:
        raise ValueError("Imię i nazwisko są wymagane.")
    if len(pesel) != 11 or not pesel.isdigit():
        raise ValueError("PESEL musi mieć 11 cyfr.")
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO patients (first_name, last_name, pesel, phone) "
                "VALUES (?, ?, ?, ?)",
                (first_name, last_name, pesel, phone or None),
            )
    except sqlite3.IntegrityError:
        raise ValueError("Pacjent z tym numerem PESEL już istnieje.")
    return cur.lastrowid


# --- wyposażenie ----------------------------------------------------------

def list_equipment(conn):
    return conn.execute("SELECT * FROM equipment ORDER BY name").fetchall()


def add_equipment(conn, name):
    name = (name or "").strip()
    if not name:
        raise ValueError("Nazwa sprzętu jest wymagana.")
    with conn:
        cur = conn.execute("INSERT INTO equipment (name) VALUES (?)", (name,))
    return cur.lastrowid


def set_equipment_status(conn, equipment_id, status):
    if status not in ("Dostępne", "Uszkodzone"):
        raise ValueError("Nieprawidłowy status sprzętu.")
    with conn:
        cur = conn.execute(
            "UPDATE equipment SET status = ? WHERE id = ?",
            (status, equipment_id),
        )
    if cur.rowcount == 0:
        raise ValueError("Nie znaleziono sprzętu.")


def equipment_free_between(conn, start, end):
    return conn.execute(
        """
        SELECT e.*
        FROM equipment e
        WHERE e.status = 'Dostępne'
          AND NOT EXISTS (
              SELECT 1 FROM reservations r
              WHERE r.equipment_id = e.id
                AND NOT (r.end_at <= ? OR r.start_at >= ?)
          )
        ORDER BY e.name
        """,
        (start, end),
    ).fetchall()


def equipment_overview(conn, now=None):
    now = now or datetime.now()
    stamp = _fmt(now)
    rows = conn.execute(
        """
        SELECT e.id, e.name, e.status,
               r.start_at, r.end_at,
               p.first_name AS patient_first, p.last_name AS patient_last
        FROM equipment e
        LEFT JOIN reservations r
               ON r.equipment_id = e.id
              AND r.start_at <= ? AND r.end_at > ?
        LEFT JOIN visits v ON v.id = r.visit_id
        LEFT JOIN patients p ON p.id = v.patient_id
        ORDER BY e.name
        """,
        (stamp, stamp),
    ).fetchall()
    result = []
    for row in rows:
        state = row["status"]
        if state == "Dostępne" and row["start_at"] is not None:
            state = "Zarezerwowane"
        result.append(
            {
                "id": row["id"],
                "name": row["name"],
                "state": state,
                "reserved_until": row["end_at"],
                "patient": (
                    f'{row["patient_first"]} {row["patient_last"]}'
                    if row["patient_first"]
                    else None
                ),
            }
        )
    return result


# --- wizyty ---------------------------------------------------------------

def book_visit(conn, doctor_id, patient_id, day, time, equipment_ids=()):
    parse_day(day)
    doctor = conn.execute(
        "SELECT * FROM doctors WHERE id = ?", (doctor_id,)
    ).fetchone()
    if doctor is None:
        raise ValueError("Nie znaleziono lekarza.")
    if time not in slot_times(doctor["work_start"], doctor["work_end"]):
        raise ValueError("Termin jest poza godzinami pracy lekarza.")
    start_dt, _ = slot_bounds(day, time)
    if start_dt < datetime.now():
        raise ValueError("Ten termin już minął.")
    if conn.execute(
        "SELECT 1 FROM patients WHERE id = ?", (patient_id,)
    ).fetchone() is None:
        raise ValueError("Wybierz pacjenta z listy.")

    equipment = _equipment_rows(conn, equipment_ids)
    start, end = slot_range(day, time)

    with conn:
        busy = conn.execute(
            "SELECT 1 FROM visits WHERE doctor_id = ? AND date = ? "
            "AND time = ? AND status != 'anulowana'",
            (doctor_id, day, time),
        ).fetchone()
        if busy:
            raise ValueError("Ten termin jest już zajęty.")
        for item in equipment:
            if item["status"] != "Dostępne":
                raise ValueError(f'Sprzęt „{item["name"]}” jest oznaczony jako uszkodzony.')
            conflict = conn.execute(
                "SELECT 1 FROM reservations WHERE equipment_id = ? "
                "AND NOT (end_at <= ? OR start_at >= ?)",
                (item["id"], start, end),
            ).fetchone()
            if conflict:
                raise ValueError(f'Sprzęt „{item["name"]}” jest zajęty w tym terminie.')
        cur = conn.execute(
            "INSERT INTO visits (doctor_id, patient_id, date, time, status) "
            "VALUES (?, ?, ?, ?, 'zaplanowana')",
            (doctor_id, patient_id, day, time),
        )
        visit_id = cur.lastrowid
        for item in equipment:
            conn.execute(
                "INSERT INTO reservations (equipment_id, visit_id, start_at, end_at) "
                "VALUES (?, ?, ?, ?)",
                (item["id"], visit_id, start, end),
            )
    return visit_id


def finish_visit(conn, visit_id):
    with conn:
        cur = conn.execute(
            "UPDATE visits SET status = 'odbyta' "
            "WHERE id = ? AND status = 'zaplanowana'",
            (visit_id,),
        )
    return cur.rowcount > 0


# --- pomocnicze -----------------------------------------------------------

def _equipment_rows(conn, equipment_ids):
    ids = sorted({int(value) for value in equipment_ids})
    if not ids:
        return []
    placeholders = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT * FROM equipment WHERE id IN ({placeholders})", ids
    ).fetchall()
    if len(rows) != len(ids):
        raise ValueError("Wybrany sprzęt nie istnieje.")
    return rows


def _fmt(value):
    return value.strftime("%Y-%m-%d %H:%M")


def _seed(conn):
    conn.executemany(
        "INSERT INTO doctors (first_name, last_name, specialization, work_start, work_end) "
        "VALUES (?, ?, ?, ?, ?)",
        [
            ("Anna", "Kowalska", "Internista", "08:00", "16:00"),
            ("Piotr", "Nowak", "Kardiolog", "08:00", "14:00"),
            ("Maria", "Wiśniewska", "Pediatra", "09:00", "15:00"),
        ],
    )
    conn.executemany(
        "INSERT INTO users (login, password, role, doctor_id) VALUES (?, ?, ?, ?)",
        [
            ("rejestracja", hash_password("rejestracja123"), "rejestracja", None),
            ("lekarz", hash_password("lekarz123"), "lekarz", 1),
            ("admin", hash_password("admin123"), "admin", None),
        ],
    )
    conn.executemany(
        "INSERT INTO patients (first_name, last_name, pesel, phone) VALUES (?, ?, ?, ?)",
        [
            ("Jan", "Kowalski", "80010112345", "601 100 200"),
            ("Zofia", "Lewandowska", "92020254321", "602 300 400"),
        ],
    )
    conn.executemany(
        "INSERT INTO equipment (name) VALUES (?)",
        [("EKG",), ("USG",), ("Ciśnieniomierz",), ("Holter",), ("Inhalator",)],
    )

    today = date_cls.today().isoformat()
    conn.execute(
        "INSERT INTO visits (doctor_id, patient_id, date, time, status) "
        "VALUES (1, 1, ?, '09:00', 'odbyta')",
        (today,),
    )
    cur = conn.execute(
        "INSERT INTO visits (doctor_id, patient_id, date, time, status) "
        "VALUES (1, 2, ?, '10:30', 'zaplanowana')",
        (today,),
    )
    start, end = slot_range(today, "10:30")
    conn.execute(
        "INSERT INTO reservations (equipment_id, visit_id, start_at, end_at) "
        "VALUES (1, ?, ?, ?)",
        (cur.lastrowid, start, end),
    )
