// Assessly frontend. "state" holds everything the page knows, and draw() shows it.
const $ = (id) => document.getElementById(id);
const BLOOMS = ["Not specified", "Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create"];
const TYPES = [["MCQ", "Multiple choice questions"], ["Short", "Short questions"], ["Long", "Long questions"]];

const state = { step: 1, file: null, oldPapers: [], history: [], structure: null, approved: false, plan: [], exam: null, busy: false, editing: null, open: new Set() };

// ---------- Helpers ----------
function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function api(url, body) {
  const isFile = body instanceof FormData;
  const options = body === undefined ? {} : {
    method: "POST",
    body: isFile ? body : JSON.stringify(body),
    headers: isFile ? {} : { "Content-Type": "application/json" },
  };
  let response;
  try { response = await fetch(url, options); }
  catch { throw new Error("The server is not answering. Check that app.py is running."); }
  if (response.status === 413) throw new Error("This file is larger than 25 MB. Choose a smaller one.");
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "The server had a problem. Try again.");
  return data;
}

function toast(message) {
  $("toast").textContent = message;
  $("toast").classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => $("toast").classList.remove("show"), 3000);
}

function showError(step, message = "") { $("error-" + step).textContent = message; }
const sum = (rows) => rows.reduce((total, row) => total + (Number(row.marks) || 0), 0);
const okToReplace = () => !state.exam || confirm("This closes the exam you have now. You can open it again from Earlier exams. Continue?");

// Runs a slow action: shows progress on the button and stops double clicks.
async function run(button, step, busyText, action) {
  const label = button.textContent;
  showError(step);
  state.busy = true;
  button.textContent = busyText;
  draw();
  try { await action(); }
  catch (error) { showError(step, error.message); }
  state.busy = false;
  button.textContent = label;
  draw();
}

// ---------- Steps ----------
function canOpen(step) {
  if (state.busy) return false;
  return [true, !!state.structure, state.approved, !!state.exam, !!state.exam][step - 1];
}

function go(step) {
  state.step = step;
  draw();
  scrollTo(0, 0);
  if (step === 3 && !state.plan.length) makePlan();
  if (step === 1 || step === 5) loadHistory();
}

function draw() {
  $("desk").dataset.at = state.step;
  document.querySelectorAll("[data-step]").forEach((s) => { s.hidden = Number(s.dataset.step) !== state.step; });
  document.querySelectorAll("[data-go]").forEach((button) => {
    const step = Number(button.dataset.go);
    button.disabled = !canOpen(step);
    button.className = step < state.step ? "done" : "";
    if (step === state.step) button.setAttribute("aria-current", "step");
    else button.removeAttribute("aria-current");
  });
  $("file").disabled = state.busy;
  $("find").disabled = state.busy || !state.file;
  $("approve").disabled = state.busy;
  $("write").disabled = state.busy || !state.plan.length;
  $("writing").hidden = !(state.busy && state.step === 3);
  $("finish").disabled = $("rewrite").disabled = state.busy || state.editing !== null;
  document.querySelectorAll("#plan input").forEach((input) => { input.disabled = state.busy; });
  drawFile();
  drawSplit();
  drawChecks();
  drawLists();
  drawPaper();
}

// ---------- Step 1: course file ----------
function drawFile() {
  $("drop").classList.toggle("full", !!state.file);
  $("drop-title").textContent = state.file ? state.file.name : "Choose a file or drop it here";
  $("drop-info").textContent = state.file
    ? `${state.file.characters.toLocaleString()} characters read. Choose again to replace it.`
    : "PDF, Word, PowerPoint or TXT, up to 25 MB";
}

async function upload(file) {
  if (!file || state.busy || !okToReplace()) return;
  showError(1);
  $("drop-title").textContent = "Reading " + file.name;
  const form = new FormData();
  form.append("file", file);
  try {
    const data = await api("/api/upload", form);
    Object.assign(state, { file: { name: data.filename, characters: data.characters }, structure: null, approved: false, plan: [], exam: null });
  } catch (error) { showError(1, error.message); }
  $("file").value = "";
  draw();
}

$("file").onchange = () => upload($("file").files[0]);
["dragover", "dragleave", "drop"].forEach((name) => $("drop").addEventListener(name, (event) => {
  event.preventDefault();
  $("drop").classList.toggle("over", name === "dragover");
  if (name === "drop") upload(event.dataTransfer.files[0]);
}));

