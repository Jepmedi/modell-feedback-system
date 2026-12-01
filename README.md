# Projekt 4: Semantische Analyse und Feedback für grafische Modelle

Dieses Projekt entsteht im Rahmen von Projekt 4 an der Technischen Hochschule Mittelhessen. Ziel ist die Entwicklung eines prototypischen Systems zur automatisierten Analyse, Bewertung und Rückmeldung für grafische Modelle in einer Lernplattform.

## Projektidee

Studierende erstellen in Lehrveranstaltungen grafische Modelle, zum Beispiel UML-Klassendiagramme, ER-Diagramme oder BPMN-Prozessmodelle. Diese Modelle werden häufig als XML-Dateien aus einem Modellierungswerkzeug exportiert.

Das System soll solche XML-Modelle entgegennehmen, technisch verarbeiten, mit einer Referenzlösung vergleichen und daraus ein verständliches Feedback für Lernende generieren.

## MVP

Der erste Prototyp konzentriert sich auf einen einfachen, aber vollständigen Workflow.

### Lehrerbereich

Lehrende können eine Aufgabe erstellen und folgende Informationen speichern:

- Titel der Aufgabe
- Aufgabenstellung
- Referenzlösung im XML-Format
- Mindestpunktzahl zum Bestehen

### Studierendenbereich

Studierende können:

- eine Aufgabe auswählen
- ihre Lösung im XML-Format einreichen
- eine automatische Analyse starten
- einen Score und ein verständliches Feedback erhalten

## Geplanter Workflow

```text
Aufgabe erstellen
→ Aufgabe in der Datenbank speichern
→ Studierende wählen eine Aufgabe aus
→ XML-Lösung einreichen
→ XML parsen
→ Syntax prüfen
→ Semantik prüfen
→ Feedback generieren
→ Ergebnis anzeigen
```

## Projekt starten

Das Projekt läuft vollständig über Docker – es wird lediglich Docker Desktop benötigt, keine lokale Python- oder MariaDB-Installation.

### Voraussetzungen

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installiert und gestartet
- Eine `.env`-Datei im Projektordner mit mindestens:
  ```
  GROQ_API_KEY=dein_groq_api_key
  ```
  (kostenloser API-Key unter [console.groq.com](https://console.groq.com))

### Starten

```bash
docker compose up --build
```

Startet drei Container: die Flask-Anwendung, eine eigenständige MariaDB-Datenbank und phpMyAdmin. Ein Healthcheck stellt sicher, dass die Anwendung erst startet, wenn die Datenbank bereit ist.

### Zugriff

| Bereich | Adresse |
| --- | --- |
| Studierenden-Seite | http://localhost:5000 |
| Professoren-Seite | http://localhost:5000/professor |
| phpMyAdmin (Datenbank-Inspektion) | http://localhost:8081 |
| MariaDB direkt (z. B. für einen DB-Client) | `localhost:3307` |

**phpMyAdmin-Zugangsdaten:**
- Server: `db`
- Benutzer: `root`
- Passwort: `projekt4_root_pw`

**Zugangscode für die Professoren-Seite** (zum Erstellen von Aufgaben): `prof`

### Beenden

```bash
docker compose down
```