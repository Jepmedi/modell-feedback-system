# =============================================================================
# analyzer/feedback_generator.py
# Schritt 4 der Analyse-Pipeline
# LLM :llama-3.3-70b-versatile  (Google, instruction-tuned)
# Generiert ein sauberes, studentenfreundliches Feedback
# Keine technischen Details – nur was der Studierende sehen soll
# =============================================================================

import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client    = Groq(api_key=os.getenv("GROQ_API_KEY"))
LLM_MODEL = "llama-3.3-70b-versatile"


def generate_feedback(syntax_report: dict, semantic_report: dict, exercise: dict,
                      score_result: dict, previous_rubric: list = None) -> dict:
    """
    Generiert ein pädagogisches Feedback für den Studierenden.

    Wichtig (Vorgabe des Profs): das Feedback soll NICHT jeden Fehler
    auflisten und jede Korrektur vorgeben - der Studierende soll selbst
    lernen. Es stützt sich daher auf das Bewertungsraster aus
    analyzer/scoring.py (score_result["rubric"]) statt auf die volle
    Fehlerliste, und gibt Denkanstöße statt fertiger Lösungen.

    Parameter:
        score_result    (dict) : Rückgabe von analyzer.scoring.compute_score()
                                  (enthält "total" und "rubric").
        previous_rubric (list) : rubric der letzten Einreichung desselben
                                  Studierenden für dieselbe Aufgabe (aus
                                  database.get_last_rubric), oder None.
                                  Wird genutzt, um bereits gemeisterte
                                  Kriterien nicht erneut zu erwähnen
                                  (Fortschrittsverfolgung, RQ3.2).

    Rückgabe :
        {
            "summary"       : Gesamtbewertung anhand des Bewertungsrasters,
            "syntax_issues" : höchstens ein Denkanstoß zur Syntax,
            "semantic_hints": höchstens ein inhaltlicher Denkanstoß,
            "positive"      : was laut Raster bereits gut erfüllt ist,
            "next_steps"    : 1-2 offene Leitfragen (keine Checkliste)
        }
    """
    rubric = score_result.get("rubric", [])
    diff   = _diff_rubric(rubric, previous_rubric) if previous_rubric else None

    prompt = _build_prompt(syntax_report, semantic_report, exercise, score_result, previous_rubric, diff)

    try:
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1000,
            temperature=0.3,
        )
        raw = response.choices[0].message.content.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        # Nettoyer les retours à la ligne dans les valeurs JSON
        raw = raw.replace("\n", " ")
        return json.loads(raw)

    except json.JSONDecodeError:
        raw_text = response.choices[0].message.content if response else ""
        return {
            "summary":        raw_text or "Fehler bei der Feedback-Generierung.",
            "syntax_issues":  "",
            "semantic_hints": "",
            "positive":       "",
            "next_steps":     "",
        }
    except Exception as e:
        return {
            "summary":        f"Fehler: {str(e)}",
            "syntax_issues":  "",
            "semantic_hints": "",
            "positive":       "",
            "next_steps":     "",
        }


_MASTERED_LEVELS = ("Vollständig erfüllt", "Weitgehend erfüllt")


def _diff_rubric(rubric: list, previous_rubric: list) -> dict:
    """
    Vergleicht das aktuelle Bewertungsraster mit dem der letzten Einreichung.

    Rückgabe : {"mastered_again", "improved", "regressed", "still_weak"} -
    je eine Liste von Kriteriumsnamen. Grundlage dafür, dass das Feedback
    nicht wiederholt, was der Studierende schon gemeistert hat.
    """
    prev_by_kriterium = {r["kriterium"]: r["niveau"] for r in (previous_rubric or [])}

    mastered_again, improved, regressed, still_weak = [], [], [], []

    for r in rubric:
        crit, niveau_now = r["kriterium"], r["niveau"]
        niveau_before = prev_by_kriterium.get(crit)
        if niveau_before is None:
            continue  # kein Vergleichswert vorhanden

        good_now    = niveau_now    in _MASTERED_LEVELS
        good_before = niveau_before in _MASTERED_LEVELS

        if good_now and good_before:
            mastered_again.append(crit)
        elif good_now and not good_before:
            improved.append(crit)
        elif not good_now and good_before:
            regressed.append(crit)
        else:
            still_weak.append(crit)

    return {
        "mastered_again": mastered_again,
        "improved":       improved,
        "regressed":      regressed,
        "still_weak":     still_weak,
    }


