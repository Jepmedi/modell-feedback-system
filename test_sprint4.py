# =============================================================================
# test_sprint4.py
# Test complet du pipeline avec scoring dans le prompt SLM
# =============================================================================

from analyzer.parser             import parse_xml
from analyzer.syntax_checker     import check_syntax
from analyzer.scoring            import compute_score
from analyzer.semantic_checker   import check_semantics
from analyzer.feedback_generator import generate_feedback


def _run_pipeline(xml, exercise, previous_rubric=None):
    parsed       = parse_xml(xml)
    syntax       = check_syntax(parsed, exercise)
    score_result = compute_score(parsed, exercise, syntax)
    semantic     = check_semantics(parsed, exercise,
                               syntax_error_count=syntax["error_count"])
    feedback     = generate_feedback(syntax, semantic, exercise, score_result, previous_rubric)

    print(f"\n── Schritt 1 : Parser ──")
    print(f"Knoten: {parsed['metadata']['node_count']}  "
          f"Kanten: {parsed['metadata']['edge_count']}")

    print(f"\n── Schritt 2 : Syntaxprüfung ──")
    print(f"passed  : {syntax['passed']}")
    print(f"Fehler  : {syntax['error_count']}")
    for e in syntax["errors"]:
        print(f"  ✗ {e['message']}")
    for w in syntax["warnings"]:
        print(f"  ⚠ {w}")

    print(f"\n── Schritt 3 : Semantikanalyse ──")
    print(f"Vollständigkeit : {semantic['completeness'].get('score')}/100")
    print(f"  → {semantic['completeness'].get('comment')}")
    print(f"Beziehungen     : {semantic['relations'].get('score')}/100")
    print(f"  → {semantic['relations'].get('comment')}")
    print(f"Äquivalenz      : {semantic['equivalence'].get('is_equivalent')}")

    print(f"\n── Schritt 3b : Scoring (deterministisch, analyzer/scoring.py) ──")
    print(f"  Entitäten      : +{score_result.get('entities_score',      0)} Punkte")
    print(f"  Attribute      : +{score_result.get('attributes_score',    0)} Punkte")
    print(f"  Beziehungen    : +{score_result.get('relations_score',     0)} Punkte")
    print(f"  Kardinalitäten : +{score_result.get('cardinalities_score', 0)} Punkte")
    print(f"  Syntaxabzug    : -{score_result.get('syntax_penalty',      0)} Punkte")
    print(f"  ──────────────────────────────")
    print(f"  Gesamtscore    : {score_result.get('total', 0)}/100")

    print(f"\n── Bewertungsraster ──")
    for r in score_result.get("rubric", []):
        print(f"  {r['kriterium']:15s} : {r['niveau']:22s} ({r['erreicht_prozent']}%)")

    # Aufschlüsselung
    details = score_result.get("details", {})
    if details.get("entities"):
        print(f"\n  Entitäten im Detail :")
        for e in details["entities"]:
            symbol = "✓" if e.get("found") else "✗"
            print(f"    {symbol} {e.get('name')} → {e.get('points')} Punkte")
    if details.get("attributes"):
        print(f"  Attribute im Detail :")
        for a in details["attributes"]:
            symbol = "✓" if a.get("found") else "✗"
            print(f"    {symbol} {a.get('name')} → {a.get('points')} Punkte")
    if details.get("relations"):
        print(f"  Beziehungen im Detail :")
        for r in details["relations"]:
            symbol = "✓" if r.get("found") else "✗"
            print(f"    {symbol} {r.get('from')} → {r.get('to')} : {r.get('points')} Punkte")
    if details.get("cardinalities"):
        print(f"  Kardinalitäten im Detail :")
        for c in details["cardinalities"]:
            symbol = "✓" if c.get("status") == "both_correct" else "✗"
            print(f"    {symbol} {c.get('from')} → {c.get('to')} : {c.get('points')} Punkte")

    print(f"\n── Schritt 4 : Feedback ──")
    print(f"Summary    : {feedback.get('summary')}")
    print(f"Syntax     : {feedback.get('syntax_issues')}")
    print(f"Semantik   : {feedback.get('semantic_hints')}")
    print(f"Positives  : {feedback.get('positive')}")
    print(f"Next Steps : {feedback.get('next_steps')}")

    return score_result


