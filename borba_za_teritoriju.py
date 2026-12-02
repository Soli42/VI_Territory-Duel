"""
Borba za teritoriju (Territory Duel) - logika igre i konzolni interfejs.

Domen je modelovan nepromenljivim klasama (Boja, SkupBoja, Igrac, Polje, Region,
Tabla, Stanje), a sva logika je u cistim funkcijama bez propratnih efekata.
Unos/ispis je odvojen u odeljak "Ivica programa".

Reprezentacija:
  * Polje cuva indeks boje u skupu boja i vlasnika (Igrac.NIKO / PRVI / DRUGI),
    isto kao u JSON formatu iz specifikacije: [boja, vlasnik].
  * Region se izvodi iz table (funkcija region), a ne cuva se posebno.

Odluke gde zadatak nije precizan:
  1. Pocetna polja imaju razlicite boje (boja DRUGOG se pomera za +1 mod K
     ako se poklapa sa bojom PRVOG).
  2. Ako igrac nema dozvoljen potez, a regioni su jednaki -> nereseno.

Pokretanje konzolne verzije:  python borba_za_teritoriju.py
Grafickog interfejs:          python borba_za_teritoriju_ui.py
"""
from __future__ import annotations

import os
import random
import sys
from dataclasses import dataclass
from enum import IntEnum
from typing import Callable, Dict, FrozenSet, Iterable, NamedTuple, Optional, Tuple

MIN_N, MAX_N = 2, 30
MIN_K, MAX_K = 2, 15
SMEROVI = ((1, 0), (-1, 0), (0, 1), (0, -1))     # samo horizontalno / vertikalno
COVEK, RACUNAR = "covek", "racunar"

Poz = Tuple[int, int]


# ---------------------------------------------------------------------------
# Domen
# ---------------------------------------------------------------------------
class Igrac(IntEnum):
    NIKO = 0      # neutralno polje / nereseno
    PRVI = 1      # P1 (crni), gore-levo
    DRUGI = 2     # P2 (beli), dole-desno

    @property
    def ime(self) -> str:
        return {0: "niko", 1: "P1", 2: "P2"}[self.value]


def protivnik(igrac: Igrac) -> Igrac:
    return Igrac.DRUGI if igrac == Igrac.PRVI else Igrac.PRVI


class Boja(NamedTuple):
    r: int
    g: int
    b: int

    @staticmethod
    def iz_heksa(heks: str) -> "Boja":
        h = heks.lstrip("#")
        return Boja(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

    @property
    def heks(self) -> str:
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}"

    @property
    def svetla(self) -> bool:
        return 0.299 * self.r + 0.587 * self.g + 0.114 * self.b > 140


SVE_BOJE: Tuple[Boja, ...] = tuple(Boja.iz_heksa(h) for h in (
    "#E96F50", "#F4CA58", "#A7D36A", "#9671C4", "#F59E4B",
    "#3FB8C5", "#4C78C7", "#D96AA7", "#2E8B57", "#8B4513",
    "#808080", "#7B1E3A", "#1B2A49", "#E0E0E0", "#6B8E23"))


@dataclass(frozen=True)
class SkupBoja:
    boje: Tuple[Boja, ...]

    @property
    def k(self) -> int:
        return len(self.boje)


def napravi_skup_boja(k: int) -> SkupBoja:
    if not MIN_K <= k <= MAX_K:
        raise ValueError(f"Broj razlicitih boja mora biti iz skupa [{MIN_K},{MAX_K}]")
    return SkupBoja(SVE_BOJE[:k])


class Polje(NamedTuple):
    boja: int          # indeks u SkupBoja
    vlasnik: Igrac     # Igrac.NIKO = neosvojeno


class Region(NamedTuple):
    vlasnik: Igrac
    polja: FrozenSet[Poz]
    boja: Optional[int]


@dataclass(frozen=True)
class Tabla:
    n: int
    polja: Tuple[Tuple[Polje, ...], ...]


@dataclass(frozen=True)
class Stanje:
    tabla: Tabla
    skup_boja: SkupBoja
    na_potezu: Igrac

    @property
    def n(self) -> int:
        return self.tabla.n

    @property
    def k(self) -> int:
        return self.skup_boja.k


class Ishod(NamedTuple):
    kraj: bool
    pobednik: Igrac
    razlog: str


@dataclass(frozen=True)
class Podesavanja:
    n: int
    k: int
    prvi_na_potezu: Igrac
    upravljaci: Dict[Igrac, str]      # {PRVI: COVEK/RACUNAR, DRUGI: ...}


NASTAVLJA_SE = Ishod(False, Igrac.NIKO, "")