def _build_prompt(syntax_report: dict, semantic_report: dict, exercise: dict,
                  score_result: dict, previous_rubric: list = None,
                  diff: dict = None) -> str:
    """
    Baut den Prompt für llama-3.3-70b-versatile auf.
    Nur relevante Informationen – keine technischen SLM-Details, und
    bewusst KEINE vollständige Fehlerliste (siehe generate_feedback docstring).
    """
    total_score = score_result.get("total",  0)
    rubric      = score_result.get("rubric", [])

    syntax_errors = syntax_report.get("errors", [])
    error_count   = len(syntax_errors)

    # SLM-Kommentare (kurz, nur der Inhalt)
    completeness = semantic_report.get("completeness", {})
    relations    = semantic_report.get("relations",    {})
    equivalence  = semantic_report.get("equivalence",  {})
    is_equivalent = equivalence.get("is_equivalent", False)

    # Nur 2 Beispiele zeigen, nicht die volle Liste - der Rest soll vom
    # Studierenden selbst im Modell gefunden werden.
    example_errors = syntax_errors[:2]
    errors_text = "\n".join(f"  - {e['message']}" for e in example_errors) or "  Keine Syntaxfehler."
    if error_count > len(example_errors):
        errors_text += f"\n  (... insgesamt {error_count} Syntaxfehler, absichtlich nicht alle aufgelistet)"

    missing_concepts = completeness.get("missing_concepts", [])[:2]
    relation_issues  = relations.get("issues", [])[:2]

    # Bewertungsraster als Text - das ist die Grundlage für das Feedback,
    # nicht die rohen Fehlerlisten.
    rubric_text = "\n".join(
        f"  - {r['kriterium']}: {r['niveau']} ({r['erreicht_prozent']}%)"
        for r in rubric
    ) or "  Kein Bewertungsraster verfügbar."

    schwache_kriterien = [
        r["kriterium"] for r in rubric
        if r["niveau"] not in _MASTERED_LEVELS
    ]

    # Vergleich mit der letzten Einreichung (Fortschrittsverfolgung, RQ3.2)
    progress_block = ""
    if previous_rubric and diff:
        lines = []
        if diff["mastered_again"]:
            lines.append(f"Bereits seit letzter Abgabe gemeistert (NICHT erneut erwähnen): {', '.join(diff['mastered_again'])}")
        if diff["improved"]:
            lines.append(f"Seit letzter Abgabe neu gemeistert (kurz loben): {', '.join(diff['improved'])}")
        if diff["regressed"]:
            lines.append(f"Seit letzter Abgabe verschlechtert (ansprechen): {', '.join(diff['regressed'])}")
        if diff["still_weak"]:
            lines.append(f"Weiterhin offen seit letzter Abgabe (hier Fokus setzen): {', '.join(diff['still_weak'])}")

        progress_block = f"""
══ VERGLEICH MIT LETZTER ABGABE ══
{chr(10).join(lines) if lines else "Keine relevanten Unterschiede zur letzten Abgabe."}
Erwähne dies KURZ (ein halber Satz) im "summary" - z.B. ob sich der
Studierende seit der letzten Abgabe verbessert hat oder ob er auf dem
gleichen Stand ist. So merkt der Studierende, dass seine letzte Abgabe
berücksichtigt wurde.
"""

    # Bewertungsniveau (Ton)
    if total_score < 30 or error_count >= 5:
        niveau = "SEHR SCHLECHT"
        ton    = "Direkt und klar, aber respektvoll. Fokus auf EIN Kernproblem, nicht auf alles."
    elif total_score < 60 or error_count >= 3:
        niveau = "TEILWEISE KORREKT"
        ton    = "Anerkennend was stimmt, ein Denkanstoß für die größte Lücke."
    elif total_score < 80:
        niveau = "GUT"
        ton    = "Ermutigend, ein konkreter Denkanstoß zur Vertiefung."
    else:
        niveau = "SEHR GUT"
        ton    = "Sehr ermutigend, evtl. eine Vertiefungsfrage."

    return f"""<start_of_turn>user
Du bist ein Tutor für UML/ER-Modellierung. Schreibe ein PÄDAGOGISCHES Feedback -
kein Korrekturprotokoll, das jeden Fehler auflistet.

══ WICHTIGSTES PRINZIP (unbedingt einhalten) ══
Der Studierende soll SELBST lernen, Fehler zu finden - nicht eine fertige
Fehlerliste zum Abarbeiten bekommen.
- Zähle NICHT jeden Fehler einzeln auf. Wähle höchstens 1-2 Schwerpunkte.
- Formuliere Hinweise wenn möglich als Frage oder Denkanstoß, nicht als fertige Lösung.
- Bestätige explizit, was laut Bewertungsraster bereits gut erfüllt ist.
- "next_steps" ist KEINE Checkliste, sondern 1-2 offene Leitfragen zum Weiterdenken.
- Wenn ein Kriterium unter "bereits gemeistert" steht: erwähne es NICHT erneut,
  der Studierende weiß das schon - konzentriere dich auf Veränderungen und Offenes.

══ AUFGABE ══
{exercise.get('title', '')} : {exercise.get('description', '')}

══ BEWERTUNGSRASTER (Kriterium: Niveau) ══
{rubric_text}
Noch nicht vollständig erfüllt: {', '.join(schwache_kriterien) if schwache_kriterien else 'nichts - alles erfüllt'}
{progress_block}
══ GESAMTPUNKTZAHL ══
{total_score}/100 – Bewertung: {niveau}
Ton: {ton}

══ BEISPIELE (bewusst unvollständig) ══
Syntax:
{errors_text}
Inhaltlich fehlend (Auswahl): {missing_concepts if missing_concepts else 'keine'}
Beziehungsprobleme (Auswahl): {relation_issues if relation_issues else 'keine'}
Semantisch korrekt: {'Ja' if is_equivalent else 'Nein'}

══ ANWEISUNGEN ══
- Schreibe auf Deutsch
- Halte dich an das pädagogische Prinzip oben
- Nenne höchstens die 1-2 wichtigsten Kriterien aus dem Bewertungsraster
- Antworte NUR mit diesem JSON :

{{
  "summary"       : "<2-3 Sätze: Gesamtbewertung anhand des Bewertungsrasters, dem Niveau entsprechend. Falls ein Vergleich mit der letzten Abgabe vorliegt: kurz (ein halber Satz) erwähnen>",
  "syntax_issues" : "<Höchstens EIN Syntaxthema als Denkanstoß, kein vollständiges Protokoll. Oder: Keine Syntaxfehler.>",
  "semantic_hints": "<Höchstens EIN inhaltlicher Denkanstoß zum schwächsten Kriterium>",
  "positive"      : "<Was laut Bewertungsraster bereits gut erfüllt ist>",
  "next_steps"    : "<1-2 offene Leitfragen, die zum eigenständigen Nachdenken anregen - keine Checkliste>"
}}
<end_of_turn>
<start_of_turn>model"""