$("old-file").onchange = async () => {
  const form = new FormData();
  form.append("file", $("old-file").files[0]);
  $("old-file").value = "";
  showError(1);
  try { state.oldPapers = (await api("/api/old-paper", form)).old_papers; }
  catch (error) { showError(1, error.message); }
  draw();
};
$("old-papers").onclick = async (event) => {
  if (event.target.dataset.old === undefined) return;
  try { state.oldPapers = (await api("/api/old-paper/remove", { name: state.oldPapers[event.target.dataset.old] })).old_papers; }
  catch (error) { showError(1, error.message); }
  draw();
};

$("find").onclick = () => {
  if (!okToReplace()) return;
  run($("find"), 1, "Finding outcomes", async () => {
    const data = await api("/api/extract", {});
    Object.assign(state, { structure: data.structure, approved: false, plan: [], exam: null, step: 2 });
    drawClos();
  });
};

// ---------- Step 2: learning outcomes ----------
function drawClos() {
  const { clos, source, reason } = state.structure;
  const notice = $("clo-notice");
  notice.hidden = source !== "sample" && source !== "text";
  notice.className = "notice" + (source === "sample" ? " warn" : "");
  notice.innerHTML = source === "sample"
    ? `<b>These are only examples, not your course outcomes.</b> Replace them before you continue. Reason: ${esc(reason)}`
    : `The AI did not find these. They were copied from lines in your file that mention a CLO. Reason: ${esc(reason)}`;
  $("clos").innerHTML = clos.map((clo, i) => `
    <li>
      <b>${esc(clo.id)}</b>
      <button class="quiet" data-remove="${i}" aria-label="Remove ${esc(clo.id)}">Remove</button>
      <textarea aria-label="${esc(clo.id)} description">${esc(clo.description)}</textarea>
      <select aria-label="${esc(clo.id)} Bloom's level">${BLOOMS.map((level) =>
        `<option ${level.toLowerCase() === String(clo.bloom_level).toLowerCase() ? "selected" : ""}>${level}</option>`).join("")}</select>
    </li>`).join("");
}

// Copies what the teacher typed back into state.
function readClos() {
  document.querySelectorAll("#clos li").forEach((row, i) => {
    state.structure.clos[i].description = row.querySelector("textarea").value.trim();
    state.structure.clos[i].bloom_level = row.querySelector("select").value;
  });
}

$("clos").onclick = (event) => {
  const index = event.target.dataset.remove;
  if (index === undefined) return;
  readClos();
  state.structure.clos.splice(Number(index), 1);
  drawClos();
};

$("add-clo").onclick = () => {
  readClos();
  const clos = state.structure.clos;
  const highest = Math.max(0, ...clos.map((clo) => Number((String(clo.id).match(/\d+/) || [0])[0])));
  clos.push({ id: `CLO-${highest + 1}`, description: "", bloom_level: "Not specified", plo_mapping: [] });
  drawClos();
  $("clos").lastElementChild.querySelector("textarea").focus();
};

$("approve").onclick = () => {
  readClos();
  const clos = state.structure.clos;
  const empty = clos.find((clo) => !clo.description);
  if (!clos.length) return showError(2, "Add at least one outcome.");
  if (empty) return showError(2, `Write a description for ${empty.id}, or remove it.`);
  if (!okToReplace()) return;
  run($("approve"), 2, "Saving", async () => {
    await api("/api/structure", { structure: state.structure });
    Object.assign(state, { approved: true, plan: [], exam: null, step: 3 });
    await makePlan();
  });
};

// ---------- Step 3: marks plan ----------
async function makePlan() {
  showError(3);
  const request = (makePlan.latest = (makePlan.latest || 0) + 1);
  try {
    const data = await api("/api/blueprint", {
      title: $("title").value, total_marks: $("total").value || 0,
      mcq_count: $("mcq").value || 0, short_count: $("short").value || 0, long_count: $("long").value || 0,
    });
    if (request !== makePlan.latest) return; // a newer change is on its way
    state.plan = data.blueprint;
  } catch (error) {
    if (request !== makePlan.latest) return;
    state.plan = [];
    showError(3, error.message);
  }
  state.exam = null;
  draw();
}

let saved = {};
$("plan").addEventListener("focusin", (event) => { saved = { input: event.target, value: event.target.value }; });
$("plan").addEventListener("input", (event) => {
  if (state.exam && !okToReplace()) { event.target.value = saved.value; return; }
  state.exam = null;
  state.plan = event.target.id === "title" ? state.plan : [];
  $("write").disabled = true;
  clearTimeout(makePlan.timer);
  makePlan.timer = setTimeout(makePlan, 250);
});
$("plan").onsubmit = (event) => event.preventDefault();