# ── Exercice ──
exercise = {
    "title": "Studentenverwaltung",
    "description": """
        Modelliere eine einfache Studentenverwaltung.
        Ein Student hat eine Matrikelnummer und einen Namen.
        Ein Kurs hat einen Kurstitel und eine Kursnummer.
        Ein Student kann mehrere Kurse belegen.
    """,
    "reference_xml": """
<model type="UML-Klassendiagramm">
  <nodes>
    <node id="1" label="Student" type="class">
      <attribute name="matrikelnummer" type="int"/>
      <attribute name="name" type="String"/>
    </node>
    <node id="2" label="Kurs" type="class">
      <attribute name="kursnummer" type="int"/>
      <attribute name="kurstitel" type="String"/>
    </node>
  </nodes>
  <edges>
    <edge from="1" to="2" type="association" label="belegt"
          multiplicity_from="*" multiplicity_to="*"/>
  </edges>
</model>""",
    "required_classes":    '["Student", "Kurs"]',
    "required_attributes": '["matrikelnummer", "kurstitel"]',
    "required_relations":  '[]',
    "passing_score":       70,
}

# ── TEST 1 : Korrektes Modell ──
print("=" * 55)
print("TEST 1 – Korrektes Modell")
print("=" * 55)

_run_pipeline("""
<model type="UML-Klassendiagramm">
  <nodes>
    <node id="1" label="Student" type="class">
      <attribute name="matrikelnummer" type="int"/>
      <attribute name="name" type="String"/>
    </node>
    <node id="2" label="Kurs" type="class">
      <attribute name="kursnummer" type="int"/>
      <attribute name="kurstitel" type="String"/>
    </node>
  </nodes>
  <edges>
    <edge from="1" to="2" type="association" label="belegt"
          multiplicity_from="*" multiplicity_to="*"/>
  </edges>
</model>""", exercise)

# ── TEST 2 : Schlechtes Modell ──
print("\n" + "=" * 55)
print("TEST 2 – Schlechtes Modell")
print("=" * 55)

_run_pipeline("""
<model type="UML-Klassendiagramm">
  <nodes>
    <node id="1" label="student" type="class">
      <attribute name="Name" type="String"/>
    </node>
    <node id="1" label="kurs" type="class"/>
  </nodes>
  <edges>
    <edge from="1" to="99" type="association" label="hat"/>
  </edges>
</model>""", exercise)

# ── TEST 3 : Fortschrittsverfolgung (2 Abgaben desselben Studierenden) ──
print("\n" + "=" * 55)
print("TEST 3 – Fortschrittsverfolgung (RQ3.2)")
print("=" * 55)

print("\n>>> Erste Abgabe (Kurs falsch geschrieben, keine Attribute, keine Kardinalität)")
rubric_1 = _run_pipeline("""
<model type="UML-Klassendiagramm">
  <nodes>
    <node id="1" label="Student" type="class">
      <attribute name="matrikelnummer" type="int"/>
    </node>
    <node id="2" label="kurs" type="class"/>
  </nodes>
  <edges>
    <edge from="1" to="2" type="association" label="belegt"/>
  </edges>
</model>""", exercise)

print("\n>>> Zweite Abgabe (Kurs korrigiert + Attribut ergänzt, Kardinalität weiterhin offen)")
_run_pipeline("""
<model type="UML-Klassendiagramm">
  <nodes>
    <node id="1" label="Student" type="class">
      <attribute name="matrikelnummer" type="int"/>
    </node>
    <node id="2" label="Kurs" type="class">
      <attribute name="kurstitel" type="String"/>
    </node>
  </nodes>
  <edges>
    <edge from="1" to="2" type="association" label="belegt"/>
  </edges>
</model>""", exercise, previous_rubric=rubric_1["rubric"])