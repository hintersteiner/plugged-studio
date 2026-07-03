/* Plugged Studio – Frontend (Vanilla JS SPA) */
"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const view = $("#view");

const state = {
  currentView: "dashboard",
  producers: [],
  filters: { search: "", status: "", artist: "", source: "", ready: false, sort: "score" },
  kanban: false,
  job: null,            // aktueller Scan-Job
  jobTimer: null,
  previewSelection: new Set(),
  drawerProducer: null,
};

/* ---------------- Helpers ---------------- */

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
  return res.json();
}

function toast(msg, type = "") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

function scoreBadge(score) {
  return `<span class="meter" title="Reachout-Score ${score}/100">` +
    `<span class="meter-track"><span class="meter-fill" style="width:${score}%"></span></span>` +
    `<span class="meter-num">${score}</span></span>`;
}

function statusBadge(status) {
  return `<span class="status status-${esc(status)}"><i class="led"></i>${esc(status)}</span>`;
}

function confBadge(conf) {
  return conf ? `<span class="conf conf-${esc(conf)}"><i class="led"></i>${esc(conf)}</span>` : "";
}

function contactLink(c) {
  const h = c.handle_or_url;
  const urls = {
    instagram: `https://instagram.com/${h}`,
    twitter: `https://x.com/${h}`,
    tiktok: `https://tiktok.com/@${h}`,
    soundcloud: h.startsWith("http") ? h : `https://soundcloud.com/${h}`,
    email: `mailto:${h}`,
    website: h.startsWith("http") ? h : `https://${h}`,
    youtube: h.startsWith("http") ? h : `https://youtube.com/${h}`,
  };
  return urls[c.channel] || h;
}

/* ---------------- Router ---------------- */

const routes = { dashboard: renderDashboard, scan: renderScan, producers: renderProducers, settings: renderSettings };

function router() {
  const hash = location.hash.replace("#", "") || "dashboard";
  state.currentView = routes[hash] ? hash : "dashboard";
  document.querySelectorAll("#nav a").forEach(a =>
    a.classList.toggle("active", a.dataset.view === state.currentView));
  routes[state.currentView]();
}
window.addEventListener("hashchange", router);
window.addEventListener("DOMContentLoaded", () => { router(); checkForUpdate(); });

/* ---------------- Auto-Update (GitHub-Sync) ---------------- */

async function checkForUpdate() {
  try {
    const res = await api("/api/update/check");
    if (res.available) showUpdateBanner(res);
  } catch { /* offline oder kein Repo – still bleiben */ }
}

function showUpdateBanner(info) {
  if ($("#update-banner")) return;
  const el = document.createElement("div");
  el.className = "update-banner";
  el.id = "update-banner";
  el.innerHTML = `
    <span><strong>Update verfügbar</strong> – ${info.behind} neue Änderung${info.behind > 1 ? "en" : ""}:
    „${esc(info.message)}“ (${esc(info.date)})</span>
    <span class="flex-spacer"></span>
    <button class="btn btn-sm" onclick="installUpdate(this)">Update installieren</button>
    <button class="btn btn-ghost btn-sm" onclick="this.parentElement.remove()">Später</button>`;
  document.body.appendChild(el);
}

async function installUpdate(btn) {
  btn.disabled = true;
  btn.textContent = "Installiere ...";
  try {
    await api("/api/update/install", { method: "POST" });
    $("#update-banner").innerHTML = `
      <span><strong>Update installiert.</strong> Bitte die App einmal schließen und neu starten
      (Launcher erneut öffnen) – dann läuft die neue Version.</span>`;
    toast("Update installiert – Neustart nötig", "success");
  } catch (e) {
    btn.disabled = false;
    btn.textContent = "Update installieren";
    toast(e.message, "error");
  }
}

/* ---------------- Dashboard ---------------- */

