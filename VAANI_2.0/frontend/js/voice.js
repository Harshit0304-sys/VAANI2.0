/**
 * voice.js  —  VAANI 2.0  |  Continuous Persistent Voice Engine with Full Pause/Resume
 * ===================================================================================
 * Complete Anti-Repetition Architecture:
 *   1. Per-Utterance Indexing (e.resultIndex): Fixes Chrome cumulative buffer multiplication bug.
 *   2. Session Auto-Reset: Clears e.results buffer whenever a command executes.
 *   3. Pause & Resume Controls: Full user control to pause/mute voice assistant on demand.
 *   4. Instant Stop-Speaking: Cancels speech synthesis immediately on button click or command.
 *   5. Hardware Anti-Echo Cooldown: Ignores audio during speech + 900ms acoustic tail.
 *   6. Web Audio API Acoustic Feedback: Synthetic chime frequencies for all states.
 */
const Voice = (() => {

  const LANGS = {
    "en-IN": "English (India)",
    "en-US": "English (US)",
    "hi-IN": "Hindi",
    "gu-IN": "Gujarati",
    "mr-IN": "Marathi",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
    "bn-IN": "Bengali",
    "kn-IN": "Kannada",
    "es-ES": "Spanish",
    "fr-FR": "French",
    "de-DE": "German",
    "ja-JP": "Japanese",
    "zh-CN": "Chinese (Mandarin)",
    "ar-SA": "Arabic",
    "ru-RU": "Russian",
    "pt-PT": "Portuguese",
  };

  const LANG_TO_SHORT = {
    english:"en", hindi:"hi", gujarati:"gu", marathi:"mr", tamil:"ta",
    telugu:"te", bengali:"bn", kannada:"kn", spanish:"es", french:"fr",
    german:"de", japanese:"ja", chinese:"zh-CN", arabic:"ar",
    russian:"ru", portuguese:"pt",
  };

  let currentLang         = "en-IN";
  let recognizer          = null;
  let isListening         = false;
  let isPaused            = false;
  let isSpeakingTTS       = false;
  let ttsCooldownUntil    = 0;
  let restartTimer        = null;
  let onResultCb          = null;
  let onStateCb           = null;
  let soundEnabled        = true;

  // Track assistant's spoken history to prevent self-trigger echo
  const recentSpokenPhrases = [];

  function recordAssistantSpeech(text) {
    if (!text) return;
    const clean = text.toLowerCase().replace(/[^a-z0-9 ]/g, " ").trim();
    if (clean.length > 3) {
      recentSpokenPhrases.push({ text: clean, time: Date.now() });
      if (recentSpokenPhrases.length > 8) recentSpokenPhrases.shift();
    }
  }

  function isSelfEcho(transcript) {
    if (!transcript) return false;
    const tClean = transcript.toLowerCase().replace(/[^a-z0-9 ]/g, " ").trim();
    if (tClean.length < 3) return false;
    const now = Date.now();
    for (const item of recentSpokenPhrases) {
      if ((now - item.time) < 12000) {
        if (item.text.includes(tClean) || (tClean.length > 10 && item.text.includes(tClean.slice(0, 15)))) {
          return true;
        }
      }
    }
    return false;
  }

  // ── Web Audio API Sound Synthesizer ────────────────────────────────────────
  let audioCtx = null;

  function _getAudioCtx() {
    if (!audioCtx) {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      if (AudioContext) audioCtx = new AudioContext();
    }
    if (audioCtx && audioCtx.state === "suspended") {
      audioCtx.resume();
    }
    return audioCtx;
  }

  function playChime(type = "wake") {
    if (!soundEnabled) return;
    try {
      const ctx = _getAudioCtx();
      if (!ctx) return;

      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.connect(gain);
      gain.connect(ctx.destination);

      if (type === "wake") {
        osc.type = "sine";
        osc.frequency.setValueAtTime(587.33, now);
        osc.frequency.exponentialRampToValueAtTime(880, now + 0.12);
        gain.gain.setValueAtTime(0.08, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);
        osc.start(now);
        osc.stop(now + 0.25);
      } else if (type === "listen") {
        osc.type = "sine";
        osc.frequency.setValueAtTime(1174.66, now);
        gain.gain.setValueAtTime(0.06, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.15);
        osc.start(now);
        osc.stop(now + 0.15);
      } else if (type === "pause") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(440, now);
        osc.frequency.exponentialRampToValueAtTime(330, now + 0.18);
        gain.gain.setValueAtTime(0.06, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.2);
        osc.start(now);
        osc.stop(now + 0.2);
      } else if (type === "resume") {
        osc.type = "sine";
        osc.frequency.setValueAtTime(330, now);
        osc.frequency.exponentialRampToValueAtTime(587.33, now + 0.18);
        gain.gain.setValueAtTime(0.07, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
        osc.start(now);
        osc.stop(now + 0.22);
      } else if (type === "done") {
        osc.type = "triangle";
        osc.frequency.setValueAtTime(523.25, now);
        osc.frequency.setValueAtTime(659.25, now + 0.08);
        osc.frequency.setValueAtTime(783.99, now + 0.16);
        gain.gain.setValueAtTime(0.07, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.35);
        osc.start(now);
        osc.stop(now + 0.35);
      } else if (type === "error") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(260, now);
        osc.frequency.linearRampToValueAtTime(180, now + 0.2);
        gain.gain.setValueAtTime(0.05, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
        osc.start(now);
        osc.stop(now + 0.22);
      }
    } catch (_) {}
  }

  // ── Text-to-Speech (TTS) with Active Utterance Keeper ───────────────────────
  let ttsWatchdog = null;
  window._activeTTSUtterances = [];

  function stopSpeaking() {
    try {
      window.speechSynthesis.cancel();
    } catch (_) {}
    clearTimeout(ttsWatchdog);
    isSpeakingTTS = false;
    ttsCooldownUntil = Date.now() + 300;
  }

  function speak(text, { lang, onstart, onend } = {}) {
    if (!window.speechSynthesis || !text) {
      if (onend) onend();
      return;
    }

    try {
      window.speechSynthesis.cancel();
    } catch (_) {}

    clearTimeout(ttsWatchdog);

    const cleanText = text.replace(/<[^>]*>/g, "").replace(/[*_#`]/g, "").trim();
    if (!cleanText) {
      if (onend) onend();
      return;
    }

    isSpeakingTTS = true;
    ttsCooldownUntil = Date.now() + 60000;
    recordAssistantSpeech(cleanText);

    const u = new SpeechSynthesisUtterance(cleanText);
    u.lang = lang || currentLang;
    u.rate = 1.02;
    u.pitch = 1.0;

    window._activeTTSUtterances.push(u);
    if (window._activeTTSUtterances.length > 5) window._activeTTSUtterances.shift();

    const voices = window.speechSynthesis.getVoices();
    const voice = voices.find(v => v.lang === u.lang)
               || voices.find(v => v.lang.startsWith(u.lang.split("-")[0]))
               || voices.find(v => v.name.includes("Google") || v.name.includes("Natural"));
    if (voice) u.voice = voice;

    let ended = false;
    const safeEnd = () => {
      if (ended) return;
      ended = true;
      clearTimeout(ttsWatchdog);
      isSpeakingTTS = false;
      ttsCooldownUntil = Date.now() + 900;
      if (onend) onend();
    };

    u.onstart = () => {
      isSpeakingTTS = true;
      if (onstart) onstart();
    };

    u.onend   = safeEnd;
    u.onerror = safeEnd;

    const wordCount = cleanText.split(/\s+/).length;
    const estDuration = Math.max(3000, (wordCount / 2.2) * 1000 + 1200);
    ttsWatchdog = setTimeout(safeEnd, estDuration);

    try {
      window.speechSynthesis.speak(u);
      if (window.speechSynthesis.paused) window.speechSynthesis.resume();
    } catch (e) {
      safeEnd();
    }
  }

  // ── Persistent Speech-to-Text (STT) Engine with Clean Result Index ────────
  function supported() {
    return !!(window.SpeechRecognition || window.webkitSpeechRecognition);
  }

  function _initRecognizer() {
    if (!supported()) return;
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (recognizer) {
      try {
        recognizer.onresult = null;
        recognizer.onerror = null;
        recognizer.onend = null;
        recognizer.abort();
      } catch (_) {}
    }

    recognizer = new SR();
    recognizer.continuous = true;
    recognizer.interimResults = true;
    recognizer.maxAlternatives = 1;
    recognizer.lang = currentLang;

    recognizer.onstart = () => {
      if (onStateCb) onStateCb(isPaused ? "paused" : "started");
    };

    recognizer.onresult = (e) => {
      if (isPaused || isSpeakingTTS || Date.now() < ttsCooldownUntil) return;

      // Extract current speech starting from resultIndex to prevent buffer multiplying
      let finalStr = "";
      let interimStr = "";

      const startIdx = e.resultIndex !== undefined ? e.resultIndex : 0;
      for (let i = startIdx; i < e.results.length; i++) {
        const item = e.results[i];
        if (item && item[0]) {
          if (item.isFinal) {
            finalStr += item[0].transcript + " ";
          } else {
            interimStr += item[0].transcript;
          }
        }
      }

      finalStr = finalStr.trim();
      interimStr = interimStr.trim();

      if (isSelfEcho(finalStr) || isSelfEcho(interimStr)) {
        return;
      }

      if (onResultCb && (finalStr || interimStr)) {
        onResultCb({
          finalText: finalStr,
          interim: interimStr,
          rawEvent: e
        });
      }
    };

    recognizer.onerror = (e) => {
      if (e.error !== "no-speech" && onStateCb) {
        onStateCb("error", e.error);
      }
    };

    recognizer.onend = () => {
      if (onStateCb) onStateCb(isPaused ? "paused" : "ended");
      if (isListening && !isPaused) {
        clearTimeout(restartTimer);
        restartTimer = setTimeout(() => {
          if (isListening && !isPaused) _safeStart();
        }, 180);
      }
    };
  }

  function _safeStart() {
    if (isPaused) return;
    if (!recognizer) _initRecognizer();
    if (!recognizer) return;
    try {
      recognizer.lang = currentLang;
      recognizer.start();
    } catch (err) {
      if (err.name !== "InvalidStateError") {
        clearTimeout(restartTimer);
        restartTimer = setTimeout(() => {
          if (!isPaused) _safeStart();
        }, 300);
      }
    }
  }

  function start() {
    isListening = true;
    isPaused = false;
    _initRecognizer();
    _safeStart();
  }

  function stop() {
    isListening = false;
    clearTimeout(restartTimer);
    if (recognizer) {
      try { recognizer.stop(); } catch (_) {}
    }
    stopSpeaking();
  }

  function pause() {
    isPaused = true;
    clearTimeout(restartTimer);
    if (recognizer) {
      try { recognizer.stop(); } catch (_) {}
    }
    stopSpeaking();
    playChime("pause");
    if (onStateCb) onStateCb("paused");
  }

  function resume() {
    isPaused = false;
    isListening = true;
    playChime("resume");
    if (onStateCb) onStateCb("resumed");
    _initRecognizer();
    setTimeout(_safeStart, 80);
  }

  function togglePause() {
    if (isPaused) {
      resume();
      return false; // now unpaused
    } else {
      pause();
      return true; // now paused
    }
  }

  function resetSession() {
    // Reset recognizer so e.results buffer is cleared fresh
    if (!isPaused && isListening) {
      clearTimeout(restartTimer);
      if (recognizer) {
        try { recognizer.abort(); } catch (_) {}
      }
      setTimeout(() => {
        if (!isPaused && isListening) _safeStart();
      }, 100);
    }
  }

  function reconnect() {
    isListening = true;
    isPaused = false;
    clearTimeout(restartTimer);
    _initRecognizer();
    setTimeout(_safeStart, 80);
  }

  function setLanguage(code) {
    currentLang = code;
    if (isListening && !isPaused) {
      reconnect();
    }
  }

  function setLanguageByName(name) {
    const n = name.toLowerCase().trim();
    const code = Object.entries(LANGS).find(([, v]) => v.toLowerCase().includes(n))?.[0]
              || Object.entries(LANG_TO_SHORT).find(([k]) => k.startsWith(n))?.[0];
    if (!code) return false;
    const bcp = Object.keys(LANGS).find(k => k.startsWith((LANG_TO_SHORT[n] || n) + "-")) || code;
    setLanguage(bcp);
    return bcp;
  }

  function shortCode(bcp47) {
    return (LANG_TO_SHORT[bcp47.split("-")[0].toLowerCase()] || bcp47.split("-")[0]).toLowerCase();
  }

  function onResult(cb) { onResultCb = cb; }
  function onState(cb)  { onStateCb  = cb; }

  return {
    LANGS, supported, speak, stopSpeaking, start, stop, pause, resume, togglePause, resetSession, reconnect, playChime,
    setLanguage, setLanguageByName, shortCode,
    getLanguage: () => currentLang,
    languages:   () => LANGS,
    setSound:    (val) => { soundEnabled = !!val; },
    isSound:     () => soundEnabled,
    isRunning:   () => isListening,
    isPaused:    () => isPaused,
    isSpeaking:  () => isSpeakingTTS || Date.now() < ttsCooldownUntil,
    onResult, onState,
  };
})();
