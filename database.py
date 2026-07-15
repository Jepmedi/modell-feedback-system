# =============================================================================
# database.py
# Verantwortlich für die Datenbankverbindung und die Tabellenerstellung
# Wird von app.py importiert
# =============================================================================

import mysql.connector       # MySQL-Treiber für Python
from mysql.connector import Error
import os
import json
from dotenv import load_dotenv
#start sprint 1
# .env-Datei laden (MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE)
load_dotenv()

# -----------------------------------------------------------------------------
# Konfiguration – Werte kommen aus der .env-Datei
# -----------------------------------------------------------------------------
DB_CONFIG = {
    "host":     os.getenv("MYSQL_HOST",     "localhost"),
    "user":     os.getenv("MYSQL_USER",     "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "projeKt4"),
}


def get_db():
    """
    Erstellt eine neue MySQL-Verbindung und gibt sie zurück.
    Gibt None zurück, wenn die Verbindung fehlschlägt.
    """
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except Error as e:
        print(f"[DB] Verbindungsfehler: {e}")
        return None


def init_db():
    """
    Erstellt alle Tabellen, falls sie noch nicht existieren.
    Wird einmal beim Start des Servers aufgerufen.
    """
    conn = get_db()
    if not conn:
        print("[DB] Initialisierung fehlgeschlagen – keine Verbindung.")
        return

    cursor = conn.cursor()

    # ------------------------------------------------------------------
    # Tabelle 1 : exercises
    # Speichert die Aufgaben, die der Professor erstellt
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS exercises (
            id                  INT AUTO_INCREMENT PRIMARY KEY,
            title               VARCHAR(255) NOT NULL,
            description         TEXT         NOT NULL,
            reference_xml       TEXT,
            passing_score       INT          DEFAULT 60,
            required_classes    TEXT         DEFAULT '[]',
            required_attributes TEXT         DEFAULT '[]',
            required_relations  TEXT         DEFAULT '[]',
            created_at          DATETIME     DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ------------------------------------------------------------------
    # Tabelle 2 : students
    # Stabile Studierenden-Identität (Matrikelnummer). Kein Login/Passwort:
    # die eigentliche Authentifizierung übernimmt die externe Lernplattform,
    # in die dieses Tool laut Anforderung eingebunden wird.
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id             INT AUTO_INCREMENT PRIMARY KEY,
            matrikelnummer VARCHAR(50)  NOT NULL UNIQUE,
            name           VARCHAR(255) NOT NULL,
            created_at     DATETIME     DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ------------------------------------------------------------------
    # Tabelle 3 : submissions
    # Speichert jede Einreichung eines Studierenden
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS submissions (
            id            INT AUTO_INCREMENT PRIMARY KEY,
            exercise_id   INT          NOT NULL,
            student_id    INT          NOT NULL,
            submitted_xml TEXT         NOT NULL,
            score         INT          DEFAULT 0,
            feedback      TEXT,
            rubric_json   TEXT,
            created_at    DATETIME     DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (exercise_id) REFERENCES exercises(id),
            FOREIGN KEY (student_id)  REFERENCES students(id)
        )
    """)

    # rubric_json nachträglich ergänzen, falls die Tabelle aus einer
    # älteren Version bereits existiert (MariaDB-Syntax, idempotent).
    cursor.execute("""
        ALTER TABLE submissions ADD COLUMN IF NOT EXISTS rubric_json TEXT
    """)

    # ------------------------------------------------------------------
    # Tabelle 4 : analysis_results
    # Speichert die detaillierten Ergebnisse der Analyse-Pipeline
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analysis_results (
            id              INT AUTO_INCREMENT PRIMARY KEY,
            submission_id   INT  NOT NULL,
            parsed_json     TEXT,
            syntax_errors   TEXT,
            semantic_result TEXT,
            FOREIGN KEY (submission_id) REFERENCES submissions(id)
        )
    """)

    conn.commit()   # Änderungen speichern
    cursor.close()
    conn.close()
    print("[DB] Datenbank erfolgreich initialisiert.")
    #Ende sprint 1


def get_or_create_student(conn, matrikelnummer: str, name: str) -> int:
    """
    Sucht einen Studierenden anhand der Matrikelnummer (stabiler Schlüssel)
    und legt ihn bei Bedarf an. Gibt die interne student_id zurück.
    """
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id FROM students WHERE matrikelnummer = %s", (matrikelnummer,)
    )
    row = cursor.fetchone()

    if row:
        student_id = row["id"]
        cursor.execute(
            "UPDATE students SET name = %s WHERE id = %s", (name, student_id)
        )
    else:
        cursor.execute(
            "INSERT INTO students (matrikelnummer, name) VALUES (%s, %s)",
            (matrikelnummer, name)
        )
        student_id = cursor.lastrowid

    conn.commit()
    cursor.close()
    return student_id


def get_last_rubric(conn, student_id: int, exercise_id: int):
    """
    Gibt das Bewertungsraster (rubric) der letzten Einreichung desselben
    Studierenden für dieselbe Aufgabe zurück, oder None wenn es keine gibt.

    Grundlage für die Fortschrittsverfolgung (RQ3.2, Kunz & Siepermann
    ECIS 2025): das Feedback soll nicht wiederholen, was schon gemeistert
    wurde (Baghaei et al. 2007), sondern sich auf Veränderungen fokussieren.
    """
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT rubric_json FROM submissions
        WHERE student_id = %s AND exercise_id = %s
        ORDER BY created_at DESC
        LIMIT 1
    """, (student_id, exercise_id))
    row = cursor.fetchone()
    cursor.close()

    if not row or not row.get("rubric_json"):
        return None

    try:
        return json.loads(row["rubric_json"])
    except (json.JSONDecodeError, TypeError):
        return None