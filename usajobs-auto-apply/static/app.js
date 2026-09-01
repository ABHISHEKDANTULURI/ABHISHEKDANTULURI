const STATUS_COLUMNS = [
  ["matched", "Matched"],
  ["queued", "Queued"],
  ["documents_ready", "Documents ready"],
  ["applied", "Applied"],
  ["interview", "Interview"],
  ["offer", "Offer"],
  ["rejected", "Rejected"],
  ["withdrawn", "Withdrawn"],
];

const state = {
  profileId: localStorage.getItem("profileId") ? Number(localStorage.getItem("profileId")) : null,
};

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch (_) {}
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

// ---------- Tabs ----------
$$(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    $$(".tab").forEach((t) => t.classList.remove("active"));
    $$(".view").forEach((v) => v.classList.remove("active"));
    tab.classList.add("active");
    $(`#view-${tab.dataset.view}`).classList.add("active");
    if (tab.dataset.view === "board") loadBoard();
  });
});

// ---------- Profile ----------
function formToProfilePayload(form) {
  const data = new FormData(form);
  const payload = {
    name: data.get("name") || "",
    email: data.get("email") || "",
    keywords: data.get("keywords") || "",
    skills: data.get("skills") || "",
    locations: data.get("locations") || "",
    series_codes: data.get("series_codes") || "",
    min_grade: data.get("min_grade") ? Number(data.get("min_grade")) : null,
    max_grade: data.get("max_grade") ? Number(data.get("max_grade")) : null,
    auto_queue_threshold: data.get("auto_queue_threshold") ? Number(data.get("auto_queue_threshold")) : 70,
    security_clearance: data.get("security_clearance") || "",
    resume_text: data.get("resume_text") || "",
    remote_ok: form.querySelector('[name="remote_ok"]').checked,
    veteran_preference: form.querySelector('[name="veteran_preference"]').checked,
    auto_generate_documents: form.querySelector('[name="auto_generate_documents"]').checked,
  };
  return payload;
}

function populateProfileForm(profile) {
  const form = $("#profile-form");
  for (const [key, value] of Object.entries(profile)) {
    const field = form.elements[key];
    if (!field) continue;
    if (field.type === "checkbox") field.checked = Boolean(value);
    else field.value = value ?? "";
  }
}

async function loadProfile() {
  const profiles = await api("/api/profiles");
  if (profiles.length > 0) {
    const profile = profiles[0];
    state.profileId = profile.id;
    localStorage.setItem("profileId", profile.id);
    populateProfileForm(profile);
    $("#search-now-btn").disabled = false;
  }
}

