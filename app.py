"""ParkSpot - interfejs aplikacji (Streamlit).

Uruchomienie: streamlit run app.py
Wymaga Streamlit >= 1.50 (st.navigation, st.badge, st.pills, ikony Material).

Zalozenia projektowe:
- ta sama warstwa danych (db.py), zadnych zmian w regulach R1-R6,
- nawigacja zalezna od roli, kazdy ekran ma wlasny adres URL (gleboki link),
- status miejsca zawsze ikona + tekst (nie tylko kolor),
- tylko dni robocze w wyborze daty (brak recznego wpisywania dat),
- stan limitow widoczny przed klikniem (mniej komunikatow o bledach),
- przyciski min. 44 px, widoczny focus, brak emoji jako ikon.
"""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import db
from stats import strona_statystyki

st.set_page_config(page_title="ParkSpot", page_icon=":material/local_parking:",
                   layout="wide", initial_sidebar_state="auto")
db.init_db()

KOSZT_MIEJSCA = 400  # zl netto / miesiac (umowa najmu NordByte)
DNI = ["pon", "wt", "śr", "czw", "pt", "sob", "niedz"]
DNI_PELNE = ["Poniedziałek", "Wtorek", "Środa", "Czwartek", "Piątek"]

TYPY = {"standard": "Standardowe", "ev": "Ładowarka EV", "disabled": "Dla osób z niepełnosprawnością"}
IKONY_TYPU = {"standard": ":material/local_parking:", "ev": ":material/ev_station:",
              "disabled": ":material/accessible:"}
ROLE = {"employee": "Pracownik", "admin": "Administrator", "reception": "Recepcja"}

STATUSY = {  # ikona + tekst + kolor: status nigdy nie jest przekazywany samym kolorem
    "free": (":material/check_circle:", "Wolne", "green"),
    "reserved": (":material/block:", "Zajęte", "orange"),
    "fixed": (":material/lock:", "Miejsce stałe", "gray"),
    "mine": (":material/bookmark_added:", "Twoja rezerwacja", "blue"),
    "own": (":material/key:", "Twoje miejsce", "violet"),
}

