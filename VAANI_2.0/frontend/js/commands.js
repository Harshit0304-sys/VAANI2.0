/**
 * commands.js  —  VAANI 2.0  |  Priority-Ordered Fuzzy NLP Command Engine
 * =======================================================================
 * Routes voice and text commands across:
 *   0. Voice Control & Assistant State (Pause, Resume, Stop Speaking, Silence)
 *   1. Notes, Tasks & Reminders (Add, List, Complete, Export to PDF)
 *   2. CSE Code Sandbox & Synthesizer (Python, C++, Java, JS)
 *   3. Autonomous Document Studio (PowerPoint .pptx, Excel .xlsx with formulas, PDF reports)
 *   4. System Hardware Telemetry HUD (CPU, RAM, Disk, Uptime)
 *   5. 50+ Offline CSE Viva Knowledge Base & Wikipedia Lookups
 *   6. Website Launchers (YouTube, Google, GitHub, etc.)
 *   7. Time, Date, Jokes, Language Switch & Search Fallback
 */

const SITES = {
  youtube:   "https://youtube.com",
  google:    "https://google.com",
  gmail:     "https://mail.google.com",
  github:    "https://github.com",
  wikipedia: "https://wikipedia.org",
  amazon:    "https://amazon.in",
  linkedin:  "https://linkedin.com",
  chatgpt:   "https://chat.openai.com",
};

const JOKES = [
  "Why do programmers prefer dark mode? Because light attracts bugs!",
  "Why did the developer go broke? Because they used up all their cache!",
  "There are 10 types of people: those who understand binary, and those who do not.",
  "A SQL query walks into a bar, walks up to two tables and asks: can I join you?",
  "There's no place like 127.0.0.1.",
  "Why do Java programmers wear glasses? Because they don't C#!",
];