$("#profile-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const statusEl = $("#profile-status");
  statusEl.textContent = "Saving...";
  statusEl.className = "status-msg";
  try {
    const payload = formToProfilePayload(e.target);
    let profile;
    if (state.profileId) {
      profile = await api(`/api/profiles/${state.profileId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
    } else {
      profile = await api("/api/profiles", { method: "POST", body: JSON.stringify(payload) });
    }
    state.profileId = profile.id;
    localStorage.setItem("profileId", profile.id);
    statusEl.textContent = "Saved.";
    statusEl.className = "status-msg ok";
    $("#search-now-btn").disabled = false;
  } catch (err) {
    statusEl.textContent = `Error: ${err.message}`;
    statusEl.className = "status-msg error";
  }
});

$("#search-now-btn").addEventListener("click", async () => {
  if (!state.profileId) return;
  const btn = $("#search-now-btn");
  btn.disabled = true;
  btn.textContent = "Searching...";
  try {
    await api(`/api/profiles/${state.profileId}/search`, { method: "POST" });
    $$(".tab").forEach((t) => t.classList.remove("active"));
    $$(".view").forEach((v) => v.classList.remove("active"));
    $('.tab[data-view="board"]').classList.add("active");
    $("#view-board").classList.add("active");
    await loadBoard();
  } catch (err) {
    alert(`Search failed: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "Search USAJOBS now";
  }
});

// ---------- Board ----------
function scoreClass(score) {
  if (score >= 70) return "high";
  if (score < 40) return "low";
  return "";
}

function renderCard(app) {
  const job = app.job;
  const card = document.createElement("div");
  card.className = "card";
  card.innerHTML = `
    <h4>${escapeHtml(job.title)}</h4>
    <div class="meta">${escapeHtml(job.agency || job.department)} · ${escapeHtml(job.locations)}</div>
    <span class="score-badge ${scoreClass(app.match_score)}">${app.match_score.toFixed(0)} match</span>
    <div class="reasons">${escapeHtml(app.match_reasons)}</div>
    ${job.apply_url ? `<div><a href="${escapeAttr(job.apply_url)}" target="_blank" rel="noopener">View / apply on USAJOBS &rarr;</a></div>` : ""}
    <select class="status-select">
      ${STATUS_COLUMNS.map(([value, label]) => `<option value="${value}" ${value === app.status ? "selected" : ""}>${label}</option>`).join("")}
    </select>
    <div class="card-actions">
      <button class="small secondary gen-docs-btn">Draft resume/cover letter</button>
      ${app.generated_resume_summary ? `<button class="small secondary toggle-docs-btn">Show drafts</button>` : ""}
    </div>
    <div class="doc-box" style="display:none;"></div>
  `;

  card.querySelector(".status-select").addEventListener("change", async (e) => {
    await api(`/api/applications/${app.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: e.target.value }),
    });
    loadBoard();
  });

  card.querySelector(".gen-docs-btn").addEventListener("click", async (e) => {
    e.target.disabled = true;
    e.target.textContent = "Drafting...";
    try {
      const updated = await api(`/api/applications/${app.id}/generate-documents`, { method: "POST" });
      const box = card.querySelector(".doc-box");
      box.textContent = `RESUME SUMMARY\n${updated.generated_resume_summary}\n\nCOVER LETTER\n${updated.generated_cover_letter}`;
      box.style.display = "block";
    } catch (err) {
      alert(`Failed to draft documents: ${err.message}`);
    } finally {
      e.target.disabled = false;
      e.target.textContent = "Draft resume/cover letter";
    }
  });

  const toggleBtn = card.querySelector(".toggle-docs-btn");
  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      const box = card.querySelector(".doc-box");
      const showing = box.style.display === "block";
      if (!showing) {
        box.textContent = `RESUME SUMMARY\n${app.generated_resume_summary}\n\nCOVER LETTER\n${app.generated_cover_letter}`;
      }
      box.style.display = showing ? "none" : "block";
      toggleBtn.textContent = showing ? "Show drafts" : "Hide drafts";
    });
  }

  return card;
}

async function loadBoard() {
  const statusEl = $("#board-status");
  const kanban = $("#kanban");
  if (!state.profileId) {
    kanban.innerHTML = '<div class="empty-state">Save a profile first, then come back here.</div>';
    return;
  }
  statusEl.textContent = "Loading...";
  try {
    const applications = await api(`/api/profiles/${state.profileId}/applications`);
    kanban.innerHTML = "";
    for (const [status, label] of STATUS_COLUMNS) {
      const col = document.createElement("div");
      col.className = "column";
      const items = applications.filter((a) => a.status === status);
      col.innerHTML = `<h3>${label} (${items.length})</h3>`;
      if (items.length === 0) {
        col.innerHTML += '<div class="empty-state">Nothing here</div>';
      } else {
        for (const app of items) col.appendChild(renderCard(app));
      }
      kanban.appendChild(col);
    }
    statusEl.textContent = `${applications.length} tracked job(s). Last refreshed ${new Date().toLocaleTimeString()}.`;
  } catch (err) {
    statusEl.textContent = `Error: ${err.message}`;
    statusEl.className = "status-msg error";
  }
}

$("#refresh-board-btn").addEventListener("click", loadBoard);

function escapeHtml(str) {
  return String(str ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);
}
function escapeAttr(str) {
  return escapeHtml(str);
}

loadProfile().catch(() => {});
