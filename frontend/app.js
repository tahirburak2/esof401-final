const form = document.getElementById("incident-form");
const list = document.getElementById("incident-list");
const filter = document.getElementById("status-filter");
const notice = document.getElementById("notice");
const submitButton = document.getElementById("submit-button");
let listVersion = 0;
let healthVersion = 0;

function showNotice(message, isError = false) {
  notice.textContent = message;
  notice.classList.toggle("error", isError);
}

async function api(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    signal: AbortSignal.timeout(10000),
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  let payload = null;
  try { payload = await response.json(); } catch { /* The response may have no JSON body. */ }
  if (!response.ok) {
    const detail = typeof payload?.detail === "string" ? payload.detail : `Request failed (${response.status}).`;
    throw new Error(detail);
  }
  if (!payload) throw new Error("Invalid API response. Please refresh.");
  return payload;
}

function badge(text, category, value) {
  const element = document.createElement("span");
  element.className = `badge ${category}-${value}`;
  element.textContent = text;
  return element;
}

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Unknown date" : date.toLocaleString();
}

function renderIncident(incident) {
  const card = document.createElement("article");
  card.className = "incident-card";
  const top = document.createElement("div");
  top.className = "incident-top";
  const title = document.createElement("h3");
  title.className = "incident-title";
  title.textContent = incident.title;
  const badges = document.createElement("div");
  badges.className = "incident-badges";
  badges.append(badge(incident.severity, "severity", incident.severity));
  badges.append(badge(incident.status, "status", incident.status));
  top.append(title, badges);
  const description = document.createElement("p");
  description.className = "incident-description";
  description.textContent = incident.description;
  const meta = document.createElement("p");
  meta.className = "incident-meta";
  meta.textContent = `Created ${formatDate(incident.created_at)} · ID ${incident.id}`;
  const actions = document.createElement("div");
  actions.className = "incident-actions";
  const label = document.createElement("label");
  label.textContent = "Status";
  const select = document.createElement("select");
  select.id = label.htmlFor = `status-${incident.id}`;
  select.setAttribute("aria-label", `Status for ${incident.title}`);
  for (const value of ["open", "investigating", "resolved"]) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value.charAt(0).toUpperCase() + value.slice(1);
    select.append(option);
  }
  select.value = incident.status;
  const save = document.createElement("button");
  save.type = "button";
  save.className = "button";
  const failure = document.createElement("p");
  failure.setAttribute("role", "alert");
  failure.className = "notice error";
  failure.hidden = true;
  save.textContent = "Save status";
  save.disabled = true;
  select.addEventListener("change", () => { save.disabled = select.value === incident.status; });
  save.addEventListener("click", async () => {
    save.disabled = true;
    select.disabled = true;
    failure.hidden = true;
    showNotice("");
    try {
      await api(`/incidents/${incident.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: select.value }),
      });
      showNotice("Incident status updated.");
      await loadIncidents();
    } catch (error) {
      failure.textContent = `Status not saved. ${error.message}`;
      failure.hidden = false;
      select.disabled = false;
      save.disabled = false;
    }
  });
  actions.append(label, select, save);
  card.append(top, description, meta, actions, failure);
  return card;
}

async function loadIncidents() {
  const version = ++listVersion;
  try {
    const all = await api("/incidents");
    if (version !== listVersion) return;
    const counts = { open: 0, investigating: 0, resolved: 0 };
    for (const incident of all) counts[incident.status] += 1;
    document.getElementById("stat-total").textContent = String(all.length);
    for (const status of Object.keys(counts)) {
      document.getElementById(`stat-${status}`).textContent = String(counts[status]);
    }
    const visible = filter.value ? all.filter((incident) => incident.status === filter.value) : all;
    list.replaceChildren();
    if (visible.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = filter.value ? "No incidents match this status." : "No incidents yet. Create the first record using the form.";
      list.append(empty);
    } else {
      for (const incident of visible.slice().reverse()) list.append(renderIncident(incident));
    }
    document.getElementById("last-updated").textContent = `Updated ${new Date().toLocaleTimeString()}`;
  } catch (error) {
    if (version !== listVersion) return;
    document.querySelectorAll(".stat-card strong").forEach(stat => stat.textContent = "—");
    document.getElementById("last-updated").textContent = "Refresh to retry";
    list.replaceChildren();
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = `Unable to load incidents: ${error.message}`;
    list.append(empty);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  submitButton.disabled = true;
  showNotice("");
  try {
    const title = form.elements.namedItem("title").value.trim();
    const description = form.elements.namedItem("description").value.trim();
    if (!title || !description) throw new Error("Title and description are required.");
    await api("/incidents", {
      method: "POST",
      body: JSON.stringify({ title, description, severity: form.elements.namedItem("severity").value }),
    });
    form.reset();
    if (filter.value !== "open") filter.value = "";
    showNotice("Incident created successfully.");
    await loadIncidents();
  } catch (error) {
    showNotice(error.message, true);
  } finally {
    submitButton.disabled = false;
  }
});

filter.addEventListener("change", loadIncidents);
document.getElementById("refresh-button").addEventListener("click", () => {
  checkHealth();
  loadIncidents();
});

async function checkHealth() {
  const version = ++healthVersion;
  const health = document.getElementById("health-status");
  try {
    const data = await api("/health");
    if (version !== healthVersion) return;
    health.textContent = data.status === "healthy" ? "Service healthy" : "Service unavailable";
    health.className = `health-pill ${data.status === "healthy" ? "healthy" : "unhealthy"}`;
  } catch {
    if (version !== healthVersion) return;
    health.textContent = "Service unavailable";
    health.className = "health-pill unhealthy";
  }
}

checkHealth();
loadIncidents();
