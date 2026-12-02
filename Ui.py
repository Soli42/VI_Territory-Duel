"""
Borba za teritoriju (Territory Duel) - grafički interfejs (Tkinter).

Koristi logiku iz borba_za_teritoriju.py (mora biti u istom folderu).
Pokretanje:  python borba_za_teritoriju_ui.py

Tabla i paleta se crtaju na Canvas-u. Potez je klik na boju u paleti;
nedozvoljene boje su precrtane i ne reaguju na klik.

Funkcionalni stil: crtež se opisuje podacima (tuple-ovima oblika), koje čiste
funkcije vraćaju iz nepromenljivog stanja; jedino iscrtaj() dodiruje Canvas.
Klasa App samo drži trenutno stanje i povezuje događaje sa funkcijama.
"""
from __future__ import annotations

import tkinter as tk
from itertools import chain
from typing import Dict, Tuple

import borba_za_teritoriju as bz

PIKSELA_TABLE = 600
POZADINA = "#EEF2F7"
Crtez = Tuple


# ---------------------------------------------------------------------------
# Čiste funkcije: geometrija i tekstovi
# ---------------------------------------------------------------------------
def velicina_polja(n: int) -> int:
    return max(14, PIKSELA_TABLE // n)


def velicina_palete(n: int, k: int) -> int:
    return max(26, min(48, velicina_polja(n) * n // k))


def tekst_rezultata(stanje: bz.Stanje) -> str:
    a = len(bz.region(stanje, bz.Igrac.PRVI).polja)
    b = len(bz.region(stanje, bz.Igrac.DRUGI).polja)
    return f"P1 (crni ●): {a} polja     P2 (beli ○): {b} polja"


def tekst_statusa(stanje: bz.Stanje, upravljaci: Dict[bz.Igrac, str]) -> str:
    ko = "P1 (crni)" if stanje.na_potezu == bz.Igrac.PRVI else "P2 (beli)"
    vrsta = "čovek" if upravljaci[stanje.na_potezu] == bz.COVEK else "računar"
    return f"Na potezu: {ko}, {vrsta}"


def greska_podesavanja(n_tekst: str, k_tekst: str):
    """Vraća (n, k, poruka_greske); n i k su None ako unos nije ispravan."""
    n, gn = bz.procitaj_ceo_broj(n_tekst, bz.MIN_N, bz.MAX_N)
    k, gk = bz.procitaj_ceo_broj(k_tekst, bz.MIN_K, bz.MAX_K)
    poruke = " ".join(p for p in (f"N: {gn}" if gn else "", f"K: {gk}" if gk else "") if p)
    return n, k, poruke


# ---------------------------------------------------------------------------
# Čiste funkcije: opis crteža (podaci, ne pozivi Canvas-a)
#   ("pravougaonik", x1, y1, x2, y2, ispuna, ivica)
#   ("krug",         x1, y1, x2, y2, ispuna, ivica)
#   ("linija",       x1, y1, x2, y2, boja, debljina)
#   ("tekst",        x, y, tekst, boja, velicina, podebljano)
# ---------------------------------------------------------------------------
def crtez_polja(stanje: bz.Stanje, px: int, poz: bz.Poz) -> Tuple[Crtez, ...]:
    r, c = poz
    polje = bz.polje_na(stanje, poz)
    x, y = c * px, r * px
    boja = stanje.skup_boja.boje[polje.boja].heks
    pozadina = (("pravougaonik", x + 1, y + 1, x + px - 1, y + px - 1, boja, "white"),)

    start = bz.pocetni_igrac(stanje.n, poz)
    oznaka = start if start is not None else polje.vlasnik
    if oznaka == bz.Igrac.NIKO:
        return pozadina

    ispuna, ivica, slova = (("black", "white", "white") if oznaka == bz.Igrac.PRVI
                            else ("white", "black", "black"))
    radijus = px * (0.34 if start is not None else 0.16)
    cx, cy = x + px / 2, y + px / 2
    krug = (("krug", cx - radijus, cy - radijus, cx + radijus, cy + radijus, ispuna, ivica),)
    natpis = (("tekst", cx, cy, oznaka.ime, slova, max(7, px // 4), True),) \
        if start is not None and px >= 22 else ()
    return pozadina + krug + natpis


def crtezi_table(stanje: bz.Stanje) -> Tuple[Crtez, ...]:
    px = velicina_polja(stanje.n)
    return tuple(chain.from_iterable(crtez_polja(stanje, px, p)
                                     for p in bz.sve_pozicije(stanje.n)))


def crtez_boje_u_paleti(stanje: bz.Stanje, px: int, dozvoljene, boja: int) -> Tuple[Crtez, ...]:
    x = boja * px
    kvadrat = (("pravougaonik", x + 3, 2, x + px - 3, px - 2,
                stanje.skup_boja.boje[boja].heks, "#555555"),)
    precrtano = () if boja in dozvoljene else (
        ("linija", x + 8, 7, x + px - 8, px - 7, "#222222", 2),
        ("linija", x + 8, px - 7, x + px - 8, 7, "#222222", 2))
    broj = (("tekst", x + px / 2, px - 8, str(boja), "#222222", 8, False),)
    return kvadrat + precrtano + broj


def crtezi_palete(stanje: bz.Stanje, kraj: bool) -> Tuple[Crtez, ...]:
    px = velicina_palete(stanje.n, stanje.k)
    dozvoljene = frozenset() if kraj else frozenset(bz.dozvoljeni_potezi(stanje))
    return tuple(chain.from_iterable(crtez_boje_u_paleti(stanje, px, dozvoljene, b)
                                     for b in range(stanje.k)))


# ---------------------------------------------------------------------------
# Jedino mesto koje crta po Canvas-u
# ---------------------------------------------------------------------------
CRTACI = {
    "pravougaonik": lambda p, x1, y1, x2, y2, ispuna, ivica:
        p.create_rectangle(x1, y1, x2, y2, fill=ispuna, outline=ivica),
    "krug": lambda p, x1, y1, x2, y2, ispuna, ivica:
        p.create_oval(x1, y1, x2, y2, fill=ispuna, outline=ivica, width=1),
    "linija": lambda p, x1, y1, x2, y2, boja, debljina:
        p.create_line(x1, y1, x2, y2, fill=boja, width=debljina),
    "tekst": lambda p, x, y, tekst, boja, velicina, podebljano:
        p.create_text(x, y, text=tekst, fill=boja,
                      font=("Helvetica", velicina, "bold" if podebljano else "normal")),
}


def iscrtaj(platno: tk.Canvas, crtezi: Tuple[Crtez, ...]) -> None:
    platno.delete("all")
    for oblik, *argumenti in crtezi:
        CRTACI[oblik](platno, *argumenti)


# ---------------------------------------------------------------------------
# Aplikacija
# ---------------------------------------------------------------------------
class App:
    def __init__(self, koren: tk.Tk):
        self.koren = koren
        self.koren.title("Borba za teritoriju (Territory Duel)")
        self.koren.configure(bg=POZADINA)
        self.koren.resizable(False, False)
        self.stanje = None
        self.upravljaci = {}
        self.ishod = bz.NASTAVLJA_SE
        self.prikazi_podesavanja()

    def ocisti(self) -> None:
        for w in self.koren.winfo_children():
            w.destroy()

    # --- ekran za unos parametara -----------------------------------------
    def prikazi_podesavanja(self) -> None:
        self.ocisti()
        f = tk.Frame(self.koren, bg=POZADINA, padx=30, pady=25)
        f.pack()

        tk.Label(f, text="Borba za teritoriju", font=("Helvetica", 20, "bold"),
                 bg=POZADINA).grid(row=0, column=0, columnspan=2, pady=(0, 15))

        self.n_var = tk.StringVar(value="10")
        self.k_var = tk.StringVar(value="8")
        self.ko_prvi = tk.IntVar(value=1)       # 1 - čovek, 2 - računar
        self.koji_prvi = tk.IntVar(value=1)     # 1 - P1, 2 - P2

        tk.Label(f, text=f"Dimenzija table N ({bz.MIN_N}-{bz.MAX_N}):", bg=POZADINA).grid(
            row=1, column=0, sticky="w", pady=4)
        tk.Spinbox(f, from_=bz.MIN_N, to=bz.MAX_N, textvariable=self.n_var, width=6).grid(
            row=1, column=1, sticky="w")

        tk.Label(f, text=f"Broj boja K ({bz.MIN_K}-{bz.MAX_K}):", bg=POZADINA).grid(
            row=2, column=0, sticky="w", pady=4)
        tk.Spinbox(f, from_=bz.MIN_K, to=bz.MAX_K, textvariable=self.k_var, width=6).grid(
            row=2, column=1, sticky="w")

        tk.Label(f, text="Ko igra prvi:", bg=POZADINA).grid(
            row=3, column=0, sticky="w", pady=(10, 0))
        r = tk.Frame(f, bg=POZADINA)
        r.grid(row=3, column=1, sticky="w", pady=(10, 0))
        tk.Radiobutton(r, text="Čovek", variable=self.ko_prvi, value=1, bg=POZADINA).pack(side="left")
        tk.Radiobutton(r, text="Računar", variable=self.ko_prvi, value=2, bg=POZADINA).pack(side="left")

        tk.Label(f, text="Koji igrač igra prvi:", bg=POZADINA).grid(
            row=4, column=0, sticky="w", pady=4)
        r = tk.Frame(f, bg=POZADINA)
        r.grid(row=4, column=1, sticky="w")
        tk.Radiobutton(r, text="P1 (crni)", variable=self.koji_prvi, value=1, bg=POZADINA).pack(side="left")
        tk.Radiobutton(r, text="P2 (beli)", variable=self.koji_prvi, value=2, bg=POZADINA).pack(side="left")

        self.poruka_podesavanja = tk.Label(f, text="", fg="#B00020", bg=POZADINA)
        self.poruka_podesavanja.grid(row=5, column=0, columnspan=2, pady=(8, 0))

        tk.Button(f, text="Počni igru", width=18, command=self.pocni_igru).grid(
            row=6, column=0, columnspan=2, pady=(10, 0))

    def pocni_igru(self) -> None:
        n, k, poruka = greska_podesavanja(self.n_var.get(), self.k_var.get())
        if n is None or k is None:
            self.poruka_podesavanja.config(text=poruka)
            return
        prvi = bz.Igrac(self.koji_prvi.get())
        ko = bz.COVEK if self.ko_prvi.get() == 1 else bz.RACUNAR
        self.upravljaci = bz.napravi_upravljace(prvi, ko)
        self.stanje = bz.napravi_pocetno_stanje(n, k, prvi)
        self.ishod = bz.proveri_kraj_igre(self.stanje)
        self.napravi_ekran_igre()
        self.osvezi()

    # --- ekran igre ---------------------------------------------------------
    def napravi_ekran_igre(self) -> None:
        self.ocisti()
        n, k = self.stanje.n, self.stanje.k
        strana = velicina_polja(n) * n
        self.px_palete = velicina_palete(n, k)

        f = tk.Frame(self.koren, bg=POZADINA, padx=15, pady=12)
        f.pack()

        self.rezultat_lbl = tk.Label(f, text="", font=("Helvetica", 11), bg=POZADINA)
        self.rezultat_lbl.pack()
        self.status_lbl = tk.Label(f, text="", font=("Helvetica", 12, "bold"), bg=POZADINA)
        self.status_lbl.pack(pady=(2, 8))

        self.tabla_cv = tk.Canvas(f, width=strana, height=strana, bg="white", highlightthickness=0)
        self.tabla_cv.pack()

        self.paleta_cv = tk.Canvas(f, width=self.px_palete * k, height=self.px_palete + 4,
                                   bg=POZADINA, highlightthickness=0)
        self.paleta_cv.pack(pady=(10, 4))
        self.paleta_cv.bind("<Button-1>", self.kliknuta_paleta)

        tk.Button(f, text="Nova igra", command=self.prikazi_podesavanja).pack(pady=(6, 0))

    def osvezi(self) -> None:
        iscrtaj(self.tabla_cv, crtezi_table(self.stanje))
        iscrtaj(self.paleta_cv, crtezi_palete(self.stanje, self.ishod.kraj))
        self.postavi_status(bz.tekst_ishoda(self.ishod) if self.ishod.kraj
                            else tekst_statusa(self.stanje, self.upravljaci))

    def postavi_status(self, tekst: str) -> None:
        self.rezultat_lbl.config(text=tekst_rezultata(self.stanje))
        self.status_lbl.config(text=tekst)

    # --- unos poteza --------------------------------------------------------
    def kliknuta_paleta(self, dogadjaj) -> None:
        s = self.stanje
        if self.ishod.kraj:
            return
        if self.upravljaci[s.na_potezu] != bz.COVEK:
            self.postavi_status("Na potezu je računar.")
            return
        boja = dogadjaj.x // self.px_palete
        if not 0 <= boja < s.k:
            return
        if not bz.ispravan_potez(s, boja):
            self.postavi_status(f"Boja {boja} nije dozvoljena (ne povećava region).")
            return
        self.postavi_status(f"Ispravan potez: {bz.opis_poteza(s, boja)}.")


if __name__ == "__main__":
    koren = tk.Tk()
    App(koren)
    koren.mainloop()
