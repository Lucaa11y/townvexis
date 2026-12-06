// In This Town – local UI (vanilla JS, no build step)
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let previewStory = null, count = 1, selectedPid = null;

async function api(url, opts = {}) {
  if (opts.body && typeof opts.body !== "string" && !(opts.body instanceof FormData)) {
    opts.body = JSON.stringify(opts.body); opts.headers = {"Content-Type": "application/json"};
  }
  const r = await fetch(url, opts);
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch {} throw new Error(m); }
  return r.headers.get("content-type")?.includes("json") ? r.json() : r;
}
function toast(msg, ms = 4000) { const t = $("#toast"); t.textContent = msg; t.style.display = "block"; clearTimeout(t._h); t._h = setTimeout(() => t.style.display = "none", ms); }
function busy(btn, on, label) { if (on) { btn._l = btn.textContent; btn.textContent = label || "…"; btn.disabled = true; } else { btn.textContent = btn._l; btn.disabled = false; } }
function openModal(src, cap) { $("#modalImg").src = src; $("#modalCap").textContent = cap || ""; $("#modal").classList.remove("hidden"); }
function closeModal() { $("#modal").classList.add("hidden"); }

// ---------------------------------------------------------------- tabs
$$("#tabs button").forEach(b => b.onclick = () => {
  $$("#tabs button").forEach(x => x.classList.toggle("active", x === b));
  $$(".tab").forEach(t => t.classList.toggle("active", t.id === b.dataset.tab));
  if (b.dataset.tab === "history") loadHistory();
  if (b.dataset.tab === "library") loadLibrary();
  if (b.dataset.tab === "audio") loadAudio();
});

// ---------------------------------------------------------------- create
$$("input[name=mode]").forEach(r => r.onchange = () => {
  const m = $("input[name=mode]:checked").value;
  $("#idea").disabled = m !== "idea"; $("#theme").disabled = m !== "theme"; $("#script").disabled = m !== "script";
  previewStory = null;
});
function storyParams() {
  const m = $("input[name=mode]:checked").value;
  return { idea: m === "idea" ? $("#idea").value.trim() : null, theme: m === "theme" ? $("#theme").value : null,
           script: m === "script" ? $("#script").value.trim() : null };
}
function renderStory(st, el) {
  const s = st.score || {};
  const pill = (k, v) => `<span class="pill ${v >= 70 ? "ok" : v >= 55 ? "warn" : "bad"}">${k} ${Math.round(v)}</span>`;
  el.innerHTML = `<h3 style="margin:0 0 6px">${esc(st.title)}</h3>
    <div class="scores">${pill("Gesamt", s.total)}${pill("Hook", s.hook)}${pill("Struktur", s.structure)}${pill("Spannung", s.tension)}${pill("Klarheit", s.clarity)}${pill("Originalität", s.originality)}
    <span class="pill">${s.words} Wörter · ~${s.est_seconds}s</span><span class="pill">Quelle: ${esc(st.source || "kit")}</span></div>
    ${critiqueHtml(st)}
    ${st.beats.map((b, i) => { const q = st.critique && st.critique.beats[i];
      const bad = q && !q.ok ? `<div class="small" style="color:var(--bad)">⚠ ${q.issues.map(esc).join(" · ")}</div>` : "";
      const why = b.why ? `<div class="small muted">Warum: ${esc(b.why)} · Bedeutung: ${esc(b.stakes || "–")}</div>` : "";
      return `<div class="beat ${b.phase}"><span class="ph">${b.phase}</span>${esc(b.text)}
      <span class="small muted"> · ${esc(b.loc || "")}</span>${why}${bad}</div>`; }).join("")}`;
}
const CRIT_DE = {originality: "Originalität", clarity: "Verständlichkeit", logic: "Logik", character: "Figurenentwicklung",
  motivation: "Motivation", tension: "Spannung", action: "Action", emotion: "Emotion", hook: "Hook", twist: "Twist",
  feasibility: "Umsetzbarkeit", ending: "Ende"};
