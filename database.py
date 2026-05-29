# =============================================================================
# database.py
# Verantwortlich für die Datenbankverbindung und die Tabellenerstellung
# Wird von app.py importiert
# =============================================================================

import mysql.connector       # MySQL-Treiber für Python
from mysql.connector import Error
import os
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
    "database": os.getenv("MYSQL_DATABASE", "project4"),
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
    Erstellt alle drei Tabellen, falls sie noch nicht existieren.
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
    # Tabelle 2 : submissions
    # Speichert jede Einreichung eines Studierenden
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS submissions (
            id            INT AUTO_INCREMENT PRIMARY KEY,
            exercise_id   INT          NOT NULL,
            student_name  VARCHAR(255) DEFAULT 'Anonym',
            submitted_xml TEXT         NOT NULL,
            score         INT          DEFAULT 0,
            feedback      TEXT,
            created_at    DATETIME     DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (exercise_id) REFERENCES exercises(id)
        )
    """)

    # ------------------------------------------------------------------
    # Tabelle 3 : analysis_results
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