"""ParkSpot - strona Statystyki (dla zarzadu i office managera).

Autor: Osoba 3
Funkcja strona_statystyki() jest wywolywana z app.py.
"""
from datetime import date, timedelta

import streamlit as st

import db

KOSZT_MIEJSCA = 400  # zl netto / miesiac (umowa najmu NordByte)
DNI_PELNE = ["Poniedziałek", "Wtorek", "Środa", "Czwartek", "Piątek"]


def strona_statystyki():
    st.title("Statystyki wykorzystania parkingu")
    st.caption("Obłożenie liczone dla dni roboczych. Zajęte = rezerwacje + miejsca stałe, których właściciel nie zwolnił.")
    dzis = date.today()
    zakres = st.segmented_control("Zakres", ["Ostatnie 2 tygodnie", "Ostatnie 4 tygodnie", "Własny zakres"],
                                  default="Ostatnie 4 tygodnie", key="st_zakres") or "Ostatnie 4 tygodnie"
    if zakres == "Własny zakres":
        w = st.date_input("Od – do", value=(dzis - timedelta(days=28), dzis - timedelta(days=1)),
                          max_value=dzis + timedelta(days=14), format="YYYY-MM-DD")
        if not isinstance(w, tuple) or len(w) != 2:
            st.info("Wybierz datę początkową i końcową.", icon=":material/info:")
            return
        od, do = w
    else:
        od = dzis - timedelta(days=14 if "2" in zakres else 28)
        do = dzis - timedelta(days=1)

    df = db.get_occupancy(od, do)
    if df.empty:
        st.warning("Brak dni roboczych w wybranym zakresie.", icon=":material/info:")
        return
    df["wolne"] = df["total"] - df["reserved"]
    df["dzien"] = df["date"].apply(lambda d: d.weekday())
    total = int(df["total"].iloc[0])
    srednie = df["percent"].mean()
    po_dniach = df.groupby("dzien")["percent"].mean()
    puste = df["wolne"].mean()
    szczyt = int(df["reserved"].max())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Średnie obłożenie", f"{srednie:.0f}%", border=True)
    c2.metric("Najbardziej obłożony dzień", DNI_PELNE[int(po_dniach.idxmax())], border=True)
    c3.metric("Puste miejsca dziennie", f"{puste:.1f} z {total}", border=True)
    c4.metric("Koszt pustych miejsc / mies.", f"{puste * KOSZT_MIEJSCA:,.0f} zł".replace(",", " "), border=True,
              help=f"Średnia liczba pustych miejsc × {KOSZT_MIEJSCA} zł netto za miejsce miesięcznie.")

    g1, g2 = st.columns([3, 2])
    with g1:
        st.subheader("Obłożenie w czasie (%)")
        st.line_chart(df.set_index("date")["percent"], color="#0F766E", y_label="%", x_label="Dzień")
    with g2:
        st.subheader("Według dnia tygodnia (%)")
        tab = po_dniach.rename(index=lambda i: DNI_PELNE[int(i)]).reset_index()
        tab.columns = ["Dzień", "Obłożenie %"]
        tab["nr"] = range(len(tab))
        st.bar_chart(tab, x="Dzień", y="Obłożenie %", color="#0F766E", horizontal=True, sort="nr")

    bez_ryzyka = max(total - szczyt, 0)
    najlzejsze = DNI_PELNE[int(po_dniach.idxmin())].lower()
    if bez_ryzyka == 0:
        st.info(f"W wybranym okresie były dni pełnego obłożenia ({szczyt} z {total} miejsc), więc nie ma podstaw do "
                f"ograniczania liczby miejsc. Do poprawy zostaje rozłożenie rezerwacji na dni o niskim obłożeniu "
                f"(najluźniej: {najlzejsze}, średnio {po_dniach.min():.0f}%).", icon=":material/lightbulb:")
    else:
        st.info(f"W wybranym okresie jednego dnia zajętych było najwyżej **{szczyt}** z {total} miejsc, czyli "
                f"{bez_ryzyka} miejsc nigdy nie było potrzebnych (ok. {bez_ryzyka * KOSZT_MIEJSCA:,.0f} zł netto "
                f"miesięcznie). To szacunek z krótkiego okresu: decyzję o najmie warto oprzeć na dłuższych danych "
                f"i zapasie na gości.".replace(",", " "), icon=":material/lightbulb:")
    with st.expander("Dane szczegółowe"):
        st.dataframe(df[["date", "reserved", "wolne", "total", "percent"]].rename(columns={
            "date": "Data", "reserved": "Zajęte", "wolne": "Wolne", "total": "Wszystkie",
            "percent": "Obłożenie %"}), hide_index=True, use_container_width=True)