function drawSplit() {
  if (!state.plan.length) { $("split").innerHTML = ""; return; }
  const ids = [...new Set(state.plan.map((row) => row.clo))];
  $("split").innerHTML = `<table><thead><tr><th>Outcome</th><th>Questions</th><th>Marks</th></tr></thead><tbody>${ids.map((id) => {
    const rows = state.plan.filter((row) => row.clo === id);
    return `<tr><td>${esc(id)}</td><td>${rows.length}</td><td>${sum(rows)}</td></tr>`;
  }).join("")}</tbody></table>`;
}

async function writeQuestions() {
  const previous = state.exam;
  state.exam = null;
  state.editing = null;
  state.open.clear();
  draw();
  try { state.exam = (await api("/api/generate", { title: $("title").value })).exam; }
  catch (error) { state.exam = previous; throw error; } // keep the old exam if the AI fails
  state.step = 4;
  scrollTo(0, 0);
}

$("write").onclick = () => {
  if (okToReplace()) run($("write"), 3, "Writing the questions", writeQuestions);
};

// ---------- Step 4: review ----------
$("rewrite").onclick = () => {
  if (!okToReplace()) return;
  state.step = 3;
  run($("write"), 3, "Writing the questions", writeQuestions);
};
$("finish").onclick = () => go(5);

function drawChecks() {
  if (!state.exam) { $("checks").innerHTML = $("log").innerHTML = ""; return; }
  const issues = state.exam.issues || [];
  const total = sum(state.exam.questions), planned = sum(state.plan);
  $("checks").innerHTML = `
    <p class="tally ${total === planned ? "" : "bad"}">${total} of ${planned} marks, ${state.exam.questions.length} questions</p>
    ${issues.length
      ? `<ul class="issues">${issues.map((issue) => `<li>${esc(issue)}</li>`).join("")}</ul>`
      : `<p class="passed">The checker found no mistakes. It cannot tell if an answer is correct, so please read each one.</p>`}`;
  const count = (n) => (n === 0 ? "no mistakes" : n === 1 ? "1 mistake" : n + " mistakes");
  const log = state.exam.log || [];
  $("log").innerHTML = log.length ? `<h2>What the agent did</h2><ol>${log.map((entry) =>
    `<li>${esc(entry.step)}: ${entry.reason ? esc(entry.reason) : count(entry.mistakes)}</li>`).join("")}</ol>` : "";
}

async function saveQuestion(index, form) {
  const get = (name) => form.elements[name].value.trim();
  const exam = structuredClone(state.exam);
  Object.assign(exam.questions[index], {
    question: get("question"), answer: get("answer"), rubric: get("rubric"), marks: Number(get("marks")), clo: get("clo"),
    options: form.elements.options ? get("options").split("\n").map((o) => o.trim()).filter(Boolean) : exam.questions[index].options,
  });
  showError(4);
  try {
    state.exam = (await api("/api/exam", { exam })).exam;
    state.editing = null;
    toast(`Question ${index + 1} saved`);
  } catch (error) { showError(4, error.message); }
  draw();
}

$("paper").onclick = (event) => {
  const { edit, answer, cancel } = event.target.dataset;
  if (edit !== undefined) state.editing = Number(edit);
  else if (cancel !== undefined) state.editing = null;
  else if (answer !== undefined) {
    const index = Number(answer);
    if (!state.open.delete(index)) state.open.add(index);
  } else return;
  draw();
  if (edit !== undefined) $("paper").querySelector("form textarea").focus();
};
$("paper").onsubmit = (event) => {
  event.preventDefault();
  saveQuestion(state.editing, event.target);
};

// ---------- The exam paper ----------
function drawPaper() {
  const rows = state.exam ? state.exam.questions : state.plan;
  let body = `<p class="hint">Your exam paper will take shape here as you complete each step.</p>`;
  if (rows.length) {
    const numbered = rows.map((row, index) => ({ row, index }));
    const known = TYPES.map(([type]) => type);
    const groups = [...TYPES, ["Other", "Other questions"]];
    body = groups.map(([type, heading]) => {
      const list = numbered.filter(({ row }) => (known.find((k) => String(row.type).toLowerCase().startsWith(k.toLowerCase())) || (/multiple/i.test(row.type) ? "MCQ" : "Other")) === type);
      return list.length ? `<h3>${heading}</h3>` + list.map(({ row, index }) => state.exam ? drawQuestion(row, index) : drawSlot(row, index)).join("") : "";
    }).join("");
  }
  $("paper").classList.toggle("busy", state.busy && state.step === 3);
  $("paper").innerHTML = `
    <h2>${esc($("title").value || "Untitled exam")}</h2>
    <p class="total">Total marks: ${rows.length ? sum(rows) : esc($("total").value)}</p>
    <div class="student"><span>Name</span><span>Roll no.</span></div>${body}`;
}