# ---------------------------------------------------------------------------
# Pomocne funkcije
# ---------------------------------------------------------------------------
def dok_ne(gotovo: Callable, korak: Callable, x):
    """Primenjuje 'korak' dok 'gotovo' ne postane tacno (fiksna tacka)."""
    while not gotovo(x):
        x = korak(x)
    return x


def pocetna_poz(n: int, igrac: Igrac) -> Poz:
    return (0, 0) if igrac == Igrac.PRVI else (n - 1, n - 1)


def pocetni_igrac(n: int, poz: Poz) -> Optional[Igrac]:
    """Igrac cije je ovo pocetno polje (ili None)."""
    return next((i for i in (Igrac.PRVI, Igrac.DRUGI) if poz == pocetna_poz(n, i)), None)


def sve_pozicije(n: int) -> Tuple[Poz, ...]:
    return tuple((r, c) for r in range(n) for c in range(n))


def susedi(n: int, poz: Poz) -> Tuple[Poz, ...]:
    r, c = poz
    return tuple((r + dr, c + dc) for dr, dc in SMEROVI
                 if 0 <= r + dr < n and 0 <= c + dc < n)


def polje_na(stanje: Stanje, poz: Poz) -> Polje:
    return stanje.tabla.polja[poz[0]][poz[1]]


def polja_na(stanje: Stanje, pozicije: Iterable[Poz]) -> Tuple[Polje, ...]:
    return tuple(polje_na(stanje, p) for p in pozicije)


# ---------------------------------------------------------------------------
# Regioni
# ---------------------------------------------------------------------------
def region(stanje: Stanje, igrac: Igrac) -> Region:
    poz = frozenset(p for p in sve_pozicije(stanje.n)
                    if polje_na(stanje, p).vlasnik == igrac)
    boja = next((polje_na(stanje, p).boja for p in poz), None)
    return Region(igrac, poz, boja)


def granica(stanje: Stanje, polja: FrozenSet[Poz]) -> FrozenSet[Poz]:
    """Polja van 'polja' koja su susedna nekom polju iz 'polja'."""
    return frozenset(q for p in polja for q in susedi(stanje.n, p)) - polja


def dodiruju_se(stanje: Stanje, igrac: Igrac) -> bool:
    ivica = granica(stanje, region(stanje, igrac).polja)
    return any(p.vlasnik == protivnik(igrac) for p in polja_na(stanje, ivica))


def osvojena_polja(stanje: Stanje, igrac: Igrac, boja: int) -> FrozenSet[Poz]:
    """Neutralna polja koja igrac osvaja izborom boje: sva neutralna polja te boje
    povezana (preko polja te boje) sa njegovim regionom."""
    def meta(p: Poz) -> bool:
        polje = polje_na(stanje, p)
        return polje.vlasnik == Igrac.NIKO and polje.boja == boja

    seme = frozenset(p for p in granica(stanje, region(stanje, igrac).polja) if meta(p))

    def korak(par):
        videno, front = par
        novo = frozenset(q for p in front for q in susedi(stanje.n, p)
                         if q not in videno and meta(q))
        return videno | novo, novo

    videno, _ = dok_ne(lambda par: not par[1], korak, (seme, seme))
    return videno


def moze_da_preuzme(stanje: Stanje, igrac: Igrac, boja: int) -> bool:
    return (dodiruju_se(stanje, igrac)
            and region(stanje, protivnik(igrac)).boja == boja)


# ---------------------------------------------------------------------------
# Dozvoljeni potezi (jedan prolaz po granici regiona)
# ---------------------------------------------------------------------------
def dozvoljeni_potezi(stanje: Stanje, igrac: Optional[Igrac] = None) -> Tuple[int, ...]:
    igrac = stanje.na_potezu if igrac is None else igrac
    ivica = polja_na(stanje, granica(stanje, region(stanje, igrac).polja))
    neutralne = {p.boja for p in ivica if p.vlasnik == Igrac.NIKO}
    dodir = any(p.vlasnik == protivnik(igrac) for p in ivica)
    preuzimanje = {region(stanje, protivnik(igrac)).boja} if dodir else set()
    return tuple(sorted(neutralne | (preuzimanje - {None})))


def ispravan_potez(stanje: Stanje, boja, igrac: Optional[Igrac] = None) -> bool:
    return (isinstance(boja, int) and 0 <= boja < stanje.k
            and boja in dozvoljeni_potezi(stanje, igrac))


def opis_poteza(stanje: Stanje, boja: int) -> str:
    if moze_da_preuzme(stanje, stanje.na_potezu, boja):
        return f"boja {boja} (preuzimanje protivnickog regiona)"
    return f"boja {boja} (+{len(osvojena_polja(stanje, stanje.na_potezu, boja))} novih polja)"


