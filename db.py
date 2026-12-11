"""ParkSpot - warstwa bazy danych i logika biznesowa.

Autor: Osoba 1
Wszystkie funkcje zwracaja proste typy (listy slownikow, bool, krotki),
zeby app.py i stats.py nie musialy znac SQL-a.
"""
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta

import pandas as pd

DB_PATH = "parkspot.db"

MAX_DAYS_AHEAD = 14   # R3
MAX_PER_WEEK = 3      # R2


# ---------------------------------------------------------------------------
# Polaczenie i tabele
# ---------------------------------------------------------------------------
@contextmanager
def get_conn():
    """Otwiera polaczenie, zatwierdza zmiany i zawsze je zamyka."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id     INTEGER PRIMARY KEY AUTOINCREMENT,
                name   TEXT NOT NULL,
                email  TEXT NOT NULL UNIQUE,
                plate  TEXT,
                pin    TEXT NOT NULL DEFAULT '1234',
                role   TEXT NOT NULL DEFAULT 'employee',
                active INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS spots (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                code     TEXT NOT NULL UNIQUE,
                type     TEXT NOT NULL DEFAULT 'standard',
                owner_id INTEGER REFERENCES users(id),
                active   INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS reservations (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                spot_id     INTEGER NOT NULL REFERENCES spots(id),
                user_id     INTEGER NOT NULL REFERENCES users(id),
                date        TEXT NOT NULL,
                guest_name  TEXT,
                guest_plate TEXT,
                created_at  TEXT NOT NULL,
                UNIQUE (spot_id, date)
            );
            CREATE TABLE IF NOT EXISTS releases (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                spot_id INTEGER NOT NULL REFERENCES spots(id),
                date    TEXT NOT NULL,
                UNIQUE (spot_id, date)
            );
            """
        )


def _d(value):
    """Zamienia date albo tekst na tekst YYYY-MM-DD."""
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    return str(value)


def _to_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value), "%Y-%m-%d").date()


# ---------------------------------------------------------------------------
# Uzytkownicy i miejsca - odczyt
# ---------------------------------------------------------------------------
def get_users(active_only=True):
    sql = "SELECT * FROM users"
    if active_only:
        sql += " WHERE active = 1"
    sql += " ORDER BY name"
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql)]


def check_pin(user_id, pin):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT pin FROM users WHERE id = ? AND active = 1", (user_id,)
        ).fetchone()
    return row is not None and row["pin"] == str(pin)


def get_spots(active_only=True):
    sql = """SELECT s.*, u.name AS owner_name
             FROM spots s LEFT JOIN users u ON u.id = s.owner_id"""
    if active_only:
        sql += " WHERE s.active = 1"
    sql += " ORDER BY s.code"
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql)]


def get_owned_spot(user_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM spots WHERE owner_id = ? AND active = 1", (user_id,)
        ).fetchone()
    return dict(row) if row else None


def _is_released(conn, spot_id, day):
    return conn.execute(
        "SELECT 1 FROM releases WHERE spot_id = ? AND date = ?", (spot_id, day)
    ).fetchone() is not None


# ---------------------------------------------------------------------------
# Dostepnosc
# ---------------------------------------------------------------------------
def get_availability(day):
    """Lista miejsc ze statusem: free / reserved / fixed."""
    day = _d(day)
    result = []
    with get_conn() as conn:
        spots = conn.execute(
            "SELECT * FROM spots WHERE active = 1 ORDER BY code"
        ).fetchall()
        for s in spots:
            res = conn.execute(
                """SELECT r.*, u.name AS user_name FROM reservations r
                   JOIN users u ON u.id = r.user_id
                   WHERE r.spot_id = ? AND r.date = ?""",
                (s["id"], day),
            ).fetchone()
            if res:
                status = "reserved"
                who = f"Gość: {res['guest_name']}" if res["guest_name"] else res["user_name"]
            elif s["owner_id"] and not _is_released(conn, s["id"], day):
                status = "fixed"
                who = None
            else:
                status = "free"
                who = None
            result.append(
                {
                    "spot_id": s["id"],
                    "code": s["code"],
                    "type": s["type"],
                    "status": status,
                    "reserved_by": who,
                }
            )
    return result


