"""
Zuordnung von Angebots-Artikeln zu Grimoire-Zutaten (gemeinsam für alle Märkte).
Tierische Artikel werden nie zugeordnet; Ausschlüsse prüfen Name und Packung.
"""
from __future__ import annotations

import re

# Tierisches: Artikel damit werden nie zugeordnet (außer ausdrücklich pflanzlich)
TIERISCH = re.compile(
    r"fleisch|wurst|würstchen|schinken|speck|salami|hähnchen|huhn|hühner|pute|rind|schwein|kalb|lamm|"
    r"lachs|fisch|thunfisch|garnele|shrimp|käse|mozzarella|feta|sahne|butter(?!nut)|\beier?\b|milch|quark|honig|kasseler|mett",
    re.I,
)
PFLANZLICH = re.compile(r"vegan|pflanzlich|soja|tofu|hafer", re.I)

# Zutat → (passt, passt nicht). Reihenfolge zählt: der erste Treffer gewinnt.
REGELN: list[tuple[str, str, str | None]] = [
    ("tofu", r"tofu", r"wurst|würstchen|frikadelle"),
    ("soja_joghurt", r"soja.*(joghurt|ghurt)|joghurt.*soja|joghurtalternative|soja.?ghurt", r"frucht|vanille|erdbeer|kirsch|schoko"),
    ("sojadrink", r"soja.?drink|sojamilch", r"vanille|schoko|barista"),
    ("sojaschnetzel", r"soja.?schnetzel|sojagranulat|soja.?hack", None),
    ("edamame_tk", r"edamame", None),
    ("kichererbsen", r"kichererbsen", r"snack|chips|hummus|geröstet"),
    ("kidneybohnen", r"kidney", r"chili"),
    ("rote_linsen", r"rote linsen|\blinsen\b", r"suppe|eintopf|chips|nudeln|pasta"),
    ("haferflocken", r"haferflocken", r"riegel|keks|drink"),
    ("vollkornnudeln", r"vollkorn.*(nudel|spaghetti|penne|fusilli|pasta)", None),
    ("vollkornreis", r"vollkornreis|naturreis", None),
    ("bulgur", r"bulgur", r"salat"),
    ("vollkornbrot", r"vollkornbrot|roggenvollkorn|vollkorn.?brot", r"toast|knäcke|brötchen|chips"),
    ("butternut", r"butternut|speisekürbis|hokkaido", r"suppe|kerne"),
    ("kuerbiskerne", r"kürbiskerne", r"brot|brötchen|schoko"),
    ("sonnenblumenkerne", r"sonnenblumenkerne", r"brot|brötchen"),
    ("mandeln", r"\bmandeln\b", r"schoko|gebrannt|drink|mus|kuchen|stollen|marzipan"),
    ("leinsamen", r"leinsamen", r"brot|brötchen"),
    ("gemuesebruehe", r"gemüsebrühe|gemüse.?bouillon", r"suppe|eintopf"),
    ("oel", r"rapsöl|olivenöl", r"thunfisch|sardine|tomaten|antipasti|knoblauch"),
    ("kartoffeln", r"kartoffeln?\b|speisekartoffel|drillinge", r"süßkartoffel|salat|püree|chips|puffer|knödel|kroketten|pommes|gratin|rösti|wedges|suppe|kloß|klöße|teig"),
    ("zwiebel_rot", r"\bzwiebeln?\b", r"lauchzwiebel|frühlingszwiebel|röstzwiebel|schmalz|mett|kuchen|suppe"),
    ("suppengemuese", r"suppengemüse|suppengrün", None),
    ("tomate", r"tomaten", r"mark|sauce|soße|passier|gehackt|getrocknet|ketchup|stück|dose|mozzarella|suppe|saft"),
    ("gurke", r"gurken?\b|salatgurke", r"gewürz|essig|cornichon|glas|senf"),
    ("moehren", r"möhren|karotten", r"saft|erbsen"),
    ("brokkoli_tk", r"brokkoli|broccoli", r"creme|suppe|auflauf"),
    ("gemuesepfanne_tk", r"gemüse.?pfanne", None),
    ("lauch", r"porree|\blauch\b", r"lauchzwiebel|suppe"),
    ("paprika", r"\bpaprika\b|spitzpaprika|paprika.?mix", r"gewürz|pulver|chips|edelsüß|creme|aufstrich|würzer"),
    ("zucchini", r"zucchini", None),
    ("champignons", r"champignon", r"creme|suppe|soße|sauce|pfanne"),
    ("spinat_tk", r"spinat", r"rahm|blätterteig|pizza|lasagne|tortelloni"),
    ("erbsen_tk", r"\berbsen\b|erbsen.?möhren", r"kichererbsen|protein|snack|suppe|eintopf|dose|mais"),
    ("blumenkohl", r"blumenkohl", r"suppe|gratin|käse"),
    ("rotkohl", r"rotkohl|rotkraut|blaukraut", r"apfel|glas|minuten|fertig"),
    ("weisskohl", r"weißkohl|weisskohl|spitzkohl", r"salat"),
    ("avocado", r"avocado", r"creme|dip|guacamole|öl"),
    ("zitrone", r"zitronen?\b", r"saft|limo|tee|kuchen|aroma|melisse|gras|pfeffer|torte"),
    ("knoblauch", r"knoblauch", r"baguette|öl|dip|soße|sauce|brot|butter|gewürz"),
    ("apfel", r"\bäpfel\b|tafeläpfel|\bapfel\b", r"saft|mus|chips|kuchen|strudel|schorle|essig|ringe|tasche|rotkohl|tee|gelee"),
    ("tk_beeren", r"beeren", r"joghurt|kuchen|\beis\b|marmelade|konfitüre|saft|torte|schoko|müsli|tee|riegel|likör|wein|sirup|drink|glas"
     # frische Beeren (Schale/Packung) sind keine TK-Beeren: andere Menge, anderer Preis (10.12.2026)
     # – außer es steht ausdrücklich TK/tiefgekühlt/gefroren dabei
     r"|^(?!.*(?:\btk\b|tiefkühl|tiefgekühlt|tiefgefroren|gefroren)).*(?:schale|schälchen|packg|packung|körbchen|\bfrisch)"),
]
REGELN_KOMPILIERT = [(z, re.compile(p, re.I), re.compile(n, re.I) if n else None) for z, p, n in REGELN]



def zutat_fuer(name: str, menge: str = "") -> str | None:
    """Grimoire-Zutat zum Artikelnamen; Ausschlüsse prüfen auch die Packung (z. B. „Glas“)."""
    if TIERISCH.search(name) and not PFLANZLICH.search(name):
        return None
    ganz = f"{name} {menge or ''}"
    for zutat, passt, passt_nicht in REGELN_KOMPILIERT:
        if passt.search(name) and not (passt_nicht and passt_nicht.search(ganz)):
            return zutat
    return None
