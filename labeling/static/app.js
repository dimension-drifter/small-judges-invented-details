// Token indices come from the server; this file never computes character offsets.
const $ = (id) => document.getElementById(id);
let note = null, state = null, anchor = null, pending = null, dragStart = null, dragging = false;
let shownAt = 0, baseSeconds = 0, timer = null;

const key = (s) => `${s.start}-${s.end}`;
const spanText = (s) => note.tokens.slice(s.start, s.end).map((t, i) => (i ? t.gap : "") + t.t).join("");
const seconds = () => baseSeconds + (Date.now() - shownAt) / 1000;

async function load(pos) {
  note = await (await fetch(`/api/note/${pos}`)).json();
  const s = note.saved || {};
  state = {
    spans: s.spans || [], usefulness: s.usefulness ?? null, comment: s.comment || "", answers: s.answers || {},
    complete: !!s.complete, no_specifics: !!s.no_specifics,
  };
  baseSeconds = s.seconds || 0;
  shownAt = Date.now();
  anchor = pending = dragStart = null;
  dragging = false;
  $("sheet").textContent = note.sheet;
  if ($("detail")) {
    $("detail").hidden = !("detail" in note);
    if ("detail" in note) $("detail").textContent = "Detail to check: " + (note.detail ?? "(missing from record)");
  }
  $("comment").value = state.comment;
  render(note.n_complete);
}

function renderStatus() {
  const st = $("status");
  st.className = state.complete ? "done" : "";
  st.textContent = state.complete ? (state.no_specifics ? "Saved — Complete (no specifics)" : "Saved — Complete") : "Draft (not marked complete)";
}

function renderPending() {
  if (!MODE_HAS_SPANS) return;
  document.querySelectorAll("#note .tok").forEach((el, i) => {
    el.classList.toggle("pending", !!(pending && pending[0] <= i && i < pending[1]));
  });
  const info = $("sel-info"), btns = $("sel-buttons");
  if (!pending) {
    info.textContent = "Drag across words above (or click first & last word) to highlight a specific claim.";
    btns.hidden = true;
  } else {
    const txt = spanText({ start: pending[0], end: pending[1] });
    info.textContent = anchor !== null
      ? `Selected "${txt}" — click end word to extend, or label now:`
      : `Selected "${txt}" — choose label (or press S / U / E):`;
    btns.hidden = false;
  }
}

function render(nComplete) {
  if (nComplete !== undefined) $("progress").textContent = `Note ${note.pos + 1} of ${note.total} · ${nComplete} complete`;
  const p = $("note");
  p.replaceChildren();
  note.tokens.forEach((t, i) => {
    p.append(t.gap);
    const el = document.createElement("span");
    el.textContent = t.t;
    el.className = "tok";
    const cover = state.spans.find((s) => s.start <= i && i < s.end);
    if (cover) el.classList.add(cover.label);
    if (MODE_HAS_SPANS) {
      el.onmousedown = (ev) => startToken(ev, i);
      el.onmouseenter = () => hoverToken(i);
    }
    p.append(el);
  });
  if (MODE_HAS_SPANS) {
    renderPending();
    renderSpans();
    document.querySelectorAll("input[name=usefulness]").forEach((r) => (r.checked = Number(r.value) === state.usefulness));
  }
  for (const q in QUESTIONS) {
    document.querySelectorAll(`input[name=${q}]`).forEach((r) => (r.checked = r.value === state.answers[q]));
  }
  renderStatus();
}

