# =============================================================================
# analyzer/scoring.py
# Bewertungssystem – 100% Python, deterministisch, kein KI
#
# Basiert auf Lindland et al. (1994) – 3 Qualitätsdimensionen :
#   1. Syntaktische Korrektheit  → Abzüge pro Fehler
#   2. Semantische Vollständigkeit → Punkte für korrekte Elemente
#   3. Semantische Korrektheit   → Punkte für Beziehungen und Kardinalitäten
#
# Verteilung :
#   Syntaxfehler    → −5 Punkte pro Fehler (max −40)
#   Entitäten       → 30 Punkte ÷ Anzahl Pflichtklassen
#   Attribute       → 25 Punkte ÷ Anzahl Pflichtattribute
#   Beziehungen     → 25 Punkte ÷ Anzahl Referenz-Beziehungen
#   Kardinalitäten  → 20 Punkte ÷ Anzahl Referenz-Kardinalitäten
# =============================================================================

import xml.etree.ElementTree as ET
import json
from analyzer.matching import find_best_match, labels_match
from analyzer.mxgraph_adapter import is_mxgraph_format, convert_to_simple_xml


def compute_score(parsed: dict, exercise: dict, syntax_report: dict) -> dict:
    """
    Berechnet den Gesamtscore deterministisch in Python.
    Kein KI – nur Regeln und Zählen.

    Parameter :
        parsed       (dict) : JSON-Struktur vom Parser
        exercise     (dict) : Aufgabe aus der Datenbank
        syntax_report(dict) : Ergebnis des syntax_checkers

    Rückgabe :
        {
            "total":              int (0-100),
            "syntax_penalty":     int,
            "entities_score":     float,
            "attributes_score":   float,
            "relations_score":    float,
            "cardinalities_score":float,
            "details":            dict (Aufschlüsselung jedes Punktes),
            "schema":             dict (verwendetes Bewertungsschema)
        }
    """

    # ── Daten vorbereiten ──
    nodes         = parsed.get("nodes", [])
    edges         = parsed.get("edges", [])
    syntax_errors = syntax_report.get("errors", [])
    reference_xml = exercise.get("reference_xml", "")

    req_classes = _load_list(exercise.get("required_classes",    "[]"))
    req_attrs   = _load_list(exercise.get("required_attributes", "[]"))
    ref_edges   = _extract_reference_edges(reference_xml)

    # ── Bewertungsschema berechnen ──
    schema = _build_schema(req_classes, req_attrs, ref_edges)

    # ── Initialisierung ──
    details = {
        "syntax":       [],
        "entities":     [],
        "attributes":   [],
        "relations":    [],
        "cardinalities":[],
    }

    # =================================================================
    # BLOC 1 – Syntaxfehler → Abzüge
    # =================================================================
    pts_per_error   = 5
    syntax_penalty  = min(40, len(syntax_errors) * pts_per_error)

    for err in syntax_errors:
        details["syntax"].append({
            "rule":    err.get("rule",    ""),
            "element": err.get("element", ""),
            "message": err.get("message", ""),
            "points":  -pts_per_error,
        })

    # =================================================================
    # BLOC 2 – Entitäten → Punkte für korrekte Klassen
    # "Korrekt" = Name beginnt mit Großbuchstaben UND stimmt (auch bei
    # Tippfehlern, siehe analyzer/matching.py) mit Pflichtklasse überein
    # =================================================================
    entities_score = 0.0

    # Nur Klassen mit korrekter Großschreibung zählen
    valid_labels = [
        n.get("label", "")
        for n in nodes
        if n.get("type") == "class"
        and n.get("label", "")
        and n.get("label", "")[0].isupper()
    ]

    for item in schema["entities"]:
        match, ratio = find_best_match(item["name"], valid_labels)
        found = match is not None
        pts   = item["points"] if found else 0.0
        entities_score += pts
        details["entities"].append({
            "name":          item["name"],
            "found":         found,
            "matched_label": match,
            "similarity":    ratio,
            "points":        pts,
        })

    # =================================================================
    # BLOC 3 – Attribute → Punkte für korrekte Attribute
    # Attributname tolerant verglichen (Tippfehler, Groß/Kleinschreibung)
    # =================================================================
    attributes_score = 0.0

    all_attr_names = [
        attr.get("name", "")
        for node in nodes
        for attr in node.get("attributes", [])
    ]

    for item in schema["attributes"]:
        match, ratio = find_best_match(item["name"], all_attr_names)
        found = match is not None
        pts   = item["points"] if found else 0.0
        attributes_score += pts
        details["attributes"].append({
            "name":          item["name"],
            "found":         found,
            "matched_label": match,
            "similarity":    ratio,
            "points":        pts,
        })

    # =================================================================
    # BLOC 4 – Beziehungen → Punkte für korrekte Relationen
    # Vergleich über Klassennamen (IDs → Labels aufgelöst)
    # Richtung der Kante wird in beide Richtungen geprüft
    # =================================================================
    relations_score = 0.0

    # ID → Label Dictionary für Kantenauflösung (Originalschreibung, das
    # tolerante Matching übernimmt die Normalisierung selbst)
    id_to_label = {
        n.get("id", ""): n.get("label", "")
        for n in nodes
    }

    for item in schema["relations"]:
        found = False
        for edge in edges:
            src = id_to_label.get(edge.get("from", ""), "")
            dst = id_to_label.get(edge.get("to",   ""), "")
            # Beide Richtungen akzeptieren, Labels tolerant vergleichen
            if (labels_match(src, item["from"]) and labels_match(dst, item["to"])) or \
               (labels_match(src, item["to"])   and labels_match(dst, item["from"])):
                found = True
                break
        pts = item["points"] if found else 0.0
        relations_score += pts
        details["relations"].append({
            "from":   item["from"],
            "to":     item["to"],
            "label":  item.get("label", ""),
            "found":  found,
            "points": pts,
        })

    # =================================================================
    # BLOC 5 – Kardinalitäten → Punkte (Niveau 2)
    #
    # Bewertungslogik :
    #   Beide Seiten korrekt  → 100% der Punkte
    #   Eine Seite korrekt    →  50% der Punkte
    #   Vorhanden aber falsch →  25% der Punkte (Versuch wird anerkannt)
    #   Nicht vorhanden       →   0 Punkte
    # =================================================================
    cardinalities_score = 0.0

    for item in schema["cardinalities"]:
        ref_mf  = _normalize_cardinality(item.get("multiplicity_from", ""))
        ref_mt  = _normalize_cardinality(item.get("multiplicity_to",   ""))
        factor  = 0.0  # Anteil der Punkte (0.0 bis 1.0)
        status  = "absent"

        for edge in edges:
            src = id_to_label.get(edge.get("from", ""), "")
            dst = id_to_label.get(edge.get("to",   ""), "")
            mf  = _normalize_cardinality(edge.get("multiplicity_from", ""))
            mt  = _normalize_cardinality(edge.get("multiplicity_to",   ""))

            # Beziehung korrekt (beide Richtungen, Labels tolerant vergleichen)
            normal_ok  = labels_match(src, item["from"]) and labels_match(dst, item["to"])
            reverse_ok = labels_match(src, item["to"])   and labels_match(dst, item["from"])
            rel_ok     = normal_ok or reverse_ok

            if not rel_ok:
                continue

            # Kardinalität vorhanden ?
            if not mf and not mt:
                # Beziehung gefunden aber ohne Kardinalität
                status = "present_no_card"
                factor = 0.0
                break

            # Bei umgekehrter Richtung: Kardinalitäten auch tauschen
            if reverse_ok and not normal_ok:
                mf, mt = mt, mf

            # Beide Seiten prüfen
            mf_ok = (mf == ref_mf) if ref_mf else bool(mf)
            mt_ok = (mt == ref_mt) if ref_mt else bool(mt)

            if mf_ok and mt_ok:
                factor = 1.0    # Beide Seiten korrekt → 100%
                status = "both_correct"
            elif mf_ok or mt_ok:
                factor = 0.5    # Eine Seite korrekt → 50%
                status = "one_correct"
            else:
                factor = 0.25   # Vorhanden aber falsch → 25%
                status = "wrong"
            break

        pts = round(item["points"] * factor, 2)
        cardinalities_score += pts
        details["cardinalities"].append({
            "from":               item["from"],
            "to":                 item["to"],
            "expected_from":      item.get("multiplicity_from", ""),
            "expected_to":        item.get("multiplicity_to",   ""),
            "status":             status,
            "factor":             factor,
            "points":             pts,
        })

    # =================================================================
    # GESAMTSCORE berechnen
    # =================================================================
    raw_total = (
        entities_score +
        attributes_score +
        relations_score +
        cardinalities_score
    )

    total = max(0, min(100, round(raw_total - syntax_penalty)))

    result = {
        "total":               total,
        "syntax_penalty":      syntax_penalty,
        "entities_score":      round(entities_score,      2),
        "attributes_score":    round(attributes_score,    2),
        "relations_score":     round(relations_score,     2),
        "cardinalities_score": round(cardinalities_score, 2),
        "details":             details,
        "schema":              schema,
    }
    result["rubric"] = _build_rubric(result, schema)
    return result


