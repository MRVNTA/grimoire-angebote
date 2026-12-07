"""
Angebots-Scraper Aldi Nord (Schritt 3, docs/03 „Angebots-Scraper“).

Spielregeln: nur die öffentliche Seite https://www.aldi-nord.de/angebote.html, robots.txt wird vor jedem
Abruf geprüft, eine Anfrage pro Lauf, keine Logins/Zertifikate/Captchas. Gespeichert werden nur Name,
Marke, Packung, Preis und Gültigkeit der Artikel, die zu Grimoire-Zutaten passen.

Aufruf:  python scraper/aldi_nord.py [--datei gespeicherte.html] [--ausgabe pfad/angebote.json]
Ohne Fremdpakete (nur Python-Standardbibliothek), damit es überall läuft (PC, GitHub Actions).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
import urllib.robotparser
from datetime import datetime, timedelta, timezone
from pathlib import Path

from zuordnung import zutat_fuer

SEITE = "https://www.aldi-nord.de/angebote.html"
ROBOTS = "https://www.aldi-nord.de/robots.txt"
KENNUNG = "Grimoire (private Einkaufs-App; 1 Abruf pro Woche)"
MARKT = "Aldi Nord"
FORMAT = 1

try:
    from zoneinfo import ZoneInfo
    BERLIN = ZoneInfo("Europe/Berlin")
except Exception:  # Windows ohne tzdata: Winterzeit reicht für Datumsangaben
    BERLIN = timezone(timedelta(hours=1))

def erlaubt_laut_robots(url: str) -> bool:
    rp = urllib.robotparser.RobotFileParser()
    req = urllib.request.Request(ROBOTS, headers={"User-Agent": KENNUNG})
    with urllib.request.urlopen(req, timeout=20) as r:
        rp.parse(r.read().decode("utf-8", "replace").splitlines())
    return rp.can_fetch(KENNUNG, url)


def seite_laden() -> str:
    req = urllib.request.Request(SEITE, headers={"User-Agent": KENNUNG, "Accept-Language": "de"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def artikel_aus_html(html: str) -> list[dict]:
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("Keine Angebotsdaten auf der Seite gefunden (Aufbau geändert?)")
    artikel: list[dict] = []

    def suche(o):
        if isinstance(o, str) and o[:1] in "{[" and "currentPrice" in o:
            try:
                suche(json.loads(o))
            except ValueError:
                pass
        elif isinstance(o, dict):
            if "currentPrice" in o and "name" in o:
                artikel.append(o)
            else:
                for v in o.values():
                    suche(v)
        elif isinstance(o, list):
            for v in o:
                suche(v)

    suche(json.loads(m.group(1)))
    # gleiche Artikel kommen mehrfach vor (z. B. in mehreren Rubriken)
    eindeutig = {}
    for a in artikel:
        eindeutig[(a.get("objectID") or a["name"], a["currentPrice"].get("validFrom"))] = a
    return list(eindeutig.values())


def datum(ts) -> str | None:
    return datetime.fromtimestamp(int(ts), BERLIN).date().isoformat() if ts else None


def euro(wert) -> str:
    return f"{wert:.2f}".replace(".", ",") + " €"


def angebote(artikel: list[dict]) -> list[dict]:
    ergebnis = []
    for a in artikel:
        name = " ".join(a["name"].split())
        zutat = zutat_fuer(name, a.get("salesUnit") or "")
        if not zutat or not a.get("isAvailable", True):
            continue
        p = a["currentPrice"]
        if p.get("priceValue") is None:
            continue
        grund = (p.get("basePrice") or [{}])[0]
        ergebnis.append({
            "markt": MARKT,
            "zutatId": zutat,
            "name": name,
            "marke": a.get("brandName"),
            "menge": a.get("salesUnit"),
            "preisCent": round(p["priceValue"] * 100),
            "grundpreis": f"{euro(grund['basePriceValue'])}/{grund['basePriceScale']}" if grund.get("basePriceValue") else None,
            "gueltigVon": datum(p.get("validFrom")),
            "gueltigBis": datum(p.get("validUntil")),
        })
    return sorted(ergebnis, key=lambda e: (e["gueltigVon"] or "", e["zutatId"], e["preisCent"]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datei", help="gespeicherte HTML-Seite statt Abruf (zum Testen)")
    ap.add_argument("--ausgabe", default=str(Path(__file__).parent / "ausgabe" / "aldi_nord.json"))
    args = ap.parse_args()

    if args.datei:
        html = Path(args.datei).read_text(encoding="utf-8")
    else:
        if not erlaubt_laut_robots(SEITE):
            print("robots.txt erlaubt den Abruf nicht – Abbruch.", file=sys.stderr)
            return 2
        html = seite_laden()

    artikel = artikel_aus_html(html)
    if len(artikel) < 20:
        print(f"Nur {len(artikel)} Artikel gefunden – Seite vermutlich umgebaut. Abbruch.", file=sys.stderr)
        return 3
    liste = angebote(artikel)
    daten = {
        "format": FORMAT,
        "abgerufen": datetime.now(BERLIN).replace(microsecond=0).isoformat(),
        "quelle": SEITE,
        "artikelGesamt": len(artikel),
        "angebote": liste,
    }
    ziel = Path(args.ausgabe)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(artikel)} Artikel gelesen, {len(liste)} passen zu Grimoire-Zutaten → {ziel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
