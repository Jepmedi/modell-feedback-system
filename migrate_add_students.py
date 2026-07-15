# =============================================================================
# migrate_add_students.py
# Einmalige Migration : führt die neue 'students'-Tabelle ein und verknüpft
# bestehende 'submissions' (die bisher nur ein freies student_name-Feld
# hatten) mit ihr über eine student_id-Fremdschlüsselspalte.
#
# WICHTIG : alte Einreichungen hatten keine Matrikelnummer. Für bereits
# vorhandene Studierende wird hier eine Platzhalter-Matrikelnummer erzeugt
# ("MIGR-0001", "MIGR-0002", ...). Neue Einreichungen ab jetzt verwenden
# die echte matrikelnummer aus dem Request (siehe app.py).
#
# Nur EINMAL ausführen : python migrate_add_students.py
# =============================================================================

from database import get_db


def migrate():
    conn = get_db()
    if not conn:
        print("[Migration] Keine DB-Verbindung.")
        return

    cursor = conn.cursor(dictionary=True)

    # 1) students-Tabelle anlegen, falls noch nicht vorhanden
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id             INT AUTO_INCREMENT PRIMARY KEY,
            matrikelnummer VARCHAR(50)  NOT NULL UNIQUE,
            name           VARCHAR(255) NOT NULL,
            created_at     DATETIME     DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

    # 2) Ausgangslage prüfen - Migration nur nötig, wenn student_name noch existiert
    cursor.execute("SHOW COLUMNS FROM submissions LIKE 'student_name'")
    has_student_name = cursor.fetchone() is not None

    if not has_student_name:
        print("[Migration] Keine 'student_name'-Spalte gefunden - bereits migriert, nichts zu tun.")
        cursor.close()
        conn.close()
        return

    cursor.execute("SHOW COLUMNS FROM submissions LIKE 'student_id'")
    has_student_id = cursor.fetchone() is not None

    if not has_student_id:
        cursor.execute("ALTER TABLE submissions ADD COLUMN student_id INT NULL AFTER exercise_id")
        conn.commit()
        print("[Migration] Spalte 'student_id' hinzugefügt.")

    # 3) Für jeden bisherigen student_name einen students-Eintrag anlegen
    #    (Platzhalter-Matrikelnummer, da im Altbestand keine existiert)
    cursor.execute("""
        SELECT DISTINCT student_name FROM submissions
        WHERE student_id IS NULL AND student_name IS NOT NULL AND student_name <> ''
    """)
    names = [row["student_name"] for row in cursor.fetchall()]

    counter = 1
    for name in names:
        cursor.execute("SELECT id FROM students WHERE name = %s", (name,))
        existing = cursor.fetchone()

        if existing:
            student_id = existing["id"]
        else:
            placeholder = f"MIGR-{counter:04d}"
            counter += 1
            cursor.execute(
                "INSERT INTO students (matrikelnummer, name) VALUES (%s, %s)",
                (placeholder, name)
            )
            student_id = cursor.lastrowid
            print(f"[Migration] Platzhalter-Student angelegt: '{name}' -> {placeholder}")

        cursor.execute(
            "UPDATE submissions SET student_id = %s "
            "WHERE student_name = %s AND student_id IS NULL",
            (student_id, name)
        )

    conn.commit()

    # 4) Restfälle abfangen (student_name war NULL/leer, z.B. alte 'Anonym'-Defaults)
    cursor.execute("SELECT COUNT(*) AS n FROM submissions WHERE student_id IS NULL")
    remaining = cursor.fetchone()["n"]

    if remaining:
        placeholder = "MIGR-ANONYM"
        cursor.execute("SELECT id FROM students WHERE matrikelnummer = %s", (placeholder,))
        row = cursor.fetchone()

        if row:
            anon_id = row["id"]
        else:
            cursor.execute(
                "INSERT INTO students (matrikelnummer, name) VALUES (%s, %s)",
                (placeholder, "Anonym")
            )
            anon_id = cursor.lastrowid

        cursor.execute(
            "UPDATE submissions SET student_id = %s WHERE student_id IS NULL",
            (anon_id,)
        )
        conn.commit()
        print(f"[Migration] {remaining} Einreichung(en) ohne Namen -> Platzhalter '{placeholder}'.")

    # 5) student_id verpflichtend machen, Fremdschlüssel setzen, alte Spalte entfernen
    cursor.execute("ALTER TABLE submissions MODIFY student_id INT NOT NULL")
    cursor.execute("""
        ALTER TABLE submissions
        ADD CONSTRAINT fk_submissions_student
        FOREIGN KEY (student_id) REFERENCES students(id)
    """)
    cursor.execute("ALTER TABLE submissions DROP COLUMN student_name")
    conn.commit()

    print("[Migration] Abgeschlossen. 'submissions' nutzt jetzt student_id statt student_name.")
    print("[Migration] HINWEIS: Platzhalter-Matrikelnummern (MIGR-xxxx) ggf. später durch echte ersetzen.")

    cursor.close()
    conn.close()


if __name__ == "__main__":
    migrate()
