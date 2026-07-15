# =============================================================================
# analyzer/syntax_checker.py
# Schritt 2 der Analyse-Pipeline
# Syntaxprüfung – 100% Python-Regeln, KEIN KI
# Jede Regel ist eine eigene Funktion → leicht erweiterbar
# =============================================================================
#Anfang sprint 3
import json
from analyzer.matching import find_best_match


def check_syntax(parsed: dict, exercise: dict) -> dict:
    """
    Führt alle Syntaxregeln nacheinander aus.

    Parameter:
        parsed   (dict) : JSON-Struktur vom Parser
        exercise (dict) : Aufgabe aus der Datenbank

    Rückgabe (dict) :
        {
            "passed"        : True/False,
            "errors"        : [ {"element", "rule", "message"} ],
            "warnings"      : [ "..." ],
            "checked_rules" : [ "regel_name", ... ],
            "error_count"   : int,
            "warning_count" : int
        }
    """
    errors        = []
    warnings      = []
    checked_rules = []

    nodes = parsed.get("nodes", [])
    edges = parsed.get("edges", [])

    # Pflichtfelder des Professors aus der DB lesen
    required_classes    = _load_list(exercise.get("required_classes",    "[]"))
    required_attributes = _load_list(exercise.get("required_attributes", "[]"))

    # ── Alle Regeln ausführen ──
    _rule_non_empty_model     (nodes,                        errors, checked_rules)
    _rule_class_naming        (nodes,                        errors, checked_rules)
    _rule_attribute_naming    (nodes,                        errors, checked_rules)
    _rule_unique_ids          (nodes,                        errors, checked_rules)
    _rule_non_empty_labels    (nodes,                        errors, checked_rules)
    _rule_valid_edges         (nodes, edges,                 errors, checked_rules)
    _rule_required_classes    (nodes, required_classes,      errors, warnings, checked_rules)
    _rule_required_attributes (nodes, required_attributes,   errors, warnings, checked_rules)
    _rule_warnings            (nodes, edges,                 warnings)

    return {
        "passed":        len(errors) == 0,
        "errors":        errors,
        "warnings":      warnings,
        "checked_rules": checked_rules,
        "error_count":   len(errors),
        "warning_count": len(warnings),
    }


# =============================================================================
# REGELN
# =============================================================================

def _rule_non_empty_model(nodes, errors, checked_rules):
    """
    Regel : Das Modell muss mindestens einen Knoten enthalten.
    """
    checked_rules.append("non_empty_model")

    if len(nodes) == 0:
        errors.append({
            "element": "model",
            "rule":    "non_empty_model",
            "message": "Das Modell enthält keine Knoten. Mindestens eine Klasse ist erforderlich.",
        })


def _rule_class_naming(nodes, errors, checked_rules):
    """
    Regel : Klassennamen müssen mit einem Großbuchstaben beginnen.
    Richtig : 'Student'  |  Falsch : 'student'
    """
    checked_rules.append("class_naming")

    for node in nodes:
        if node.get("type") == "class":
            label = node.get("label", "")
            if label and not label[0].isupper():
                errors.append({
                    "element": label,
                    "rule":    "class_naming",
                    "message": f"Klassenname '{label}' muss mit einem Großbuchstaben beginnen.",
                })


def _rule_attribute_naming(nodes, errors, checked_rules):
    """
    Regel : Attributnamen müssen mit einem Kleinbuchstaben beginnen.
    Richtig : 'matrikelnummer'  |  Falsch : 'Matrikelnummer'
    """
    checked_rules.append("attribute_naming")

    for node in nodes:
        for attr in node.get("attributes", []):
            name = attr.get("name", "")
            if name and name[0].isupper():
                errors.append({
                    "element": f"{node.get('label', '?')}.{name}",
                    "rule":    "attribute_naming",
                    "message": f"Attribut '{name}' in '{node.get('label')}' muss mit einem Kleinbuchstaben beginnen.",
                })


def _rule_unique_ids(nodes, errors, checked_rules):
    """
    Regel : Jede Knoten-ID darf nur einmal vorkommen.
    """
    checked_rules.append("unique_ids")

    seen_ids = []
    for node in nodes:
        nid = node.get("id", "")
        if nid in seen_ids:
            errors.append({
                "element": nid,
                "rule":    "unique_ids",
                "message": f"ID '{nid}' wird mehrfach verwendet. Jede ID muss eindeutig sein.",
            })
        else:
            seen_ids.append(nid)


