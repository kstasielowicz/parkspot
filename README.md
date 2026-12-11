<div align="center">

# ParkSpot

**Rezerwacja i współdzielenie firmowej puli miejsc parkingowych**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.50%2B-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Testy](https://img.shields.io/badge/testy-12%20z%2012-0F766E)

Projekt wdrożeniowy · Informatyka · Uniwersytet WSB Merito Gdańsk · 2026

</div>

<p align="center">
  <img src="docs/screenshots/02_rezerwuj.png" alt="Ekran rezerwacji miejsca" width="860">
</p>

## O projekcie

ParkSpot to prosta aplikacja webowa, która zastępuje ręcznie prowadzony arkusz rezerwacji miejsc parkingowych. Powstała dla fikcyjnej firmy **NordByte Solutions Sp. z o.o.**, software house'u z Gdańska zatrudniającego 80 osób w modelu hybrydowym. Firma wynajmuje 20 miejsc w garażu biurowca (400 zł netto za miejsce miesięcznie), a część z nich codziennie stoi pusta.

**Cel:** pozwolić pracownikom rezerwować i zwalniać miejsca z ograniczonej puli, administratorowi zarządzać miejscami i użytkownikami, a kierownictwu mierzyć rzeczywiste wykorzystanie parkingu.

Pełny opis problemu, metodologii, testów i wniosków znajduje się w raporcie z projektu (dokument jest przechowywany lokalnie przez zespół, poza repozytorium). Wyniki testów i historię usterek opisuje [docs/04_Osoba3_wyniki_i_materialy.md](docs/04_Osoba3_wyniki_i_materialy.md).

## Funkcje

| Obszar | Co potrafi aplikacja |
|---|---|
| **Rezerwacja** | wybór dnia roboczego (do 14 dni do przodu), karty miejsc ze statusem (ikona i opis), liczniki wolnych miejsc i limitu |
| **Limity** | 1 rezerwacja dziennie i 3 w tygodniu; przyciski są nieaktywne z wyjaśnieniem, gdy rezerwacja jest niemożliwa |
| **Miejsca stałe** | zwalnianie na czas urlopu lub pracy zdalnej (szybkie przyciski i własny zakres dat), cofnięcie zwolnienia |
| **Goście** | rezerwacja z numerem rejestracyjnym, niewliczana do limitu |
| **Recepcja** | lista parkujących w wybranym dniu, wyszukiwarka, filtr gości, eksport do CSV |
| **Statystyki** | obłożenie w czasie i według dni tygodnia, koszt pustych miejsc, wniosek dla zarządu |
| **Administracja** | zarządzanie miejscami i użytkownikami, walidacja PIN-u |
| **Wygoda** | menu zależne od roli, osobny adres URL każdego ekranu, widok na telefonie |

## Zrzuty ekranu

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/08_statystyki.png" alt="Statystyki"><br><sub><b>Statystyki</b> – obłożenie i koszt pustych miejsc</sub></td>
    <td width="50%"><img src="docs/screenshots/07_recepcja.png" alt="Recepcja"><br><sub><b>Recepcja</b> – lista z numerami rejestracyjnymi</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/05_moje_miejsce_stale.png" alt="Miejsce stałe"><br><sub><b>Moje miejsce stałe</b> – zwolnienie na czas nieobecności</sub></td>
    <td width="50%"><img src="docs/screenshots/09_administracja.png" alt="Administracja"><br><sub><b>Administracja</b> – miejsca i użytkownicy</sub></td>
  </tr>
</table>

## Szybki start

Wymagania: Python 3.11 lub nowszy i przeglądarka internetowa.

```bash
pip install -r requirements.txt
python seed.py
streamlit run app.py
```

Aplikacja otworzy się pod adresem <http://localhost:8501>.
`python seed.py` tworzy bazę `parkspot.db` od nowa (z fikcyjnymi danymi NordByte), więc przed jego ponownym uruchomieniem zatrzymaj aplikację.

### Konta demonstracyjne

PIN wszystkich kont: `1234`.

| Konto | Rola |
|---|---|
| Ewa Nowicka | administratorka (office manager) |
| Piotr Recepcja | recepcja |
| Marek Zieliński | właściciel miejsca stałego P-01 |
| Anna Kowalczyk | zwykła pracownica, konto do testów manualnych |

### Dostęp z telefonu

W tej samej sieci Wi-Fi otwórz na telefonie adres „Network URL” wypisany w terminalu po uruchomieniu aplikacji (np. `http://192.168.1.15:8501`).

## Role i menu

| Ekran | Pracownik | Właściciel miejsca | Recepcja | Administrator |
|---|:---:|:---:|:---:|:---:|
| Rezerwuj, Moje rezerwacje, Gość, Statystyki | ● | ● | ● | ● |
| Moje miejsce stałe | | ● | | |
| Lista na dziś (recepcja) | | | ● | ● |
| Administracja | | | | ● |

## Reguły biznesowe

| | Reguła |
|---|---|
| **R1** | 1 rezerwacja na osobę dziennie (rezerwacje dla gości się nie wliczają) |
| **R2** | maksymalnie 3 rezerwacje na osobę w tygodniu kalendarzowym |
| **R3** | do 14 dni do przodu, nigdy wstecz (interfejs oferuje tylko dni robocze pon–pt; moduł bazy nie blokuje weekendów) |
| **R4** | miejsce stałe jest dostępne dla innych tylko w dni zwolnione przez właściciela |
| **R5** | jedno miejsce może mieć tylko jedną rezerwację w danym dniu (wymuszone też w bazie: `UNIQUE(spot_id, date)`) |
| **R6** | anulować można tylko własną rezerwację na dziś lub przyszłość |

## Architektura

```mermaid
flowchart LR
    B["Przeglądarka"] --> A["app.py + stats.py<br/>interfejs (Streamlit)"]
    A --> D["db.py<br/>logika biznesowa i dostęp do danych"]
    D --> S[("parkspot.db<br/>SQLite")]
```

Interfejs komunikuje się wyłącznie z modułem `db.py`, który zawiera wszystkie reguły i zapytania SQL.

```mermaid
erDiagram
    users ||--o| spots : "jest właścicielem"
    users ||--o{ reservations : "rezerwuje"
    spots ||--o{ reservations : "ma"
    spots ||--o{ releases : "jest zwalniane"

    users {
        int id PK
        text name
        text email UK
        text plate
        text pin
        text role
        int active
    }
    spots {
        int id PK
        text code UK
        text type
        int owner_id FK
        int active
    }
    reservations {
        int id PK
        int spot_id FK
        int user_id FK
        text date
        text guest_name
        text guest_plate
        text created_at
    }
    releases {
        int id PK
        int spot_id FK
        text date
    }
```

## Testy

```bash
pytest -v
```

- **12 testów automatycznych** sprawdza reguły R1–R6, walidację PIN-u i podstawowe operacje na danych.
- **21 scenariuszy manualnych** wykonano w przeglądarce na danych z `seed.py`: 20 zakończyło się wynikiem pozytywnym, a jeden (dostęp z prawdziwego telefonu) czeka na sprawdzenie na urządzeniu.

Szczegóły: [docs/04_Osoba3_wyniki_i_materialy.md](docs/04_Osoba3_wyniki_i_materialy.md).

## Struktura repozytorium

```text
parkspot/
├── app.py                  interfejs aplikacji i nawigacja zależna od roli
├── stats.py                strona Statystyki
├── db.py                   baza danych i reguły rezerwacji
├── seed.py                 dane testowe (fikcyjna firma NordByte)
├── test_db.py              testy automatyczne
├── requirements.txt        zależności
├── .streamlit/config.toml  motyw kolorystyczny
└── docs/
    ├── 04_Osoba3_wyniki_i_materialy.md wyniki testów i usterki
    └── screenshots/                    zrzuty ekranu
```

## Zespół

| Rola | Zakres |
|---|---|
| **Osoba 1** – backend, kierownik techniczny | `db.py`, `test_db.py`, repozytorium, raport (karta projektu, rozdz. 3, 4 i 6) |
| **Osoba 2** – frontend | `app.py`, demo aplikacji, raport (rozdz. 2 i 5) |
| **Osoba 3** – analityk i tester | analiza wymagań, `seed.py`, `stats.py`, testy manualne, raport (wprowadzenie, rozdz. 1 i 7, bibliografia) |

## Ograniczenia i dalszy rozwój

Aplikacja ma charakter projektu edukacyjnego. Obecne ograniczenia: logowanie uproszczone do wyboru konta i 4-cyfrowego PIN-u (PIN jest przechowywany w bazie jawnie), działanie lokalne i brak powiadomień.

Kierunki rozwoju: wdrożenie na serwerze lub w chmurze, logowanie kontem firmowym (SSO), powiadomienia e-mail, potwierdzanie przyjazdu kodem QR z automatycznym zwalnianiem miejsc, lista oczekujących i integracja ze szlabanem.

---

<sub>NordByte Solutions jest firmą fikcyjną, a wszystkie dane w aplikacji są przykładowe. Projekt niekomercyjny, wykonany na potrzeby zajęć.</sub>