async function renderDashboard() {
  view.innerHTML = `<div class="page-title">Dashboard</div>
    <div class="page-sub">Überblick über deine Producer-Pipeline</div>
    <div id="dash-body">Lade ...</div>`;
  try {
    const [a, scans, producers] = await Promise.all([
      api("/api/analytics"), api("/api/scans"),
      api("/api/producers?ready=true&sort=score"),
    ]);
    const maxN = Math.max(1, ...a.verlauf.map(v => v.n));
    const topSource = Object.entries(a.nach_quelle).sort((x, y) => y[1] - x[1])[0]?.[0] ?? "–";
    $("#dash-body").innerHTML = `
      <div class="kpi-strip">
        <div class="kpi volt"><div class="kpi-value">${a.producer_gesamt}</div><div class="kpi-label">Producer gesamt</div></div>
        <div class="kpi"><div class="kpi-value">${a.ready_to_contact}</div><div class="kpi-label">Ready to contact</div></div>
        <div class="kpi"><div class="kpi-value">${a.kontaktiert}</div><div class="kpi-label">Kontaktiert</div></div>
        <div class="kpi"><div class="kpi-value">${a.antwortquote}<span class="unit">%</span></div><div class="kpi-label">Antwortquote</div></div>
        <div class="kpi"><div class="kpi-value">${a.deals}</div><div class="kpi-label">Deals</div></div>
        <div class="kpi"><div class="kpi-value">${esc(topSource)}</div><div class="kpi-label">Stärkste Quelle</div></div>
      </div>
      <div class="grid grid-2">
        <div class="card">
          <h3>Top Producer <span class="src">READY</span></h3>
          ${producers.length ? `<table><thead><tr><th>Name</th><th>Score</th><th>Instagram</th><th>Status</th></tr></thead>
            <tbody>${producers.slice(0, 8).map(p => `
              <tr onclick="openDrawer(${p.id})">
                <td><strong>${esc(p.name)}</strong></td>
                <td>${scoreBadge(p.reachout_score)}</td>
                <td class="mono">${p.instagram ? "@" + esc(p.instagram) : '<span class="muted">–</span>'}</td>
                <td>${statusBadge(p.status)}</td>
              </tr>`).join("")}</tbody></table>`
        : `<div class="empty-state">Noch keine Producer.<br>Starte deinen ersten Scan unter <strong>Scannen</strong>.</div>`}
        </div>
        <div>
          <div class="card">
            <h3>Neue Producer <span class="src">30 TAGE</span></h3>
            <div class="mini-chart">${a.verlauf.map(v =>
              `<div class="bar" style="height:${Math.round(v.n / maxN * 100)}%" title="${esc(v.tag)}: ${v.n}"></div>`).join("") || '<span class="muted">Noch keine Daten</span>'}</div>
          </div>
          <div class="card">
            <h3>Scan-Verlauf</h3>
            ${scans.length ? scans.slice(0, 6).map(s =>
              `<div class="contact-row"><span class="chip">${esc(s.type)}</span> ${esc(s.query)}
               <span class="flex-spacer"></span><span class="mono muted">${s.result_count} Treffer</span></div>`).join("")
        : '<div class="empty-state">Noch keine Scans.</div>'}
          </div>
        </div>
      </div>`;
  } catch (e) {
    $("#dash-body").innerHTML = `<div class="card">Fehler: ${esc(e.message)}</div>`;
  }
}

/* ---------------- Scannen ---------------- */

function renderScan() {
  view.innerHTML = `
    <div class="page-title">Scannen</div>
    <div class="page-sub">Producer aus Genius und YouTube importieren – mit Vorschau vor dem Speichern</div>
    <div class="grid grid-2">
      <div class="card">
        <h3>Artist-Scanner <span class="src">GENIUS</span></h3>
        <p class="muted">Scannt die neuesten Songs eines Artists und zieht alle Producer-Credits.</p>
        <div class="form-row mt">
          <div><label>Artist suchen</label><input id="ga-q" placeholder="z. B. Gunna" onkeydown="if(event.key==='Enter')searchGeniusArtist()"></div>
          <div style="flex:0 0 110px"><label>Songs (5–50)</label><input id="ga-count" type="number" value="20" min="5" max="50"></div>
          <button class="btn" onclick="searchGeniusArtist()">Suchen</button>
        </div>
        <div id="ga-results" class="pick-list"></div>
      </div>
      <div class="card">
        <h3>Album-Scanner <span class="src">GENIUS</span></h3>
        <p class="muted">Scannt alle Tracks eines Albums inklusive Co-Producer und Additional Production.</p>
        <div class="form-row mt">
          <div><label>Album suchen</label><input id="gal-q" placeholder="z. B. DS4EVER" onkeydown="if(event.key==='Enter')searchGeniusAlbum()"></div>
          <button class="btn" onclick="searchGeniusAlbum()">Suchen</button>
        </div>
        <div id="gal-results" class="pick-list"></div>
      </div>
    </div>
    <div class="card">
      <h3>Type-Beat-Scanner <span class="src">YOUTUBE</span></h3>
      <p class="muted">Findet Beatmaker über Keyword-Suche (Standard: letzte 12 Monate). Instagram-Handles werden aus Video- und Kanalbeschreibung gezogen.</p>
      <div class="form-row mt">
        <div><label>Suchbegriff</label><input id="yt-q" placeholder='z. B. "gunna type beat" oder "dark trap beat"' onkeydown="if(event.key==='Enter')startYoutubeScan()"></div>
        <div style="flex:0 0 130px"><label>Max. Videos</label><input id="yt-max" type="number" value="40" min="5" max="100"></div>
        <button class="btn" onclick="startYoutubeScan()">Scan starten</button>
      </div>
    </div>
    <div class="card">
      <h3>Instagram-Anreicherung <span class="src">WEBSUCHE</span></h3>
      <p class="muted">Sucht per Websuche Instagram-Handles für alle Producer, die noch keins haben. Ergebnisse bekommen ein Confidence-Level (wahrscheinlich/unsicher) und werden per Cross-Check gegen Name und Credits geprüft.</p>
      <button class="btn btn-secondary mt" onclick="startEnrichAll()">Alle Producer ohne Instagram anreichern</button>
    </div>
    <div id="job-area"></div>`;
  if (state.job) pollJob(state.job.id);
}