# ---------------------------------------------------------------------------
# Rezerwacje
# ---------------------------------------------------------------------------
def create_reservation(user_id, spot_id, day, guest_name=None, guest_plate=None):
    """Tworzy rezerwacje. Zwraca (ok, komunikat). Sprawdza reguly R1-R5."""
    d = _to_date(day)
    today = date.today()
    is_guest = bool(guest_name)

    # R3 - zakres dat
    if d < today:
        return False, "Nie można rezerwować wstecz."
    if d > today + timedelta(days=MAX_DAYS_AHEAD):
        return False, f"Można rezerwować maksymalnie {MAX_DAYS_AHEAD} dni do przodu."

    if is_guest and not guest_plate:
        return False, "Podaj numer rejestracyjny gościa."

    with get_conn() as conn:
        spot = conn.execute(
            "SELECT * FROM spots WHERE id = ? AND active = 1", (spot_id,)
        ).fetchone()
        if not spot:
            return False, "Takie miejsce nie istnieje."

        # R4 - miejsce stale bez zwolnienia
        if spot["owner_id"] and not _is_released(conn, spot_id, _d(d)):
            return False, f"Miejsce {spot['code']} jest miejscem stałym i nie zostało zwolnione."

        # R5 - miejsce zajete
        if conn.execute(
            "SELECT 1 FROM reservations WHERE spot_id = ? AND date = ?", (spot_id, _d(d))
        ).fetchone():
            return False, f"Miejsce {spot['code']} jest już zajęte w tym dniu."

        if not is_guest:
            # R1 - jedna rezerwacja dziennie
            if conn.execute(
                """SELECT 1 FROM reservations
                   WHERE user_id = ? AND date = ? AND guest_name IS NULL""",
                (user_id, _d(d)),
            ).fetchone():
                return False, "Masz już rezerwację w tym dniu."

            # R2 - limit tygodniowy
            monday = d - timedelta(days=d.weekday())
            sunday = monday + timedelta(days=6)
            count = conn.execute(
                """SELECT COUNT(*) FROM reservations
                   WHERE user_id = ? AND guest_name IS NULL
                   AND date BETWEEN ? AND ?""",
                (user_id, _d(monday), _d(sunday)),
            ).fetchone()[0]
            if count >= MAX_PER_WEEK:
                return False, f"Wykorzystano limit {MAX_PER_WEEK} rezerwacji w tym tygodniu."

        conn.execute(
            """INSERT INTO reservations
               (spot_id, user_id, date, guest_name, guest_plate, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (spot_id, user_id, _d(d), guest_name, guest_plate,
             datetime.now().isoformat(timespec="seconds")),
        )
    kto = f" dla gościa {guest_name}" if is_guest else ""
    return True, f"Zarezerwowano miejsce {spot['code']} na {_d(d)}{kto}."


def cancel_reservation(reservation_id, user_id):
    """Anulowanie wlasnej rezerwacji na dzis lub przyszlosc (R6)."""
    with get_conn() as conn:
        res = conn.execute(
            "SELECT * FROM reservations WHERE id = ?", (reservation_id,)
        ).fetchone()
        if not res:
            return False, "Nie znaleziono rezerwacji."
        if res["user_id"] != user_id:
            return False, "Możesz anulować tylko własne rezerwacje."
        if _to_date(res["date"]) < date.today():
            return False, "Nie można anulować rezerwacji z przeszłości."
        conn.execute("DELETE FROM reservations WHERE id = ?", (reservation_id,))
    return True, "Rezerwacja anulowana."


def get_user_reservations(user_id, from_date=None):
    from_date = _d(from_date or date.today())
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT r.*, s.code FROM reservations r
               JOIN spots s ON s.id = r.spot_id
               WHERE r.user_id = ? AND r.date >= ?
               ORDER BY r.date""",
            (user_id, from_date),
        ).fetchall()
    return [dict(r) for r in rows]


def get_reservations_for_day(day):
    """Dla recepcji: kto parkuje danego dnia i z jakim numerem."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT s.code AS miejsce,
                      COALESCE('Gość: ' || r.guest_name, u.name) AS osoba,
                      COALESCE(r.guest_plate, u.plate) AS rejestracja
               FROM reservations r
               JOIN spots s ON s.id = r.spot_id
               JOIN users u ON u.id = r.user_id
               WHERE r.date = ?
               ORDER BY s.code""",
            (_d(day),),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Zwalnianie miejsc stalych
# ---------------------------------------------------------------------------
def _dni(n):
    """1 dzień, w pozostałych przypadkach (0, 2, 5, 22...) 'dni'."""
    return "dzień" if n == 1 else "dni"


