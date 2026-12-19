let token = "";
let session = null;
let activeModule = null;
const jobs = [];

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || "Anfrage fehlgeschlagen");
  return body;
}

async function login(event) {
  event.preventDefault();
  token = document.querySelector("#key").value.trim();
  try {
    session = await api("/api/v1/session");
    document.querySelector("#login").hidden = true;
    document.querySelector("#workspace").hidden = false;
    document.querySelector("#identity").textContent = `${session.owner} · ${session.write ? "Bearbeitung" : "Lesend"}`;
    document.querySelector("#readonly").hidden = session.write;
    document.querySelector("#run").disabled = !session.write;
    renderNavigation();
    await selectModule(session.modules[0]);
  } catch (error) {
    document.querySelector("#status").textContent = error.message;
  }
}

function renderNavigation() {
  const nav = document.querySelector("#nav");
  nav.replaceChildren();
  for (const module of session.modules) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = module === "aia" ? "AIA" : "Jobcenter";
    button.addEventListener("click", () => selectModule(module));
    nav.append(button);
  }
}

async function selectModule(module) {
  activeModule = module;
  for (const button of document.querySelectorAll("#nav button")) {
    button.setAttribute("aria-current", button.textContent.toLowerCase() === (module === "aia" ? "aia" : "jobcenter") ? "true" : "false");
  }
  const data = await api(`/api/v1/modules/${module}`);
  document.querySelector("#heading").textContent = data.title;
  document.querySelector("#mode").textContent = "Synthetische Daten · kein Live-Anschluss";
  document.querySelector("#records").replaceChildren(
    ...data.records.map((record) => {
      const item = document.createElement("li");
      item.textContent = record;
      return item;
    }),
  );
}

async function runJob(event) {
  event.preventDefault();
  if (!session.write) return;
  const kind = document.querySelector("#kind").value;
  const key = `demo-${crypto.randomUUID()}`;
  try {
    const job = await api(`/api/v1/modules/${activeModule}/jobs`, {
      method: "POST",
      body: JSON.stringify({ key, kind }),
    });
    jobs.unshift(job);
    renderJobs();
  } catch (error) {
    document.querySelector("#status").textContent = error.message;
  }
}

function renderJobs() {
  document.querySelector("#jobs").replaceChildren(
    ...jobs.map((job) => {
      const item = document.createElement("div");
      item.className = "job";
      const result = job.result ? JSON.stringify(job.result) : "Keine Außenwirkung";
      item.innerHTML = `<strong>${job.kind}</strong><small>${job.module} · ${job.state}</small>${result}`;
      return item;
    }),
  );
}

document.querySelector("#loginForm").addEventListener("submit", login);
document.querySelector("#runForm").addEventListener("submit", runJob);
document.querySelector("#logout").addEventListener("click", () => location.reload());