async function searchGeniusArtist() {
  const q = $("#ga-q").value.trim();
  if (!q) return;
  $("#ga-results").innerHTML = '<span class="muted">Suche ...</span>';
  try {
    const artists = await api(`/api/genius/artists?q=${encodeURIComponent(q)}`);
    $("#ga-results").innerHTML = artists.length ? artists.slice(0, 6).map(a => `
      <div class="pick-item" onclick="startArtistScan(${a.id}, '${esc(a.name).replace(/'/g, "\\'")}')">
        ${a.image_url ? `<img src="${esc(a.image_url)}" alt="">` : "🎤"}
        <div><div>${esc(a.name)}</div><div class="p-sub">Genius-Artist #${a.id}</div></div>
      </div>`).join("") : '<span class="muted">Keine Treffer.</span>';
  } catch (e) {
    $("#ga-results").innerHTML = `<span class="muted">Fehler: ${esc(e.message)}</span>`;
  }
}

async function startArtistScan(artistId, name) {
  const count = parseInt($("#ga-count").value) || 20;
  try {
    state.job = await api("/api/scans", { method: "POST", body: { type: "genius_artist", query: name, artist_id: artistId, song_count: count } });
    toast(`Artist-Scan gestartet: ${name}`);
    pollJob(state.job.id);
  } catch (e) { toast(e.message, "error"); }
}

async function searchGeniusAlbum() {
  const q = $("#gal-q").value.trim();
  if (!q) return;
  $("#gal-results").innerHTML = '<span class="muted">Suche ...</span>';
  try {
    const albums = await api(`/api/genius/albums?q=${encodeURIComponent(q)}`);
    $("#gal-results").innerHTML = albums.length ? albums.slice(0, 6).map(a => `
      <div class="pick-item" onclick="startAlbumScan(${a.id}, '${esc(a.name + " – " + a.artist).replace(/'/g, "\\'")}')">
        ${a.cover_url ? `<img src="${esc(a.cover_url)}" alt="">` : "💿"}
        <div><div>${esc(a.name)}</div><div class="p-sub">${esc(a.artist)}</div></div>
      </div>`).join("") : '<span class="muted">Keine Treffer.</span>';
  } catch (e) {
    $("#gal-results").innerHTML = `<span class="muted">Fehler: ${esc(e.message)}</span>`;
  }
}

async function startAlbumScan(albumId, label) {
  try {
    state.job = await api("/api/scans", { method: "POST", body: { type: "genius_album", query: label, album_id: albumId } });
    toast(`Album-Scan gestartet: ${label}`);
    pollJob(state.job.id);
  } catch (e) { toast(e.message, "error"); }
}

async function startYoutubeScan() {
  const q = $("#yt-q").value.trim();
  if (!q) return;
  const max = parseInt($("#yt-max").value) || 40;
  try {
    state.job = await api("/api/scans", { method: "POST", body: { type: "youtube", keyword: q, query: q, max_results: max } });
    toast(`YouTube-Scan gestartet: ${q}`);
    pollJob(state.job.id);
  } catch (e) { toast(e.message, "error"); }
}

async function startEnrichAll() {
  try {
    state.job = await api("/api/enrich-all", { method: "POST" });
    toast("Anreicherung gestartet");
    pollJob(state.job.id);
  } catch (e) { toast(e.message, "error"); }
}

