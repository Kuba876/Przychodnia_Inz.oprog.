"""Minimalny działający MVP przychodni (Python, stdlib only).

Uruchomienie:
    python3 app.py
Domyślnie http://127.0.0.1:8000
"""

import os
import re
import secrets
from datetime import date as date_cls
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import db
import views

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))

# token sesji -> {"id", "login", "role", "doctor_id"}
SESSIONS = {}
ROUTES = []


def route(method, pattern, roles=None):
    def decorator(function):
        ROUTES.append(
            (method, re.compile("^" + pattern + "$"), set(roles or ()), function)
        )
        return function

    return decorator


def _int(value, field):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"Nieprawidłowa wartość pola: {field}.")


class Form(dict):
    def __init__(self, pairs):
        super().__init__({key: values[-1] for key, values in pairs.items()})
        self._pairs = pairs

    def getlist(self, key):
        return self._pairs.get(key, [])


class Handler(BaseHTTPRequestHandler):
    server_version = "PrzychodniaMVP/1.0"

    # --- infrastruktura ---------------------------------------------------

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def _dispatch(self, method):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = {key: values[0] for key, values in parse_qs(parsed.query).items()}
        user = self._current_user()

        for route_method, pattern, roles, function in ROUTES:
            if route_method != method:
                continue
            match = pattern.match(path)
            if not match:
                continue
            if roles and (user is None or user["role"] not in roles):
                if user is None:
                    self._redirect("/login")
                else:
                    self._send_html(
                        403, views.error("Brak uprawnień do tej operacji.", user)
                    )
                return
            try:
                function(self, user, query, *match.groups())
            except ValueError as exc:
                self._send_html(400, views.error(str(exc), user))
            return

        self._send_html(404, views.error("Nie znaleziono strony.", user))

    def _send_html(self, status, body):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _redirect(self, location, cookie=None, clear_cookie=False):
        self.send_response(303)
        self.send_header("Location", location)
        if cookie:
            self.send_header(
                "Set-Cookie", f"sid={cookie}; HttpOnly; Path=/; SameSite=Lax"
            )
        if clear_cookie:
            self.send_header("Set-Cookie", "sid=; Max-Age=0; Path=/")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _read_form(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode("utf-8") if length else ""
        return Form(parse_qs(raw, keep_blank_values=True))

    def _sid(self):
        header = self.headers.get("Cookie", "")
        for part in header.split(";"):
            name, _, value = part.strip().partition("=")
            if name == "sid":
                return value
        return None

    def _current_user(self):
        sid = self._sid()
        return SESSIONS.get(sid) if sid else None

    @staticmethod
    def _safe_next(target):
        if target and target.startswith("/") and not target.startswith("//"):
            return target
        return None

    # --- logowanie --------------------------------------------------------

    @route("GET", "/")
    def index(handler, user, query):
        if user is None:
            handler._redirect("/login")
        elif user["role"] == "lekarz":
            handler._redirect("/plan")
        else:
            handler._redirect("/terminarz")

    @route("GET", "/login")
    def login_page(handler, user, query):
        if user is not None:
            handler._redirect("/")
            return
        handler._send_html(200, views.login())

    @route("POST", "/login")
    def login_action(handler, user, query):
        form = handler._read_form()
        conn = db.connect()
        try:
            account = db.authenticate(
                conn,
                (form.get("login") or "").strip(),
                form.get("password") or "",
            )
        finally:
            conn.close()
        if account is None:
            handler._send_html(400, views.login("Nieprawidłowy login lub hasło."))
            return
        token = secrets.token_hex(16)
        SESSIONS[token] = account
        handler._redirect("/", cookie=token)

    @route("POST", "/logout")
    def logout(handler, user, query):
        sid = handler._sid()
        if sid:
            SESSIONS.pop(sid, None)
        handler._redirect("/login", clear_cookie=True)

    # --- terminarz i wizyty ----------------------------------------------

    @route("GET", "/terminarz", roles={"rejestracja", "admin"})
    def terminarz(handler, user, query):
        conn = db.connect()
        try:
            doctors = db.list_doctors(conn)
            if not doctors:
                raise ValueError("Brak lekarzy w bazie.")
            try:
                selected = int(query.get("doctor_id", doctors[0]["id"]))
            except (TypeError, ValueError):
                selected = doctors[0]["id"]
            doctor = next(
                (item for item in doctors if item["id"] == selected), doctors[0]
            )
            day = query.get("date") or date_cls.today().isoformat()
            db.parse_day(day)
            search = (query.get("q") or "").strip()
            patients = db.search_patients(conn, search)
            free = set(db.free_slots(conn, doctor["id"], day))
            visits = {visit["time"]: visit for visit in db.visits_for_day(conn, doctor["id"], day)}

            slots = []
            for time in db.slot_times(doctor["work_start"], doctor["work_end"]):
                if time in free:
                    start, end = db.slot_range(day, time)
                    slots.append(
                        {
                            "time": time,
                            "free": True,
                            "equipment": db.equipment_free_between(conn, start, end),
                        }
                    )
                elif time in visits:
                    slots.append(
                        {"time": time, "free": False, "visit": visits[time]}
                    )
                else:
                    slots.append({"time": time, "free": False, "visit": None})
        finally:
            conn.close()
        handler._send_html(
            200, views.terminarz(user, doctors, doctor, day, slots, patients, search)
        )

    @route("POST", "/wizyty", roles={"rejestracja", "admin"})
    def create_visit(handler, user, query):
        form = handler._read_form()
        doctor_id = _int(form.get("doctor_id"), "lekarz")
        patient_id = _int(form.get("patient_id"), "pacjent")
        day = form.get("date") or ""
        time = form.get("time") or ""
        equipment_ids = [
            _int(value, "sprzęt")
            for value in form.getlist("equipment")
            if value != ""
        ]
        conn = db.connect()
        try:
            db.book_visit(conn, doctor_id, patient_id, day, time, equipment_ids)
        finally:
            conn.close()
        target = handler._safe_next(form.get("next"))
        handler._redirect(
            target or f"/terminarz?doctor_id={doctor_id}&date={day}"
        )

    @route("POST", r"/wizyty/(\d+)/zakoncz", roles={"lekarz", "admin"})
    def finish_visit(handler, user, query, visit_id):
        form = handler._read_form()
        conn = db.connect()
        try:
            if not db.finish_visit(conn, int(visit_id)):
                raise ValueError("Wizyta nie istnieje lub została już zakończona.")
        finally:
            conn.close()
        handler._redirect(handler._safe_next(form.get("next")) or "/plan")

    @route("GET", "/plan", roles={"lekarz", "admin"})
    def plan(handler, user, query):
        conn = db.connect()
        try:
            doctors = db.list_doctors(conn)
            if not doctors:
                raise ValueError("Brak lekarzy w bazie.")
            if user["role"] == "lekarz":
                doctor_id = user.get("doctor_id")
            else:
                try:
                    doctor_id = int(query.get("doctor_id", doctors[0]["id"]))
                except (TypeError, ValueError):
                    doctor_id = doctors[0]["id"]
            doctor = next(
                (item for item in doctors if item["id"] == doctor_id), None
            )
            if doctor is None:
                raise ValueError("Nie znaleziono lekarza powiązanego z kontem.")
            day = query.get("date") or date_cls.today().isoformat()
            db.parse_day(day)
            visits = db.visits_for_day(conn, doctor["id"], day)
        finally:
            conn.close()
        handler._send_html(200, views.plan(user, doctors, doctor, day, visits))

    # --- pacjenci ---------------------------------------------------------

    @route("POST", "/pacjenci", roles={"rejestracja", "admin"})
    def create_patient(handler, user, query):
        form = handler._read_form()
        conn = db.connect()
        try:
            db.add_patient(
                conn,
                form.get("first_name") or "",
                form.get("last_name") or "",
                form.get("pesel") or "",
                form.get("phone") or "",
            )
        finally:
            conn.close()
        handler._redirect(handler._safe_next(form.get("next")) or "/terminarz")

    # --- wyposazenie ------------------------------------------------------

    @route("GET", "/wyposazenie", roles={"rejestracja", "admin"})
    def equipment_page(handler, user, query):
        conn = db.connect()
        try:
            items = db.equipment_overview(conn)
        finally:
            conn.close()
        handler._send_html(200, views.wyposazenie(user, items))

    @route("POST", "/wyposazenie", roles={"rejestracja", "admin"})
    def create_equipment(handler, user, query):
        form = handler._read_form()
        conn = db.connect()
        try:
            db.add_equipment(conn, form.get("name") or "")
        finally:
            conn.close()
        handler._redirect("/wyposazenie")

    @route("POST", "/wyposazenie/status", roles={"rejestracja", "admin"})
    def change_equipment_status(handler, user, query):
        form = handler._read_form()
        equipment_id = _int(form.get("id"), "sprzęt")
        conn = db.connect()
        try:
            db.set_equipment_status(conn, equipment_id, form.get("status") or "")
        finally:
            conn.close()
        handler._redirect("/wyposazenie")


def main():
    db.init_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Przychodnia MVP: http://{HOST}:{PORT}")
    print("Konta demo: rejestracja/rejestracja123, lekarz/lekarz123, admin/admin123")
    print("Zatrzymanie: Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nZatrzymano.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
