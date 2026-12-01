/**
 * app.js  —  VAANI 2.0  |  Main Application Controller (Natural Interaction)
 * ===========================================================================
 * Complete Voice Control Suite:
 *   1. Hardware Pause & Resume: Instant mic toggling via UI button, spacebar or voice.
 *   2. Stop Speaking Button: Silences TTS output instantly.
 *   3. Atomic Execution Lock (isBusyProcessing): Completely blocks voice loops/repetitions.
 *   4. Deduplication Engine: Prevents duplicate executions within 3.0s.
 *   5. Dynamic State Coordinator: Synchronizes UI orb, telemetry HUD & chimes.
 */
(function () {
  "use strict";

  const $ = id => document.getElementById(id);
  const $$ = sel => document.querySelectorAll(sel);

  // Wake-word patterns
  const WK = /\b(hi|hey|hello|okay|ok|yo|aye|hai)\s*(vaani|vani|bani|vonnie|barney|bonnie|wani|fani|vane|bunny)\b/i;

  function isWake(text) { return WK.test(text); }
  function stripWake(t) { return t.replace(WK, "").replace(/\s+/g, " ").trim(); }

  let mode = "idle"; // idle | listen | speak | paused
  let conv, liveTxt, statusPill, sdot, orbWrapper, statusLabel;
  let hudCpu, hudRam, pauseToggleBtn, stopSpeakBtn;

  let isBusyProcessing = false;
  let lastHandledCommand = "";
  let lastHandledTime = 0;

  const STATE_LABELS = {
    idle:   "Idle — Click Start VAANI",
    listen: "Listening… (Speak anytime)",
    speak:  "Speaking…",
    paused: "⏸️ Paused (Mic Off)",
  };

  function setState(s, customLabel) {
    mode = s;
    if (orbWrapper)  orbWrapper.className  = "orb-wrapper s-" + s;
    if (sdot)        sdot.className        = "sdot " + s;
    if (statusLabel) statusLabel.textContent = customLabel || STATE_LABELS[s] || s;
    if (statusPill)  statusPill.classList.toggle("glow", s !== "idle" && s !== "paused");
    if (liveTxt)     liveTxt.classList.toggle("active", s === "listen");

    if (stopSpeakBtn) {
      stopSpeakBtn.style.display = (s === "speak") ? "inline-flex" : "none";
    }
  }

  function updatePauseUI(isPaused) {
    if (pauseToggleBtn) {
      pauseToggleBtn.textContent = isPaused ? "▶️ Resume Mic" : "⏸️ Pause Mic";
      pauseToggleBtn.classList.toggle("active-pause", isPaused);
    }
    if (isPaused) {
      setState("paused", "⏸️ Paused (Mic Off)");
      if (liveTxt) liveTxt.textContent = "VAANI is paused. Click Resume or press Spacebar.";
    } else {
      setState("listen", "Listening… (Speak anytime)");
      if (liveTxt) liveTxt.textContent = "Say 'Hi Vaani' or speak a command directly";
    }
  }

  function addUserBubble(text) {
    if (!text) return;
    const b = document.createElement("div");
    b.className = "bub u";
    b.textContent = text;
    conv.appendChild(b);
    conv.scrollTop = conv.scrollHeight;
  }

  function addVaaniBubble(html) {
    const b = document.createElement("div");
    b.className = "bub v";
    b.innerHTML = html;
    conv.appendChild(b);
    conv.scrollTop = conv.scrollHeight;
  }

  function showStatusBubble(html) {
    if (html) addVaaniBubble(html);
  }

  function respond(speechText, displayHtml) {
    setState("speak");
    if (displayHtml) addVaaniBubble(displayHtml);
    if (liveTxt) liveTxt.textContent = speechText || "";
    Voice.speak(speechText, {
      onend: () => {
        isBusyProcessing = false;
        if (Voice.isPaused()) {
          setState("paused", "⏸️ Paused (Mic Off)");
        } else {
          setState("listen", "Listening… (Speak anytime)");
          if (liveTxt) liveTxt.textContent = "Ready for next command…";
        }
      },
    });
  }

  function openUrl(url, label) {
    addVaaniBubble(`🌐 Opening <strong>${label || url}</strong> in a new tab.`);
    window.open(url, "_blank", "noopener");
  }

  function parseTimeToISO(timeStr) {
    const now = new Date();
    if (!timeStr) {
      now.setMinutes(now.getMinutes() + 30);
      return now.toISOString().slice(0, 16);
    }
    const m = timeStr.match(/(\d{1,2})(?::(\d{2}))?\s*(am|pm)?/i);
    if (!m) {
      now.setMinutes(now.getMinutes() + 30);
      return now.toISOString().slice(0, 16);
    }
    let h = parseInt(m[1], 10);
    const min = m[2] ? parseInt(m[2], 10) : 0;
    const ap  = (m[3] || "").toLowerCase();
    if (ap === "pm" && h < 12) h += 12;
    if (ap === "am" && h === 12) h = 0;
    const target = new Date();
    target.setHours(h, min, 0, 0);
    if (target <= now) target.setDate(target.getDate() + 1);
    return target.toISOString().slice(0, 16);
  }

  function switchLangByName(name) {
    const code = Voice.setLanguageByName(name);
    if (!code) return false;
    const sel = $("langSelect");
    if (sel) sel.value = code;
    return code;
  }

  const ctx = {
    addUserBubble,
    respond,
    showStatusBubble,
    openUrl,
    parseTimeToISO,
    switchLangByName,
    updatePauseUI,
    logCommand: p => API.logCommand(p).catch(() => {}),
    refreshNotes:     () => Notes.render(),
    refreshTodos:     () => Todos.render(),
    refreshReminders: () => Reminders.render(),
    refreshDocs:      () => { if (window.DocStudio) DocStudio.render(); },
    runCodeStudio:    () => { if (window.CodeStudio) CodeStudio.runCurrentCode(); },
  };

  // ── Navigation ────────────────────────────────────────────────────────────
  function setupNav() {
    $$(".nav-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        $$(".nav-btn").forEach(b => b.classList.remove("active"));
        $$(".view").forEach(v => v.classList.remove("active"));
        btn.classList.add("active");
        const view = $("view-" + btn.dataset.view);
        if (view) view.classList.add("active");
        $("pageTitle").textContent = btn.dataset.title || "";
        $("pageSub").textContent   = btn.dataset.sub   || "";
        if (btn.dataset.view === "dashboard" && window.Dashboard) Dashboard.render();
        if (btn.dataset.view === "docs" && window.DocStudio) DocStudio.render();
        if (btn.dataset.view === "code" && window.CodeStudio) CodeStudio.render();
      });
    });
  }

  // ── Inputs & Shortcuts ────────────────────────────────────────────────────
  function setupInputs() {
    $$(".qc-btn").forEach(b =>
      b.addEventListener("click", () => {
        executeCommandSafe(b.dataset.cmd);
      })
    );
    const input = $("ti");
    const send  = () => {
      const v = input.value.trim();
      if (v) {
        executeCommandSafe(v);
        input.value = "";
      }
    };
    $("sendBtn").addEventListener("click", send);
    input.addEventListener("keydown", e => { if (e.key === "Enter") send(); });
    $("clearLog").addEventListener("click", () => {
      conv.innerHTML = "";
      addVaaniBubble('Log cleared. Say a command or <strong>"Hi Vaani"</strong>.');
    });

    const soundToggle = $("soundToggle");
    if (soundToggle) {
      soundToggle.addEventListener("click", () => {
        const next = !Voice.isSound();
        Voice.setSound(next);
        soundToggle.textContent = next ? "🔊 Sound: ON" : "🔇 Sound: OFF";
        soundToggle.classList.toggle("muted", !next);
        if (next) Voice.playChime("wake");
      });
    }

    pauseToggleBtn = $("pauseToggleBtn");
    if (pauseToggleBtn) {
      pauseToggleBtn.addEventListener("click", () => {
        const isNowPaused = Voice.togglePause();
        updatePauseUI(isNowPaused);
      });
    }

    stopSpeakBtn = $("stopSpeakBtn");
    if (stopSpeakBtn) {
      stopSpeakBtn.addEventListener("click", () => {
        Voice.stopSpeaking();
        isBusyProcessing = false;
        if (Voice.isPaused()) {
          setState("paused", "⏸️ Paused (Mic Off)");
        } else {
          setState("listen", "Listening… (Speak anytime)");
        }
      });
    }

    const micSyncBtn = $("micSyncBtn");
    if (micSyncBtn) {
      micSyncBtn.addEventListener("click", () => {
        isBusyProcessing = false;
        Voice.reconnect();
        updatePauseUI(false);
        Voice.playChime("wake");
        if (liveTxt) liveTxt.textContent = "Mic re-synchronized. Speak anytime…";
      });
    }

    const exportBtn = $("exportNotesBtn");
    if (exportBtn) {
      exportBtn.addEventListener("click", async () => {
        const res = await API.exportNotes();
        if (res && res.success) {
          Voice.playChime("done");
          window.open(res.file_url, "_blank");
          if (ctx.refreshDocs) ctx.refreshDocs();
        }
      });
    }
  }

  // ── Language Selector ─────────────────────────────────────────────────────
  function setupLangSelect() {
    const sel = $("langSelect");
    Object.entries(Voice.languages()).forEach(([code, name]) => {
      const opt = document.createElement("option");
      opt.value = code;
      opt.textContent = name;
      sel.appendChild(opt);
    });
    sel.value = Voice.getLanguage();
    sel.addEventListener("change", () => Voice.setLanguage(sel.value));
  }

  // ── Atomic Safe Command Execution ──────────────────────────────────────────
  async function executeCommandSafe(commandText) {
    if (!commandText) return;
    const clean = commandText.trim();
    if (!clean || clean.length < 2) return;

    // Strict Deduplication Window: 3000ms cooldown for identical commands
    const now = Date.now();
    if (clean.toLowerCase() === lastHandledCommand.toLowerCase() && (now - lastHandledTime) < 3000) {
      return;
    }

    if (isBusyProcessing || Voice.isSpeaking()) {
      return;
    }

    isBusyProcessing = true;
    lastHandledCommand = clean;
    lastHandledTime = now;

    try {
      if (isWake(clean)) {
        const rest = stripWake(clean);
        Voice.playChime("wake");
        if (rest && rest.length > 1) {
          setState("listen", "Executing command…");
          await handleCommand(rest, ctx);
        } else {
          isBusyProcessing = false;
          setState("listen", "Listening — say your command…");
          if (liveTxt) liveTxt.textContent = "Awaiting command…";
        }
      } else {
        Voice.playChime("listen");
        setState("listen", "Executing command…");
        await handleCommand(clean, ctx);
      }
    } catch (err) {
      isBusyProcessing = false;
      console.error("[app] execute error:", err);
      setState("listen", "Listening… (Speak anytime)");
    }
  }

  // ── Clean Speech Dispatcher with Silence Debounce ──────────────────────────
  let activeTranscript = "";
  let silenceTimer = null;

  function setupVoice() {
    if (!Voice.supported()) {
      $("gateWarn").textContent =
        "⚠️ This browser does not support SpeechRecognition (Chrome / Edge required). " +
        "You can still type commands in the text box below.";
    }

    Voice.onState(state => {
      if (state === "started" || state === "resumed") {
        if (mode !== "speak" && !isBusyProcessing && !Voice.isPaused()) {
          setState("listen", "Listening… (Speak anytime)");
        }
      } else if (state === "paused") {
        setState("paused", "⏸️ Paused (Mic Off)");
      }
    });

    Voice.onResult(({ finalText, interim }) => {
      if (mode === "speak" || Voice.isSpeaking() || isBusyProcessing || Voice.isPaused()) return;

      const currentDisplay = finalText || interim;
      if (currentDisplay && liveTxt && mode !== "speak") {
        liveTxt.textContent = `🎙️ ${currentDisplay}…`;
      }

      if (finalText) {
        activeTranscript = finalText;
        clearTimeout(silenceTimer);
        silenceTimer = setTimeout(() => {
          const toRun = activeTranscript.trim();
          activeTranscript = "";
          if (toRun && mode !== "speak" && !Voice.isSpeaking() && !isBusyProcessing && !Voice.isPaused()) {
            executeCommandSafe(toRun);
          }
        }, 450);
      }
    });
  }

  function setupOrbShortcut() {
    orbWrapper.addEventListener("click", () => {
      if (mode === "speak") {
        Voice.stopSpeaking();
        return;
      }
      const isNowPaused = Voice.togglePause();
      updatePauseUI(isNowPaused);
    });

    document.addEventListener("keydown", e => {
      if (e.code === "Space" && document.activeElement.tagName !== "INPUT"
          && document.activeElement.tagName !== "TEXTAREA") {
        e.preventDefault();
        const isNowPaused = Voice.togglePause();
        updatePauseUI(isNowPaused);
      }
    });
  }

  // ── Live Hardware Telemetry ───────────────────────────────────────────────
  function setupHudPolling() {
    hudCpu = $("hudCpu");
    hudRam = $("hudRam");
    const updateHud = async () => {
      try {
        const stats = await API.systemStats();
        if (stats && hudCpu && hudRam) {
          hudCpu.textContent = `CPU ${stats.cpu_percent}%`;
          hudRam.textContent = `RAM ${stats.ram_percent}%`;
          hudCpu.className = "hud-metric" + (stats.cpu_percent > 75 ? " warn" : "");
          hudRam.className = "hud-metric" + (stats.ram_percent > 85 ? " warn" : "");
        }
      } catch (_) {}
    };
    updateHud();
    setInterval(updateHud, 4000);
  }

  // ── Reminder Polling ──────────────────────────────────────────────────────
  function setupReminderPoll() {
    if ("Notification" in window && Notification.permission === "default") {
      Notification.requestPermission();
    }
    setInterval(async () => {
      const due = await API.dueReminders().catch(() => []) || [];
      due.forEach(r => {
        const msg = `⏰ Reminder: ${r.content}`;
        addVaaniBubble(msg);
        Voice.playChime("done");
        Voice.speak("Reminder: " + r.content);
        if ("Notification" in window && Notification.permission === "granted") {
          new Notification("VAANI 2.0 Reminder", { body: r.content });
        }
        Reminders.render();
      });
    }, 20000);
  }

  // ── Mic Permission Gate ───────────────────────────────────────────────────
  function setupGate() {
    $("allowBtn").addEventListener("click", async () => {
      try {
        await navigator.mediaDevices.getUserMedia({ audio: true });
      } catch (_) {}
      $("gate").style.display = "none";
      Voice.start();
      Voice.playChime("wake");
      setTimeout(() => respond(
        "VAANI is online and ready! Say Hi Vaani or speak any command directly to create presentations, Excel sheets, or PDF documents. You can pause anytime by clicking the orb or pressing Spacebar.",
        '✅ <strong>VAANI 2.0 ONLINE.</strong> Continuous voice listening active. Say any command directly or with <b>"Hi Vaani"</b>. Press <b>Spacebar</b> or click Orb to Pause/Resume.'
      ), 500);
    });
  }

  // ── Init ──────────────────────────────────────────────────────────────────
  document.addEventListener("DOMContentLoaded", () => {
    conv        = $("conv");
    liveTxt     = $("liveTxt");
    statusPill  = $("statusPill");
    sdot        = $("sdot");
    orbWrapper  = $("orbWrapper");
    statusLabel = $("statusLabel");

    setupNav();
    setupInputs();
    setupLangSelect();
    setupVoice();
    setupOrbShortcut();
    setupGate();
    setupHudPolling();
    setupReminderPoll();

    Notes.init();
    Todos.init();
    Reminders.init();
    if (window.DocStudio) DocStudio.init();
    if (window.CodeStudio) CodeStudio.init();

    API.health().then(res => {
      if (!res) addVaaniBubble('⚠️ Could not reach backend. Run <code>python server.py</code> in <code>backend/</code> folder.');
    }).catch(() => {
      addVaaniBubble('⚠️ Backend not detected. Run <code>python server.py</code> in <code>backend/</code> folder.');
    });
  });

})();