function pollJob(jobId) {
  clearTimeout(state.jobTimer);
  const area = $("#job-area");
  if (!area) return;
  const tick = async () => {
    try {
      const job = await api(`/api/jobs/${jobId}`);
      state.job = job;
      renderJob(job);
      if (job.status === "laeuft") {
        state.jobTimer = setTimeout(tick, 900);
      }
    } catch (e) {
      area.innerHTML = `<div class="card">Job-Fehler: ${esc(e.message)}</div>`;
    }
  };
  tick();
}

function renderJob(job) {
  const area = $("#job-area");
  if (!area) return;
  const pct = job.total ? Math.round(job.progress / job.total * 100) : 0;
  if (job.status === "laeuft") {
    area.innerHTML = `<div class="card">
      <h3>Scan läuft <span class="src">${esc(job.query).toUpperCase().slice(0, 24)}</span></h3>
      <div class="progress-wrap"><div class="progress-bar" style="width:${pct}%"></div></div>
      <div class="progress-msg"><i class="led led-run"></i>${esc(job.message)} · ${job.progress}/${job.total || "?"}</div>
    </div>`;
  } else if (job.status === "fehler") {
    area.innerHTML = `<div class="card"><h3>Scan fehlgeschlagen <span class="conf conf-unsicher"><i class="led"></i>fehler</span></h3>
      <p class="muted">${esc(job.error)}</p></div>`;
  } else if (job.status === "fertig") {
    if (Array.isArray(job.result)) {
      renderPreview(job);
    } else {
      area.innerHTML = `<div class="card"><h3>Anreicherung abgeschlossen <span class="conf conf-sicher"><i class="led"></i>fertig</span></h3>
        <p class="muted mono">${esc(JSON.stringify(job.result))}</p></div>`;
      toast("Anreicherung abgeschlossen", "success");
    }
  }
}

function renderPreview(job) {
  const area = $("#job-area");
  const items = job.result;
  state.previewSelection = new Set(items.map((_, i) => i));
  area.innerHTML = `<div class="card">
    <h3>Vorschau: ${items.length} Producer gefunden – „${esc(job.query)}“</h3>
    ${items.length ? `
    <p class="muted">Abwählen, was du nicht importieren willst. Duplikate werden beim Import automatisch zusammengeführt.</p>
    <table class="mt"><thead><tr><th></th><th>Producer</th><th>Credits</th><th>Kontakte</th></tr></thead>
      <tbody>${items.map((p, i) => `
        <tr>
          <td><input type="checkbox" checked onchange="togglePreview(${i}, this.checked)" onclick="event.stopPropagation()"></td>
          <td><strong>${esc(p.name)}</strong></td>
          <td>${p.credits.slice(0, 3).map(c => `<span class="chip">${esc(c.song || c.artist)}${c.role !== "haupt" ? " · " + esc(c.role) : ""}</span>`).join("")}
              ${p.credits.length > 3 ? `<span class="muted">+${p.credits.length - 3}</span>` : ""}</td>
          <td>${p.contacts.map(c => `<span class="chip">${esc(c.channel)}: ${esc(c.handle_or_url).slice(0, 24)} ${confBadge(c.confidence)}</span>`).join("") || '<span class="muted">–</span>'}</td>
        </tr>`).join("")}</tbody></table>
    <div class="mt">
      <button class="btn" onclick="importPreview('${job.id}')">Auswahl importieren</button>
      <button class="btn btn-secondary" onclick="state.job=null; $('#job-area').innerHTML=''">Verwerfen</button>
    </div>` : '<div class="empty-state">Keine Producer in diesem Scan gefunden.</div>'}
  </div>`;
}

function togglePreview(i, checked) {
  checked ? state.previewSelection.add(i) : state.previewSelection.delete(i);
}

async function importPreview(jobId) {
  try {
    const counts = await api(`/api/jobs/${jobId}/import`, {
      method: "POST", body: { indices: [...state.previewSelection] },
    });
    toast(`Importiert: ${counts.neu} neu, ${counts.zusammengefuehrt} zusammengeführt`, "success");
    state.job = null;
    location.hash = "producers";
  } catch (e) { toast(e.message, "error"); }
}

/* ---------------- Producer (CRM) ---------------- */

