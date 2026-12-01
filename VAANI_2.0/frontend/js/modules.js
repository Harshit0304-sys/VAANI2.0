/**
 * modules.js  —  VAANI 2.0  |  Productivity Suite UI
 * ====================================================
 * Notes / To-Do Tasks / Reminders — panel CRUD logic.
 * Each module:
 *   init()   → bind add-button + Enter key, then render
 *   render() → fetch from backend API, rebuild the list DOM
 *
 * These panels are also voice-addressable (commands.js routes
 * add_note / add_todo / add_reminder intents here via ctx.refreshNotes /
 * ctx.refreshTodos / ctx.refreshReminders).
 *
 * escapeHtml() is a shared helper defined at the bottom of this file.
 */

// ══════════════════════════════════════════════════════════════════
//  NOTES
// ══════════════════════════════════════════════════════════════════
const Notes = (() => {

  function init() {
    const input = document.getElementById("noteInput");
    document.getElementById("noteAddBtn").addEventListener("click", add);
    input.addEventListener("keydown", e => { if (e.key === "Enter") add(); });
    render();
  }

  async function add() {
    const input   = document.getElementById("noteInput");
    const content = input.value.trim();
    if (!content) return;
    const res = await API.addNote(content);
    if (res) { input.value = ""; render(); }
  }

  async function render() {
    const notes = await API.listNotes() || [];
    const list  = document.getElementById("notesList");
    list.innerHTML = "";

    if (!notes.length) {
      list.innerHTML = `<div class="empty-state">No notes yet.<br>Say <em>"add a note buy groceries"</em> or type above.</div>`;
      return;
    }

    notes.forEach(n => {
      const row = document.createElement("div");
      row.className = "list-item" + (n.completed ? " done" : "");
      row.innerHTML = `
        <div class="checkbox ${n.completed ? "checked" : ""}" title="Toggle complete">${n.completed ? "✓" : ""}</div>
        <div class="item-text">
          ${escapeHtml(n.content)}
          <div class="item-meta">${n.created_at}</div>
        </div>
        <button class="icon-btn danger" title="Delete note">🗑</button>`;

      row.querySelector(".checkbox").addEventListener("click", async () => {
        await API.toggleNote(n.id, !n.completed);
        render();
      });
      row.querySelector(".icon-btn").addEventListener("click", async () => {
        await API.deleteNote(n.id);
        render();
      });
      list.appendChild(row);
    });
  }

  return { init, render };
})();

// ══════════════════════════════════════════════════════════════════
//  TODOS / TASKS
// ══════════════════════════════════════════════════════════════════
const Todos = (() => {

  function init() {
    const input = document.getElementById("todoInput");
    document.getElementById("todoAddBtn").addEventListener("click", add);
    input.addEventListener("keydown", e => { if (e.key === "Enter") add(); });
    render();
  }

  async function add() {
    const input   = document.getElementById("todoInput");
    const content = input.value.trim();
    if (!content) return;
    const res = await API.addTodo(content);
    if (res) { input.value = ""; render(); }
  }

  async function render() {
    const todos  = await API.listTodos() || [];
    const list   = document.getElementById("todosList");
    list.innerHTML = "";

    if (!todos.length) {
      list.innerHTML = `<div class="empty-state">No tasks yet.<br>Say <em>"add task finish assignment"</em> or type above.</div>`;
      return;
    }

    // Show pending first, then completed — number them separately for voice commands
    const pending   = todos.filter(t => !t.completed);
    const completed = todos.filter(t =>  t.completed);

    [...pending, ...completed].forEach((t, i) => {
      const num = i < pending.length ? i + 1 : "✓";
      const row = document.createElement("div");
      row.className = "list-item" + (t.completed ? " done" : "");
      row.innerHTML = `
        <div class="checkbox ${t.completed ? "checked" : ""}" title="Toggle complete">${t.completed ? "✓" : num}</div>
        <div class="item-text">
          ${escapeHtml(t.content)}
          <div class="item-meta">${t.created_at}</div>
        </div>
        <button class="icon-btn danger" title="Delete task">🗑</button>`;

      row.querySelector(".checkbox").addEventListener("click", async () => {
        await API.toggleTodo(t.id, !t.completed);
        render();
      });
      row.querySelector(".icon-btn").addEventListener("click", async () => {
        await API.deleteTodo(t.id);
        render();
      });
      list.appendChild(row);
    });
  }

  return { init, render };
})();

// ══════════════════════════════════════════════════════════════════
//  REMINDERS
// ══════════════════════════════════════════════════════════════════
const Reminders = (() => {

  function init() {
    document.getElementById("remAddBtn").addEventListener("click", add);
    // Set minimum datetime to now so users can't pick the past
    const dtInput = document.getElementById("remTime");
    dtInput.min = new Date().toISOString().slice(0, 16);
    render();
  }

  async function add() {
    const input   = document.getElementById("remInput");
    const timeEl  = document.getElementById("remTime");
    const content = input.value.trim();
    const remind_at = timeEl.value;
    if (!content || !remind_at) {
      alert("Please enter both a reminder text and a date/time.");
      return;
    }
    const res = await API.addReminder(content, remind_at);
    if (res) { input.value = ""; timeEl.value = ""; render(); }
  }

  async function render() {
    const rems = await API.listReminders() || [];
    const list = document.getElementById("remList");
    list.innerHTML = "";

    if (!rems.length) {
      list.innerHTML = `<div class="empty-state">No reminders yet.<br>Say <em>"remind me to call mom at 6 pm"</em> or set one above.</div>`;
      return;
    }

    rems.forEach(r => {
      const row = document.createElement("div");
      row.className = "list-item" + (r.fired ? " done" : "");
      const when = r.remind_at
        ? new Date(r.remind_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
        : "—";
      row.innerHTML = `
        <div style="font-size:1.4rem; flex-shrink:0">${r.fired ? "✅" : "⏰"}</div>
        <div class="item-text">
          ${escapeHtml(r.content)}
          <div class="item-meta">📅 ${when}${r.fired ? " · Notified" : " · Pending"}</div>
        </div>
        <button class="icon-btn danger" title="Delete reminder">🗑</button>`;

      row.querySelector(".icon-btn").addEventListener("click", async () => {
        await API.deleteReminder(r.id);
        render();
      });
      list.appendChild(row);
    });
  }

  return { init, render };
})();

// ── Shared helper ─────────────────────────────────────────────────────────────
function escapeHtml(str) {
  const d = document.createElement("div");
  d.textContent = str;
  return d.innerHTML;
}