function drawSlot(row, index) {
  return `<div class="q slot"><span class="no">${index + 1}.</span>
    <div><div class="rule"></div><div class="meta"><span>${esc(row.clo)}</span><span>${esc(row.bloom_level)}</span></div></div>
    <span class="marks">${row.marks}</span></div>`;
}

function drawQuestion(q, index) {
  if (state.editing === index) return drawForm(q, index);
  const open = state.open.has(index), locked = state.editing !== null;
  return `<div class="q"><span class="no">${index + 1}.</span><div>
      <p>${esc(q.question) || "No question text"}</p>
      ${q.options.length ? `<ul>${q.options.map((option) => `<li>${esc(option)}</li>`).join("")}</ul>` : ""}
      <div class="meta"><span>${esc(q.clo)}</span><span>${esc(q.bloom_level)}</span>
        ${state.step === 4 ? `<button class="quiet" data-answer="${index}" aria-expanded="${open}" ${locked ? "disabled" : ""}>${open ? "Hide answer" : "Show answer"}</button>
        <button class="quiet" data-edit="${index}" aria-label="Edit question ${index + 1}" ${locked ? "disabled" : ""}>Edit</button>` : ""}</div>
      ${open && state.step === 4 ? `<div class="key"><p><b>Answer:</b> ${esc(q.answer) || "Missing"}</p><p><b>Rubric:</b> ${esc(q.rubric) || "Missing"}</p></div>` : ""}
    </div><span class="marks">${q.marks}</span></div>`;
}

function drawForm(q, index) {
  const area = (label, name, value) => `<label class="wide">${label}<textarea name="${name}">${esc(value)}</textarea></label>`;
  const ids = [...new Set([...state.structure.clos.map((clo) => clo.id), q.clo])];
  return `<div class="q"><span class="no">${index + 1}.</span><form>
      ${area("Question", "question", q.question)}
      ${q.options.length || /mcq|multiple/i.test(q.type) ? area("Options, one on each line", "options", q.options.join("\n")) : ""}
      ${area("Answer", "answer", q.answer)}${area("Rubric", "rubric", q.rubric)}
      <label>Marks<input name="marks" type="number" min="1" max="500" required value="${q.marks}"></label>
      <label>Outcome<select name="clo">${ids.map((id) => `<option ${id === q.clo ? "selected" : ""}>${esc(id)}</option>`).join("")}</select></label>
      <div class="row"><button class="primary">Save question</button><button type="button" class="quiet" data-cancel>Cancel</button></div>
    </form></div>`;
}

// ---------- Lists: old papers and earlier exams ----------
function drawLists() {
  $("old-papers").innerHTML = state.oldPapers.map((name, i) =>
    `<li><span>${esc(name)}</span><button class="quiet" data-old="${i}" aria-label="Remove ${esc(name)}">Remove</button></li>`).join("");
  $("earlier").hidden = !state.history.length;
  const rows = state.history.map(([id, title, date]) =>
    `<li><button class="quiet" data-open="${id}">${esc(title)}</button><time>${esc(new Date(date).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }))}</time></li>`).join("");
  document.querySelectorAll("[data-history]").forEach((list) => { list.innerHTML = rows; });
}

async function loadHistory() {
  try { state.history = (await api("/api/status")).history; drawLists(); } catch { /* the list is optional */ }
}

document.querySelectorAll("[data-history]").forEach((list) => {
  list.onclick = async (event) => {
    const id = event.target.dataset.open;
    if (!id || state.busy) return;
    if (state.file && !state.exam && !confirm("This closes the course file you are working on. Continue?")) return;
    try {
      await api("/api/open/" + id, {});
      state.editing = null;
      state.open.clear();
      await load();
    } catch (error) { showError(state.step, error.message); }
  };
});

// ---------- Start: bring back the work after a page refresh ----------
async function load() {
  const data = await api("/api/status");
  $("key-notice").hidden = data.ai_ready;
  Object.assign(state, {
    file: data.filename ? { name: data.filename, characters: data.characters } : null, oldPapers: data.old_papers, history: data.history,
    structure: data.structure, approved: data.approved, plan: data.blueprint, exam: data.exam,
  });
  if (data.title) $("title").value = data.title;
  if (data.blueprint.length) {
    const count = (type) => data.blueprint.filter((row) => row.type === type).length;
    $("total").value = sum(data.blueprint);
    $("mcq").value = count("MCQ"); $("short").value = count("Short"); $("long").value = count("Long");
  }
  if (state.structure) drawClos();
  go(state.exam ? 4 : state.approved ? 3 : state.structure ? 2 : 1);
}

document.querySelectorAll("[data-go]").forEach((button) => { button.onclick = () => go(Number(button.dataset.go)); });
load().catch((error) => { draw(); showError(1, error.message); });