async function handleCommand(raw, ctx) {
  const t0 = performance.now();
  if (!raw || !raw.trim()) return;
  raw = raw.trim();
  const q = raw.toLowerCase();
  ctx.addUserBubble(raw);

  const finish = (intentType, speech, html, success = true) => {
    const rt = Math.round(performance.now() - t0);
    ctx.respond(speech, html || `<span>${speech}</span>`);
    if (success) Voice.playChime("done");
    else Voice.playChime("error");

    // Clean session recognizer buffer so old sentences never repeat
    Voice.resetSession();

    API.logCommand({
      command_text: raw,
      intent_type: intentType,
      language: Voice.getLanguage(),
      success,
      response_time_ms: rt,
      response_text: speech,
    }).catch(() => {});
  };

  // ── PRIORITY 0: ASSISTANT STATE & VOICE CONTROLS ───────────────────────────
  if (/\b(stop speaking|stop talking|be quiet|shut up|silence|mute speech)\b/i.test(q)) {
    Voice.stopSpeaking();
    return finish("stop_speaking", "Voice silenced.", "🔇 <strong>Speech output stopped.</strong>");
  }

  if (/\b(pause|pause assistant|pause listening|stop listening|mute mic|mute microphone|go to sleep|sleep now)\b/i.test(q)) {
    ctx.respond("VAANI is now paused. Click Resume or press Spacebar anytime.", "⏸️ <strong>VAANI Paused.</strong> Microphone is off. Click Resume or press Spacebar.");
    setTimeout(() => {
      Voice.pause();
      if (ctx.updatePauseUI) ctx.updatePauseUI(true);
    }, 1500);
    return;
  }

  if (/\b(resume|resume assistant|resume listening|start listening|unmute|wake up|listen again)\b/i.test(q)) {
    Voice.resume();
    if (ctx.updatePauseUI) ctx.updatePauseUI(false);
    return finish("resume_listening", "VAANI is back online and listening.", "▶️ <strong>Listening resumed.</strong> Speak your command.");
  }

  // ── PRIORITY 1: NOTES, TASKS & REMINDERS ───────────────────────────────────
  if (/\b(export notes|download notes|export notes to pdf|save notes to pdf|export tasks)\b/i.test(q)) {
    const res = await API.exportNotes();
    if (res && res.success) {
      if (ctx.refreshDocs) ctx.refreshDocs();
      const cardHtml = `
        <div class="chat-doc-card pdf">
          <div class="cdc-header"><span class="cdc-icon">📄</span><div><div class="cdc-title">Productivity Notes &amp; Tasks Export</div><div class="cdc-sub">Formatted Summary Report · ${res.file_size_kb} KB</div></div></div>
          <div class="cdc-actions"><a href="${res.file_url}" download class="doc-btn primary">⬇ Download PDF</a><a href="${res.file_url}" target="_blank" class="doc-btn secondary">👁 View PDF</a></div>
        </div>`;
      return finish("export_notes", "Your notes and tasks have been exported to a PDF document.", cardHtml);
    }
    return finish("export_notes", "Could not export notes.", "⚠️ Export failed.", false);
  }

  // List / Show Notes
  if (/\b(show(?:\s+my)?\s+notes|list(?:\s+my)?\s+notes|my\s+notes|view\s+notes)\b/i.test(q)) {
    const notes = await API.listNotes() || [];
    if (!notes.length) {
      return finish("list_notes", "You have no notes saved yet.", "📝 <em>No notes found. Say 'add note [text]' to create one.</em>");
    }
    const notesHtml = `<div class="chat-sys-card"><div class="csc-head">📝 Your Saved Notes (${notes.length})</div><ul style="margin:8px 0 0 18px;padding:0;">${notes.slice(0, 5).map(n => `<li>${escapeHtml(n.content)}</li>`).join("")}</ul></div>`;
    const speech = `You have ${notes.length} note${notes.length > 1 ? "s" : ""}. Here are your recent notes.`;
    return finish("list_notes", speech, notesHtml);
  }

  // Add Note
  if (/\b(add(?:\s+a|\s+new)?\s+note|take(?:\s+a)?\s+note|make(?:\s+a)?\s+note|create(?:\s+a)?\s+note|save(?:\s+a)?\s+note)\b/i.test(q)) {
    const content = raw
      .replace(/^(?:hi|hey|hello|okay|ok)\s*(?:vaani|vani)?\s*/i, "")
      .replace(/\b(?:can you|please|i want to|could you|just)\b\s*/gi, "")
      .replace(/^(?:add|take|make|create|save)\s+(?:a\s+|new\s+)?note\s*(?:that|saying|:)?\s*/i, "")
      .trim();
    if (content) {
      await API.addNote(content);
      ctx.refreshNotes();
      return finish("add_note", `Noted: "${content}"`, `📝 Note saved: <strong>${escapeHtml(content)}</strong>`);
    }
  }

  // Complete / Done Task
  const compMatch = q.match(/\b(?:complete|finish|mark|done)\s+(?:task|todo)?\s*#?(\d+)(?:\s+as\s+done)?\b/i);
  if (compMatch) {
    const num = parseInt(compMatch[1], 10);
    const todos = await API.listTodos() || [];
    const pending = todos.filter(t => !t.completed);
    const target = pending[num - 1] || todos[num - 1];
    if (target) {
      await API.toggleTodo(target.id, true);
      ctx.refreshTodos();
      return finish("complete_todo", `Completed task ${num}: "${target.content}".`, `✅ Completed task ${num}: <strong>${escapeHtml(target.content)}</strong>`);
    } else {
      return finish("complete_todo", `Task number ${num} was not found.`, `⚠️ Task #${num} not found.`, false);
    }
  }

  // List / Show Tasks
  if (/\b(show(?:\s+my)?\s+(?:tasks|todos)|list(?:\s+my)?\s+(?:tasks|todos)|my\s+tasks|view\s+tasks)\b/i.test(q)) {
    const todos = await API.listTodos() || [];
    const pending = todos.filter(t => !t.completed);
    if (!todos.length) {
      return finish("list_todos", "You have no tasks in your list.", "✅ <em>No tasks found. Say 'add task [text]' to create one.</em>");
    }
    const todosHtml = `<div class="chat-sys-card"><div class="csc-head">✅ Pending Tasks (${pending.length})</div><ol style="margin:8px 0 0 18px;padding:0;">${pending.slice(0, 5).map((t, i) => `<li><strong>#${i + 1}</strong> ${escapeHtml(t.content)}</li>`).join("")}</ol></div>`;
    const speech = `You have ${pending.length} pending task${pending.length === 1 ? "" : "s"}.`;
    return finish("list_todos", speech, todosHtml);
  }

  // Add Task
  if (/\b(add(?:\s+a|\s+new)?\s+task|create(?:\s+a|\s+new)?\s+task|new\s+task|add(?:\s+a|\s+new)?\s+todo|new\s+todo)\b/i.test(q)) {
    const content = raw
      .replace(/^(?:hi|hey|hello|okay|ok)\s*(?:vaani|vani)?\s*/i, "")
      .replace(/\b(?:can you|please|could you)\b\s*/gi, "")
      .replace(/^(?:add|create|new)\s+(?:a\s+|new\s+)?(?:task|todo|to-do|to do)\s*(?:that|saying|:)?\s*/i, "")
      .trim();
    if (content) {
      await API.addTodo(content);
      ctx.refreshTodos();
      return finish("add_todo", `Added to your tasks: "${content}"`, `✅ Task added: <strong>${escapeHtml(content)}</strong>`);
    }
  }

  // List / Show Reminders
  if (/\b(show(?:\s+my)?\s+reminders|list(?:\s+my)?\s+reminders|my\s+reminders|view\s+reminders)\b/i.test(q)) {
    const rems = await API.listReminders() || [];
    const active = rems.filter(r => !r.fired);
    if (!active.length) {
      return finish("list_reminders", "You have no pending reminders.", "⏰ <em>No pending reminders.</em>");
    }
    const remsHtml = `<div class="chat-sys-card"><div class="csc-head">⏰ Active Reminders (${active.length})</div><ul style="margin:8px 0 0 18px;padding:0;">${active.slice(0, 5).map(r => `<li>${escapeHtml(r.content)} <small>(${r.remind_at || ""})</small></li>`).join("")}</ul></div>`;
    return finish("list_reminders", `You have ${active.length} active reminder${active.length > 1 ? "s" : ""}.`, remsHtml);
  }

  // Add Reminder
  if (/\b(remind(?:\s+me)?|set(?:\s+a)?\s+reminder|add(?:\s+a)?\s+reminder)\b/i.test(q)) {
    let remMatch = raw.match(/remind(?:\s+me)?\s+(?:to\s+)?(.+?)\s+(?:at|on|by|in)\s+(.+)$/i);
    let content = "";
    let timeStr = "";
    if (remMatch) {
      content = remMatch[1].trim();
      timeStr = remMatch[2].trim();
    } else {
      content = raw
        .replace(/^(?:hi|hey|hello|okay|ok)\s*(?:vaani|vani)?\s*/i, "")
        .replace(/\b(?:can you|please|remind(?:\s+me)?|set(?:\s+a)?\s+reminder|add(?:\s+a)?\s+reminder)\s+(?:to\s+)?/i, "")
        .trim();
      timeStr = "in 30 minutes";
    }
    const isoTime = ctx.parseTimeToISO(timeStr);
    if (content) {
      await API.addReminder(content, isoTime);
      ctx.refreshReminders();
      const formatted = new Date(isoTime).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
      return finish("add_reminder", `Reminder set: "${content}" at ${formatted}.`, `⏰ Reminder set for <strong>${formatted}</strong>: <strong>${escapeHtml(content)}</strong>`);
    }
  }

  // ── PRIORITY 2: CODE EXECUTION & SYNTHESIS ─────────────────────────────────
  if (/\b(run code|execute code|test code|run script|execute script|run the code)\b/i.test(q)) {
    if (ctx.runCodeStudio) {
      ctx.runCodeStudio();
      return finish("run_code", "Executing code in the Code Studio sandbox.", "▶ <strong>Running code in execution sandbox…</strong>");
    }
  }

  const isCodeIntent = /\b(write code|generate code|write python|give me code|show code|code for|program for|function for|algorithm for|write a program|write a function)\b/i.test(q)
    || /\b(binary search|quicksort|mergesort|dijkstra|fibonacci|linked list|bubble sort|linear search)\b/i.test(q);

  if (isCodeIntent) {
    let prompt = q
      .replace(/^(?:hi|hey|hello|okay|ok)\s*(?:vaani|vani)?\s*/i, "")
      .replace(/\b(?:can you|please|write|generate|give me|show|create|code|program|function|algorithm|for|to|a|an|in|python|javascript|cpp|c\+\+|java)\b/gi, "")
      .replace(/\s+/g, " ")
      .trim();
    if (!prompt || prompt.length < 2) prompt = "binary search";

    let lang = "python";
    if (/\b(javascript|js)\b/i.test(q)) lang = "javascript";
    else if (/\b(c\+\+|cpp)\b/i.test(q)) lang = "cpp";
    else if (/\b(java)\b/i.test(q)) lang = "java";

    const res = await API.generateCode(prompt, lang);
    if (res) {
      const codeHtml = `<div class="chat-code-card"><div class="ccc-head"><span>💻 ${escapeHtml(res.title)}</span><span class="badge-pill">${res.complexity}</span></div><pre><code>${escapeHtml(res.code)}</code></pre><div class="ccc-expl">${escapeHtml(res.explanation)}</div></div>`;
      return finish("generate_code", `Here is the ${res.language} implementation for ${prompt}.`, codeHtml);
    }
  }

  // ── PRIORITY 3: AUTONOMOUS DOCUMENT STUDIO ─────────────────────────────────
  const isPptIntent = /\b(ppt|presentation|powerpoint|slides|slide deck)\b/i.test(q);
  if (isPptIntent) {
    let topicRaw = q;
    let numSlides = 4;
    const slideMatch = topicRaw.match(/(?:with\s+)?(\d+)\s+slides?/i);
    if (slideMatch) {
      numSlides = Math.min(10, Math.max(2, parseInt(slideMatch[1], 10)));
      topicRaw = topicRaw.replace(/(?:with\s+)?\d+\s+slides?/i, "").trim();
    }
    topicRaw = topicRaw
      .replace(/^(?:hi|hey|hello|okay|ok)\s*(?:vaani|vani)?\s*/i, "")
      .replace(/\b(?:can you|please|create|make|generate|build|an?|new|the|ppt|presentation|powerpoint|slides|slide deck|on|about|for|of|titled)\b/gi, "")
      .replace(/\s+/g, " ")
      .trim();
    if (!topicRaw || topicRaw.length < 2) topicRaw = "Computer Science & Engineering";

    ctx.showStatusBubble(`⚙️ Synthesizing ${numSlides}-slide PowerPoint presentation on <em>${escapeHtml(topicRaw)}</em>…`);
    const res = await API.generatePPT({ topic: topicRaw, num_slides: numSlides });
    if (res && res.success) {
      if (ctx.refreshDocs) ctx.refreshDocs();
      const cardHtml = `<div class="chat-doc-card pptx"><div class="cdc-header"><span class="cdc-icon">📙</span><div><div class="cdc-title">${escapeHtml(res.title)}</div><div class="cdc-sub">PowerPoint Presentation · ${res.slides_count} Slides · ${res.file_size_kb} KB</div></div></div><div class="cdc-actions"><a href="${res.file_url}" download class="doc-btn primary">⬇ Download PPTX</a><a href="${res.file_url}" target="_blank" class="doc-btn secondary">👁 Open</a></div></div>`;
      return finish("generate_ppt", `Your presentation on ${res.title} is ready with ${res.slides_count} slides. You can download it now.`, cardHtml);
    }
    return finish("generate_ppt", "I encountered an issue generating the presentation.", "⚠️ PPT generation failed.", false);
  }

  const isExcelIntent = /\b(excel|spreadsheet|excel sheet|data sheet|sheet of|sheet for|sheet|workbook)\b/i.test(q);
  if (isExcelIntent) {
    let topicRaw = q;
    let headers = null;
    const colMatch = topicRaw.match(/with\s+columns?\s+(.+)/i);
    if (colMatch) {
      headers = colMatch[1].split(/,|and/).map(s => s.trim()).filter(Boolean);
      topicRaw = topicRaw.replace(/with\s+columns?\s+.+/i, "").trim();
    }
    topicRaw = topicRaw
      .replace(/^(?:hi|hey|hello|okay|ok)\s*(?:vaani|vani)?\s*/i, "")
      .replace(/\b(?:can you|please|create|make|generate|build|an?|new|the|excel|spreadsheet|excel sheet|data sheet|sheet|workbook|on|about|for|of|titled)\b/gi, "")
      .replace(/\s+/g, " ")
      .trim();
    if (!topicRaw || topicRaw.length < 2) topicRaw = "Project Metrics & Budget";

    ctx.showStatusBubble(`⚙️ Constructing Excel spreadsheet with formulas for <em>${escapeHtml(topicRaw)}</em>…`);
    const res = await API.generateExcel({ topic: topicRaw, headers });
    if (res && res.success) {
      if (ctx.refreshDocs) ctx.refreshDocs();
      const cardHtml = `<div class="chat-doc-card xlsx"><div class="cdc-header"><span class="cdc-icon">📗</span><div><div class="cdc-title">${escapeHtml(res.title)}</div><div class="cdc-sub">Excel Workbook (.xlsx) · ${res.row_count} Rows · Formulas Included · ${res.file_size_kb} KB</div></div></div><div class="cdc-actions"><a href="${res.file_url}" download class="doc-btn primary">⬇ Download Excel</a><a href="${res.file_url}" target="_blank" class="doc-btn secondary">👁 Open</a></div></div>`;
      return finish("generate_excel", `Your Excel spreadsheet for ${res.title} has been created with automated formulas. Download it below.`, cardHtml);
    }
    return finish("generate_excel", "I encountered an error while generating the Excel spreadsheet.", "⚠️ Excel generation failed.", false);
  }

  const isPdfIntent = /\b(pdf|report|pdf report|technical report|whitepaper)\b/i.test(q);
  if (isPdfIntent) {
    let topicRaw = q
      .replace(/^(?:hi|hey|hello|okay|ok)\s*(?:vaani|vani)?\s*/i, "")
      .replace(/\b(?:can you|please|create|make|generate|build|an?|new|the|pdf|report|pdf report|technical report|whitepaper|on|about|for|of|titled)\b/gi, "")
      .replace(/\s+/g, " ")
      .trim();
    if (!topicRaw || topicRaw.length < 2) topicRaw = "Computer Science Technical Architecture";

    ctx.showStatusBubble(`⚙️ Formulating PDF technical report on <em>${escapeHtml(topicRaw)}</em>…`);
    const res = await API.generatePDF({ topic: topicRaw });
    if (res && res.success) {
      if (ctx.refreshDocs) ctx.refreshDocs();
      const cardHtml = `<div class="chat-doc-card pdf"><div class="cdc-header"><span class="cdc-icon">📕</span><div><div class="cdc-title">${escapeHtml(res.title)}</div><div class="cdc-sub">Technical Publication Report · ${res.sections_count} Sections · ${res.file_size_kb} KB</div></div></div><div class="cdc-actions"><a href="${res.file_url}" download class="doc-btn primary">⬇ Download PDF</a><a href="${res.file_url}" target="_blank" class="doc-btn secondary">👁 Open</a></div></div>`;
      return finish("generate_pdf", `Your technical PDF report on ${res.title} is ready.`, cardHtml);
    }
    return finish("generate_pdf", "I could not generate the PDF report.", "⚠️ PDF generation failed.", false);
  }

  // ── PRIORITY 4: HARDWARE TELEMETRY ─────────────────────────────────────────
  if (/\b(system status|system health|diagnostics|system info|check cpu|check ram|battery status|hardware info|system stats)\b/i.test(q)) {
    const stats = await API.systemStats();
    if (stats) {
      const batStr = stats.battery ? `Battery: ${stats.battery.percent}% (${stats.battery.power_plugged ? "Plugged in" : "On battery"}). ` : "";
      const speech = `All systems operational. CPU load is at ${stats.cpu_percent} percent, RAM usage is ${stats.ram_percent} percent (${stats.ram_used_gb} GB of ${stats.ram_total_gb} GB). ${batStr}Uptime is ${stats.uptime}.`;
      const html = `<div class="chat-sys-card"><div class="csc-head">⚡ VAANI System Telemetry</div><div class="csc-grid"><div class="csc-item"><div class="csc-lbl">CPU LOAD</div><div class="csc-val ${stats.cpu_percent > 70 ? "warn" : ""}">${stats.cpu_percent}%</div></div><div class="csc-item"><div class="csc-lbl">RAM USAGE</div><div class="csc-val">${stats.ram_percent}% <small>(${stats.ram_used_gb}/${stats.ram_total_gb} GB)</small></div></div><div class="csc-item"><div class="csc-lbl">FREE DISK</div><div class="csc-val">${stats.disk_free_gb} GB</div></div><div class="csc-item"><div class="csc-lbl">SYSTEM UPTIME</div><div class="csc-val">${stats.uptime}</div></div></div><div class="csc-os">OS: ${stats.os_name} (${stats.architecture}) · Python ${stats.python_version}</div></div>`;
      return finish("system_stats", speech, html);
    }
  }

  // ── PRIORITY 5: 50+ CSE OFFLINE VIVA Q&A ───────────────────────────────────
  const local = await API.ask(raw);
  if (local && local.found) {
    const qaCard = `<div class="chat-sys-card" style="border-color:rgba(56,189,248,.35);"><div class="csc-head" style="color:var(--accent);">🤖 CSE Knowledge Engine (Confidence: ${Math.round((local.confidence || 1) * 100)}%)</div><div style="font-size:.84rem;line-height:1.55;color:#f1f5f9;margin-top:6px;">${escapeHtml(local.answer)}</div></div>`;
    return finish("ai_qa_local", local.answer, qaCard);
  }

  // ── PRIORITY 6: WEBSITE LAUNCHERS ──────────────────────────────────────────
  const openMatch = q.match(/\b(?:open|launch|go\s+to)\s+([a-z0-9\.\-]+)\b/i);
  if (openMatch) {
    const target = openMatch[1].toLowerCase().replace(/\s+/g, "");
    let url = SITES[target];
    if (!url) {
      url = target.includes(".") ? (target.startsWith("http") ? target : "https://" + target) : `https://www.${target}.com`;
    }
    ctx.openUrl(url, target);
    return finish("open_site", `Opening ${target}.`, `🌐 Opening <strong><a href="${url}" target="_blank" rel="noopener">${escapeHtml(target)}</a></strong>…`);
  }

  // ── PRIORITY 7: UTILITIES & VOICE LANGUAGE SWITCH ──────────────────────────
  const langMatch = q.match(/\b(?:switch(?:\s+voice|\s+language)?\s+to|change(?:\s+voice|\s+language)?\s+to|speak(?:\s+in)?)\s+([a-z]+)\b/i);
  if (langMatch) {
    const targetLang = langMatch[1].toLowerCase();
    const switched = ctx.switchLangByName(targetLang);
    if (switched) {
      return finish("switch_language", `Switched voice language to ${targetLang}.`, `🌐 Voice language switched to <strong>${targetLang.toUpperCase()}</strong>.`);
    }
  }

  if (/\b(time|what time|current time|clock)\b/i.test(q)) {
    const now = new Date();
    const timeStr = now.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    return finish("time", `The current time is ${timeStr}.`, `🕐 Current Time: <strong>${timeStr}</strong>`);
  }

  if (/\b(date|today's date|what is today|what day is it)\b/i.test(q)) {
    const now = new Date();
    const dateStr = now.toLocaleDateString("en-IN", { weekday: "long", year: "numeric", month: "long", day: "numeric" });
    return finish("date", `Today is ${dateStr}.`, `📅 Date: <strong>${dateStr}</strong>`);
  }

  if (/\b(joke|tell me a joke|make me laugh|funny)\b/i.test(q)) {
    const joke = JOKES[Math.floor(Math.random() * JOKES.length)];
    return finish("joke", joke, `😄 <em>"${escapeHtml(joke)}"</em>`);
  }

  // ── DEFAULT: WEB SEARCH ────────────────────────────────────────────────────
  const sM = q.match(/(?:search(?:\s+for)?|find|look\s+up|google)\s+(.+?)(?:\?|$)/i);
  const sq = sM ? sM[1].trim() : raw;
  finish("web_search", `Searching for "${sq}".`, `🔍 Searching for <strong>"${escapeHtml(sq)}"</strong>…`);
  setTimeout(() => ctx.openUrl(`https://www.google.com/search?q=${encodeURIComponent(sq)}`, sq.slice(0, 20)), 300);
}

function escapeHtml(str) {
  const d = document.createElement("div");
  d.textContent = str || "";
  return d.innerHTML;
}