def release_spot(spot_id, date_from, date_to):
    d_from, d_to = _to_date(date_from), _to_date(date_to)
    if d_to < d_from:
        return False, "Data końcowa jest wcześniejsza niż początkowa."
    if d_from < date.today():
        return False, "Nie można zwalniać miejsca wstecz."
    added = 0
    with get_conn() as conn:
        d = d_from
        while d <= d_to:
            cur = conn.execute(
                "INSERT OR IGNORE INTO releases (spot_id, date) VALUES (?, ?)",
                (spot_id, _d(d)),
            )
            added += cur.rowcount
            d += timedelta(days=1)
    return True, f"Zwolniono miejsce na {added} {_dni(added)}."


def get_releases(spot_id, from_date=None):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM releases WHERE spot_id = ? AND date >= ? ORDER BY date",
            (spot_id, _d(from_date or date.today())),
        ).fetchall()
    return [dict(r) for r in rows]


def cancel_release(spot_id, day):
    with get_conn() as conn:
        if conn.execute(
            "SELECT 1 FROM reservations WHERE spot_id = ? AND date = ?", (spot_id, _d(day))
        ).fetchone():
            return False, "Ktoś już zarezerwował Twoje miejsce w tym dniu, nie można cofnąć."
        conn.execute(
            "DELETE FROM releases WHERE spot_id = ? AND date = ?", (spot_id, _d(day))
        )
    return True, "Zwolnienie cofnięte, miejsce znów jest Twoje."


# ---------------------------------------------------------------------------
# Statystyki
# ---------------------------------------------------------------------------
def get_occupancy(date_from, date_to):
    """DataFrame: date, reserved, total, percent (tylko dni robocze).

    Zajete = zarezerwowane + miejsca stale niezwolnione (wlasciciel parkuje).
    """
    d_from, d_to = _to_date(date_from), _to_date(date_to)
    rows = []
    with get_conn() as conn:
        spots = conn.execute("SELECT * FROM spots WHERE active = 1").fetchall()
        total = len(spots)
        d = d_from
        while d <= d_to:
            if d.weekday() < 5:
                day = _d(d)
                taken = 0
                for s in spots:
                    reserved = conn.execute(
                        "SELECT 1 FROM reservations WHERE spot_id = ? AND date = ?",
                        (s["id"], day),
                    ).fetchone()
                    fixed = s["owner_id"] and not _is_released(conn, s["id"], day)
                    if reserved or fixed:
                        taken += 1
                rows.append(
                    {
                        "date": d,
                        "reserved": taken,
                        "total": total,
                        "percent": round(100 * taken / total, 1) if total else 0,
                    }
                )
            d += timedelta(days=1)
    return pd.DataFrame(rows, columns=["date", "reserved", "total", "percent"])


# ---------------------------------------------------------------------------
# Administracja
# ---------------------------------------------------------------------------
def upsert_spot(code, type_="standard", owner_id=None, active=True, spot_id=None):
    code = (code or "").strip().upper()
    if not code:
        return False, "Podaj kod miejsca."
    try:
        with get_conn() as conn:
            if spot_id:
                conn.execute(
                    "UPDATE spots SET code=?, type=?, owner_id=?, active=? WHERE id=?",
                    (code, type_, owner_id, int(active), spot_id),
                )
            else:
                conn.execute(
                    "INSERT INTO spots (code, type, owner_id, active) VALUES (?, ?, ?, ?)",
                    (code, type_, owner_id, int(active)),
                )
    except sqlite3.IntegrityError:
        return False, f"Miejsce {code} już istnieje."
    return True, f"Zapisano miejsce {code}."


def upsert_user(name, email, plate="", pin="1234", role="employee",
                active=True, user_id=None):
    if not name or not email:
        return False, "Podaj imię i nazwisko oraz e-mail."
    if not (len(str(pin)) == 4 and str(pin).isdigit()):
        return False, "PIN musi składać się z 4 cyfr."
    try:
        with get_conn() as conn:
            if user_id:
                conn.execute(
                    """UPDATE users SET name=?, email=?, plate=?, pin=?, role=?, active=?
                       WHERE id=?""",
                    (name, email, plate, str(pin), role, int(active), user_id),
                )
            else:
                conn.execute(
                    """INSERT INTO users (name, email, plate, pin, role, active)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (name, email, plate, str(pin), role, int(active)),
                )
    except sqlite3.IntegrityError:
        return False, f"Użytkownik z e-mailem {email} już istnieje."
    return True, f"Zapisano użytkownika {name}."
