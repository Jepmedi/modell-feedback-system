// =============================================================================
// static/professor.js
// Logik der Professoren-Seite: Aufgaben erstellen, auflisten, löschen.
// =============================================================================

const API = "/api";
const el = (id) => document.getElementById(id);

function toList(commaSeparated) {
  return commaSeparated
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

// -----------------------------------------------------------------------
// Aufgaben auflisten
// -----------------------------------------------------------------------
async function loadExercises() {
  const list = el("exercise-list");
  list.innerHTML = "<li class='muted'>Lädt...</li>";

  try {
    const res = await fetch(`${API}/exercises`);
    const exercises = await res.json();

    if (!exercises.length) {
      list.innerHTML = "<li class='muted'>Noch keine Aufgaben vorhanden.</li>";
      return;
    }

    list.innerHTML = "";
    exercises.forEach((ex) => {
      const li = document.createElement("li");
      li.innerHTML = `
        <div>
          <strong>${ex.title}</strong>
          <div class="muted">Bestehensgrenze: ${ex.passing_score}/100</div>
        </div>
        <button class="danger" data-id="${ex.id}">Löschen</button>
      `;
      li.querySelector("button").addEventListener("click", () => deleteExercise(ex.id, ex.title));
      list.appendChild(li);
    });
  } catch (e) {
    list.innerHTML = "<li class='muted'>Fehler beim Laden der Aufgaben.</li>";
  }
}

async function deleteExercise(id, title) {
  if (!confirm(`Aufgabe "${title}" und alle zugehörigen Einreichungen wirklich löschen?`)) return;

  try {
    const res = await fetch(`${API}/exercises/${id}`, { method: "DELETE" });
    if (!res.ok) {
      const data = await res.json();
      alert(data.error || "Löschen fehlgeschlagen.");
      return;
    }
    loadExercises();
  } catch (e) {
    alert("Verbindung zum Server fehlgeschlagen: " + e.message);
  }
}

// -----------------------------------------------------------------------
// Aufgabe erstellen
// -----------------------------------------------------------------------
el("create-btn").addEventListener("click", createExercise);

async function createExercise() {
  const title       = el("ex-title").value.trim();
  const description = el("ex-description").value.trim();
  const referenceXml = el("ex-reference-xml").value.trim();
  const requiredClasses    = toList(el("ex-required-classes").value);
  const requiredAttributes = toList(el("ex-required-attributes").value);
  const passingScore = Number(el("ex-passing-score").value) || 60;
  const code = el("ex-code").value.trim();

  const errorBox = el("create-error");
  const status   = el("create-status");
  const btn      = el("create-btn");

  errorBox.classList.add("hidden");

  if (!title || !description) {
    errorBox.textContent = "Titel und Beschreibung sind Pflichtfelder.";
    errorBox.classList.remove("hidden");
    return;
  }
  if (!code) {
    errorBox.textContent = "Bitte Zugangscode eingeben.";
    errorBox.classList.remove("hidden");
    return;
  }

  btn.disabled = true;
  status.classList.remove("hidden");
  status.textContent = "Wird erstellt...";

  try {
    const res = await fetch(`${API}/exercises`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title,
        description,
        reference_xml: referenceXml,
        passing_score: passingScore,
        required_classes: requiredClasses,
        required_attributes: requiredAttributes,
        code,
      }),
    });

    const data = await res.json();

    if (!res.ok) {
      errorBox.textContent = data.error || "Erstellen fehlgeschlagen.";
      errorBox.classList.remove("hidden");
    } else {
      el("ex-title").value = "";
      el("ex-description").value = "";
      el("ex-reference-xml").value = "";
      el("ex-required-classes").value = "";
      el("ex-required-attributes").value = "";
      el("ex-passing-score").value = "60";
      loadExercises();
    }
  } catch (e) {
    errorBox.textContent = "Verbindung zum Server fehlgeschlagen: " + e.message;
    errorBox.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    status.classList.add("hidden");
  }
}

// -----------------------------------------------------------------------
// Init
// -----------------------------------------------------------------------
loadExercises();
