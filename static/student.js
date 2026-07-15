// =============================================================================
// static/student.js
// Logik der Studierenden-Seite: Aufgabe wählen, Modell einreichen, Ergebnis
// und Verlauf anzeigen. Reines Vanilla JS, keine Frameworks.
// =============================================================================

const API = "/api";

const el = (id) => document.getElementById(id);

// -----------------------------------------------------------------------
// Identität – lokal im Browser gespeichert
// -----------------------------------------------------------------------
function loadIdentity() {
  el("matrikelnummer").value = localStorage.getItem("matrikelnummer") || "";
  el("student-name").value   = localStorage.getItem("student_name")   || "";
}

function saveIdentity() {
  localStorage.setItem("matrikelnummer", el("matrikelnummer").value.trim());
  localStorage.setItem("student_name",   el("student-name").value.trim());
}

el("matrikelnummer").addEventListener("change", saveIdentity);
el("student-name").addEventListener("change", saveIdentity);

// -----------------------------------------------------------------------
// Aufgaben laden
// -----------------------------------------------------------------------
let exercises = [];

async function loadExercises() {
  const select = el("exercise-select");
  try {
    const res = await fetch(`${API}/exercises`);
    exercises = await res.json();

    select.innerHTML = '<option value="">-- Aufgabe wählen --</option>';
    exercises.forEach((ex) => {
      const opt = document.createElement("option");
      opt.value = ex.id;
      opt.textContent = ex.title;
      select.appendChild(opt);
    });
  } catch (e) {
    select.innerHTML = '<option value="">Fehler beim Laden der Aufgaben</option>';
  }
}

el("exercise-select").addEventListener("change", () => {
  const id = el("exercise-select").value;
  const desc = el("exercise-description");
  const ex = exercises.find((e) => String(e.id) === id);

  if (ex) {
    desc.textContent = ex.description;
    desc.classList.remove("hidden");
    loadHistory();
  } else {
    desc.classList.add("hidden");
    el("history-card").classList.add("hidden");
  }
});

// -----------------------------------------------------------------------
// XML-Datei laden
// -----------------------------------------------------------------------
el("xml-file").addEventListener("change", (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => { el("xml-input").value = reader.result; };
  reader.readAsText(file);
});

// -----------------------------------------------------------------------
// Einreichen
// -----------------------------------------------------------------------
el("submit-btn").addEventListener("click", submitModel);

async function submitModel() {
  const exerciseId     = el("exercise-select").value;
  const matrikelnummer = el("matrikelnummer").value.trim();
  const studentName    = el("student-name").value.trim();
  const submittedXml   = el("xml-input").value.trim();
  const status         = el("submit-status");
  const btn            = el("submit-btn");

  if (!exerciseId) return alert("Bitte zuerst eine Aufgabe wählen.");
  if (!matrikelnummer) return alert("Bitte Matrikelnummer angeben.");
  if (!submittedXml) return alert("Bitte ein XML-Modell einfügen oder laden.");

  saveIdentity();

  btn.disabled = true;
  status.classList.remove("hidden");
  status.innerHTML = '<span class="spinner" style="border-top-color:#2563eb;border-color:rgba(37,99,235,0.3);"></span>Analyse läuft (kann bis zu 30s dauern)...';

  try {
    const res = await fetch(`${API}/submit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        exercise_id:    Number(exerciseId),
        matrikelnummer: matrikelnummer,
        student_name:   studentName || "Anonym",
        submitted_xml:  submittedXml,
      }),
    });

    const data = await res.json();

    if (!res.ok) {
      showError(data.error || "Unbekannter Fehler bei der Einreichung.");
    } else {
      showResult(data);
      loadHistory();
    }
  } catch (e) {
    showError("Verbindung zum Server fehlgeschlagen: " + e.message);
  } finally {
    btn.disabled = false;
    status.classList.add("hidden");
  }
}

// -----------------------------------------------------------------------
// Ergebnis anzeigen
// -----------------------------------------------------------------------
function showError(message) {
  el("result-card").classList.remove("hidden");
  const box = el("error-box");
  box.textContent = message;
  box.classList.remove("hidden");
}

function levelClass(niveau) {
  if (niveau === "Vollständig erfüllt") return "good";
  if (niveau === "Weitgehend erfüllt")  return "good";
  if (niveau === "Ansatzweise erfüllt") return "mid";
  return "bad";
}

function scoreClass(score) {
  if (score >= 80) return "good";
  if (score >= 50) return "warn";
  return "bad";
}

function showResult(data) {
  el("result-card").classList.remove("hidden");
  el("error-box").classList.add("hidden");

  const badge = el("score-badge");
  badge.textContent = data.score;
  badge.className = "score-badge " + scoreClass(data.score);

  el("passing-score").textContent = data.passing_score;
  el("pass-status").innerHTML = data.passed
    ? '<span class="pass">✓ Bestanden</span>'
    : '<span class="fail">✗ Noch nicht bestanden</span>';

  const rubric = (data.score_breakdown && data.score_breakdown.rubric) || [];
  const tbody = document.querySelector("#rubric-table tbody");
  tbody.innerHTML = "";
  rubric.forEach((r) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${r.kriterium}</td>
      <td><span class="niveau ${levelClass(r.niveau)}">${r.niveau}</span></td>
      <td>${r.erreicht_prozent}%</td>
    `;
    tbody.appendChild(tr);
  });

  const fb = data.feedback || {};
  el("fb-summary").textContent  = fb.summary        || "–";
  el("fb-positive").textContent = fb.positive       || "–";
  el("fb-syntax").textContent   = fb.syntax_issues  || "–";
  el("fb-semantic").textContent = fb.semantic_hints || "–";
  el("fb-next").textContent     = fb.next_steps     || "–";

  el("result-card").scrollIntoView({ behavior: "smooth", block: "start" });
}

// -----------------------------------------------------------------------
// Verlauf (frühere Einreichungen zu dieser Aufgabe)
// -----------------------------------------------------------------------
async function loadHistory() {
  const matrikelnummer = el("matrikelnummer").value.trim();
  const exerciseId     = el("exercise-select").value;
  const historyCard    = el("history-card");
  const list           = el("history-list");

  if (!matrikelnummer || !exerciseId) {
    historyCard.classList.add("hidden");
    return;
  }

  try {
    const res = await fetch(
      `${API}/students/${encodeURIComponent(matrikelnummer)}/submissions?exercise_id=${exerciseId}`
    );
    if (!res.ok) { historyCard.classList.add("hidden"); return; }

    const submissions = await res.json();
    if (!submissions.length) { historyCard.classList.add("hidden"); return; }

    list.innerHTML = "";
    submissions.forEach((s) => {
      const li = document.createElement("li");
      const date = new Date(s.created_at).toLocaleString("de-DE");
      li.innerHTML = `<span>${date}</span><span class="score-badge ${scoreClass(s.score)}" style="width:44px;height:44px;font-size:15px;">${s.score}</span>`;
      list.appendChild(li);
    });
    historyCard.classList.remove("hidden");
  } catch (e) {
    historyCard.classList.add("hidden");
  }
}

// -----------------------------------------------------------------------
// Init
// -----------------------------------------------------------------------
loadIdentity();
loadExercises();
