"""
Alle Märkte abrufen und zu einer Datei angebote.json zusammenfassen (die App lädt genau diese Datei).

Fällt ein Markt aus (Seite umgebaut, gesperrt …), bleiben seine Angebote aus der letzten angebote.json drin,
solange sie noch gültig sind, und der Markt steht in „maerkte“ mit ok=false. Abgelaufene Angebote fliegen raus.

Aufruf:  python alle.py [--ausgabe angebote.json]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

import aldi_nord

HIER = Path(__file__).parent
MAERKTE = [("Aldi Nord", "aldi_nord.py"), ("Kaufland", "kaufland.py")]
FORMAT = 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ausgabe", default=str(HIER / "angebote.json"))
    args = ap.parse_args()
    ziel = Path(args.ausgabe)
    alt = json.loads(ziel.read_text(encoding="utf-8")) if ziel.exists() else {"angebote": []}
    heute = date.today().isoformat()

    angebote, maerkte = [], {}
    with tempfile.TemporaryDirectory() as tmp:
        for markt, skript in MAERKTE:
            datei = Path(tmp) / f"{skript}.json"
            lauf = subprocess.run([sys.executable, "-X", "utf8", str(HIER / skript), "--ausgabe", str(datei)],
                                  capture_output=True, text=True, encoding="utf-8")
            if lauf.returncode == 0 and datei.exists():
                d = json.loads(datei.read_text(encoding="utf-8"))
                angebote += d["angebote"]
                maerkte[markt] = {"ok": True, "abgerufen": d["abgerufen"], "quelle": d["quelle"], "anzahl": len(d["angebote"])}
            else:
                print(f"{markt}: Fehler – {lauf.stderr.strip() or lauf.stdout.strip()}", file=sys.stderr)
                behalten = [a for a in alt["angebote"] if a["markt"] == markt and (a.get("gueltigBis") or "") >= heute]
                angebote += behalten
                frueher = alt.get("maerkte", {}).get(markt, {})
                maerkte[markt] = {"ok": False, "abgerufen": frueher.get("abgerufen"), "quelle": frueher.get("quelle"),
                                  "anzahl": len(behalten), "fehler": datetime.now(aldi_nord.BERLIN).replace(microsecond=0).isoformat()}

    angebote = [a for a in angebote if (a.get("gueltigBis") or "9") >= heute]
    angebote.sort(key=lambda a: (a["zutatId"], a["gueltigVon"] or "", a["preisCent"]))
    daten = {
        "format": FORMAT,
        "erstellt": datetime.now(aldi_nord.BERLIN).replace(microsecond=0).isoformat(),
        "hinweis": "Gefilterte Angebote für die private App Grimoire. Ohne Gewähr; maßgeblich ist der Markt.",
        "maerkte": maerkte,
        "angebote": angebote,
    }
    ziel.write_text(json.dumps(daten, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(angebote)} Angebote → {ziel}; " + ", ".join(f"{m}: {'ok' if v['ok'] else 'FEHLER'}" for m, v in maerkte.items()))
    return 0 if any(v["ok"] for v in maerkte.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