async function renderProducers() {
  view.innerHTML = `
    <div class="page-title">Producer</div>
    <div class="page-sub">Deine Outreach-Pipeline – sortiert nach Reachout-Score</div>
    <div class="card">
      <div class="form-row">
        <div><label>Suche</label><input id="f-search" value="${esc(state.filters.search)}" placeholder="Name ..." oninput="debouncedFilter()"></div>
        <div><label>Status</label><select id="f-status" onchange="applyFilters()">
          <option value="">Alle</option>
          ${["neu", "angeschrieben", "geantwortet", "deal"].map(s =>
            `<option ${state.filters.status === s ? "selected" : ""}>${s}</option>`).join("")}
        </select></div>
        <div><label>Artist</label><select id="f-artist" onchange="applyFilters()"><option value="">Alle</option></select></div>
        <div><label>Quelle</label><select id="f-source" onchange="applyFilters()">
          <option value="">Alle</option>
          ${["genius", "youtube", "spotify", "soundcloud"].map(s =>
            `<option ${state.filters.source === s ? "selected" : ""}>${s}</option>`).join("")}
        </select></div>
        <div><label>Sortierung</label><select id="f-sort" onchange="applyFilters()">
          <option value="score" ${state.filters.sort === "score" ? "selected" : ""}>Reachout-Score</option>
          <option value="name" ${state.filters.sort === "name" ? "selected" : ""}>Name</option>
          <option value="neueste" ${state.filters.sort === "neueste" ? "selected" : ""}>Neueste</option>
          <option value="credits" ${state.filters.sort === "credits" ? "selected" : ""}>Credits</option>
        </select></div>
        <div style="flex:0 0 auto"><label>&nbsp;</label>
          <label style="display:inline-flex;align-items:center;gap:7px;margin:0;cursor:pointer;white-space:nowrap;padding:8px 0">
            <input type="checkbox" id="f-ready" ${state.filters.ready ? "checked" : ""} onchange="applyFilters()"> Ready to contact
          </label></div>
      </div>
    </div>
    <div class="tabs">
      <button class="${state.kanban ? "" : "active"}" onclick="state.kanban=false; renderProducerList()">Tabelle</button>
      <button class="${state.kanban ? "active" : ""}" onclick="state.kanban=true; renderProducerList()">Kanban</button>
    </div>
    <div id="producer-list">Lade ...</div>`;
  loadArtistFilter();
  await loadProducers();
  renderProducerList();
}

let filterTimer = null;
function debouncedFilter() {
  clearTimeout(filterTimer);
  filterTimer = setTimeout(applyFilters, 300);
}

async function loadArtistFilter() {
  try {
    const artists = await api("/api/artists");
    const sel = $("#f-artist");
    if (!sel) return;
    sel.innerHTML = '<option value="">Alle</option>' + artists.map(a =>
      `<option ${state.filters.artist === a ? "selected" : ""} value="${esc(a)}">${esc(a)}</option>`).join("");
  } catch {}
}

async function applyFilters() {
  state.filters = {
    search: $("#f-search").value.trim(),
    status: $("#f-status").value,
    artist: $("#f-artist").value,
    source: $("#f-source").value,
    ready: $("#f-ready").checked,
    sort: $("#f-sort").value,
  };
  await loadProducers();
  renderProducerList();
}

async function loadProducers() {
  const f = state.filters;
  const params = new URLSearchParams({
    search: f.search, status: f.status, artist: f.artist,
    source: f.source, ready: f.ready, sort: f.sort,
  });
  state.producers = await api(`/api/producers?${params}`);
}

function renderProducerList() {
  document.querySelectorAll(".tabs button").forEach((b, i) =>
    b.classList.toggle("active", (i === 1) === state.kanban));
  const el = $("#producer-list");
  if (!el) return;
  if (!state.producers.length) {
    el.innerHTML = '<div class="card"><div class="empty-state">Keine Producer gefunden.<br>Starte einen Scan oder passe die Filter an.</div></div>';
    return;
  }
  if (state.kanban) {
    const cols = ["neu", "angeschrieben", "geantwortet", "deal"];
    el.innerHTML = `<div class="kanban">${cols.map(col => {
      const items = state.producers.filter(p => p.status === col);
      return `<div class="kanban-col"><h4>${col} <span>${items.length}</span></h4>
        ${items.map(p => `
          <div class="kanban-card" onclick="openDrawer(${p.id})">
            <div class="k-name"><span>${esc(p.name)}</span>${scoreBadge(p.reachout_score)}</div>
            <div class="k-meta">${p.instagram ? "@" + esc(p.instagram) : "kein Instagram"} · ${p.credit_count} Credits</div>
          </div>`).join("")}</div>`;
    }).join("")}</div>`;
  } else {
    el.innerHTML = `<div class="card"><table>
      <thead><tr><th>Name</th><th>Score</th><th>Instagram</th><th>Weitere</th><th>Artists</th><th>Status</th></tr></thead>
      <tbody>${state.producers.map(p => `
        <tr onclick="openDrawer(${p.id})">
          <td><strong>${esc(p.name)}</strong></td>
          <td>${scoreBadge(p.reachout_score)}</td>
          <td>${p.instagram ? `<span class="mono">@${esc(p.instagram)}</span> ${confBadge(p.instagram_confidence)}` : '<span class="muted">–</span>'}</td>
          <td class="mono muted">${Math.max(0, p.contact_count - (p.instagram ? 1 : 0))} Kanäle</td>
          <td>${(p.artists || "").split(",").filter(Boolean).slice(0, 3).map(a => `<span class="chip">${esc(a)}</span>`).join("")}</td>
          <td>${statusBadge(p.status)}</td>
        </tr>`).join("")}</tbody>
    </table></div>`;
  }
}