# ---------------------------------------------------------------------------
# Kraj igre
# ---------------------------------------------------------------------------
def proveri_kraj_igre(stanje: Stanje) -> Ishod:
    a, b = len(region(stanje, Igrac.PRVI).polja), len(region(stanje, Igrac.DRUGI).polja)
    if a == 0:
        return Ishod(True, Igrac.DRUGI, "P2 je preuzeo sva polja protivnika.")
    if b == 0:
        return Ishod(True, Igrac.PRVI, "P1 je preuzeo sva polja protivnika.")
    if not dozvoljeni_potezi(stanje):
        pobednik = (Igrac.PRVI if a > b else Igrac.DRUGI if b > a else Igrac.NIKO)
        return Ishod(True, pobednik,
                     f"{stanje.na_potezu.ime} nema dozvoljen potez; regioni {a} : {b}.")
    return NASTAVLJA_SE


def tekst_ishoda(ishod: Ishod) -> str:
    naslov = {Igrac.PRVI: "Pobednik: P1 (crni)",
              Igrac.DRUGI: "Pobednik: P2 (beli)",
              Igrac.NIKO: "Nerešeno!"}[ishod.pobednik]
    return f"{naslov}\n{ishod.razlog}"


# ---------------------------------------------------------------------------
# Kreiranje stanja
# ---------------------------------------------------------------------------
def napravi_pocetno_stanje(n: int, k: int, prvi: Igrac = Igrac.PRVI,
                           rng: random.Random = random) -> Stanje:
    if not MIN_N <= n <= MAX_N:
        raise ValueError(f"N mora biti u opsegu {MIN_N}-{MAX_N}")
    skup = napravi_skup_boja(k)

    boje = tuple(tuple(rng.randrange(k) for _ in range(n)) for _ in range(n))
    p1, p2 = pocetna_poz(n, Igrac.PRVI), pocetna_poz(n, Igrac.DRUGI)
    boja_p2 = boje[p2[0]][p2[1]]
    if boja_p2 == boje[p1[0]][p1[1]]:
        boja_p2 = (boja_p2 + 1) % k                       # odluka 1

    def vlasnik(poz: Poz) -> Igrac:
        return Igrac.PRVI if poz == p1 else Igrac.DRUGI if poz == p2 else Igrac.NIKO

    def boja(poz: Poz) -> int:
        return boja_p2 if poz == p2 else boje[poz[0]][poz[1]]

    polja = tuple(tuple(Polje(boja((r, c)), vlasnik((r, c))) for c in range(n))
                  for r in range(n))
    return Stanje(Tabla(n, polja), skup, prvi)


def napravi_upravljace(prvi: Igrac, ko_je_prvi: str) -> Dict[Igrac, str]:
    drugi = RACUNAR if ko_je_prvi == COVEK else COVEK
    return {prvi: ko_je_prvi, protivnik(prvi): drugi}


# ---------------------------------------------------------------------------
# Provera unosa (cisto: vraca (vrednost, poruka_greske))
# ---------------------------------------------------------------------------
def procitaj_ceo_broj(tekst: str, donja: int, gornja: int) -> Tuple[Optional[int], str]:
    try:
        v = int(tekst.strip())
    except ValueError:
        return None, "Unesite ceo broj."
    if not donja <= v <= gornja:
        return None, f"Vrednost mora biti u opsegu {donja}-{gornja}."
    return v, ""


def proveri_unos_poteza(stanje: Stanje, tekst: str) -> Tuple[Optional[int], str]:
    boja, greska = procitaj_ceo_broj(tekst, 0, stanje.k - 1)
    if boja is None:
        return None, greska
    if boja not in dozvoljeni_potezi(stanje):
        return None, "Ta boja ne povecava region (nedozvoljen potez)."
    return boja, ""


# ---------------------------------------------------------------------------
# Tekstualni prikaz (ciste funkcije koje vracaju tekst)
# ---------------------------------------------------------------------------
RESET = "\033[0m"


def _pozadina(b: Boja) -> str:
    return f"\033[48;2;{b.r};{b.g};{b.b}m"


def _slova(b: Boja) -> str:
    return "\033[30m" if b.svetla else "\033[97m"


def _oboji(tekst: str, b: Boja, fg: str, u_boji: bool) -> str:
    return f"{_pozadina(b)}{fg}{tekst}{RESET}" if u_boji else tekst