function critiqueHtml(st) {
  const c = st.critique; if (!c) return "";
  const p = (k, v) => `<span class="pill ${v >= 75 ? "ok" : v >= 60 ? "warn" : "bad"}">${CRIT_DE[k] || k} ${Math.round(v)}</span>`;
  const drafts = (st.drafts || []).slice(0, 5).map(d => `${esc(d.title)} (${esc(d.variant)}): ${d.total}`).join(" · ");
  return `<div class="small"><b>Story-QA:</b> ${c.passed ? '<span class="pill ok">bestanden</span>' : '<span class="pill warn">mit Hinweisen</span>'} Gesamt ${c.total}, ~${c.est_seconds}s</div>
    <div class="scores">${Object.entries(c.scores).map(([k, v]) => p(k, v)).join("")}</div>
    ${c.issues.length ? `<div class="small muted">Hinweise: ${c.issues.map(esc).join(" · ")}</div>` : ""}
    ${(st.revision || []).length ? `<div class="small muted">Überarbeitet: ${st.revision.map(esc).join(" · ")}</div>` : ""}
    ${drafts ? `<div class="small muted">Verglichene Entwürfe: ${drafts}</div>` : ""}`;
}
$("#btnPreview").onclick = async e => {
  const b = e.target; busy(b, true, "Schreibe…");
  try { previewStory = await api("/api/story/preview", {method: "POST", body: storyParams()}); renderStory(previewStory, $("#storyPreview")); }
  catch (err) { $("#storyPreview").innerHTML = `<p class="err">${esc(err.message)}</p>`; }
  busy(b, false);
};
$$("#countSeg button").forEach(b => b.onclick = () => { count = +b.dataset.n; $("#countCustom").value = "";
  $$("#countSeg button").forEach(x => x.classList.toggle("active", x === b)); });
$("#btnGenerate").onclick = async e => {
  const n = +$("#countCustom").value || count;
  const body = {kind: "produce", count: n, ...storyParams()};
  if (previewStory) body.story = previewStory;
  try {
    const jobs = await api("/api/jobs", {method: "POST", body});
    toast(`${jobs.length} Video(s) in die Warteschlange gestellt.`);
    previewStory = null; $("#storyPreview").innerHTML = '<p class="muted">Gestartet – siehe Tab „Fortschritt“.</p>';
    $('[data-tab=jobs]').click();
  } catch (err) { toast("Fehler: " + err.message, 8000); }
};

// ---------------------------------------------------------------- jobs
const STEP_DE = {story: "Geschichte", tts: "Sprache", plan: "Planung", render: "3D-Rendern", mix: "Audio-Mix", composite: "Schnitt & Untertitel", qa: "Qualitätskontrolle", metadata: "Metadaten"};
async function pollJobs() {
  try {
    const jobs = await api("/api/jobs");
    const active = jobs.filter(j => j.status === "queued" || j.status === "running").length;
    $("#jobcount").textContent = active || "";
    $("#jobList").innerHTML = jobs.length ? jobs.slice().reverse().map(j => `
      <div class="job"><div class="row" style="justify-content:space-between">
        <b>${j.kind === "produce" ? "Neues Video" : j.kind === "resume" ? "Fortsetzen" : "Einstellung neu"} ${j.pid ? "· " + esc(j.pid) : ""}</b>
        <span class="pill ${j.status === "done" ? "ok" : j.status === "error" ? "bad" : j.status === "running" ? "warn" : ""}">${j.status}</span></div>
        <div class="bar"><i style="width:${(j.progress * 100).toFixed(1)}%"></i></div>
        <div class="small muted">${STEP_DE[j.step] || j.step || "wartet"} – ${esc(j.message || "")} ${(j.progress * 100).toFixed(0)}%</div>
        ${j.error ? `<div class="err">${esc(j.error)}</div>` : ""}
        ${j.result ? `<div class="small">Fertig: QA ${j.result.passed ? "bestanden" : `mit ${j.result.fails} Problem(en)`} – <a href="#" onclick="showProd('${j.pid}');return false">ansehen</a></div>` : ""}
        ${(j.status === "queued" || j.status === "running") ? `<button class="danger" onclick="cancelJob('${j.id}')">Abbrechen</button>` : ""}
      </div>`).join("") : '<p class="muted">Keine Aufträge.</p>';
  } catch {}
}
async function cancelJob(id) { await api(`/api/jobs/${id}/cancel`, {method: "POST"}); pollJobs(); }
setInterval(pollJobs, 2500); pollJobs();

