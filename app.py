# =============================================================================
# app.py
# Hauptdatei der Flask-Anwendung
# Enthält alle API-Routen und HTML-Seiten
# =============================================================================

# -----------------------------------------------------------------------------
# Imports
# -----------------------------------------------------------------------------
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import json
from database import get_db, init_db, get_or_create_student, get_last_rubric


# -----------------------------------------------------------------------------
# Flask-Anwendung erstellen
# -----------------------------------------------------------------------------
app = Flask(__name__)
CORS(app)

# Einfacher Zugangscode für Professor-Aktionen (kein echtes Auth-System,
# nur um zu verhindern, dass Studierende versehentlich/absichtlich über
# die Professor-Seite Aufgaben erstellen).
PROFESSOR_CODE = "prof"


# =============================================================================
# HTML-SEITEN
# =============================================================================

@app.route("/")
def index():
    """Startseite – zeigt die Studierenden-Seite an."""
    return render_template("student.html")


@app.route("/professor")
def professor_page():
    """Professoren-Seite – Aufgaben erstellen und verwalten."""
    return render_template("professor.html")
# Anfang Zusamenzetzung von vorherigen Sprint teilen
# =============================================================================
# API-ROUTEN – AUFGABEN (exercises)
# =============================================================================

@app.route("/api/exercises", methods=["GET"])
def get_exercises():
    """
    Gibt die Liste aller Aufgaben zurück.
    Wird von der Studierenden-Seite aufgerufen.
    """
    conn = get_db()
    if not conn:
        return jsonify({"error": "Datenbankverbindung fehlgeschlagen"}), 500

    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id, title, description, passing_score FROM exercises ORDER BY id DESC"
    )
    exercises = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(exercises)


@app.route("/api/exercises/<int:exercise_id>", methods=["GET"])
def get_exercise(exercise_id):
    """
    Gibt eine einzelne Aufgabe zurück.
    Wird aufgerufen wenn der Studierende eine Aufgabe auswählt.
    """
    conn = get_db()
    if not conn:
        return jsonify({"error": "Datenbankverbindung fehlgeschlagen"}), 500

    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM exercises WHERE id = %s", (exercise_id,))
    exercise = cursor.fetchone()
    cursor.close()
    conn.close()

    if not exercise:
        return jsonify({"error": "Aufgabe nicht gefunden"}), 404

    return jsonify(exercise)


@app.route("/api/exercises", methods=["POST"])
def create_exercise():
    """
    Erstellt eine neue Aufgabe.
    Wird vom Professor über das Formular aufgerufen.
    """
    data = request.get_json()

    if data.get("code") != PROFESSOR_CODE:
        return jsonify({"error": "Ungültiger Zugangscode"}), 403

    if not data.get("title") or not data.get("description"):
        return jsonify({"error": "Titel und Beschreibung sind Pflichtfelder"}), 400

    conn = get_db()
    if not conn:
        return jsonify({"error": "Datenbankverbindung fehlgeschlagen"}), 500

    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO exercises
        (title, description, reference_xml, passing_score,
         required_classes, required_attributes, required_relations)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (
        data["title"],
        data["description"],
        data.get("reference_xml", ""),
        data.get("passing_score", 60),
        json.dumps(data.get("required_classes", [])),
        json.dumps(data.get("required_attributes", [])),
        json.dumps(data.get("required_relations", [])),
    ))

    conn.commit()
    new_id = cursor.lastrowid
    cursor.close()
    conn.close()

    return jsonify({"id": new_id, "message": "Aufgabe erfolgreich erstellt"}), 201


