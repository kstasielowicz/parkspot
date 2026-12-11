"""ParkSpot - dane testowe (fikcyjna firma NordByte Solutions).

Autor: Osoba 3
Uruchomienie: python seed.py
UWAGA: skrypt usuwa istniejaca baze parkspot.db i tworzy ja od nowa.
"""
import os
import random
from datetime import date, datetime, timedelta

import db

random.seed(42)  # zeby dane byly zawsze takie same

USERS = [
    # (imie i nazwisko, e-mail, rejestracja, rola)
    ("Ewa Nowicka",        "ewa.nowicka",        "GD 10001", "admin"),      # office manager
    ("Piotr Recepcja",     "recepcja",           "",         "reception"),
    ("Marek Zieliński",    "marek.zielinski",    "GD 20001", "employee"),   # zarzad
    ("Joanna Wiśniewska",  "joanna.wisniewska",  "GA 20002", "employee"),   # zarzad
    ("Tomasz Lewandowski", "tomasz.lewandowski", "GD 20003", "employee"),   # kierownik
    ("Katarzyna Kamińska", "katarzyna.kaminska", "GSP 2004", "employee"),   # kierownik
    ("Paweł Wójcik",       "pawel.wojcik",       "GD 20005", "employee"),   # kierownik
    ("Anna Kowalczyk",     "anna.kowalczyk",     "GD 30001", "employee"),
    ("Michał Kaczmarek",   "michal.kaczmarek",   "GA 30002", "employee"),
    ("Agnieszka Mazur",    "agnieszka.mazur",    "GD 30003", "employee"),
    ("Krzysztof Krawczyk", "krzysztof.krawczyk", "GKA 3004", "employee"),
    ("Magdalena Piotrowska", "magdalena.piotrowska", "GD 30005", "employee"),
    ("Jakub Grabowski",    "jakub.grabowski",    "GWE 3006", "employee"),
    ("Natalia Pawłowska",  "natalia.pawlowska",  "GD 30007", "employee"),
    ("Łukasz Michalski",   "lukasz.michalski",   "GA 30008", "employee"),
    ("Monika Król",        "monika.krol",        "GD 30009", "employee"),
    ("Bartosz Wieczorek",  "bartosz.wieczorek",  "GSP 3010", "employee"),
    ("Aleksandra Jabłońska", "aleksandra.jablonska", "GD 30011", "employee"),
    # Dodatkowi pracownicy: bez nich w historii bylo tylko 11 osob do
    # rozdzielenia na ok. 15-20 miejsc dziennie i obloznie nie dalo sie
    # uzyskac wyzszego niz ok. 11 rezerwacji.
    ("Dominik Szymański",  "dominik.szymanski",  "GD 40001", "employee"),
    ("Karolina Woźniak",   "karolina.wozniak",   "GA 40002", "employee"),
    ("Rafał Dąbrowski",    "rafal.dabrowski",    "GSP 4003", "employee"),
    ("Patrycja Kozłowska", "patrycja.kozlowska", "GD 40004", "employee"),
    ("Sebastian Jankowski", "sebastian.jankowski", "GKA 4005", "employee"),
    ("Weronika Mazurek",   "weronika.mazurek",   "GD 40006", "employee"),
    ("Damian Kwiatkowski", "damian.kwiatkowski", "GWE 4007", "employee"),
    ("Izabela Krawczyk",   "izabela.krawczyk",   "GD 40008", "employee"),
    ("Mateusz Piątek",     "mateusz.piatek",     "GA 40009", "employee"),
    ("Julia Zielińska",    "julia.zielinska",    "GD 40010", "employee"),
    ("Grzegorz Sikora",    "grzegorz.sikora",    "GSP 4011", "employee"),
    ("Dorota Baran",       "dorota.baran",       "GD 40012", "employee"),
    ("Kamil Duda",         "kamil.duda",         "GA 40013", "employee"),
    ("Sylwia Kubiak",      "sylwia.kubiak",      "GD 40014", "employee"),
]

GUESTS = [("Jan Klient", "WA 55555"), ("Maria Partner", "PO 77777"),
          ("Adam Audytor", "KR 12121")]


