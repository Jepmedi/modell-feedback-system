# =============================================================================
# app.py
# Hauptdatei – Startet den Flask-Server und initialisiert die Datenbank
# Sprint 1 : nur der Server-Start und die DB-Initialisierung
# Die API-Routen werden in späteren Sprints hinzugefügt
# =============================================================================
#anfang sprint 1
from flask import Flask
from flask_cors import CORS
from database import get_db, init_db   # Importiert aus database.py

# -----------------------------------------------------------------------------
# Flask-Anwendung erstellen
# -----------------------------------------------------------------------------
app = Flask(__name__)
CORS(app)

# -----------------------------------------------------------------------------
# Testroute – zeigt ob der Server läuft
# -----------------------------------------------------------------------------
@app.route("/")
def index():
    return "Server läuft ✓"


# -----------------------------------------------------------------------------
# Server starten
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    init_db()                       # Tabellen erstellen beim Start
    app.run(debug=True, port=5000)  # Server auf Port 5000 starten

# Ende sprint 1