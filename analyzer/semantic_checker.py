# =============================================================================
# analyzer/semantic_checker.py
# Schritt 3 der Analyse-Pipeline
#
# 3 SLMs für rein qualitative Diagnose (kein Scoring hier!)
#
# SLM 1 → Vollständigkeit
# SLM 2 → Beziehungen und Kardinalitäten
# SLM 3 → Semantische Äquivalenz
#
# Der Gesamtscore wird bewusst NICHT von einem LLM berechnet, sondern
# deterministisch in analyzer/scoring.py. Grund: LLMs sind nichtdeterministisch
# und daher für eine faire, reproduzierbare Benotung ungeeignet
# (Kunz & Siepermann, ECIS 2025, Abschnitt 4.3). Diese SLMs liefern nur
# den inhaltlichen Diagnosetext, der später ins Feedback einfließt.
# =============================================================================

import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client    = Groq(api_key=os.getenv("GROQ_API_KEY"))
SLM_MODEL = "llama-3.3-70b-versatile"


def check_semantics(parsed: dict, exercise: dict,
                    syntax_error_count: int = 0) -> dict:
    """
    Startet 3 fokussierte SLM-Aufrufe für die qualitative Diagnose.
    Liefert KEINEN Score - der kommt aus analyzer/scoring.py.
    """
    description   = exercise.get("description",   "")
    reference_xml = exercise.get("reference_xml", "")
    model_summary = _summarize_model(parsed)

    results = {}

    # ── SLM 1 : Vollständigkeit ──
    results["completeness"] = _slm_completeness(
        model_summary, description, syntax_error_count
    )

    # ── SLM 2 : Beziehungen und Kardinalitäten ──
    results["relations"] = _slm_relations(
        model_summary, description, syntax_error_count
    )

    # ── SLM 3 : Semantische Äquivalenz ──
    results["equivalence"] = _slm_equivalence(
        model_summary, reference_xml, description
    )

    return results


# =============================================================================
# SLM 1 – Vollständigkeit
# =============================================================================

def _slm_completeness(model_summary: str, description: str,
                      syntax_errors: int) -> dict:
    syntax_info = (f"Hinweis: Das Modell hat {syntax_errors} Syntaxfehler."
                   if syntax_errors > 0 else "")

    prompt = f"""Du bist ein fairer UML/ER-Modell-Prüfer.

Aufgabenstellung:
{description}

Eingereichtes Modell:
{model_summary}

{syntax_info}

Prüfe ob alle wichtigen Konzepte aus der Aufgabenstellung vorhanden sind.
Wenn Kernkonzepte vorhanden sind, vergib mindestens 70 Punkte.

Antworte NUR mit diesem JSON:
{{
  "score": <Zahl 0-100>,
  "missing_concepts": ["Konzept1"],
  "present_concepts": ["Konzept2"],
  "comment": "<ein kurzer Satz>"
}}"""

    return _call_slm(prompt, "completeness")


# =============================================================================
# SLM 2 – Beziehungen und Kardinalitäten
# =============================================================================

def _slm_relations(model_summary: str, description: str,
                   syntax_errors: int) -> dict:
    syntax_info = (f"Hinweis: Das Modell hat {syntax_errors} Syntaxfehler."
                   if syntax_errors > 0 else "")

    prompt = f"""Du bist ein fairer UML/ER-Modell-Prüfer.

Aufgabenstellung:
{description}

Eingereichtes Modell:
{model_summary}

{syntax_info}

Prüfe die Beziehungen und Kardinalitäten.
Fehlende Kardinalitäten allein → kein Score unter 60.

Antworte NUR mit diesem JSON:
{{
  "score": <Zahl 0-100>,
  "issues": ["Problem 1"],
  "correct_relations": ["korrekte Relation"],
  "missing_cardinalities": false,
  "comment": "<ein kurzer Satz>"
}}"""

    return _call_slm(prompt, "relations")


# =============================================================================
# SLM 3 – Äquivalenz
# =============================================================================

def _slm_equivalence(model_summary: str, reference_xml: str,
                     description: str) -> dict:
    ref_info = (f"Referenzlösung des Professors:\n{reference_xml}"
                if reference_xml else "Keine Referenzlösung vorhanden.")

    prompt = f"""Du bist ein fairer UML/ER-Experte.

Aufgabenstellung:
{description}

{ref_info}

Eingereichtes Modell:
{model_summary}

Bestimme ob das Modell semantisch korrekt ist.
Kleine strukturelle Unterschiede sind akzeptabel.

Antworte NUR mit diesem JSON:
{{
  "is_equivalent": true,
  "confidence": <Zahl 0-100>,
  "differences": ["Unterschied 1"],
  "comment": "<ein kurzer Satz>"
}}"""

    return _call_slm(prompt, "equivalence")


# =============================================================================
# HILFSFUNKTIONEN
# =============================================================================

def _call_slm(prompt: str, block_name: str) -> dict:
    """Sendet einen Prompt an das SLM und gibt das JSON-Ergebnis zurück."""
    try:
        response = client.chat.completions.create(
            model=SLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1024,
            temperature=0.1,
        )
        raw = response.choices[0].message.content.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"error": f"Ungültige JSON-Antwort ({block_name})", "score": 0}
    except Exception as e:
        return {"error": str(e), "score": 0}


def _summarize_model(parsed: dict) -> str:
    """Wandelt die JSON-Struktur in einen lesbaren Text um."""
    id_to_label = {
        node["id"]: node["label"]
        for node in parsed.get("nodes", [])
    }

    lines = [f"Modelltyp: {parsed.get('model_type', 'unbekannt')}"]

    lines.append(f"\nKlassen ({parsed['metadata']['node_count']}):")
    for node in parsed.get("nodes", []):
        attrs = ", ".join(
            f"{a['name']}:{a['type']}"
            for a in node.get("attributes", [])
        )
        lines.append(
            f"  - [class] {node['label']}  "
            f"Attribute: {attrs if attrs else 'keine'}"
        )

    lines.append(f"\nBeziehungen ({parsed['metadata']['edge_count']}):")
    for edge in parsed.get("edges", []):
        src  = id_to_label.get(edge.get("from", ""), edge.get("from", "?"))
        dst  = id_to_label.get(edge.get("to",   ""), edge.get("to",   "?"))
        mf   = edge.get("multiplicity_from", "")
        mt   = edge.get("multiplicity_to",   "")
        card = (f" (Kardinalität: {mf}..{mt})"
                if mf or mt else " (keine Kardinalität)")
        lines.append(
            f"  - {src} --[{edge['type']}: {edge.get('label','')}]"
            f"{card}--> {dst}"
        )

    return "\n".join(lines)