"""Widoki HTML MVP. Zwykłe f-stringi -- bez szablonów i zależności."""

import html
from urllib.parse import quote

CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 0;
       color: #1f2937; background: #f8fafc; }
header { display: flex; align-items: center; gap: 1.5rem; padding: .8rem 1.5rem;
         background: #0f766e; color: #fff; flex-wrap: wrap; }
header strong { font-size: 1.05rem; }
nav { display: flex; gap: 1rem; align-items: center; margin-left: auto; flex-wrap: wrap; }
nav a { color: #fff; text-decoration: none; }
nav a:hover { text-decoration: underline; }
nav form { margin: 0; }
main { max-width: 1050px; margin: 1.5rem auto; padding: 0 1rem 3rem; }
h1 { font-size: 1.5rem; margin: .2rem 0 1rem; }
h2 { font-size: 1.1rem; margin: 1.5rem 0 .6rem; }
table { width: 100%; border-collapse: collapse; background: #fff; }
th, td { border: 1px solid #d1d5db; padding: .45rem .6rem; text-align: left;
         vertical-align: top; }
th { background: #e5e7eb; font-size: .85rem; }
tr.taken td { background: #ecfdf5; }
tr.past td { color: #9ca3af; }
td.time { white-space: nowrap; font-variant-numeric: tabular-nums; width: 5.5rem; }
form.filters { display: flex; gap: .8rem; flex-wrap: wrap; align-items: end;
               background: #fff; border: 1px solid #d1d5db; padding: .8rem;
               margin-bottom: 1rem; }
label { display: flex; flex-direction: column; gap: .2rem; font-size: .85rem; }
input, select, button { font: inherit; padding: .3rem .45rem; }
button { cursor: pointer; }
form.inline { display: flex; gap: .6rem; flex-wrap: wrap; align-items: center; }
.eqs { display: flex; gap: .6rem; flex-wrap: wrap; }
label.eq { flex-direction: row; align-items: center; gap: .25rem; font-size: .85rem; }
.muted { color: #6b7280; }
.card { background: #fff; border: 1px solid #d1d5db; padding: 1rem;
        margin-top: 1.5rem; max-width: 32rem; }
.card label { margin-bottom: .6rem; }
button.link { background: none; border: none; color: #fff; text-decoration: underline;
              padding: 0; font-size: .9rem; }
.badge { display: inline-block; padding: .05rem .4rem; border-radius: .3rem;
         font-size: .8rem; }
.badge.ok { background: #d1fae5; }
.badge.bad { background: #fee2e2; }
.badge.busy { background: #fef3c7; }
.error { background: #fee2e2; border: 1px solid #fca5a5; padding: .75rem 1rem;
         border-radius: .4rem; }
.hint { font-size: .85rem; color: #6b7280; }
"""

NAV = {
    "rejestracja": [("/terminarz", "Terminarz"), ("/wyposazenie", "Wyposażenie")],
    "lekarz": [("/plan", "Mój plan")],
    "admin": [
        ("/terminarz", "Terminarz"),
        ("/wyposazenie", "Wyposażenie"),
        ("/plan", "Plan lekarzy"),
    ],
}


def esc(value):
    return html.escape("" if value is None else str(value))


def _nav(user):
    if user is None:
        return ""
    links = "".join(
        f'<a href="{href}">{esc(label)}</a>'
        for href, label in NAV.get(user["role"], [])
    )
    return (
        f'<nav>{links}'
        f'<form method="post" action="/logout">'
        f'<button class="link" type="submit">Wyloguj ({esc(user["login"])})</button>'
        f"</form></nav>"
    )


def _layout(user, title, body):
    return f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} — Przychodnia MVP</title>
<style>{CSS}</style>
</head>
<body>
<header><strong>Przychodnia MVP</strong>{_nav(user)}</header>
<main>{body}</main>
</body>
</html>"""


def login(error=None):
    message = f'<p class="error">{esc(error)}</p>' if error else ""
    body = f"""
<h1>Logowanie</h1>
<form method="post" action="/login" class="card">
  {message}
  <label>Login <input name="login" autofocus required autocomplete="username"></label>
  <label>Hasło <input type="password" name="password" required
          autocomplete="current-password"></label>
  <p><button type="submit">Zaloguj</button></p>
  <p class="hint">Konta demo: rejestracja / rejestracja123,
     lekarz / lekarz123, admin / admin123</p>
</form>"""
    return _layout(None, "Logowanie", body)


def error(message, user=None):
    body = f"""
<h1>Nie udało się wykonać operacji</h1>
<p class="error">{esc(message)}</p>
<p><a href="/">Wróć do aplikacji</a></p>"""
    return _layout(user, "Błąd", body)


def _status_badge(status):
    css = {"zaplanowana": "busy", "odbyta": "ok", "anulowana": "bad"}.get(status, "")
    return f'<span class="badge {css}">{esc(status)}</span>'


def _equipment_badge(state):
    css = {"Dostępne": "ok", "Uszkodzone": "bad", "Zarezerwowane": "busy"}.get(state, "")
    return f'<span class="badge {css}">{esc(state)}</span>'


def terminarz(user, doctors, doctor, day, slots, patients, search):
    doctor_options = "".join(
        f'<option value="{item["id"]}"'
        f'{" selected" if item["id"] == doctor["id"] else ""}>'
        f'{esc(item["last_name"])} {esc(item["first_name"])} '
        f'— {esc(item["specialization"])}</option>'
        for item in doctors
    )
    if patients:
        patient_options = "".join(
            f'<option value="{item["id"]}">{esc(item["last_name"])} '
            f'{esc(item["first_name"])} ({esc(item["pesel"])})</option>'
            for item in patients
        )
    else:
        patient_options = '<option value="">— brak pacjentów —</option>'
    next_url = f"/terminarz?doctor_id={doctor['id']}&amp;date={esc(day)}"
    if search:
        next_url += "&amp;q=" + esc(quote(search))

    rows = []
    for slot in slots:
        if slot.get("free"):
            equipment = "".join(
                f'<label class="eq"><input type="checkbox" name="equipment" '
                f'value="{item["id"]}"> {esc(item["name"])}</label>'
                for item in slot["equipment"]
            ) or '<span class="muted">brak wolnego sprzętu</span>'
            rows.append(
                f"""
<tr>
  <td class="time">{esc(slot["time"])}</td>
  <td>
    <form method="post" action="/wizyty" class="inline">
      <input type="hidden" name="doctor_id" value="{doctor['id']}">
      <input type="hidden" name="date" value="{esc(day)}">
      <input type="hidden" name="time" value="{esc(slot["time"])}">
      <input type="hidden" name="next" value="{next_url}">
      <select name="patient_id">{patient_options}</select>
      <span class="eqs">{equipment}</span>
      <button type="submit">Zapisz</button>
    </form>
  </td>
</tr>"""
            )
        elif slot.get("visit"):
            visit = slot["visit"]
            equipment = ", ".join(esc(name) for name in visit["equipment"]) or "—"
            rows.append(
                f"""
<tr class="taken">
  <td class="time">{esc(slot["time"])}</td>
  <td>{esc(visit["last_name"])} {esc(visit["first_name"])}
      {_status_badge(visit["status"])}
      <br><small>sprzęt: {equipment}</small></td>
</tr>"""
            )
        else:
            rows.append(
                f'<tr class="past"><td class="time">{esc(slot["time"])}</td>'
                f'<td class="muted">termin minął</td></tr>'
            )

    body = f"""
<h1>Terminarz</h1>
<form method="get" action="/terminarz" class="filters">
  <label>Lekarz <select name="doctor_id">{doctor_options}</select></label>
  <label>Data <input type="date" name="date" value="{esc(day)}" required></label>
  <label>Pacjent <input name="q" value="{esc(search)}"
         placeholder="nazwisko lub PESEL"></label>
  <button type="submit">Pokaż</button>
</form>

<h2>Wizyty i wolne terminy — {esc(day)}</h2>
<table>
  <tr><th>Godzina</th><th>Pacjent / rejestracja</th></tr>
  {''.join(rows)}
</table>

<div class="card">
  <h2>Dodaj pacjenta</h2>
  <form method="post" action="/pacjenci">
    <input type="hidden" name="next" value="{next_url}">
    <label>Imię <input name="first_name" required></label>
    <label>Nazwisko <input name="last_name" required></label>
    <label>PESEL (11 cyfr) <input name="pesel" required inputmode="numeric"
           minlength="11" maxlength="11"></label>
    <label>Telefon <input name="phone"></label>
    <button type="submit">Dodaj pacjenta</button>
  </form>
</div>"""
    return _layout(user, "Terminarz", body)


def plan(user, doctors, doctor, day, visits):
    filters = ""
    if user["role"] == "admin":
        options = "".join(
            f'<option value="{item["id"]}"'
            f'{" selected" if item["id"] == doctor["id"] else ""}>'
            f'{esc(item["last_name"])} {esc(item["first_name"])}'
            f' — {esc(item["specialization"])}</option>'
            for item in doctors
        )
        filters = f"""
<label>Lekarz <select name="doctor_id">{options}</select></label>"""

    rows = []
    for visit in visits:
        equipment = ", ".join(esc(name) for name in visit["equipment"]) or "—"
        action = ""
        if visit["status"] == "zaplanowana":
            action = (
                f'<form method="post" action="/wizyty/{visit["id"]}/zakoncz">'
                f'<input type="hidden" name="next" '
                f'value="/plan?doctor_id={doctor["id"]}&amp;date={esc(day)}">'
                f'<button type="submit">Zakończ wizytę</button></form>'
            )
        rows.append(
            f"""
<tr>
  <td class="time">{esc(visit["time"])}</td>
  <td>{esc(visit["last_name"])} {esc(visit["first_name"])}
      <br><small>PESEL: {esc(visit["pesel"])}</small></td>
  <td>{equipment}</td>
  <td>{_status_badge(visit["status"])}</td>
  <td>{action}</td>
</tr>"""
        )
    if not rows:
        rows = ['<tr><td colspan="5" class="muted">Brak wizyt w tym dniu.</td></tr>']

    body = f"""
<h1>Plan dnia: {esc(doctor["first_name"])} {esc(doctor["last_name"])}</h1>
<form method="get" action="/plan" class="filters">
  {filters}
  <label>Data <input type="date" name="date" value="{esc(day)}" required></label>
  <button type="submit">Pokaż</button>
</form>

<table>
  <tr><th>Godzina</th><th>Pacjent</th><th>Sprzęt</th><th>Status</th><th></th></tr>
  {''.join(rows)}
</table>"""
    return _layout(user, "Plan dnia", body)


def wyposazenie(user, items):
    rows = []
    for item in items:
        details = ""
        if item["state"] == "Zarezerwowane":
            details = (
                f'{esc(item["patient"])}, do {esc(item["reserved_until"][11:16])}'
            )
        if item["state"] == "Uszkodzone":
            action = (
                f'<form method="post" action="/wyposazenie/status">'
                f'<input type="hidden" name="id" value="{item["id"]}">'
                f'<input type="hidden" name="status" value="Dostępne">'
                f'<button type="submit">Oznacz jako sprawne</button></form>'
            )
        else:
            action = (
                f'<form method="post" action="/wyposazenie/status">'
                f'<input type="hidden" name="id" value="{item["id"]}">'
                f'<input type="hidden" name="status" value="Uszkodzone">'
                f'<button type="submit">Zgłoś usterkę</button></form>'
            )
        rows.append(
            f"""
<tr>
  <td>{esc(item["name"])}</td>
  <td>{_equipment_badge(item["state"])}</td>
  <td>{details or "—"}</td>
  <td>{action}</td>
</tr>"""
        )

    body = f"""
<h1>Wyposażenie</h1>
<table>
  <tr><th>Nazwa</th><th>Status</th><th>Zajęte przez</th><th></th></tr>
  {''.join(rows)}
</table>

<div class="card">
  <h2>Dodaj sprzęt</h2>
  <form method="post" action="/wyposazenie" class="inline">
    <input name="name" placeholder="np. Glukometr" required>
    <button type="submit">Dodaj</button>
  </form>
</div>"""
    return _layout(user, "Wyposażenie", body)
