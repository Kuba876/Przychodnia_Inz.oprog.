# MVP przychodni (Python, bez zależności)

Najmniejsza działająca wersja systemu opisana w `../mvp.tex` — tylko przepływy
potrzebne, żeby rejestracja mogła obsłużyć wizytę, a lekarz zobaczył swój plan.
Wszystko na bibliotece standardowej Pythona (`http.server` + `sqlite3`), więc nie
trzeba nic instalować ani konfigurować.

## Uruchomienie

```bash
cd mvp
python3 app.py
```

Aplikacja działa pod <http://127.0.0.1:8000>. Baza `przychodnia.db` tworzy się
automatycznie przy pierwszym starcie wraz z danymi demo.

Zmienne środowiskowe (opcjonalne):

| Zmienna     | Domyślnie        | Znaczenie                       |
|-------------|------------------|---------------------------------|
| `HOST`      | `127.0.0.1`      | adres nasłuchu                  |
| `PORT`      | `8000`           | port                            |
| `CLINIC_DB` | `mvp/przychodnia.db` | ścieżka do pliku bazy SQLite |

## Konta demo

| Login        | Hasło           | Rola        |
|--------------|-----------------|-------------|
| `rejestracja`| `rejestracja123`| rejestracja |
| `lekarz`     | `lekarz123`     | lekarz      |
| `admin`      | `admin123`      | administrator |

## Co działa (zakres MVP)

| PU | Funkcja | Gdzie w aplikacji |
|----|---------|-------------------|
| 8  | Rejestracja pacjenta (dodanie pacjenta + zapis wizyty) | Terminarz |
| 2  | Sprawdzanie dostępności lekarza (wolne terminy) | Terminarz |
| 6  | Rezerwacja wyposażenia przypisanego do wizyty | Terminarz (checkboxy przy terminie) |
| 9  | Plan dnia lekarza i zamknięcie wizyty | Plan dnia |

Dodatkowo minimalna obsługa wyposażenia: lista ze statusem, dodawanie sprzętu,
oznaczanie usterki/naprawy.

Zasady, których pilnuje logika:

- jeden lekarz nie może mieć dwóch wizyt w tym samym terminie,
- sprzęt nie może być zarezerwowany w nakładających się terminach,
- zepsuty sprzęt nie może być przypisany do wizyty,
- terminy z przeszłości nie są pokazywane i nie da się ich zarezerwować.

## Poza zakresem MVP

Zgodnie z `../mvp.tex`: zakup/instalacja/przeglądy/naprawy sprzętu (PU 3–5, 7),
e-recepta i NFZ (PU 10), skierowania (PU 11), powiadomienia, raporty i rozliczenia.

## Struktura

```
mvp/
├── app.py          # serwer HTTP, routing, sesje, kontrola ról
├── db.py           # schemat SQLite, zapytania, reguły biznesowe
├── views.py        # widoki HTML (f-stringi, wspólny layout i CSS)
├── tests/
│   └── test_db.py  # testy logiki (unittest, bez serwera)
└── README.md
```

## Testy

```bash
cd mvp
python3 -m unittest discover -s tests -v
```

## Reset danych

Zatrzymaj serwer i usuń plik bazy:

```bash
rm -f przychodnia.db
```

Przy następnym starcie dane demo zostaną odtworzone.

## Uwagi projektowe (świadome uproszczenia MVP)

- Status „Zarezerwowane” jest wyliczany z aktywnej rezerwacji, a nie zapisywany
  w tabeli `equipment` — dzięki temu nie trzeba go ręcznie synchronizować.
- Sesje trzymane są w pamięci procesu: restart aplikacji wylogowuje użytkowników.
- Brak HTTPS, CSRF i limitowania prób logowania — to wersja demo, nie produkcja.
- Godziny pracy lekarzy i długość wizyty (30 min) są ustalone w bazie/stałej
  `SLOT_MINUTES`, bez panelu konfiguracji.