/* ---------------- Producer-Drawer ---------------- */

async function openDrawer(pid) {
  try {
    const p = await api(`/api/producers/${pid}`);
    state.drawerProducer = p;
    renderDrawer(p);
    $("#drawer").classList.remove("hidden");
    $("#drawer-backdrop").classList.remove("hidden");
  } catch (e) { toast(e.message, "error"); }
}

function closeDrawer() {
  $("#drawer").classList.add("hidden");
  $("#drawer-backdrop").classList.add("hidden");
  state.drawerProducer = null;
  if (state.currentView === "producers") loadProducers().then(renderProducerList);
  if (state.currentView === "dashboard") renderDashboard();
}

function renderDrawer(p) {
  const lastMsg = p.messages[0];
  $("#drawer").innerHTML = `
    <div style="display:flex;align-items:flex-start;gap:10px">
      <div style="flex:1">
        <h2>${esc(p.name)}</h2>
        <div class="muted mt" style="display:flex;align-items:center;gap:14px;margin-top:8px">
          ${scoreBadge(p.reachout_score)}
          <span class="mono muted">${p.credit_count} Credits · ${p.contact_count} Kontakte</span>
        </div>
      </div>
      <button class="btn btn-secondary btn-sm" onclick="closeDrawer()" aria-label="Schließen">Schließen</button>
    </div>

    <div class="drawer-section">
      <h4>Status-Pipeline</h4>
      <div class="tabs" style="width:100%">
        ${["neu", "angeschrieben", "geantwortet", "deal"].map(s =>
          `<button class="${p.status === s ? "active" : ""}" onclick="setStatus(${p.id}, '${s}')">${s}</button>`).join("")}
      </div>
    </div>

    <div class="drawer-section">
      <h4>Kontakte (Fallback-Kette)</h4>
      ${p.contacts.map(c => `
        <div class="contact-row">
          <span class="chip">${esc(c.channel)}</span>
          <a class="mono" href="${esc(contactLink(c))}" target="_blank" rel="noopener">${esc(c.handle_or_url)}</a>
          ${confBadge(c.confidence)} ${c.is_primary ? '<span class="chip">primär</span>' : ""}
          <span class="flex-spacer"></span>
          <button class="btn btn-danger btn-sm" onclick="removeContact(${c.id})" aria-label="Kontakt entfernen">Entfernen</button>
        </div>`).join("") || '<div class="muted">Keine Kontakte hinterlegt.</div>'}
      <div class="form-row mt">
        <div style="flex:0 0 120px"><select id="nc-channel">
          ${["instagram", "twitter", "website", "soundcloud", "email", "tiktok"].map(c => `<option>${c}</option>`).join("")}
        </select></div>
        <div><input id="nc-handle" placeholder="Handle oder URL"></div>
        <button class="btn btn-secondary btn-sm" onclick="addContact(${p.id})">Kontakt anlegen</button>
        <button class="btn btn-secondary btn-sm" onclick="enrichOne(${p.id})" title="Instagram per Websuche suchen">Instagram suchen</button>
      </div>
    </div>

    <div class="drawer-section">
      <h4>Credits – arbeitet für</h4>
      <div>${[...new Set(p.credits.map(c => c.artist).filter(Boolean))].map(a => `<span class="chip">${esc(a)}</span>`).join("") || '<span class="muted">–</span>'}</div>
      <div class="mt">${p.credits.slice(0, 12).map(c => `
        <div class="credit-row">
          <span class="chip">${esc(c.source)}</span>
          <span>${esc(c.song || "?")}${c.artist ? " – " + esc(c.artist) : ""}${c.album ? ` <span class="muted">(${esc(c.album)})</span>` : ""}</span>
          <span class="flex-spacer"></span>
          <span class="mono muted">${esc(c.role)}${c.year ? " · " + c.year : ""}</span>
          ${c.source_url ? `<a href="${esc(c.source_url)}" target="_blank" rel="noopener" title="Quelle öffnen">↗</a>` : ""}
        </div>`).join("")}
        ${p.credits.length > 12 ? `<div class="muted mt">+${p.credits.length - 12} weitere</div>` : ""}
      </div>
    </div>

    <div class="drawer-section">
      <h4>DM-Werkzeug</h4>
      <div class="form-row">
        <button class="btn btn-secondary btn-sm" onclick="generateDM(${p.id}, false)">Template füllen</button>
        <button class="btn btn-sm" onclick="generateDM(${p.id}, true)">AI-personalisieren</button>
      </div>
      <div id="dm-result">${lastMsg ? dmBox(lastMsg) : ""}</div>
    </div>

    <div class="drawer-section">
      <h4>Notiz</h4>
      <textarea id="p-note" placeholder="Notizen zu diesem Producer ...">${esc(p.note)}</textarea>
      <div class="form-row mt">
        <button class="btn btn-secondary btn-sm" onclick="saveNote(${p.id})">Notiz speichern</button>
        <span class="flex-spacer"></span>
        <button class="btn btn-danger btn-sm" onclick="removeProducer(${p.id})">Producer löschen</button>
      </div>
    </div>`;
}