def tekst_polja(stanje: Stanje, poz: Poz, u_boji: bool) -> str:
    polje = polje_na(stanje, poz)
    boja = stanje.skup_boja.boje[polje.boja]
    start = pocetni_igrac(stanje.n, poz)
    if start == Igrac.PRVI:
        t, fg = "P1", "\033[30;1m"
    elif start == Igrac.DRUGI:
        t, fg = "P2", "\033[97;1m"
    elif polje.vlasnik == Igrac.PRVI:
        t, fg = f"{polje.boja}●", "\033[30;1m"
    elif polje.vlasnik == Igrac.DRUGI:
        t, fg = f"{polje.boja}○", "\033[97;1m"
    else:
        t, fg = str(polje.boja), _slova(boja)
    return _oboji(f"{t:^4}", boja, fg, u_boji)


def tekst_palete(stanje: Stanje, u_boji: bool) -> str:
    dozvoljene = set(dozvoljeni_potezi(stanje))

    def stavka(i: int) -> str:
        b = stanje.skup_boja.boje[i]
        return _oboji(f" {i}{' ' if i in dozvoljene else 'X'}", b, _slova(b), u_boji)

    return "Paleta: " + " ".join(map(stavka, range(stanje.k))) + "   (X = nedozvoljena boja)"


def tekst_stanja(stanje: Stanje, u_boji: bool = True, prikazi_poteze: bool = True) -> str:
    zaglavlje = "    " + "".join(f"{c:^4}" for c in range(stanje.n))
    redovi = (f"{r:>3} " + "".join(tekst_polja(stanje, (r, c), u_boji)
                                   for c in range(stanje.n))
              for r in range(stanje.n))
    r1, r2 = region(stanje, Igrac.PRVI), region(stanje, Igrac.DRUGI)
    status = (f"Region P1 (●): {len(r1.polja)} polja, boja {r1.boja}   |   "
              f"Region P2 (○): {len(r2.polja)} polja, boja {r2.boja}")
    podnozje = (tekst_palete(stanje, u_boji),
                f"Na potezu: {stanje.na_potezu.ime}") if prikazi_poteze else ()
    return "\n".join(("", zaglavlje, *redovi, "", status, *podnozje, ""))


def podrzava_boje(tok=sys.stdout, okruzenje=os.environ) -> bool:
    return (hasattr(tok, "isatty") and tok.isatty()
            and "NO_COLOR" not in okruzenje and okruzenje.get("TERM") != "dumb")


# ---------------------------------------------------------------------------
# Ivica programa (jedino mesto sa unosom/ispisom)
# ---------------------------------------------------------------------------
def pitaj(poruka: str, obrada: Callable, unos=input, ispis=print):
    vrednost, greska = obrada(unos(poruka))
    while vrednost is None:
        ispis("  " + greska)
        vrednost, greska = obrada(unos(poruka))
    return vrednost


def unesi_podesavanja(unos=input, ispis=print) -> Podesavanja:
    u_opsegu = lambda a, b: (lambda t: procitaj_ceo_broj(t, a, b))
    n = pitaj(f"Dimenzija table N ({MIN_N}-{MAX_N}): ", u_opsegu(MIN_N, MAX_N), unos, ispis)
    k = pitaj(f"Broj boja K ({MIN_K}-{MAX_K}): ", u_opsegu(MIN_K, MAX_K), unos, ispis)
    ko = pitaj("Ko igra prvi? (1 - covek, 2 - racunar): ", u_opsegu(1, 2), unos, ispis)
    koji = pitaj("Koji igrac igra prvi? (1 - P1, 2 - P2): ", u_opsegu(1, 2), unos, ispis)
    prvi = Igrac(koji)
    return Podesavanja(n, k, prvi, napravi_upravljace(prvi, COVEK if ko == 1 else RACUNAR))


def unesi_potez(stanje: Stanje, unos=input, ispis=print) -> int:
    poruka = f"Izaberite boju {list(dozvoljeni_potezi(stanje))}: "
    return pitaj(poruka, lambda t: proveri_unos_poteza(stanje, t), unos, ispis)


def prikazi(stanje: Stanje) -> None:
    print(tekst_stanja(stanje, u_boji=podrzava_boje()))


def main() -> None:
    os.system("")                       # ANSI sekvence na Windows terminalu
    pod = unesi_podesavanja()
    stanje = napravi_pocetno_stanje(pod.n, pod.k, pod.prvi_na_potezu)
    print(f"\nP1: {pod.upravljaci[Igrac.PRVI]}, P2: {pod.upravljaci[Igrac.DRUGI]}")
    prikazi(stanje)

    ishod = proveri_kraj_igre(stanje)
    if ishod.kraj:
        print(tekst_ishoda(ishod))
    elif pod.upravljaci[stanje.na_potezu] == COVEK:
        print(f"\nIspravan potez: {opis_poteza(stanje, unesi_potez(stanje))}.")
    else:
        print("\nNa potezu je racunar.")


if __name__ == "__main__":
    main()