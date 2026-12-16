const app = document.querySelector("#app");

const state = {
  mode: "login",
  token: localStorage.getItem("token") || "",
  email: localStorage.getItem("email") || "",
  error: "",
  documents: [],
  jobs: [],
  selectedId: null,
  job: null,
  busy: false,
};

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderMarkdown(markdown) {
  const escaped = escapeHtml(markdown || "");
  const blocks = escaped.split(/```/);
  return blocks
    .map((block, index) => {
      if (index % 2 === 1) {
        const code = block.replace(/^[a-z]*\n/, "");
        return `<pre><code>${code}</code></pre>`;
      }
      return block
        .split("\n")
        .map((line) => {
          if (line.startsWith("# ")) return `<h1>${inline(line.slice(2))}</h1>`;
          if (line.startsWith("## ")) return `<h2>${inline(line.slice(3))}</h2>`;
          if (line.startsWith("### ")) return `<h3>${inline(line.slice(4))}</h3>`;
          if (line.startsWith("&gt; ")) return `<blockquote>${inline(line.slice(5))}</blockquote>`;
          if (line.startsWith("- ") || line.startsWith("* ")) return `<li>${inline(line.slice(2))}</li>`;
          if (!line.trim()) return "";
          return `<p>${inline(line)}</p>`;
        })
        .join("");
    })
    .join("");
}

function inline(text) {
  return text
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (state.token) headers.set("Authorization", `Bearer ${state.token}`);
  if (options.json) {
    headers.set("Content-Type", "application/json");
    options.body = JSON.stringify(options.json);
  }
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401 && path !== "/auth/login") {
    signOut();
    throw new Error("Sign in again.");
  }
  const text = await response.text();
  const payload = text ? JSON.parse(text) : null;
  if (!response.ok) {
    const detail = payload && payload.detail;
    throw new Error(typeof detail === "string" ? detail : "Request failed");
  }
  return payload;
}

function signOut() {
  state.token = "";
  state.email = "";
  state.job = null;
  localStorage.removeItem("token");
  localStorage.removeItem("email");
  draw();
}

async function refreshLists() {
  const [documents, jobs] = await Promise.all([api("/documents"), api("/jobs")]);
  state.documents = documents;
  state.jobs = jobs;
  if (state.selectedId) await openJob(state.selectedId, false);
}

async function openJob(id, redraw = true) {
  state.selectedId = id;
  state.job = await api(`/jobs/${id}`);
  if (redraw) draw();
}

async function onAuthSubmit(event) {
  event.preventDefault();
  const data = new FormData(event.target);
  const email = String(data.get("email") || "").trim();
  const password = String(data.get("password") || "");
  state.error = "";
  state.busy = true;
  draw();
  try {
    if (state.mode === "register") {
      await api("/auth/register", { method: "POST", json: { email, password } });
    }
    const body = new URLSearchParams({ username: email, password });
    const token = await api("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    });
    state.token = token.access_token;
    state.email = email;
    localStorage.setItem("token", state.token);
    localStorage.setItem("email", email);
    await refreshLists();
  } catch (error) {
    state.error = error.message;
  } finally {
    state.busy = false;
    draw();
  }
}

async function onUpload(event) {
  event.preventDefault();
  state.error = "";
  const data = new FormData(event.target);
  try {
    await api("/documents", { method: "POST", body: data });
    event.target.reset();
    await refreshLists();
    draw();
  } catch (error) {
    state.error = error.message;
    draw();
  }
}

async function onCreateJob(event) {
  event.preventDefault();
  state.error = "";
  const data = new FormData(event.target);
  try {
    const job = await api("/jobs", {
      method: "POST",
      json: {
        document_id: Number(data.get("document_id")),
        topic: String(data.get("topic") || "").trim(),
        audience: data.get("audience"),
      },
    });
    event.target.reset();
    await openJob(job.id);
    await refreshLists();
    draw();
  } catch (error) {
    state.error = error.message;
    draw();
  }
}

async function onFeedback(event) {
  event.preventDefault();
  const feedback = String(new FormData(event.target).get("feedback") || "").trim();
  try {
    await api(`/jobs/${state.job.id}/feedback`, { method: "POST", json: { feedback } });
    event.target.reset();
    await refreshLists();
    draw();
  } catch (error) {
    state.error = error.message;
    draw();
  }
}

async function onApprove() {
  try {
    await api(`/jobs/${state.job.id}/approve`, { method: "POST" });
    await refreshLists();
    draw();
  } catch (error) {
    state.error = error.message;
    draw();
  }
}

async function onDownload() {
  const response = await fetch(`/jobs/${state.job.id}/download`, {
    headers: { Authorization: `Bearer ${state.token}` },
  });
  if (!response.ok) {
    state.error = "The guide is not ready to download yet.";
    draw();
    return;
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${state.job.topic}-study-guide.md`;
  link.click();
  URL.revokeObjectURL(url);
}

function authView() {
  app.innerHTML = `
    <main class="auth">
      <section class="intro">
        <div class="mark">Study Guide</div>
        <div>
          <h1>Notes in. A checked guide out.</h1>
          <p>Upload a markdown or text file, name the topic, and review the draft before it is saved.</p>
        </div>
        <div class="steps"><span>1. Account</span><span>2. Notes</span><span>3. Review</span></div>
      </section>
      <section class="panel">
        <form class="card" id="auth-form">
          <div class="switcher">
            <button type="button" data-mode="login" class="${state.mode === "login" ? "active" : ""}">Sign in</button>
            <button type="button" data-mode="register" class="${state.mode === "register" ? "active" : ""}">Create account</button>
          </div>
          <h2>${state.mode === "login" ? "Welcome back" : "Create your account"}</h2>
          <label for="email">Email</label>
          <input id="email" name="email" type="email" autocomplete="username" required>
          <label for="password">Password</label>
          <input id="password" name="password" type="password" minlength="8" autocomplete="${state.mode === "login" ? "current-password" : "new-password"}" required>
          ${state.error ? `<div class="error">${escapeHtml(state.error)}</div>` : ""}
          <div class="actions">
            <button class="primary" type="submit" ${state.busy ? "disabled" : ""}>${state.mode === "login" ? "Sign in" : "Create account"}</button>
          </div>
        </form>
      </section>
    </main>`;
  app.querySelectorAll("[data-mode]").forEach((button) => {
    button.onclick = () => {
      state.mode = button.dataset.mode;
      state.error = "";
      draw();
    };
  });
  app.querySelector("#auth-form").onsubmit = onAuthSubmit;
}

function jobView() {
  const job = state.job;
  if (!job) return `<section class="box"><h2>Guide</h2><p class="empty">Choose a guide, or start one from a note.</p></section>`;
  const latest = (job.revisions || []).at(-1);
  const draft = job.status === "Approved" ? job.final_markdown : latest && latest.draft_markdown;
  const critique = latest && latest.critique;
  return `
    <section class="box">
      <div class="job-head">
        <div>
          <h2>${escapeHtml(job.topic)}</h2>
          <div class="meta">${escapeHtml(job.audience.replaceAll("_", " "))} · revision ${job.human_revision_count}</div>
        </div>
        <span class="pill ${escapeHtml(job.status)}">${escapeHtml(job.status)}</span>
      </div>
      ${job.error_message ? `<div class="error">${escapeHtml(job.error_message)}</div>` : ""}
      ${job.status === "Drafting" || job.status === "Pending" ? `<p class="meta">The writing team is working. This page refreshes on its own.</p>` : ""}
      ${critique ? `<h3>Latest critique</h3><p class="critique">${escapeHtml(critique)}</p>` : ""}
      ${draft ? `<h3>Draft</h3><div class="guide">${renderMarkdown(draft)}</div>` : ""}
      ${job.status === "Reviewing" ? `
        <form id="feedback-form">
          <label for="feedback">Ask for a change</label>
          <textarea id="feedback" name="feedback" required placeholder="Add a short warning about merge conflicts using only the notes."></textarea>
          <div class="actions">
            <button class="quiet" type="submit">Send feedback</button>
            <button class="primary" id="approve" type="button">Approve guide</button>
          </div>
        </form>` : ""}
      ${job.status === "Approved" ? `<div class="actions"><button class="primary" id="download" type="button">Download markdown</button></div>` : ""}
    </section>`;
}

function workspaceView() {
  const noteOptions = state.documents.map((doc) => `<option value="${doc.id}">${escapeHtml(doc.filename)}</option>`).join("");
  app.innerHTML = `
    <main class="shell">
      <header class="topbar">
        <div class="mark">Study Guide</div>
        <div class="row">
          <span class="who">${escapeHtml(state.email)}</span>
          <button class="quiet" id="sign-out" type="button">Sign out</button>
        </div>
      </header>
      ${state.error ? `<div class="error">${escapeHtml(state.error)}</div>` : ""}
      <div class="workspace">
        <aside>
          <section class="box">
            <h2>Notes</h2>
            <form id="upload-form" class="file">
              <input name="file" type="file" accept=".md,.txt,text/markdown,text/plain" required>
              <div class="actions"><button class="primary" type="submit">Upload</button></div>
            </form>
            <div class="list">
              ${state.documents.length ? state.documents.map((doc) => `<div class="item"><strong>${escapeHtml(doc.filename)}</strong><br><small>#${doc.id}</small></div>`).join("") : `<p class="empty">No notes yet.</p>`}
            </div>
          </section>
          <section class="box">
            <h2>New guide</h2>
            ${state.documents.length ? `
              <form id="job-form">
                <label for="document_id">Note</label>
                <select id="document_id" name="document_id" required>${noteOptions}</select>
                <label for="topic">Topic</label>
                <input id="topic" name="topic" required maxlength="200" placeholder="git branching">
                <label for="audience">Audience</label>
                <select id="audience" name="audience">
                  <option value="beginner">Beginner</option>
                  <option value="junior_developer">Junior developer</option>
                </select>
                <div class="actions"><button class="primary" type="submit">Generate</button></div>
              </form>` : `<p class="empty">Upload a note before generating.</p>`}
          </section>
        </aside>
        <section>
          <section class="box">
            <h2>Your guides</h2>
            <div class="list">
              ${state.jobs.length ? state.jobs.map((job) => `
                <button class="job ${job.id === state.selectedId ? "active" : ""}" data-job="${job.id}" type="button">
                  <strong>${escapeHtml(job.topic)}</strong>
                  <span class="pill ${escapeHtml(job.status)}">${escapeHtml(job.status)}</span>
                  <br><small>${escapeHtml(job.audience.replaceAll("_", " "))}</small>
                </button>`).join("") : `<p class="empty">No guides yet.</p>`}
            </div>
          </section>
          ${jobView()}
        </section>
      </div>
    </main>`;
  app.querySelector("#sign-out").onclick = signOut;
  app.querySelector("#upload-form").onsubmit = onUpload;
  const jobForm = app.querySelector("#job-form");
  if (jobForm) jobForm.onsubmit = onCreateJob;
  app.querySelectorAll("[data-job]").forEach((button) => {
    button.onclick = () => openJob(Number(button.dataset.job));
  });
  const feedback = app.querySelector("#feedback-form");
  if (feedback) feedback.onsubmit = onFeedback;
  const approve = app.querySelector("#approve");
  if (approve) approve.onclick = onApprove;
  const download = app.querySelector("#download");
  if (download) download.onclick = onDownload;
}

function draw() {
  if (!state.token) authView();
  else workspaceView();
}

setInterval(async () => {
  if (!state.token) return;
  const active = state.jobs.some((job) => job.status === "Pending" || job.status === "Drafting")
    || (state.job && (state.job.status === "Pending" || state.job.status === "Drafting"));
  if (!active) return;
  const focused = document.activeElement;
  if (focused && ["INPUT", "TEXTAREA", "SELECT"].includes(focused.tagName)) return;
  try {
    await refreshLists();
    draw();
  } catch (_error) {
    /* The next poll retries. A sign-out from a 401 already redraws. */
  }
}, 4000);

if (state.token) {
  refreshLists().then(draw).catch(() => {
    state.token = "";
    draw();
  });
} else {
  draw();
}