# =============================================================================
# BEWERTUNGSSCHEMA AUTOMATISCH BERECHNEN
# =============================================================================

def _build_schema(req_classes: list, req_attrs: list, ref_edges: list) -> dict:
    """
    Berechnet das Bewertungsschema automatisch aus den Aufgabendaten.

    Verteilung :
        Entitäten      → 30 Punkte ÷ Anzahl Pflichtklassen
        Attribute      → 25 Punkte ÷ Anzahl Pflichtattribute
        Beziehungen    → 25 Punkte ÷ Anzahl Referenz-Beziehungen
        Kardinalitäten → 20 Punkte ÷ Anzahl Referenz-Kardinalitäten
    """
    schema = {
        "entities":      [],
        "attributes":    [],
        "relations":     [],
        "cardinalities": [],
    }

    # Entitäten (30 Punkte)
    if req_classes:
        pts = round(30 / len(req_classes), 2)
        for cls in req_classes:
            schema["entities"].append({ "name": cls, "points": pts })

    # Attribute (25 Punkte)
    if req_attrs:
        pts = round(25 / len(req_attrs), 2)
        for attr in req_attrs:
            schema["attributes"].append({ "name": attr, "points": pts })

    # Beziehungen (25 Punkte)
    if ref_edges:
        pts = round(25 / len(ref_edges), 2)
        for edge in ref_edges:
            schema["relations"].append({
                "from":   edge.get("from_label", ""),
                "to":     edge.get("to_label",   ""),
                "label":  edge.get("label",       ""),
                "points": pts,
            })

    # Kardinalitäten (20 Punkte) – nur Kanten MIT Kardinalität
    edges_with_card = [
        e for e in ref_edges
        if e.get("multiplicity_from") or e.get("multiplicity_to")
    ]
    if edges_with_card:
        pts = round(20 / len(edges_with_card), 2)
        for edge in edges_with_card:
            schema["cardinalities"].append({
                "from":              edge.get("from_label",       ""),
                "to":                edge.get("to_label",         ""),
                "multiplicity_from": edge.get("multiplicity_from",""),
                "multiplicity_to":   edge.get("multiplicity_to",  ""),
                "points":            pts,
            })

    return schema