function dmBox(msg) {
  const ig = state.drawerProducer?.contacts.find(c => c.channel === "instagram");
  return `
    <div class="dm-box" id="dm-text">${esc(msg.draft)}</div>
    <div class="form-row mt">
      <button class="btn btn-secondary btn-sm" onclick="copyDM()">Kopieren</button>
      ${ig ? `<button class="btn btn-sm" onclick="copyDM(); window.open('https://ig.me/m/${esc(ig.handle_or_url)}', '_blank')">Kopieren + Instagram öffnen</button>` : ""}
      ${msg.sent_at ? `<span class="mono muted">gesendet ${esc(msg.sent_at.slice(0, 10))}</span>`
        : `<button class="btn btn-secondary btn-sm" onclick="markSent(${msg.id})">Als gesendet markieren</button>`}
      <span class="chip">${msg.personalized ? "AI" : "Template"}</span>
    </div>`;
}

async function generateDM(pid, personalized) {
  const el = $("#dm-result");
  el.innerHTML = '<div class="muted mt">Erzeuge Nachricht ...</div>';
  try {
    const msg = await api(`/api/producers/${pid}/message`, { method: "POST", body: { personalized } });
    state.drawerProducer.messages.unshift({ ...msg, sent_at: null });
    el.innerHTML = dmBox({ ...msg, sent_at: null });
  } catch (e) {
    el.innerHTML = `<div class="muted mt">Fehler: ${esc(e.message)}</div>`;
  }
}

function copyDM() {
  const text = $("#dm-text")?.textContent || "";
  navigator.clipboard.writeText(text).then(() => toast("Nachricht kopiert", "success"));
}

async function markSent(mid) {
  try {
    await api(`/api/messages/${mid}/sent`, { method: "POST" });
    toast("Als gesendet markiert – Status: angeschrieben", "success");
    openDrawer(state.drawerProducer.id);
  } catch (e) { toast(e.message, "error"); }
}

async function setStatus(pid, status) {
  try {
    const p = await api(`/api/producers/${pid}`, { method: "PATCH", body: { status } });
    state.drawerProducer = p;
    renderDrawer(p);
  } catch (e) { toast(e.message, "error"); }
}

async function addContact(pid) {
  const channel = $("#nc-channel").value;
  const handle = $("#nc-handle").value.trim();
  if (!handle) return;
  try {
    const p = await api(`/api/producers/${pid}/contacts`, { method: "POST", body: { channel, handle_or_url: handle } });
    state.drawerProducer = p;
    renderDrawer(p);
  } catch (e) { toast(e.message, "error"); }
}

async function removeContact(cid) {
  try {
    await api(`/api/contacts/${cid}`, { method: "DELETE" });
    openDrawer(state.drawerProducer.id);
  } catch (e) { toast(e.message, "error"); }
}

async function enrichOne(pid) {
  toast("Suche Instagram-Handle ...");
  try {
    const res = await api(`/api/producers/${pid}/enrich`, { method: "POST" });
    if (res.found) {
      toast(`Gefunden: @${res.found.handle} (${res.found.confidence})`, "success");
    } else {
      toast("Kein Instagram-Handle gefunden – Fallback-Kanäle prüfen", "error");
    }
    openDrawer(pid);
  } catch (e) { toast(e.message, "error"); }
}