@app.route("/api/exercises/<int:exercise_id>", methods=["DELETE"])
def delete_exercise(exercise_id):
    """
    Löscht eine Aufgabe und alle zugehörigen Einreichungen.
    Reihenfolge wichtig: erst Kinder löschen, dann Eltern.
    """
    conn = get_db()
    if not conn:
        return jsonify({"error": "Datenbankverbindung fehlgeschlagen"}), 500

    cursor = conn.cursor()

    # Schritt 1 : analysis_results löschen (Kind von submissions)
    cursor.execute("""
        DELETE FROM analysis_results
        WHERE submission_id IN (
            SELECT id FROM submissions WHERE exercise_id = %s
        )
    """, (exercise_id,))

    # Schritt 2 : submissions löschen (Kind von exercises)
    cursor.execute(
        "DELETE FROM submissions WHERE exercise_id = %s", (exercise_id,)
    )

    # Schritt 3 : exercise löschen (erst jetzt möglich)
    cursor.execute(
        "DELETE FROM exercises WHERE id = %s", (exercise_id,)
    )

    conn.commit()
    cursor.close()
    conn.close()

    return jsonify({"message": "Aufgabe und alle Einreichungen erfolgreich gelöscht"})
# =============================================================================
# API-ROUTE – EINREICHUNG (submit)
# Hauptroute : startet die komplette Analyse-Pipeline
# =============================================================================