# =============================================================================
# BEWERTUNGSRASTER (analytic rubric)
#
# Kriterien (Zeilen) × Niveaustufen (Spalten), wie vom Prof gefordert.
# Wird aus den Punktzahlen von compute_score() abgeleitet und dient als
# Grundlage für das Feedback: statt jeden einzelnen Fehler aufzuzählen,
# bekommt der LLM-Feedback-Generator nur "welches Kriterium auf welchem
# Niveau" und kann sich pädagogisch auf die schwächsten Punkte fokussieren.
# =============================================================================

_RUBRIC_LEVELS = [
    (85, "Vollständig erfüllt"),
    (50, "Weitgehend erfüllt"),
    (25, "Ansatzweise erfüllt"),
    (0,  "Nicht erfüllt"),
]


def _level_for(pct: float) -> str:
    """Ordnet einen Prozentsatz (0-100) einer Niveaustufe zu."""
    for threshold, label in _RUBRIC_LEVELS:
        if pct >= threshold:
            return label
    return _RUBRIC_LEVELS[-1][1]


def _build_rubric(result: dict, schema: dict) -> list:
    """
    Baut das Bewertungsraster : ein Eintrag pro Kriterium mit erreichter
    Niveaustufe. "max_points" von 0 (Kriterium war für die Aufgabe nicht
    definiert) wird als "Vollständig erfüllt" gewertet - es gibt dafür
    nichts zu bewerten.
    """
    def _max_points(items):
        return sum(i["points"] for i in items)

    def _pct(score, max_points):
        return 100.0 if max_points == 0 else round(100 * score / max_points, 1)

    syntax_pct = max(0.0, round(100 - (result["syntax_penalty"] / 40) * 100, 1))

    criteria = [
        ("Syntax",         syntax_pct),
        ("Entitäten",      _pct(result["entities_score"],      _max_points(schema.get("entities",      [])))),
        ("Attribute",      _pct(result["attributes_score"],    _max_points(schema.get("attributes",    [])))),
        ("Beziehungen",    _pct(result["relations_score"],     _max_points(schema.get("relations",     [])))),
        ("Kardinalitäten", _pct(result["cardinalities_score"],  _max_points(schema.get("cardinalities", [])))),
    ]

    return [
        {"kriterium": name, "niveau": _level_for(pct), "erreicht_prozent": pct}
        for name, pct in criteria
    ]


# =============================================================================
# HILFSFUNKTIONEN
# =============================================================================

