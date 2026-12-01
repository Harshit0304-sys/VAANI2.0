/**
 * api.js  —  VAANI 2.0  |  Backend REST API Client
 * ==================================================
 * Async fetch() wrappers around every backend endpoint.
 * All functions return parsed JSON or null on network error.
 */
const API = (() => {
  async function req(method, path, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    try {
      const res = await fetch(path, opts);
      return await res.json();
    } catch (e) {
      console.warn("[API]", method, path, e.message);
      return null;
    }
  }

  return {
    // Health & System
    health:         ()                     => req("GET",  "/api/health"),
    systemStats:    ()                     => req("GET",  "/api/system/stats"),
    analytics:      ()                     => req("GET",  "/api/analytics"),
    logCommand:     (payload)              => req("POST", "/api/log", payload),

    // Autonomous Document Studio (PPTX, XLSX, PDF)
    generatePPT:    (payload)              => req("POST", "/api/generate/ppt", payload),
    generateExcel:  (payload)              => req("POST", "/api/generate/excel", payload),
    generatePDF:    (payload)              => req("POST", "/api/generate/pdf", payload),
    listDocuments:  ()                     => req("GET",  "/api/documents"),
    deleteDocument: (id)                   => req("DELETE",`/api/documents/${id}`),
    exportNotes:    ()                     => req("POST", "/api/notes/export"),

    // CSE Code & Algorithm Studio
    generateCode:   (prompt, language)     => req("POST", "/api/code/generate", { prompt, language }),
    runCode:        (code)                 => req("POST", "/api/code/run", { code }),

    // Notes CRUD
    listNotes:      ()                     => req("GET",  "/api/notes"),
    addNote:        (content)              => req("POST", "/api/notes", { content }),
    toggleNote:     (id, completed)        => req("PUT",  `/api/notes/${id}`, { completed }),
    deleteNote:     (id)                   => req("DELETE",`/api/notes/${id}`),

    // Todos CRUD
    listTodos:      ()                     => req("GET",  "/api/todos"),
    addTodo:        (content)              => req("POST", "/api/todos", { content }),
    toggleTodo:     (id, completed)        => req("PUT",  `/api/todos/${id}`, { completed }),
    deleteTodo:     (id)                   => req("DELETE",`/api/todos/${id}`),

    // Reminders CRUD
    listReminders:  ()                     => req("GET",  "/api/reminders"),
    addReminder:    (c, remind_at)         => req("POST", "/api/reminders", { content: c, remind_at }),
    deleteReminder: (id)                   => req("DELETE",`/api/reminders/${id}`),
    dueReminders:   ()                     => req("GET",  "/api/reminders/due"),

    // External API proxies & AI Q&A
    translate:      (text, target)         => req("GET",  `/api/translate?text=${encodeURIComponent(text)}&target=${encodeURIComponent(target)}`),
    wiki:           (query)                => req("GET",  `/api/wiki?query=${encodeURIComponent(query)}`),
    ask:            (query)                => req("GET",  `/api/ask?query=${encodeURIComponent(query)}`),
  };
})();