@app.route("/api/submit", methods=["POST"])
def submit_model():
    """
    Empfängt das XML des Studierenden und startet die Pipeline :
        1. XML parsen       → JSON
        2. Syntaxprüfung    → regelbasiert, kein KI
        3. Semantikanalyse  → SLMs
        4. Feedback         → LLM
        5. In DB speichern
        6. JSON-Antwort zurückgeben
    """
    data = request.get_json()

    exercise_id    = data.get("exercise_id")
    matrikelnummer = data.get("matrikelnummer")
    student_name   = data.get("student_name", "Anonym")
    submitted_xml  = data.get("submitted_xml", "")

    if not exercise_id or not submitted_xml:
        return jsonify({"error": "exercise_id und submitted_xml sind erforderlich"}), 400
    if not matrikelnummer:
        return jsonify({"error": "matrikelnummer ist erforderlich"}), 400

    # Aufgabe aus der Datenbank laden
    conn = get_db()
    if not conn:
        return jsonify({"error": "Datenbankverbindung fehlgeschlagen"}), 500

    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM exercises WHERE id = %s", (exercise_id,))
    exercise = cursor.fetchone()
    cursor.close()

    if not exercise:
        conn.close()
        return jsonify({"error": "Aufgabe nicht gefunden"}), 404

    # Studierenden anhand der Matrikelnummer auflösen (legt ihn bei Bedarf an)
    student_id = get_or_create_student(conn, matrikelnummer, student_name)

    # Bewertungsraster der letzten Einreichung zu dieser Aufgabe laden
    # (Fortschrittsverfolgung, RQ3.2) - None, wenn es keine gibt.
    previous_rubric = get_last_rubric(conn, student_id, exercise_id)

    # ------------------------------------------------------------------
    # ANALYSE-PIPELINE
    # ------------------------------------------------------------------
    from analyzer.parser             import parse_xml
    from analyzer.syntax_checker     import check_syntax
    from analyzer.scoring            import compute_score
    from analyzer.semantic_checker   import check_semantics
    from analyzer.feedback_generator import generate_feedback

    # Schritt 1 : XML parsen
    parsed = parse_xml(submitted_xml)
    if parsed.get("error"):
        conn.close()
        return jsonify({"error": f"Ungültiges XML: {parsed['error']}"}), 400

    # Schritt 2 : Syntaxprüfung (kein KI)
    syntax_report = check_syntax(parsed, exercise)

    # Schritt 3a : Score deterministisch berechnen (kein KI)
    # LLMs sind für Scoring ungeeignet (Nichtdeterminismus, fehlende
    # Reproduzierbarkeit)  Abschnitt 4.3.
    score_result = compute_score(parsed, exercise, syntax_report)
    score        = score_result["total"]

    # Schritt 3b : Qualitative Semantikanalyse (SLMs) - liefert nur
    # Diagnose-Inhalte fürs Feedback, keinen Score mehr.
    semantic_report = check_semantics(
        parsed, exercise,
        syntax_error_count=syntax_report["error_count"]
    )

    # Schritt 4 : Feedback generieren (LLM) - pädagogisch, stützt sich auf
    # das Bewertungsraster (score_result["rubric"]), nicht auf die volle
    # Fehlerliste, und vergleicht mit der letzten Abgabe (previous_rubric),
    # um bereits Gemeistertes nicht zu wiederholen.
    feedback = generate_feedback(
        syntax_report, semantic_report, exercise, score_result, previous_rubric
    )

    # ------------------------------------------------------------------
    # ERGEBNISSE IN DATENBANK SPEICHERN
    # ------------------------------------------------------------------
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO submissions
        (exercise_id, student_id, submitted_xml, score, feedback, rubric_json)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        exercise_id, student_id, submitted_xml, score,
        json.dumps(feedback), json.dumps(score_result["rubric"])
    ))
    submission_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO analysis_results
        (submission_id, parsed_json, syntax_errors, semantic_result)
        VALUES (%s, %s, %s, %s)
    """, (
        submission_id,
        json.dumps(parsed),
        json.dumps(syntax_report.get("errors", [])),
        json.dumps(semantic_report),
    ))

    conn.commit()
    cursor.close()
    conn.close()

    # ------------------------------------------------------------------
    # JSON-ANTWORT AN DAS FRONTEND
    # ------------------------------------------------------------------
    return jsonify({
        "submission_id":   submission_id,
        "score":           score,
        "score_breakdown": score_result,
        "passed":          score >= exercise["passing_score"],
        "passing_score":   exercise["passing_score"],
        "syntax_report":   syntax_report,
        "semantic_report": semantic_report,
        "feedback":        feedback,
        "previous_rubric": previous_rubric,
    })

# =============================================================================
# API-ROUTE – STUDIERENDEN-VERLAUF
# Grundlage für die spätere Fortschrittsverfolgung (RQ3.2)
# =============================================================================

@app.route("/api/students/<matrikelnummer>/submissions", methods=["GET"])
def get_student_submissions(matrikelnummer):
    """
    Gibt alle bisherigen Einreichungen eines Studierenden zurück,
    optional gefiltert nach Aufgabe (?exercise_id=...).
    """
    conn = get_db()
    if not conn:
        return jsonify({"error": "Datenbankverbindung fehlgeschlagen"}), 500

    exercise_id = request.args.get("exercise_id")

    cursor = conn.cursor(dictionary=True)
    if exercise_id:
        cursor.execute("""
            SELECT s.id, s.exercise_id, s.score, s.created_at, e.title AS exercise_title
            FROM submissions s
            JOIN students  st ON st.id = s.student_id
            JOIN exercises e  ON e.id  = s.exercise_id
            WHERE st.matrikelnummer = %s AND s.exercise_id = %s
            ORDER BY s.created_at DESC
        """, (matrikelnummer, exercise_id))
    else:
        cursor.execute("""
            SELECT s.id, s.exercise_id, s.score, s.created_at, e.title AS exercise_title
            FROM submissions s
            JOIN students  st ON st.id = s.student_id
            JOIN exercises e  ON e.id  = s.exercise_id
            WHERE st.matrikelnummer = %s
            ORDER BY s.created_at DESC
        """, (matrikelnummer,))

    submissions = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(submissions)

#Ende Zusamenzetzung von vrherigen Sprint teilen

# =============================================================================
# SERVER STARTEN
# =============================================================================

if __name__ == "__main__":
    init_db()  # Tabellen beim Start erstellen
    # host="0.0.0.0" : notwendig, damit der Server auch aus einem Docker-
    # Container heraus von aussen erreichbar ist (nicht nur von localhost).
    app.run(host="0.0.0.0", debug=True, port=5000)