def _normalize_cardinality(value: str) -> str:
    """
    Normalisiert Kardinalitätswerte für den Vergleich.
    Verschiedene Schreibweisen werden auf einen Standard gebracht.

    Beispiele :
        "1..*"  → "1..*"
        "1..n"  → "1..*"
        "1..N"  → "1..*"
        "n"     → "*"
        "N"     → "*"
        "0..*"  → "0..*"
        "0..n"  → "0..*"
        "*"     → "*"
        "1"     → "1"
        "1..1"  → "1"
    """
    if not value:
        return ""

    v = value.strip().lower()

    # Einzelne Werte normalisieren
    mapping = {
        "n":    "*",
        "m":    "*",
        "*":    "*",
        "0":    "0",
        "1":    "1",
        "1..1": "1",
        "0..1": "0..1",
        "1..*": "1..*",
        "1..n": "1..*",
        "1..m": "1..*",
        "0..*": "0..*",
        "0..n": "0..*",
        "0..m": "0..*",
        "*..*": "*",
        "n..n": "*",
    }

    if v in mapping:
        return mapping[v]

    # X..Y Format parsen
    if ".." in v:
        parts = v.split("..", 1)
        left  = parts[0].strip()
        right = parts[1].strip()
        left  = "*" if left  in ("n", "m") else left
        right = "*" if right in ("n", "m") else right
        result = f"{left}..{right}"
        return mapping.get(result, result)

    return v


def _extract_reference_edges(reference_xml: str) -> list:
    """
    Extrahiert Kanten aus dem Referenz-XML des Professors.
    Löst IDs in Klassennamen auf.
    """
    if not reference_xml or not reference_xml.strip():
        return []

    if is_mxgraph_format(reference_xml):
        reference_xml = convert_to_simple_xml(reference_xml)

    try:
        root      = ET.fromstring(reference_xml.strip())
        id_label  = {}
        edges     = []

        nodes_elem = root.find("nodes")
        if nodes_elem is not None:
            for node in nodes_elem.findall("node"):
                nid   = node.attrib.get("id",    "")
                label = node.attrib.get("label", "")
                id_label[nid] = label

        edges_elem = root.find("edges")
        if edges_elem is not None:
            for edge in edges_elem.findall("edge"):
                src = edge.attrib.get("from", "")
                dst = edge.attrib.get("to",   "")
                edges.append({
                    "from_label":        id_label.get(src, src),
                    "to_label":          id_label.get(dst, dst),
                    "label":             edge.attrib.get("label",             ""),
                    "multiplicity_from": edge.attrib.get("multiplicity_from", ""),
                    "multiplicity_to":   edge.attrib.get("multiplicity_to",   ""),
                })
        return edges

    except Exception:
        return []


def _load_list(value) -> list:
    """Wandelt einen JSON-String aus der DB in eine Python-Liste um."""
    if isinstance(value, list):
        return value
    try:
        result = json.loads(value)
        return result if isinstance(result, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def format_score_report(score_result: dict) -> str:
    """
    Formatiert das Scoring-Ergebnis als lesbaren Text für den LLM-Prompt.
    """
    lines = []
    lines.append(f"Gesamtscore : {score_result['total']}/100")
    lines.append(f"")
    lines.append(f"Syntaxfehler-Abzug : -{score_result['syntax_penalty']} Punkte")
    lines.append(f"Entitäten          : +{score_result['entities_score']} Punkte")
    lines.append(f"Attribute          : +{score_result['attributes_score']} Punkte")
    lines.append(f"Beziehungen        : +{score_result['relations_score']} Punkte")
    lines.append(f"Kardinalitäten     : +{score_result['cardinalities_score']} Punkte")
    lines.append(f"")

    details = score_result.get("details", {})

    if details.get("entities"):
        lines.append("Entitäten im Detail :")
        for e in details["entities"]:
            symbol = "✓" if e["found"] else "✗"
            lines.append(f"  {symbol} {e['name']} → {e['points']} Punkte")

    if details.get("attributes"):
        lines.append("Attribute im Detail :")
        for a in details["attributes"]:
            symbol = "✓" if a["found"] else "✗"
            lines.append(f"  {symbol} {a['name']} → {a['points']} Punkte")

    if details.get("relations"):
        lines.append("Beziehungen im Detail :")
        for r in details["relations"]:
            symbol = "✓" if r["found"] else "✗"
            lines.append(f"  {symbol} {r['from']} → {r['to']} : {r['points']} Punkte")

    if details.get("cardinalities"):
        lines.append("Kardinalitäten im Detail :")
        status_map = {
            "both_correct":    ("✓", "beide Seiten korrekt"),
            "one_correct":     ("~", "eine Seite korrekt (50%)"),
            "wrong":           ("✗", "vorhanden aber falsch (25%)"),
            "present_no_card": ("✗", "Beziehung da, keine Kardinalität"),
            "absent":          ("✗", "nicht vorhanden"),
        }
        for c in details["cardinalities"]:
            symbol, label = status_map.get(c.get("status", "absent"), ("✗", ""))
            expected = f"{c.get('expected_from','')}..{c.get('expected_to','')}"
            lines.append(f"  {symbol} {c['from']} → {c['to']} (erwartet: {expected}) [{label}] : {c['points']} Punkte")

    return "\n".join(lines)