async function saveNote(pid) {
  try {
    await api(`/api/producers/${pid}`, { method: "PATCH", body: { note: $("#p-note").value } });
    toast("Notiz gespeichert", "success");
  } catch (e) { toast(e.message, "error"); }
}

async function removeProducer(pid) {
  if (!confirm("Diesen Producer inkl. aller Kontakte und Credits löschen?")) return;
  try {
    await api(`/api/producers/${pid}`, { method: "DELETE" });
    toast("Producer gelöscht", "success");
    closeDrawer();
  } catch (e) { toast(e.message, "error"); }
}

/* ---------------- Einstellungen ---------------- */

async function renderSettings() {
  view.innerHTML = `<div class="page-title">Einstellungen</div>
    <div class="page-sub">API-Zugänge, DM-Template und Speicherorte</div>
    <div id="settings-body">Lade ...</div>`;
  try {
    const [cfg, tpl] = await Promise.all([api("/api/config"), api("/api/template")]);
    $("#settings-body").innerHTML = `
      <div class="grid grid-2">
        <div class="card">
          <h3>API-Zugänge</h3>
          <label>Genius API Token <span class="muted">(kostenlos: genius.com/api-clients – ohne Token läuft ein fragilerer Fallback)</span></label>
          <input id="s-genius" style="width:100%" value="${esc(cfg.genius_token)}" placeholder="Bearer Token">
          <label>YouTube Data API Key <span class="muted">(Google Cloud Console – ohne Key läuft Scraping-Fallback)</span></label>
          <input id="s-youtube" style="width:100%" value="${esc(cfg.youtube_api_key)}" placeholder="API Key">
          <label>Anthropic API Key <span class="muted">(für AI-personalisierte DMs, optional)</span></label>
          <input id="s-anthropic" style="width:100%" value="${esc(cfg.anthropic_api_key)}" placeholder="sk-ant-...">
        </div>
        <div class="card">
          <h3>Scan-Verhalten</h3>
          <label>YouTube: Zeitraum (Monate zurück)</label>
          <input id="s-months" type="number" value="${cfg.youtube_months_back}" min="1" max="60">
          <label>YouTube: Mindestaufrufe (0 = aus)</label>
          <input id="s-views" type="number" value="${cfg.youtube_min_views}" min="0">
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:14px">
            <input type="checkbox" id="s-mixing" ${cfg.include_mixing_credits ? "checked" : ""}>
            Mixing/Mastering-Credits mit erfassen
          </label>
          <h3 class="mt">Speicherort</h3>
          <p class="muted">Datenbank: <code class="inline">${esc(cfg.db_path)}</code><br>
          Config: <code class="inline">~/PluggedStudio/config.json</code><br>
          Backup: Button unten links kopiert die DB-Datei in denselben Ordner.</p>
        </div>
      </div>
      <div class="card">
        <h3>DM-Template</h3>
        <p class="muted">Platzhalter: <code class="inline">{name}</code> <code class="inline">{artist}</code> <code class="inline">{album}</code> <code class="inline">{song}</code> – befüllt mit dem neuesten Credit.</p>
        <textarea id="s-template" class="mt">${esc(tpl.template)}</textarea>
      </div>
      <button class="btn" onclick="saveSettings()">Einstellungen speichern</button>`;
  } catch (e) {
    $("#settings-body").innerHTML = `<div class="card">Fehler: ${esc(e.message)}</div>`;
  }
}

async function saveSettings() {
  try {
    await api("/api/config", {
      method: "PUT",
      body: {
        genius_token: $("#s-genius").value.trim(),
        youtube_api_key: $("#s-youtube").value.trim(),
        anthropic_api_key: $("#s-anthropic").value.trim(),
        youtube_months_back: parseInt($("#s-months").value) || 12,
        youtube_min_views: parseInt($("#s-views").value) || 0,
        include_mixing_credits: $("#s-mixing").checked,
      },
    });
    await api("/api/template", { method: "PUT", body: { template: $("#s-template").value } });
    toast("Einstellungen gespeichert", "success");
  } catch (e) { toast(e.message, "error"); }
}

/* ---------------- Export / Backup ---------------- */

function doExport(format) {
  window.open(`/api/export?format=${format}`, "_blank");
}

async function doBackup() {
  try {
    const res = await api("/api/backup", { method: "POST" });
    toast(`Backup erstellt: ${res.backup}`, "success");
  } catch (e) { toast(e.message, "error"); }
}