// ---------------------------------------------------------------- history
async function loadHistory() {
  const ps = await api("/api/productions");
  $("#prodList").innerHTML = ps.length ? ps.map(p => `<div class="prod ${p.id === selectedPid ? "sel" : ""}" onclick="showProd('${p.id}')">
     <b>${esc(p.title || p.id)}</b><br><span class="small muted">${new Date(p.created * 1000).toLocaleString()} · ${esc(p.status)}${p.error ? " · Fehler" : ""}</span></div>`).join("")
    : '<p class="muted">Noch keine Videos.</p>';
}
async function showProd(pid) {
  selectedPid = pid; $('[data-tab=history]').classList.contains("active") || $('[data-tab=history]').click();
  const d = await api(`/api/productions/${pid}`); loadHistory();
  const meta = d.meta || {}, qa = d.qa || {checks: []}, st = d.story;
  const has = d.files.includes("final.mp4");
  const badShots = new Set((qa.frame_analysis || {}).bad_shots || []);
  const stCls = s => ({pass: "ok", fail: "bad", warn: "warn", human: "human"}[s] || "");
  $("#prodDetail").innerHTML = `
   <div class="detail-top"><div>
     ${has ? `<video src="/api/productions/${pid}/file/final.mp4" controls playsinline></video>` : '<p class="muted">Video noch nicht fertig.</p>'}
     <div class="row">${has ? `<a href="/api/productions/${pid}/export"><button class="primary">⬇ Export (ZIP)</button></a>` : ""}
       ${d.db && d.db.status === "running" ? '<span class="pill warn">läuft gerade</span>' : `<button onclick="resumeProd('${pid}')">Fortsetzen / neu prüfen</button>`}</div>
     ${has ? `<div class="row"><button class="secondary" onclick="approve('${pid}')">✔ Geprüft – bereit zum Hochladen</button></div>
       <p class="small muted">Es wird nichts automatisch veröffentlicht. Lade das Video selbst in YouTube Studio hoch.</p>` : ""}
     ${d.db && d.db.error ? `<p class="err">${esc(d.db.error)}</p><button onclick="showLog('${pid}')">Log anzeigen</button>` : ""}
   </div><div>
     <h3>${esc(meta.title || (st && st.title) || pid)}</h3>
     ${meta.description ? `<pre class="meta">${esc(meta.description)}</pre>` : ""}
     ${meta.assessment ? `<div class="small">${Object.entries(meta.assessment).map(([k, v]) => `<div><b>${esc(k)}</b>: ${esc(v)}</div>`).join("")}</div>` : ""}
     ${meta.policy_notes ? `<details><summary class="small">YouTube-Richtlinien-Hinweise</summary><ul class="small">${meta.policy_notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul></details>` : ""}
   </div></div>
   <h3>Qualitätskontrolle ${qa.passed ? '<span class="pill ok">bestanden</span>' : qa.checks.length ? '<span class="pill warn">mit Hinweisen</span>' : ""}</h3>
   <table class="qa">${qa.checks.map(c => `<tr><td><span class="pill ${stCls(c.status)}">${c.status === "human" ? "manuell prüfen" : c.status}</span></td><td><b>${esc(c.name)}</b><br><span class="muted">${esc(c.detail || "")}</span></td><td>${esc(typeof c.value === "object" ? JSON.stringify(c.value) : c.value)}</td></tr>`).join("")}</table>
   <h3>Einstellungen (Shots)</h3>
   <p class="small muted">Klick auf „Neu“ wählt eine andere Kamera für diese Einstellung – nur deren Bilder werden neu gerendert.</p>
   <div class="shots">${d.shots.map((s, i) => `<div class="shot ${badShots.has(i) ? "bad" : ""}">
     <img loading="lazy" src="/api/productions/${pid}/shot/${i}.jpg" onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'ph',textContent:'noch nicht gerendert',style:'aspect-ratio:9/16;font-size:11px;display:flex;align-items:center;justify-content:center;background:#0b0c10;border-radius:6px'}))" onclick="openModal(this.src,'Shot ${i}: ${s.kind} – ${esc(s.subject)}')">
     ${i}: ${s.kind}<br>${esc(s.subject)} ${has ? `<button onclick="regenShot('${pid}',${i})">Neu</button>` : ""}</div>`).join("")}</div>
   ${st ? `<h3>Geschichte bearbeiten</h3><p class="small muted">Ändere Sätze und erzeuge daraus ein neues Video (Szenen, Figuren und Orte bleiben erhalten).</p>
     ${st.beats.map((b, i) => `<div class="beat ${b.phase}"><span class="ph">${b.phase}</span><textarea class="edit" rows="2" data-i="${i}">${esc(b.text)}</textarea></div>`).join("")}
     <button class="primary" onclick="editStory('${pid}')">Bearbeitete Version erzeugen</button>` : ""}`;
}
async function regenShot(pid, i) { await api("/api/jobs", {method: "POST", body: {kind: "regenerate_shot", pid, shot: i}}); toast(`Shot ${i} wird neu erzeugt.`); }
async function resumeProd(pid) { await api("/api/jobs", {method: "POST", body: {kind: "resume", pid}}); toast("Fortsetzen gestartet."); }
async function approve(pid) { const r = await api(`/api/productions/${pid}/approve`, {method: "POST"}); toast(r.note, 7000); }
async function showLog(pid) { const r = await api(`/api/productions/${pid}/log`); openModal("", ""); $("#modalCap").innerHTML = `<pre class="meta" style="max-width:80vw;max-height:70vh;overflow:auto;text-align:left">${esc(r.error || "")}\n\n${esc(r.render_log_tail)}</pre>`; }
async function editStory(pid) {
  const texts = $$("#prodDetail textarea.edit").map(t => t.value);
  try { await api(`/api/productions/${pid}/edit`, {method: "POST", body: {texts}}); toast("Bearbeitete Version wird erzeugt."); $('[data-tab=jobs]').click(); }
  catch (e) { toast("Fehler: " + e.message, 8000); }
}

