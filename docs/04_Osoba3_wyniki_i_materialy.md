# 04 – Wyniki testów i historia usterek

Testy wykonano 11.12.2026 na aktualnej wersji aplikacji (Streamlit 1.68, Python 3.14, Edge) i danych z `seed.py`.
Zrzuty ekranu: `docs/screenshots/`.

## 1. Stan projektu

| Element | Wynik |
|---|---|
| Testy automatyczne (`pytest`) | **12 testów, 12 zaliczonych** (10 pierwotnych + walidacja PIN-u + odmiana „dzień/dni”) |
| Testy manualne | **21 scenariuszy**: 20 OK, 1 (T20) do sprawdzenia na prawdziwym telefonie |
| Dane testowe (`seed.py`) | 32 użytkowników, 20 miejsc, 4 tygodnie historii |
| Statystyki z danych testowych | 20 dni roboczych: średnie obłożenie **79%**, śr. **4,2** pustego miejsca dziennie, ok. **1 660 zł/mies.** za puste miejsca; wtorek 95%, piątek 58% |

Wartości zależą od daty uruchomienia `seed.py` (dane liczone względem „dziś”).

## 2. Historia usterek

Pierwsza wersja interfejsu (`app_v1.py`, nie jest w repozytorium) została przetestowana tymi samymi scenariuszami.

| ID | Waga | Opis | Status |
|---|---|---|---|
| D1 | średnia | Brak walidacji PIN-u: admin mógł zapisać pusty lub 2-znakowy PIN, a użytkownik z pustym PIN-em logował się bez wpisywania PIN-u | **naprawione** (`db.upsert_user`, test `test_pin_musi_miec_4_cyfry`) |
| D2 | niska | Po ręcznym wpisaniu daty spoza zakresu lista miejsc zostawała dla poprzedniej daty | **usunięte przez nowy interfejs** (wybór dnia przyciskami, brak wpisywania dat) |
| D3 | kosmetyczna | „Zwolniono miejsce na 1 dni.” | **naprawione** (`db._dni`, test `test_komunikat_zwolnienia_odmiana`) |
| D4 | obserwacja | Można było rezerwować weekendy, a statystyki liczą tylko dni robocze | **usunięte w interfejsie** (tylko dni robocze); baza nadal dopuszcza weekendy |
| D5 | – | `seed.py`: tylko 11 osób do rezerwacji historycznych zaniżało obłożenie | **naprawione** (dodano 14 pracowników) |

Obserwacja z testu T08: gdy dwie osoby klikną to samo miejsce, druga nie dostaje osobnego komunikatu błędu. Widok odświeża się i pokazuje miejsce jako zajęte. Podwójna rezerwacja nie jest możliwa (baza: `UNIQUE(spot_id, date)`).

## 3. Wyniki testów manualnych

| ID | Scenariusz | Wym. | Wynik |
|---|---|---|---|
| T01 | Logowanie poprawnym PIN-em | F1 | OK |
| T02 | Logowanie błędnym PIN-em (0000) | F1 | OK |
| T03 | Rezerwacja na najbliższy dzień roboczy | F2, F3 | OK |
| T04 | Dalsza rezerwacja w tym samym dniu: przyciski nieaktywne + informacja | R1 | OK |
| T05 | Czwarty dzień w tygodniu po trzech rezerwacjach: przyciski nieaktywne + ostrzeżenie | R2 | OK |
| T06 | Wybór dnia: tylko dni robocze do 14 dni, brak wpisywania dat | R3 | OK |
| T07 | Miejsca stałe bez przycisku; zwolnione P-03 rezerwuje inny pracownik | R4, F5 | OK |
| T08 | Dwie osoby rezerwują to samo miejsce: zapisana jedna rezerwacja | R5 | OK |
| T09 | Anulowanie własnej rezerwacji z potwierdzeniem | F4, R6 | OK |
| T10 | Właściciel zwalnia miejsce na tydzień | F5, R4 | OK |
| T11 | Cofnięcie zwolnienia już zarezerwowanych dni | F5 | OK |
| T12 | Rezerwacja dla gościa i widok recepcji | F6, F9 | OK |
| T13 | Gość: puste pola | F6 | OK |
| T14 | Admin dodaje miejsce P-21 | F7 | OK |
| T15 | Admin dezaktywuje miejsce | F7 | OK |
| T16 | Menu zależne od roli (4 role) | F1 | OK |
| T17 | Statystyki | F8 | OK |
| T18 | Zwolnienie: „Od” późniejsze niż „Do” | F5 | OK |
| T19 | Widok mobilny (emulacja 390×844) | NF | OK |
| T20 | Dostęp z telefonu w tej samej sieci Wi-Fi | NF | **do wykonania ręcznie** |
| T21 | Panel admina odrzuca PIN inny niż 4 cyfry | F1, F7 | OK po poprawce |

T20: uruchom `streamlit run app.py`, wpisz na telefonie (ta sama sieć Wi-Fi) adres „Network URL” z terminala, zrób zrzut i dopisz wynik w raporcie.


## 4. Przegląd rozwiązań rynkowych

Parkalot (Capterra: od 49 USD/mies. do 15 miejsc i 50 użytkowników), Deskbird (parking w ramach platformy, od ok. 3,75 USD za użytkownika według serwisów porównawczych), Wayleadr (cennik indywidualny). Ceny z serwisów porównawczych mogą być nieaktualne, więc przed ostatecznym wnioskiem warto je potwierdzić u dostawców.

Źródła: capterra.com/p/159919/Parkalot/pricing/, deskbird.com/platform/parking-space-booking, itqlick.com/deskbird, capterra.com/p/181872/Wayleadr/pricing/.