def _rule_non_empty_labels(nodes, errors, checked_rules):
    """
    Regel : Jeder Knoten muss einen Namen (Label) haben.
    """
    checked_rules.append("non_empty_labels")

    for node in nodes:
        if not node.get("label", "").strip():
            errors.append({
                "element": node.get("id", "?"),
                "rule":    "non_empty_labels",
                "message": f"Knoten mit ID '{node.get('id')}' hat kein Label.",
            })


def _rule_valid_edges(nodes, edges, errors, checked_rules):
    """
    Regel : Kanten müssen auf existierende Knoten-IDs verweisen.
    """
    checked_rules.append("valid_edges")

    node_ids = [n.get("id") for n in nodes]

    for edge in edges:
        src = edge.get("from", "")
        dst = edge.get("to",   "")

        if src not in node_ids:
            errors.append({
                "element": f"Kante {src} → {dst}",
                "rule":    "valid_edges",
                "message": f"Kante verweist auf nicht existierenden Quellknoten '{src}'.",
            })
        if dst not in node_ids:
            errors.append({
                "element": f"Kante {src} → {dst}",
                "rule":    "valid_edges",
                "message": f"Kante verweist auf nicht existierenden Zielknoten '{dst}'.",
            })


def _rule_required_classes(nodes, required_classes, errors, warnings, checked_rules):
    """
    Regel : Alle vom Professor vorgeschriebenen Klassen müssen vorhanden sein.
    Toleriert Tippfehler (find_best_match) - bei einer nahen, aber nicht
    exakten Übereinstimmung gibt es nur einen Hinweis, keinen Fehler.
    """
    checked_rules.append("required_classes")

    if not required_classes:
        return

    existing = [n.get("label", "") for n in nodes if n.get("type") == "class"]

    for req in required_classes:
        match, ratio = find_best_match(req, existing)
        if match is None:
            errors.append({
                "element": req,
                "rule":    "required_classes",
                "message": f"Pflichtklasse '{req}' fehlt im Modell.",
            })
        elif match.lower() != req.lower():
            warnings.append(
                f"Klasse '{req}' erwartet - '{match}' gefunden. Bitte Schreibweise prüfen."
            )


def _rule_required_attributes(nodes, required_attributes, errors, warnings, checked_rules):
    """
    Regel : Alle vom Professor vorgeschriebenen Attribute müssen vorhanden sein.
    Toleriert Tippfehler (find_best_match) - bei einer nahen, aber nicht
    exakten Übereinstimmung gibt es nur einen Hinweis, keinen Fehler.
    """
    checked_rules.append("required_attributes")

    if not required_attributes:
        return

    all_attrs = [
        attr.get("name", "")
        for node in nodes
        for attr in node.get("attributes", [])
    ]

    for req in required_attributes:
        match, ratio = find_best_match(req, all_attrs)
        if match is None:
            errors.append({
                "element": req,
                "rule":    "required_attributes",
                "message": f"Pflichtattribut '{req}' fehlt im Modell.",
            })
        elif match.lower() != req.lower():
            warnings.append(
                f"Attribut '{req}' erwartet - '{match}' gefunden. Bitte Schreibweise prüfen."
            )


def _rule_warnings(nodes, edges, warnings):
    """
    Hinweise – kein Punktabzug, aber hilfreich für den Studierenden.
    """
    # Mehrere Klassen aber keine Beziehungen
    if len(nodes) > 1 and len(edges) == 0:
        warnings.append(
            "Das Modell hat mehrere Klassen, aber keine Beziehungen zwischen ihnen."
        )

    # Klasse ohne Attribute
    for node in nodes:
        if node.get("type") == "class" and len(node.get("attributes", [])) == 0:
            warnings.append(f"Klasse '{node.get('label')}' hat keine Attribute.")

    # Kante ohne Kardinalität
    for edge in edges:
        if not edge.get("multiplicity_from") and not edge.get("multiplicity_to"):
            warnings.append(
                f"Beziehung '{edge.get('label', '?')}' hat keine Kardinalitäten."
            )


# =============================================================================
# HILFSFUNKTION
# =============================================================================

def _load_list(value) -> list:
    """
    Wandelt einen JSON-String aus der DB in eine Python-Liste um.
    Beispiel : '["Student", "Kurs"]' → ["Student", "Kurs"]
    """
    if isinstance(value, list):
        return value
    try:
        result = json.loads(value)
        return result if isinstance(result, list) else []
    except (json.JSONDecodeError, TypeError):
        return []
    #ende sprint 3