def main():
    if os.path.exists(db.DB_PATH):
        os.remove(db.DB_PATH)
    db.init_db()

    # --- uzytkownicy ---
    for name, login, plate, role in USERS:
        db.upsert_user(name, f"{login}@nordbyte.example", plate, "1234", role)
    users = {u["email"].split("@")[0]: u["id"] for u in db.get_users()}

    # --- 20 miejsc ---
    owners = ["marek.zielinski", "joanna.wisniewska", "tomasz.lewandowski",
              "katarzyna.kaminska", "pawel.wojcik"]
    for i in range(1, 21):
        code = f"P-{i:02d}"
        type_ = "ev" if i in (19, 20) else "disabled" if i == 18 else "standard"
        owner = users[owners[i - 1]] if i <= 5 else None
        db.upsert_spot(code, type_, owner)
    spots = db.get_spots()
    fixed = [s for s in spots if s["owner_id"]]
    shared = [s for s in spots if not s["owner_id"]]

    employees = [u for u in db.get_users()
                 if u["role"] == "employee"
                 and u["id"] not in {s["owner_id"] for s in fixed}]

    # Anna Kowalczyk to osoba do testow manualnych - nie dostaje
    # rezerwacji na najblizsze dni, zeby scenariusze testowe byly przewidywalne
    anna_id = users["anna.kowalczyk"]
    employees_future = [u for u in employees if u["id"] != anna_id]

    today = date.today()
    now = datetime.now().isoformat(timespec="seconds")

    # --- historia: ostatnie 4 tygodnie (wstawiana bezposrednio SQL-em,
    #     bo create_reservation nie pozwala na daty wstecz) ---
    # docelowe oblozenie miejsc wspolnych wg dnia tygodnia (pon..pt)
    target = {0: 0.60, 1: 0.95, 2: 0.90, 3: 0.85, 4: 0.50}
    with db.get_conn() as conn:
        for back in range(28, 0, -1):
            d = today - timedelta(days=back)
            if d.weekday() >= 5:
                continue
            ds = d.strftime("%Y-%m-%d")
            # wlasciciele miejsc stalych czasem zwalniaja (urlop, delegacja)
            for s in fixed:
                if random.random() < 0.3:
                    conn.execute("INSERT INTO releases (spot_id, date) VALUES (?, ?)",
                                 (s["id"], ds))
            released = [s for s in fixed if conn.execute(
                "SELECT 1 FROM releases WHERE spot_id=? AND date=?", (s["id"], ds)
            ).fetchone()]
            pool = shared + released
            n = round(len(pool) * min(1.0, target[d.weekday()] + random.uniform(-0.1, 0.1)))
            chosen_spots = random.sample(pool, n)
            chosen_users = random.sample(employees, min(n, len(employees)))
            for s, u in zip(chosen_spots, chosen_users):
                conn.execute(
                    """INSERT INTO reservations (spot_id, user_id, date, created_at)
                       VALUES (?, ?, ?, ?)""",
                    (s["id"], u["id"], ds, now))

    # --- najblizsze dni: przez normalne funkcje (sprawdzaja reguly) ---
    db.release_spot(fixed[0]["id"], today + timedelta(days=1), today + timedelta(days=5))
    db.release_spot(fixed[2]["id"], today + timedelta(days=2), today + timedelta(days=3))
    for offset in range(0, 6):
        d = today + timedelta(days=offset)
        if d.weekday() >= 5:
            continue
        free = [a for a in db.get_availability(d) if a["status"] == "free"]
        for a, u in zip(random.sample(free, len(free) // 2),
                        random.sample(employees_future, len(employees_future))):
            db.create_reservation(u["id"], a["spot_id"], d)

    # --- goscie ---
    admin_id = users["ewa.nowicka"]
    for offset, (g_name, g_plate) in zip((1, 2, 3), GUESTS):
        d = today + timedelta(days=offset)
        free = [a for a in db.get_availability(d) if a["status"] == "free"]
        if free:
            db.create_reservation(admin_id, free[0]["spot_id"], d, g_name, g_plate)

    print("Baza parkspot.db utworzona.")
    print(f"Użytkownicy: {len(db.get_users())}, miejsca: {len(db.get_spots())}")
    print("Logowanie: wybierz osobę z listy, PIN dla wszystkich: 1234")
    print("Admin: Ewa Nowicka | Recepcja: Piotr Recepcja | "
          "Miejsce stałe: Marek Zieliński (P-01)")


if __name__ == "__main__":
    main()
