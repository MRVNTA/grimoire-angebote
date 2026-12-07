"""
Angebots-Scraper Kaufland (eine Filiale) – docs/03 „Angebots-Scraper“.

Die Filialnummer (z. B. „DE1234“) kommt aus der Umgebungsvariable KAUFLAND_FILIALE (bei GitHub als Secret),
damit sie nicht im öffentlichen Code steht.

Spielregeln: nur die öffentliche Seite https://filiale.kaufland.de/angebote/uebersicht.html, robots.txt wird vor
jedem Abruf geprüft (Detailseiten sind dort gesperrt und werden nie geladen), eine Anfrage pro Lauf, keine Logins.
Die Filiale wird wie im Browser über das Cookie „x-aem-variant“ gewählt. Gespeichert werden nur Name, Packung,
Preis und Gültigkeit der Artikel, die zu Grimoire-Zutaten passen. Die Seite enthält diese und nächste Woche.

Aufruf:  python scraper/kaufland.py [--datei gespeicherte.html] [--ausgabe pfad.json]
"""
from __future__ import annotations

import argparse
import os
import html as htmllib
import json
import sys
import urllib.request
import urllib.robotparser
from datetime import datetime, timedelta, timezone
from pathlib import Path

from zuordnung import zutat_fuer

SEITE = "https://filiale.kaufland.de/angebote/uebersicht.html"
ROBOTS = "https://filiale.kaufland.de/robots.txt"
FILIALE = os.environ.get("KAUFLAND_FILIALE", "").strip()
KENNUNG = "Grimoire (private Einkaufs-App; 1 Abruf pro Woche)"
MARKT = "Kaufland"
FORMAT = 1

try:
    from zoneinfo import ZoneInfo
    BERLIN = ZoneInfo("Europe/Berlin")
except Exception:
    BERLIN = timezone(timedelta(hours=1))


def erlaubt_laut_robots(url: str) -> bool:
    rp = urllib.robotparser.RobotFileParser()
    req = urllib.request.Request(ROBOTS, headers={"User-Agent": KENNUNG})
    with urllib.request.urlopen(req, timeout=20) as r:
        rp.parse(r.read().decode("utf-8", "replace").splitlines())
    return rp.can_fetch(KENNUNG, url)


def seite_laden() -> str:
    req = urllib.request.Request(SEITE, headers={
        "User-Agent": KENNUNG, "Accept-Language": "de", "Cookie": f"x-aem-variant={FILIALE}",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def angebotsdaten(html: str) -> dict:
    """Die Seite legt die Angebote als JSON in window.SSR[…] = {"component":"OfferTemplate", …} ab."""
    i = html.find("window.SSR[")
    while i >= 0:
        j = html.find("</script>", i)
        teil = html[i:j]
        if '"OfferTemplate"' in teil:
            return json.loads(teil[teil.find("= {") + 2:].strip().rstrip(";"))["props"]["offerData"]
        i = html.find("window.SSR[", j)
    raise ValueError("Keine Angebotsdaten auf der Seite gefunden (Aufbau geändert?)")


def text(*teile) -> str:
    roh = " ".join(t for t in teile if t)
    return " ".join(htmllib.unescape(roh).replace(" ", " ").split())


def cent(wert) -> int | None:
    if wert in (None, ""):
        return None
    return round(float(str(wert).rstrip("*").replace(",", ".")) * 100)


def artikel(daten: dict) -> list[dict]:
    """Alle Angebote, jedes nur einmal (sie stehen oft in mehreren Rubriken)."""
    eindeutig: dict[str, dict] = {}
    for zyklus in daten.get("cycles", []):
        for rubrik in zyklus.get("categories", []):
            for o in rubrik.get("offers", []):
                eindeutig.setdefault(o["offerId"], o)
    return list(eindeutig.values())


def angebote(liste: list[dict]) -> list[dict]:
    ergebnis = []
    for o in liste:
        name = text(o.get("title"), o.get("subtitle"))
        menge = text(o.get("unit")).removeprefix("je ").strip()
        zutat = zutat_fuer(name, menge)
        if not zutat or o.get("price") is None:
            continue
        hinweise = []
        if o.get("bbyMessage"):
            hinweise.append(text(*o["bbyMessage"]) if isinstance(o["bbyMessage"], list) else text(o["bbyMessage"]))
        grund = text(o.get("formattedBasePrice") or o.get("basePrice")).strip("()") or None
        ergebnis.append({
            "markt": MARKT,
            "zutatId": zutat,
            "name": name,
            "marke": None,
            "menge": menge or None,
            "preisCent": cent(o["price"]),
            # Preis nur mit Kaufland Card – getrennt, damit die App ehrlich den normalen Preis zeigen kann
            "kartenpreisCent": cent(o.get("loyaltyFormattedPrice")),
            "grundpreis": grund.replace(".", ",") + " €" if grund else None,
            "hinweis": " · ".join(hinweise) or None,
            "gueltigVon": o.get("salesFrom"),
            "gueltigBis": o.get("salesTo"),
        })
    return sorted(ergebnis, key=lambda e: (e["gueltigVon"] or "", e["zutatId"], e["preisCent"]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datei", help="gespeicherte HTML-Seite statt Abruf (zum Testen)")
    ap.add_argument("--ausgabe", default=str(Path(__file__).parent / "ausgabe" / "kaufland.json"))
    args = ap.parse_args()

    if args.datei:
        html = Path(args.datei).read_text(encoding="utf-8")
    else:
        if not FILIALE:
            print("KAUFLAND_FILIALE ist nicht gesetzt – Abbruch.", file=sys.stderr)
            return 4
        if not erlaubt_laut_robots(SEITE):
            print("robots.txt erlaubt den Abruf nicht – Abbruch.", file=sys.stderr)
            return 2
        html = seite_laden()

    alle = artikel(angebotsdaten(html))
    if len(alle) < 20:
        print(f"Nur {len(alle)} Artikel gefunden – Seite vermutlich umgebaut. Abbruch.", file=sys.stderr)
        return 3
    liste = angebote(alle)
    daten = {
        "format": FORMAT,
        "abgerufen": datetime.now(BERLIN).replace(microsecond=0).isoformat(),
        "quelle": SEITE,
        "artikelGesamt": len(alle),
        "angebote": liste,
    }
    ziel = Path(args.ausgabe)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(alle)} Artikel gelesen, {len(liste)} passen zu Grimoire-Zutaten → {ziel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
