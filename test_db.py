"""ParkSpot - testy automatyczne regul biznesowych.

Autor: Osoba 1
Uruchomienie: pytest -v
"""
from datetime import date, timedelta

import pytest

import db


@pytest.fixture(autouse=True)
def baza(tmp_path, monkeypatch):
    """Kazdy test dostaje nowa, pusta baze w folderze tymczasowym."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.upsert_user("Anna Test", "anna@test.pl", "GD 1")
    db.upsert_user("Bartek Test", "bartek@test.pl", "GD 2")
    db.upsert_user("Szef Test", "szef@test.pl", "GD 3")
    users = {u["name"]: u["id"] for u in db.get_users()}
    db.upsert_spot("P-01", owner_id=users["Szef Test"])  # miejsce stale
    db.upsert_spot("P-02")
    db.upsert_spot("P-03")
    spots = {s["code"]: s["id"] for s in db.get_spots()}
    return users, spots


def najblizszy_poniedzialek():
    d = date.today() + timedelta(days=1)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d


def test_rezerwacja_wolnego_miejsca(baza):
    users, spots = baza
    ok, _ = db.create_reservation(users["Anna Test"], spots["P-02"], date.today())
    assert ok


def test_r5_miejsce_juz_zajete(baza):
    users, spots = baza
    db.create_reservation(users["Anna Test"], spots["P-02"], date.today())
    ok, msg = db.create_reservation(users["Bartek Test"], spots["P-02"], date.today())
    assert not ok and "zajęte" in msg


def test_r1_jedna_rezerwacja_dziennie(baza):
    users, spots = baza
    db.create_reservation(users["Anna Test"], spots["P-02"], date.today())
    ok, msg = db.create_reservation(users["Anna Test"], spots["P-03"], date.today())
    assert not ok and "już rezerwację" in msg


def test_r2_limit_tygodniowy(baza):
    users, spots = baza
    pon = najblizszy_poniedzialek()
    for i in range(3):
        ok, _ = db.create_reservation(users["Anna Test"], spots["P-02"], pon + timedelta(days=i))
        assert ok
    ok, msg = db.create_reservation(users["Anna Test"], spots["P-02"], pon + timedelta(days=3))
    assert not ok and "limit" in msg


def test_r3_nie_wstecz_i_nie_za_daleko(baza):
    users, spots = baza
    ok1, _ = db.create_reservation(users["Anna Test"], spots["P-02"],
                                   date.today() - timedelta(days=1))
    ok2, _ = db.create_reservation(users["Anna Test"], spots["P-02"],
                                   date.today() + timedelta(days=15))
    assert not ok1 and not ok2


def test_r4_miejsce_stale_tylko_po_zwolnieniu(baza):
    users, spots = baza
    jutro = date.today() + timedelta(days=1)
    ok, _ = db.create_reservation(users["Anna Test"], spots["P-01"], jutro)
    assert not ok
    db.release_spot(spots["P-01"], jutro, jutro)
    ok, _ = db.create_reservation(users["Anna Test"], spots["P-01"], jutro)
    assert ok


def test_nie_mozna_cofnac_zwolnienia_po_rezerwacji(baza):
    users, spots = baza
    jutro = date.today() + timedelta(days=1)
    db.release_spot(spots["P-01"], jutro, jutro)
    db.create_reservation(users["Anna Test"], spots["P-01"], jutro)
    ok, _ = db.cancel_release(spots["P-01"], jutro)
    assert not ok


def test_r6_nie_mozna_anulowac_cudzej(baza):
    users, spots = baza
    db.create_reservation(users["Anna Test"], spots["P-02"], date.today())
    rez = db.get_user_reservations(users["Anna Test"])[0]
    ok, _ = db.cancel_reservation(rez["id"], users["Bartek Test"])
    assert not ok
    ok, _ = db.cancel_reservation(rez["id"], users["Anna Test"])
    assert ok


def test_gosc_nie_wlicza_sie_do_limitu(baza):
    users, spots = baza
    db.create_reservation(users["Anna Test"], spots["P-02"], date.today())
    ok, _ = db.create_reservation(users["Anna Test"], spots["P-03"], date.today(),
                                  "Jan Gość", "WA 123")
    assert ok


def test_dostepnosc_statusy(baza):
    users, spots = baza
    db.create_reservation(users["Anna Test"], spots["P-02"], date.today())
    statusy = {m["code"]: m["status"] for m in db.get_availability(date.today())}
    assert statusy == {"P-01": "fixed", "P-02": "reserved", "P-03": "free"}


def test_pin_musi_miec_4_cyfry(baza):
    for zly in ("", "ab", "12", "12345"):
        ok, _ = db.upsert_user("Nowy", f"nowy{zly}@test.pl", "GD 9", zly)
        assert not ok
    ok, _ = db.upsert_user("Nowy", "nowy@test.pl", "GD 9", "4321")
    assert ok


def test_komunikat_zwolnienia_odmiana(baza):
    users, spots = baza
    jutro = date.today() + timedelta(days=1)
    _, msg = db.release_spot(spots["P-01"], jutro, jutro)
    assert "1 dzień" in msg
    _, msg = db.release_spot(spots["P-01"], jutro, jutro + timedelta(days=3))
    assert "3 dni" in msg