function renderSpans() {
  const body = $("spans");
  body.replaceChildren();
  state.spans.sort((a, b) => a.start - b.start || a.end - b.end);
  if (!state.spans.length) {
    const tr = document.createElement("tr");
    tr.className = "empty-row";
    tr.innerHTML = `<td colspan="6">No specifics marked yet. Highlight claims in the note above, or use "No specifics" below if there are none.</td>`;
    body.append(tr);
    return;
  }
  for (const s of state.spans) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td><span class="span-chip"></span></td>
      <td><select class="label">
        <option value="s">s — Supported</option>
        <option value="u">u — Unsupported</option>
        <option value="e">e — Exaggerated</option>
      </select></td>
      <td><label><input type="checkbox" class="relevant"> Relevant</label></td>
      <td><select class="dup"><option value="">—</option></select></td>
      <td><input type="text" class="comment" placeholder="e.g. hedged"></td>
      <td><button type="button" class="del">Remove</button></td>`;
    const chip = tr.querySelector(".span-chip");
    chip.textContent = spanText(s);
    chip.classList.add(s.label);
    const [label, relevant, dup, comment] = ["label", "relevant", "dup", "comment"].map((c) => tr.querySelector("." + c));
    state.spans.filter((o) => o !== s).forEach((o) => dup.add(new Option(`${spanText(o)}`, key(o))));
    label.value = s.label;
    relevant.checked = s.relevant;
    relevant.disabled = s.label !== "s";
    dup.value = s.duplicate_of ? s.duplicate_of.join("-") : "";
    comment.value = s.comment;
    label.onchange = () => { s.label = label.value; if (s.label !== "s") s.relevant = false; edit(); };
    relevant.onchange = () => { s.relevant = relevant.checked; edit(); };
    dup.onchange = () => { s.duplicate_of = dup.value ? dup.value.split("-").map(Number) : null; edit(); };
    comment.oninput = () => { s.comment = comment.value; softEdit(); };
    tr.querySelector(".del").onclick = () => {
      state.spans = state.spans.filter((o) => o !== s);
      state.spans.forEach((o) => { if (o.duplicate_of && o.duplicate_of.join("-") === key(s)) o.duplicate_of = null; });
      edit();
    };
    body.append(tr);
  }
}

function startToken(ev, i) {
  if (ev.button !== 0 || !MODE_HAS_SPANS) return;
  ev.preventDefault();
  if (anchor !== null) {
    pending = [Math.min(anchor, i), Math.max(anchor, i) + 1];
    anchor = null;
    dragging = false;
    renderPending();
  } else {
    dragStart = i;
    dragging = true;
    pending = [i, i + 1];
    renderPending();
  }
}

function hoverToken(i) {
  if (!dragging) return;
  pending = [Math.min(dragStart, i), Math.max(dragStart, i) + 1];
  renderPending();
}

window.addEventListener("mouseup", () => {
  if (!dragging) return;
  dragging = false;
  anchor = (pending && pending[1] - pending[0] === 1 && pending[0] === dragStart) ? dragStart : null;
  dragStart = null;
  renderPending();
});

function clearSelection() {
  anchor = pending = dragStart = null;
  dragging = false;
  renderPending();
}

function addSpan(label) {
  if (!pending) return;
  const existing = state.spans.find((s) => s.start === pending[0] && s.end === pending[1]);
  if (existing) { existing.label = label; if (label !== "s") existing.relevant = false; }
  else state.spans.push({ start: pending[0], end: pending[1], label, relevant: false, duplicate_of: null, comment: "" });
  anchor = pending = null;
  edit();
}

// Text typing marks draft without rebuilding DOM so focus stays in the input.
function softEdit() {
  state.complete = false;
  state.no_specifics = false;
  renderStatus();
  clearTimeout(timer);
  timer = setTimeout(save, 800);
}

function edit() {
  state.complete = false;
  state.no_specifics = false;
  render();
  clearTimeout(timer);
  timer = setTimeout(save, 800);
}

async function save() {
  clearTimeout(timer);
  const r = await fetch("/api/save", {
    method: "POST", headers: { "Content-Type": "application/json" }, keepalive: true,
    body: JSON.stringify({ note_id: note.note_id, ...state, seconds: seconds() }),
  });
  const d = await r.json();
  if (!d.ok) {
    state.complete = false;
    state.no_specifics = false;
    render();
    $("status").className = "error";
    $("status").textContent = d.error;
    return false;
  }
  render(d.n_complete);
  return true;
}

async function finish(noSpecifics) {
  state.complete = true;
  state.no_specifics = noSpecifics;
  await save();
}

async function go(delta) {
  if (!(await save())) return;
  await load(note.pos + delta);
}

document.addEventListener("keydown", (ev) => {
  const t = ev.target;
  if (t.tagName === "TEXTAREA" || t.tagName === "SELECT" || (t.tagName === "INPUT" && t.type === "text")) return;
  const k = ev.key.toLowerCase();
  if (ev.key === "Escape") clearSelection();
  else if (pending && ["s", "u", "e"].includes(k)) addSpan(k);
  else if (MODE_HAS_SPANS && ["1", "2", "3"].includes(k)) { state.usefulness = Number(k); edit(); }
});
if ($("sel-buttons")) {
  $("sel-buttons").querySelectorAll("button[data-label]").forEach((b) => (b.onclick = () => addSpan(b.dataset.label)));
  $("clear-sel").onclick = clearSelection;
}
document.querySelectorAll("input[name=usefulness]").forEach((r) => (r.onchange = () => { state.usefulness = Number(r.value); edit(); }));
for (const q in QUESTIONS) {
  document.querySelectorAll(`input[name=${q}]`).forEach((r) => (r.onchange = () => { state.answers[q] = r.value; edit(); }));
}
$("comment").oninput = () => { state.comment = $("comment").value; softEdit(); };
$("complete").onclick = () => finish(false);
if ($("nospec")) $("nospec").onclick = () => finish(true);
$("prev").onclick = () => go(-1);
$("next").onclick = () => go(1);
window.addEventListener("beforeunload", () => { if (note) save(); });
load(START);