CSS = """
<style>
.block-container {padding-top: 2.2rem; max-width: 1180px;}
h1 {font-size: 1.8rem !important; letter-spacing: -0.01em; margin-bottom: .1rem;}
div[data-testid="stCaptionContainer"], div[data-testid="stCaptionContainer"] * {color: #475569 !important; opacity: 1 !important;}
/* cele dotykowe min. 44 px */
.stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] > button {
    min-height: 44px; font-weight: 600; border-radius: 8px;}
div[data-baseweb="select"] > div, .stTextInput input, .stDateInput input {min-height: 44px;}
/* wyrazny focus dla klawiatury */
button:focus-visible, input:focus-visible, [role="radio"]:focus-visible, [role="button"]:focus-visible {
    outline: 3px solid #0F766E !important; outline-offset: 2px;}
/* karty miejsc */
div[data-testid="stVerticalBlockBorderWrapper"] {border-radius: 10px;}
/* mobilnie: 2 karty w rzedzie zamiast 1 */
@media (max-width: 640px) {
  div[data-testid="stHorizontalBlock"] {flex-wrap: wrap; gap: .6rem;}
  div[data-testid="stColumn"] {min-width: calc(50% - .6rem) !important; flex: 1 1 calc(50% - .6rem) !important;}
  .block-container {padding-left: 1rem; padding-right: 1rem;}
}
@media (prefers-reduced-motion: reduce) {* {animation: none !important; transition: none !important;}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Pomocnicze
# ---------------------------------------------------------------------------
def flash(ok, tekst):
    """Komunikat widoczny po odswiezeniu strony."""
    st.session_state["flash"] = (ok, tekst)


def pokaz_flash():
    if "flash" in st.session_state:
        ok, tekst = st.session_state.pop("flash")
        if ok:
            st.success(tekst, icon=":material/check_circle:")
        else:
            st.error(tekst, icon=":material/error:")


def naglowek(tytul, opis=None):
    st.title(tytul)
    if opis:
        st.caption(opis)


def dni_robocze(ile_dni=db.MAX_DAYS_AHEAD):
    dzis = date.today()
    return [dzis + timedelta(days=i) for i in range(ile_dni + 1)
            if (dzis + timedelta(days=i)).weekday() < 5]


def etykieta_dnia(d):
    dzis = date.today()
    if d == dzis:
        prefix = "Dziś · "
    elif d == dzis + timedelta(days=1):
        prefix = "Jutro · "
    else:
        prefix = ""
    return f"{prefix}{DNI[d.weekday()]} {d:%d.%m}"


def pelna_data(d):
    dni = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]
    return f"{dni[d.weekday()]}, {d:%d.%m.%Y}"


def wybierz_dzien(klucz, opis="Dzień"):
    dni = dni_robocze()
    wybrany = st.pills(opis, dni, selection_mode="single", default=dni[0],
                       format_func=etykieta_dnia, key=klucz)
    return wybrany or dni[0]


def tydzien(d):
    pon = d - timedelta(days=d.weekday())
    return pon, pon + timedelta(days=6)


def rezerwacje_tygodnia(user_id, d):
    """Wlasne (nie goscinne) rezerwacje w tygodniu daty d."""
    pon, nd = tydzien(d)
    wszystkie = db.get_user_reservations(user_id, from_date=pon)
    return [r for r in wszystkie if not r["guest_name"] and str(pon) <= r["date"] <= str(nd)]


def zakresy_dat(daty):
    """['2026-12-14','2026-12-15','2026-12-17'] -> [(start, koniec), ...] kolejnych dni."""
    out = []
    for s in sorted(daty):
        d = date.fromisoformat(s)
        if out and out[-1][1] + timedelta(days=1) == d:
            out[-1][1] = d
        else:
            out.append([d, d])
    return [(a, b) for a, b in out]


def skrot_nazwy(nazwa):
    """Marek Zieliński -> M. Zieliński (krótsze podpisy na kartach)."""
    czesci = nazwa.split()
    return f"{czesci[0][0]}. {' '.join(czesci[1:])}" if len(czesci) > 1 else nazwa


def wszystkich_ok(wszystkie, zablokowane):
    n = wszystkie - len(zablokowane)
    return f"{n} z {wszystkie} dni"


def odmiana_dni(n):
    return "dzień" if n == 1 else "dni"


# ---------------------------------------------------------------------------
# Logowanie
# ---------------------------------------------------------------------------
def ekran_logowania():
    _, srodek, _ = st.columns([1, 1.4, 1])
    with srodek:
        st.markdown("")
        st.title(":material/local_parking: ParkSpot")
        st.caption("Rezerwacja miejsc parkingowych · NordByte Solutions")
        users = db.get_users()
        if not users:
            st.warning("Baza jest pusta. Uruchom najpierw: python seed.py", icon=":material/info:")
            return
        with st.form("logowanie", border=True):
            user = st.selectbox("Kim jesteś?", users, format_func=lambda u: u["name"])
            pin = st.text_input("PIN (4 cyfry)", type="password", max_chars=4,
                                help="Domyślny PIN kont demonstracyjnych to 1234.")
            ok = st.form_submit_button("Zaloguj się", type="primary", use_container_width=True)
        if ok:
            if db.check_pin(user["id"], pin):
                st.session_state["user"] = user
                st.rerun()
            else:
                st.error("Nieprawidłowy PIN. Sprawdź cyfry i spróbuj ponownie.", icon=":material/error:")
        with st.expander("Konta demonstracyjne"):
            wlasciciel = next((u for u in users if db.get_owned_spot(u["id"])), None)
            for u in users:
                if u["role"] in ("admin", "reception"):
                    st.write(f"**{u['name']}** · {ROLE[u['role']]}")
            if wlasciciel:
                st.write(f"**{wlasciciel['name']}** · właściciel miejsca stałego")
            st.caption("PIN wszystkich kont: 1234")


# ---------------------------------------------------------------------------
# Rezerwuj
# ---------------------------------------------------------------------------
def karta_miejsca(m, spot, user, moja_na_dzien, limit_wyczerpany, dzien):
    typ = m["type"]
    mine = bool(moja_na_dzien) and moja_na_dzien["code"] == m["code"]
    own = m["status"] == "fixed" and spot and spot.get("owner_id") == user["id"]
    if mine:
        klucz = "mine"
    elif own:
        klucz = "own"
    else:
        klucz = m["status"]
    ikona, tekst, kolor = STATUSY[klucz]
    with st.container(border=True, height=195):
        st.markdown(f"**{m['code']}**")
        st.caption(f"{IKONY_TYPU.get(typ, '')} {TYPY.get(typ, typ)}")
        st.badge(tekst, icon=ikona, color=kolor)
        if m["status"] == "free":
            blokada = None
            if moja_na_dzien:
                blokada = "Masz już rezerwację w tym dniu."
            elif limit_wyczerpany:
                blokada = f"Wykorzystano limit {db.MAX_PER_WEEK} rezerwacji w tym tygodniu."
            if st.button("Rezerwuj", key=f"rez_{m['spot_id']}_{dzien}", type="primary",
                         icon=":material/add:", use_container_width=True,
                         disabled=bool(blokada), help=blokada):
                flash(*db.create_reservation(user["id"], m["spot_id"], dzien))
                st.rerun()
        elif mine:
            if st.button("Anuluj", key=f"anul_{moja_na_dzien['id']}", icon=":material/close:",
                         use_container_width=True):
                flash(*db.cancel_reservation(moja_na_dzien["id"], user["id"]))
                st.rerun()
        elif m["status"] == "reserved":
            st.caption(m["reserved_by"])
        elif own:
            st.caption("Możesz je zwolnić w zakładce „Moje miejsce stałe”.")
        else:
            st.caption(f"Właściciel: {skrot_nazwy(spot['owner_name'])}" if spot and spot.get("owner_name") else "")


def strona_rezerwuj():
    user = st.session_state["user"]
    naglowek("Zarezerwuj miejsce",
             f"Do {db.MAX_DAYS_AHEAD} dni do przodu · 1 miejsce dziennie · {db.MAX_PER_WEEK} w tygodniu")
    pokaz_flash()
    dzien = wybierz_dzien("rez_dzien")

    miejsca = db.get_availability(dzien)
    spoty = {s["code"]: s for s in db.get_spots()}
    tyg = rezerwacje_tygodnia(user["id"], dzien)
    moja_na_dzien = next((r for r in tyg if r["date"] == str(dzien)), None)
    limit_wyczerpany = len(tyg) >= db.MAX_PER_WEEK

    wolne = sum(1 for m in miejsca if m["status"] == "free")
    zajete = sum(1 for m in miejsca if m["status"] == "reserved")
    stale = sum(1 for m in miejsca if m["status"] == "fixed")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Wolne miejsca", f"{wolne} z {len(miejsca)}", border=True)
    k2.metric("Zarezerwowane", zajete, border=True)
    k3.metric("Stałe (niezwolnione)", stale, border=True)
    k4.metric("Twój limit w tygodniu", f"{len(tyg)} z {db.MAX_PER_WEEK}", border=True)

    if moja_na_dzien:
        st.info(f"Masz już miejsce **{moja_na_dzien['code']}** w dniu {pelna_data(dzien)}.",
                icon=":material/bookmark_added:")
    elif limit_wyczerpany:
        st.warning(f"Wykorzystano limit {db.MAX_PER_WEEK} rezerwacji w tygodniu "
                   f"({tydzien(dzien)[0]:%d.%m}–{tydzien(dzien)[1]:%d.%m}). Wybierz dzień z innego tygodnia.",
                   icon=":material/info:")

    f1, f2 = st.columns([3, 1])
    filtr = f1.segmented_control("Rodzaj miejsca", ["Wszystkie", "Standardowe", "Ładowarka EV",
                                                    "Dla osób z niepełnosprawnością"],
                                 default="Wszystkie", key="rez_filtr") or "Wszystkie"
    tylko_wolne = f2.toggle("Tylko wolne", value=False, key="rez_wolne")

    widoczne = [m for m in miejsca
                if (filtr == "Wszystkie" or TYPY.get(m["type"]) == filtr)
                and (not tylko_wolne or m["status"] == "free")]
    if not widoczne:
        st.info("Brak miejsc spełniających wybrane filtry.", icon=":material/search_off:")
        return
    kolumny = st.columns(4)
    for i, m in enumerate(widoczne):
        with kolumny[i % 4]:
            karta_miejsca(m, spoty.get(m["code"]), user, moja_na_dzien, limit_wyczerpany, dzien)


# ---------------------------------------------------------------------------
# Moje rezerwacje
# ---------------------------------------------------------------------------
def strona_moje_rezerwacje():
    user = st.session_state["user"]
    naglowek("Moje rezerwacje", "Nadchodzące rezerwacje, własne i dla gości")
    pokaz_flash()
    wszystkie = db.get_user_reservations(user["id"])
    if not wszystkie:
        st.info("Nie masz nadchodzących rezerwacji. Zarezerwuj miejsce w zakładce „Rezerwuj”.",
                icon=":material/event_available:")
        return
    wlasne = [r for r in wszystkie if not r["guest_name"]]
    st.metric("Własne rezerwacje w bieżącym tygodniu",
              f"{len(rezerwacje_tygodnia(user['id'], date.today()))} z {db.MAX_PER_WEEK}", border=True)
    for r in wszystkie:
        d = date.fromisoformat(r["date"])
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 3, 1.4], vertical_alignment="center")
            c1.markdown(f"**{pelna_data(d)}**")
            if d == date.today():
                c1.badge("Dziś", color="blue")
            c2.markdown(f"Miejsce **{r['code']}**")
            if r["guest_name"]:
                c2.caption(f"Gość: {r['guest_name']} · {r['guest_plate']}")
            with c3.popover("Anuluj", icon=":material/close:", use_container_width=True):
                st.write(f"Anulować rezerwację miejsca **{r['code']}** na {d:%d.%m}?")
                if st.button("Tak, anuluj", key=f"anul_{r['id']}", type="primary"):
                    flash(*db.cancel_reservation(r["id"], user["id"]))
                    st.rerun()
    if not wlasne:
        st.caption("Rezerwacje dla gości nie wliczają się do limitu.")


# ---------------------------------------------------------------------------
# Gosc
# ---------------------------------------------------------------------------
def strona_gosc():
    user = st.session_state["user"]
    naglowek("Rezerwacja dla gościa",
             "Gość nie wlicza się do Twojego limitu. Numer rejestracyjny trafi na listę recepcji.")
    pokaz_flash()
    dzien = wybierz_dzien("gosc_dzien", "Dzień wizyty")
    wolne = [m for m in db.get_availability(dzien) if m["status"] == "free"]
    if not wolne:
        st.warning("Brak wolnych miejsc w tym dniu. Wybierz inny dzień.", icon=":material/info:")
        return
    st.caption(f"Wolnych miejsc: {len(wolne)}")
    with st.form("gosc", border=True):
        c1, c2 = st.columns(2)
        imie = c1.text_input("Imię i nazwisko gościa", placeholder="np. Jan Kowalski")
        rej = c2.text_input("Numer rejestracyjny", placeholder="np. GD 12345")
        miejsce = st.selectbox("Miejsce", wolne,
                               format_func=lambda m: f"{m['code']} · {TYPY.get(m['type'], m['type'])}")
        ok = st.form_submit_button("Zarezerwuj dla gościa", type="primary", icon=":material/person_add:")
    if ok:
        braki = []
        if not imie.strip():
            braki.append("imię i nazwisko gościa")
        if not rej.strip():
            braki.append("numer rejestracyjny")
        if braki:
            st.error("Uzupełnij: " + " oraz ".join(braki) + ".", icon=":material/error:")
        else:
            flash(*db.create_reservation(user["id"], miejsce["spot_id"], dzien,
                                         imie.strip(), rej.strip().upper()))
            st.rerun()


# ---------------------------------------------------------------------------
# Moje miejsce stale
# ---------------------------------------------------------------------------
def strona_moje_miejsce():
    user = st.session_state["user"]
    miejsce = db.get_owned_spot(user["id"])
    naglowek(f"Moje miejsce stałe: {miejsce['code']}",
             "Zwolnij miejsce na czas urlopu lub pracy zdalnej. Inni będą mogli je zarezerwować.")
    pokaz_flash()

    dzis = date.today()
    nastepny = dni_robocze()[0] if dni_robocze()[0] > dzis else (dni_robocze()[1] if len(dni_robocze()) > 1 else dzis)
    pon_nast = dzis - timedelta(days=dzis.weekday()) + timedelta(days=7)
    st.subheader("Szybkie zwolnienie")
    q1, q2, q3 = st.columns(3)
    if q1.button("Najbliższy dzień roboczy", icon=":material/event:", use_container_width=True):
        flash(*db.release_spot(miejsce["id"], nastepny, nastepny)); st.rerun()
    koniec_tyg = dzis - timedelta(days=dzis.weekday()) + timedelta(days=4)
    od = max(dzis + timedelta(days=1), dzis)
    if q2.button("Do końca tygodnia", icon=":material/date_range:", use_container_width=True,
                 disabled=od > koniec_tyg, help="Od jutra do piątku." if od <= koniec_tyg else "Tydzień się kończy."):
        flash(*db.release_spot(miejsce["id"], od, koniec_tyg)); st.rerun()
    if q3.button("Cały następny tydzień", icon=":material/next_week:", use_container_width=True):
        flash(*db.release_spot(miejsce["id"], pon_nast, pon_nast + timedelta(days=4))); st.rerun()

    with st.expander("Wybierz własny zakres dat"):
        with st.form("zwolnij"):
            c1, c2 = st.columns(2)
            od_f = c1.date_input("Od", value=dzis + timedelta(days=1), min_value=dzis,
                                 max_value=dzis + timedelta(days=90), format="YYYY-MM-DD")
            do_f = c2.date_input("Do", value=dzis + timedelta(days=1), min_value=dzis,
                                 max_value=dzis + timedelta(days=90), format="YYYY-MM-DD")
            if st.form_submit_button("Zwolnij miejsce", type="primary"):
                flash(*db.release_spot(miejsce["id"], od_f, do_f)); st.rerun()

    st.subheader("Zaplanowane zwolnienia")
    zwolnienia = db.get_releases(miejsce["id"])
    if not zwolnienia:
        st.info("Brak zaplanowanych zwolnień. Miejsce jest w całości Twoje.", icon=":material/key:")
        return
    st.caption("Cofnięcie nie jest możliwe dla dni, na które ktoś już zarezerwował miejsce.")
    for a, b in zakresy_dat([z["date"] for z in zwolnienia]):
        n = (b - a).days + 1
        with st.container(border=True):
            c1, c2 = st.columns([4, 1.4], vertical_alignment="center")
            c1.markdown(f"**{a:%d.%m}**" + (f" – **{b:%d.%m}**" if a != b else "")
                        + f" · {n} {odmiana_dni(n)}")
            if c2.button("Cofnij", key=f"cof_{a}_{b}", icon=":material/undo:", use_container_width=True):
                zablokowane, d, wszystkie = [], a, 0
                while d <= b:
                    wszystkie += 1
                    ok, _ = db.cancel_release(miejsce["id"], d)
                    if not ok:
                        zablokowane.append(f"{d:%d.%m}")
                    d += timedelta(days=1)
                if zablokowane:
                    flash(False, f"Cofnięto {wszystkich_ok(wszystkie, zablokowane)}. Nie można cofnąć dni, na które ktoś już "
                                 f"zarezerwował miejsce: {', '.join(zablokowane)}.")
                else:
                    flash(True, "Zwolnienie cofnięte, miejsce znów jest Twoje.")
                st.rerun()


# ---------------------------------------------------------------------------
# Recepcja
# ---------------------------------------------------------------------------
def strona_recepcja():
    naglowek("Recepcja", "Kto parkuje w wybranym dniu i z jakim numerem rejestracyjnym")
    c1, c2, c3 = st.columns([1.2, 1.6, 1.6])
    dzien = c1.date_input("Dzień", value=date.today(), format="YYYY-MM-DD")
    tryb = c2.segmented_control("Pokaż", ["Wszyscy", "Tylko goście"], default="Wszyscy",
                                key="rec_tryb") or "Wszyscy"
    szukaj = c3.text_input("Szukaj (osoba lub numer)", placeholder="np. GD 12345")

    lista = db.get_reservations_for_day(dzien)
    df = pd.DataFrame(lista, columns=["miejsce", "osoba", "rejestracja"])
    df["gosc"] = df["osoba"].str.startswith("Gość")
    stale = sum(1 for m in db.get_availability(dzien) if m["status"] == "fixed")
    m1, m2, m3 = st.columns(3)
    m1.metric("Rezerwacje", len(df), border=True)
    m2.metric("W tym goście", int(df["gosc"].sum()), border=True)
    m3.metric("Właściciele miejsc stałych", stale, border=True,
              help="Parkują na swoich miejscach, nie ma ich na liście.")

    if tryb == "Tylko goście":
        df = df[df["gosc"]]
    if szukaj.strip():
        s = szukaj.strip().lower()
        df = df[df["osoba"].str.lower().str.contains(s) | df["rejestracja"].fillna("").str.lower().str.contains(s)]
    if df.empty:
        st.info("Brak rezerwacji spełniających kryteria.", icon=":material/search_off:")
        return
    wyswietl = df[["miejsce", "osoba", "rejestracja"]].rename(
        columns={"miejsce": "Miejsce", "osoba": "Osoba", "rejestracja": "Nr rejestracyjny"})
    st.dataframe(wyswietl, hide_index=True, use_container_width=True)
    st.download_button("Pobierz listę (CSV)", wyswietl.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"parkspot_{dzien}.csv", mime="text/csv", icon=":material/download:")


# ---------------------------------------------------------------------------
# Administracja
# ---------------------------------------------------------------------------
def strona_admin():
    naglowek("Administracja", "Miejsca parkingowe i użytkownicy")
    pokaz_flash()
    users = db.get_users(active_only=False)
    spots = db.get_spots(active_only=False)
    nazwy = {u["id"]: u["name"] for u in users}

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Aktywne miejsca", sum(1 for s in spots if s["active"]), border=True)
    m2.metric("Miejsca stałe", sum(1 for s in spots if s["owner_id"] and s["active"]), border=True)
    m3.metric("Aktywni użytkownicy", sum(1 for u in users if u["active"]), border=True)
    m4.metric("Koszt najmu", f"{sum(1 for s in spots if s['active']) * KOSZT_MIEJSCA:,.0f} zł".replace(",", " "),
              border=True, help="Aktywne miejsca × stawka miesięczna netto.")

    t_miejsca, t_uzytk = st.tabs([":material/local_parking: Miejsca", ":material/group: Użytkownicy"])

    with t_miejsca:
        df = pd.DataFrame(spots)
        st.dataframe(pd.DataFrame({
            "Kod": df["code"], "Rodzaj": df["type"].map(TYPY),
            "Właściciel": df["owner_name"].fillna("— wspólne —"),
            "Aktywne": df["active"].map({1: "tak", 0: "nie"})}),
            hide_index=True, use_container_width=True)
        st.subheader("Dodaj lub edytuj miejsce")
        wybrane = st.selectbox("Miejsce", [None] + spots, key="adm_spot",
                               format_func=lambda s: "Nowe miejsce" if s is None else s["code"])
        typy = list(TYPY)
        with st.form(f"form_spot_{wybrane['id'] if wybrane else 'new'}", border=True):
            c1, c2 = st.columns(2)
            kod = c1.text_input("Kod miejsca", value=wybrane["code"] if wybrane else "", placeholder="np. P-21")
            typ = c2.selectbox("Rodzaj", typy, format_func=TYPY.get,
                               index=typy.index(wybrane["type"]) if wybrane else 0)
            idy = [None] + [u["id"] for u in users if u["active"]]
            wlasciciel = st.selectbox(
                "Właściciel (miejsce stałe)", idy, format_func=lambda i: "Brak (miejsce wspólne)" if i is None else nazwy[i],
                index=idy.index(wybrane["owner_id"]) if wybrane and wybrane["owner_id"] in idy else 0)
            aktywne = st.checkbox("Miejsce aktywne", value=bool(wybrane["active"]) if wybrane else True,
                                  help="Nieaktywne miejsca znikają z listy do rezerwacji.")
            if st.form_submit_button("Zapisz miejsce", type="primary", icon=":material/save:"):
                flash(*db.upsert_spot(kod, typ, wlasciciel, aktywne, wybrane["id"] if wybrane else None))
                st.rerun()

    with t_uzytk:
        szukaj = st.text_input("Szukaj użytkownika", placeholder="imię, nazwisko lub e-mail", key="adm_szukaj")
        widoczni = [u for u in users if not szukaj.strip()
                    or szukaj.strip().lower() in (u["name"] + u["email"]).lower()]
        if widoczni:
            du = pd.DataFrame(widoczni)
            st.dataframe(pd.DataFrame({
                "Imię i nazwisko": du["name"], "E-mail": du["email"], "Rejestracja": du["plate"].fillna(""),
                "Rola": du["role"].map(ROLE), "Aktywny": du["active"].map({1: "tak", 0: "nie"})}),
                hide_index=True, use_container_width=True)
        else:
            st.info("Brak użytkowników spełniających kryteria.", icon=":material/search_off:")
        st.subheader("Dodaj lub edytuj użytkownika")
        wybrany = st.selectbox("Użytkownik", [None] + users, key="adm_user",
                               format_func=lambda u: "Nowy użytkownik" if u is None else u["name"])
        role = list(ROLE)
        with st.form(f"form_user_{wybrany['id'] if wybrany else 'new'}", border=True):
            c1, c2 = st.columns(2)
            imie = c1.text_input("Imię i nazwisko", value=wybrany["name"] if wybrany else "")
            email = c2.text_input("E-mail", value=wybrany["email"] if wybrany else "")
            c3, c4, c5 = st.columns(3)
            rej = c3.text_input("Nr rejestracyjny", value=(wybrany["plate"] or "") if wybrany else "")
            pin = c4.text_input("PIN (4 cyfry)", value=wybrany["pin"] if wybrany else "1234",
                                max_chars=4, type="password")
            rola = c5.selectbox("Rola", role, format_func=ROLE.get,
                                index=role.index(wybrany["role"]) if wybrany else 0)
            aktywny = st.checkbox("Konto aktywne", value=bool(wybrany["active"]) if wybrany else True,
                                  help="Nieaktywny użytkownik nie może się zalogować.")
            if st.form_submit_button("Zapisz użytkownika", type="primary", icon=":material/save:"):
                ok, msg = db.upsert_user(imie.strip(), email.strip(), rej.strip().upper(), pin, rola,
                                         aktywny, wybrany["id"] if wybrany else None)
                flash(ok, msg)
                st.rerun()


# ---------------------------------------------------------------------------
# Start: logowanie lub nawigacja zalezna od roli
# ---------------------------------------------------------------------------
user = st.session_state.get("user")
if not user:
    login = st.navigation([st.Page(ekran_logowania, title="Logowanie", url_path="logowanie")],
                          position="hidden")
    login.run()
    st.stop()

moje_miejsce = db.get_owned_spot(user["id"])
sekcje = {"Parkowanie": [
    st.Page(strona_rezerwuj, title="Rezerwuj", icon=":material/event_available:",
            url_path="rezerwuj", default=True),
    st.Page(strona_moje_rezerwacje, title="Moje rezerwacje", icon=":material/list_alt:",
            url_path="moje-rezerwacje"),
    st.Page(strona_gosc, title="Gość", icon=":material/person_add:", url_path="gosc"),
]}
if moje_miejsce:
    sekcje["Parkowanie"].append(st.Page(strona_moje_miejsce, title="Moje miejsce stałe",
                                        icon=":material/key:", url_path="moje-miejsce"))
if user["role"] in ("reception", "admin"):
    sekcje["Recepcja"] = [st.Page(strona_recepcja, title="Lista na dziś", icon=":material/badge:",
                                  url_path="recepcja")]
zarzadzanie = [st.Page(strona_statystyki, title="Statystyki", icon=":material/monitoring:",
                       url_path="statystyki")]
if user["role"] == "admin":
    zarzadzanie.append(st.Page(strona_admin, title="Administracja",
                               icon=":material/admin_panel_settings:", url_path="administracja"))
sekcje["Zarządzanie"] = zarzadzanie

strona = st.navigation(sekcje)

with st.sidebar:
    st.markdown(f"**{user['name']}**")
    etykiety = [ROLE.get(user["role"], user["role"])]
    if moje_miejsce:
        etykiety.append(f"miejsce {moje_miejsce['code']}")
    st.caption(" · ".join(etykiety))
    if st.button("Wyloguj", icon=":material/logout:", use_container_width=True):
        st.session_state.clear()
        st.rerun()
    st.caption("ParkSpot · NordByte Solutions")

strona.run()