// ---------------------------------------------------------------- audio
async function loadAudio() {
  const [st, vs] = await Promise.all([api("/api/status"), api("/api/voices")]);
  $("#voice").innerHTML = vs.map(v => `<option ${v === st.voice ? "selected" : ""}>${v}</option>`).join("");
  $("#speed").value = st.speed;
  $("#musicStatus").innerHTML = st.music.present
    ? `<span class="pill ok">Musik hinterlegt</span> ${esc(st.music.file)}`
    : `<span class="pill bad">Keine Musik</span> Es gibt keine Ersatzmusik. Bitte lade die Datei hoch (erwarteter Pfad: <code>${esc(st.music.configured_path)}</code>). Bis dahin bricht die Produktion mit einem Hinweis ab.`;
  $("#musicRights").checked = !!st.music.rights_confirmed;
}
$("#btnVoice").onclick = async e => {
  busy(e.target, true, "Erzeuge…");
  try { const r = await api("/api/voice/test", {method: "POST", body: {voice: $("#voice").value, speed: +$("#speed").value, text: $("#voiceText").value}});
        $("#voiceAudio").src = r.url; $("#voiceAudio").play(); $("#voiceInfo").textContent = `${r.seconds}s, ${r.words.length} Wörter mit Zeitstempeln`; }
  catch (err) { toast(err.message, 8000); }
  busy(e.target, false);
};
$("#btnVoiceSave").onclick = async () => { await api("/api/voice/save", {method: "POST", body: {voice: $("#voice").value, speed: +$("#speed").value}}); toast("Stimme gespeichert."); };
$("#btnUpload").onclick = async e => {
  const f = $("#musicFile").files[0]; if (!f) return toast("Bitte zuerst eine Datei wählen.");
  const fd = new FormData(); fd.append("file", f); busy(e.target, true, "Lade hoch…");
  try { await api("/api/music/upload", {method: "POST", body: fd}); toast("Musik gespeichert."); loadAudio(); } catch (err) { toast(err.message, 8000); }
  busy(e.target, false);
};
$("#musicRights").onchange = async e => {
  await api("/api/music/rights", {method: "POST", body: {confirmed: e.target.checked}});
  toast(e.target.checked ? "Nutzungsrechte bestätigt." : "Bestätigung zurückgenommen – die QA meldet die Musik wieder zur Prüfung.");
};
$("#btnMusicTest").onclick = async e => {
  busy(e.target, true, "Mische…");
  try { const r = await api("/api/music/test", {method: "POST"}); $("#musicAudio").src = r.url; $("#musicAudio").play();
        $("#musicInfo").textContent = `Musik ${r.voice_music_ratio_db} dB unter der Stimme (Ziel 15–22 dB, gemessen) · Lautheit auf -14 LUFS normalisiert, True Peak ≤ -1.5 dB`; }
  catch (err) { toast(err.message, 8000); }
  busy(e.target, false);
};

