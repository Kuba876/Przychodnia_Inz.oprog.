# Przychodnia – system obsługi wizyt i wyposażenia

Projekt zespołowy z przedmiotu **Inżynieria Oprogramowania**. Aplikacja wspiera pracownika rejestracji w dodawaniu pacjentów, wyszukiwaniu wolnych terminów lekarzy, zapisywaniu wizyt i przypisywaniu wyposażenia. Lekarz może wyświetlić własny plan dnia i zakończyć wizytę.

## Zespół

- **Jakub Daszewski** – współautor dokumentacji projektu; konto GitHub: [UZUPEŁNIĆ].
- **Michał Kowalski** – numer albumu: **174693**; konto GitHub: [MichalKowalski0](https://github.com/MichalKowalski0).
- Nazwa zespołu: **[UZUPEŁNIĆ]**.
- Numer albumu Michała Kowalskiego: **174693**. Numer albumu Jakuba Daszewskiego i grupa laboratoryjna: **[UZUPEŁNIĆ]**.
- Sposób kontaktu: **[UZUPEŁNIĆ]**.

Dane Michała Kowalskiego (numer albumu i konto GitHub) zostały uzupełnione na podstawie informacji przekazanych przez użytkownika. Pozostałe nieuzupełnione dane zespołu należy wpisać przed oddaniem projektu.

## Idea i problem

Średniej wielkości przychodnia obsługuje codziennie wielu pacjentów i musi koordynować pracę lekarzy oraz dostępność wyposażenia. Pracownik rejestracji potrzebuje jednego miejsca, w którym sprawdzi wolne terminy i zapisze pacjenta na wizytę. Ręczne prowadzenie terminarza utrudnia szybkie sprawdzenie dostępności i zwiększa ryzyko podwójnego zapisania pacjenta na ten sam termin. Dodatkowym problemem jest sprawdzanie, czy potrzebny sprzęt nie został już przypisany do innej wizyty. Lekarz potrzebuje natomiast aktualnego planu dnia z listą pacjentów i informacją o przypisanym wyposażeniu. Projektowana aplikacja porządkuje te czynności w lokalnym systemie internetowym. Pracownik rejestracji loguje się, wybiera lekarza i datę, sprawdza wolne godziny, wyszukuje pacjenta lub dodaje nowego, a następnie zapisuje wizytę. Podczas rezerwacji może przypisać dostępne wyposażenie, a system odrzuca kolizje terminów i sprzętu. Lekarz loguje się na swoje konto, przegląda plan dnia i po wykonaniu wizyty zmienia jej status na „odbyta”. Dzięki temu rejestracja i lekarz korzystają ze wspólnego, trwałego źródła danych zamiast niezależnych notatek.

## Użytkownicy i scenariusz

**Główne role:** pracownik rejestracji, lekarz i administrator. Pracownik rejestracji loguje się, wybiera lekarza i dzień, znajduje pacjenta, wybiera wolną godzinę oraz – jeżeli jest potrzebny – dostępny sprzęt. Po zatwierdzeniu system zapisuje wizytę w SQLite. Lekarz loguje się na swoje konto, otwiera plan dnia i może zakończyć zaplanowaną wizytę.

## Zakres funkcjonalny

| ID | Funkcjonalność z perspektywy użytkownika | Zakres |
|---|---|---|
| F01 | Pracownik rejestracji może sprawdzić wolne terminy wybranego lekarza w wybranym dniu. | MVP |
| F02 | Pracownik rejestracji może dodać pacjenta i zapisać go na wolny termin lekarza. | MVP |
| F03 | Pracownik rejestracji może przypisać do wizyty dostępne wyposażenie. | MVP |
| F04 | Lekarz może wyświetlić swój plan dnia i zakończyć zaplanowaną wizytę. | MVP |
| F05 | Pracownik rejestracji może przeglądać wyposażenie, dodawać pozycje i zmieniać ich status. | Rozszerzenie już dostępne w prototypie |
| F06 | Pracownik rejestracji może wyszukiwać pacjentów po imieniu, nazwisku lub PESEL. | Rozszerzenie już dostępne w prototypie |
| F07 | Administrator może rozwijać ewidencję wyposażenia o zakup, instalację i historię przeglądów. | Poza MVP / przyszła iteracja |

**Poza zakresem MVP:** integracja z e-receptą, NFZ i skierowaniami; powiadomienia SMS/e-mail, raporty i rozliczenia; zakup, instalacja, przeglądy i naprawy wyposażenia. Szczegółowy zakres MVP wynika z `mvp.tex`.

## Technologie

- Python 3 – logika aplikacji.
- `http.server` – lokalny serwer HTTP i obsługa żądań.
- `sqlite3` / SQLite – trwałe przechowywanie danych.
- HTML i CSS generowane w `views.py` – interfejs przeglądarkowy.
- `unittest` – testy logiki modelu.
- Git i GitHub – kontrola wersji i współpraca.

Aplikacja nie wymaga zewnętrznych bibliotek Pythona.

## Uruchomienie

Wymagany jest Python 3.10+ (kod korzysta wyłącznie z biblioteki standardowej).

```bash
python3 app.py
```

Otwórz `http://127.0.0.1:8000`. Baza `przychodnia.db` i dane demonstracyjne są inicjalizowane przy pierwszym uruchomieniu. Można zmienić host, port i ścieżkę bazy przez zmienne `HOST`, `PORT` i `CLINIC_DB`.

### Konta demonstracyjne

| Login | Hasło | Rola |
|---|---|---|
| `rejestracja` | `rejestracja123` | rejestracja |
| `lekarz` | `lekarz123` | lekarz |
| `admin` | `admin123` | administrator |

To są wyłącznie konta demo. Nie używaj tych haseł w rzeczywistym środowisku.

## Testy

```bash
python3 -m unittest -v test_db.py
```

Testy korzystają z tymczasowej bazy danych i nie powinny modyfikować głównego pliku `przychodnia.db`.

## Dokumentacja laboratoriów

- [Karta projektu – Lab 01](docs/karta-projektu.md)
- [Road Map v1 – Lab 02](docs/roadmap-v1.md)
- [Technologie i prompty – Lab 03](docs/technologie.md) · [Prompty v1](docs/prompty-v1.md)
- [MVC, prompty i testy – Lab 04](docs/architektura-mvc.md) · [Prompty MVC](docs/prompty-mvc-v1.0.md) · [Testy](docs/testy-v1.md)
- [Architektura Markdown – Lab 05](docs/architektura-mvc.md) · [Przepływy](docs/przeplywy.md) · [Decyzja projektowa](docs/decyzje/001-reguly-rezerwacji.md)
- [Wymagania v1.1 – Lab 06](docs/wymagania-v1.1.md)
- [Instrukcje dla agentów](AGENTS.md)

## Ograniczenia i bezpieczeństwo

To prototyp edukacyjny, a nie system gotowy do obsługi prawdziwych danych medycznych. Baza zawiera dane demonstracyjne. Przed zastosowaniem produkcyjnym wymagane byłyby m.in. HTTPS, ochrona CSRF, trwałe i bezpieczne sesje, ograniczanie prób logowania, zarządzanie sekretami, audyt, kopie zapasowe, polityki dostępu i zgodność z przepisami o ochronie danych. Nie wpisuj prawdziwych danych pacjentów.