// ---------------------------------------------------------------- library
let libLoaded = false;
async function loadLibrary() {
  if (libLoaded) return; libLoaded = true;
  const L = await api("/api/library");
  const tile = (kind, id, label, sub, cached) => `<div class="tile">${cached
      ? `<img loading="lazy" src="/api/library/preview/${kind}/${id}.jpg" onclick="openModal(this.src,'${esc(label)}')">`
      : `<div class="ph" onclick="loadPrev(this,'${kind}','${id}')">Vorschau rendern</div>`}<b>${esc(label)}</b><br><span class="muted">${esc(sub)}</span></div>`;
  $("#charGrid").innerHTML = L.characters.map(c => tile("char", c.id, c.name, `${c.age}, ${c.outfit}${c.hat ? ", " + c.hat : ""}`, c.cached)).join("");
  $("#locGrid").innerHTML = L.locations.map(l => tile("loc", l.id, l.label, l.interior ? "innen" : "außen", l.cached)).join("");
  const C = L.catalogue;
  $("#catalogue").innerHTML = Object.entries(C).map(([k, v]) => `<p><b>${esc(k)}</b> (${v.length}): ${v.map(esc).join(", ")}</p>`).join("");
}
async function loadPrev(el, kind, id) {
  el.textContent = "rendert…";
  const url = `/api/library/preview/${kind}/${id}.jpg`;
  const img = new Image(); img.onload = () => { img.onclick = () => openModal(url, id); el.replaceWith(img); };
  img.onerror = () => el.textContent = "Fehler – erneut klicken"; img.src = url;
}
$("#btnCast").onclick = () => openModal("/api/library/preview/cast/all.jpg", "Wiederkehrende Besetzung");

// ---------------------------------------------------------------- init
(async () => {
  try {
    const th = await api("/api/story/themes");
    $("#theme").innerHTML = th.map(t => `<option>${esc(t)}</option>`).join("");
    const st = await api("/api/status");
    $("#statusLine").innerHTML = `Stimme: ${esc(st.voice)} · Musik: ${st.music.present ? (st.music.rights_confirmed ? "eigene Datei, Rechte bestätigt" : "eigene Datei, Rechte noch nicht bestätigt") : "FEHLT (siehe Stimme & Musik)"} · Geschichten-KI (Ollama): ${st.ollama ? "aktiv" : "aus – eingebaute Geschichten"} · ${st.stories_used} Geschichten bereits verwendet · Ausgabe ${st.video.width}×${st.video.height}, ${st.video.fps} FPS, max. ${st.video.max_seconds}s`;
  } catch (e) { toast("Server nicht erreichbar: " + e.message, 10000); }
})();
