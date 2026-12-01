/**
 * code_studio.js  —  VAANI 2.0  |  CSE Code & Algorithm Studio Controller
 * =======================================================================
 * Manages:
 *   • Algorithm selection & automated synthesis
 *   • Multi-language code generation (Python, C++, Java, JavaScript)
 *   • Real-time Python Code Execution Sandbox with terminal output
 */

const CodeStudio = (() => {
  const $ = id => document.getElementById(id);

  const ALGO_PRESETS = [
    { label: "Binary Search — O(log N)", prompt: "binary search", lang: "python" },
    { label: "QuickSort Algorithm — O(N log N)", prompt: "quicksort", lang: "python" },
    { label: "Merge Sort Algorithm — O(N log N)", prompt: "merge sort", lang: "python" },
    { label: "Dijkstra Shortest Path — O((V+E) log V)", prompt: "dijkstra algorithm", lang: "python" },
    { label: "Fibonacci (Dynamic Programming) — O(N)", prompt: "fibonacci", lang: "python" },
    { label: "Linked List Reversal — O(N)", prompt: "linked list", lang: "python" },
  ];

  let currentCode = "";

  function init() {
    const presetSel = $("algoPresetSelect");
    if (presetSel) {
      ALGO_PRESETS.forEach((p, idx) => {
        const opt = document.createElement("option");
        opt.value = p.prompt;
        opt.textContent = p.label;
        if (idx === 0) opt.selected = true;
        presetSel.appendChild(opt);
      });
      presetSel.addEventListener("change", () => {
        $("codePromptInput").value = presetSel.value;
      });
    }

    const genBtn = $("codeGenBtn");
    if (genBtn) {
      genBtn.addEventListener("click", generateCurrent);
    }

    const runBtn = $("codeRunBtn");
    if (runBtn) {
      runBtn.addEventListener("click", runCurrentCode);
    }

    // Generate initial algorithm on load
    setTimeout(generateCurrent, 400);
  }

  async function generateCurrent() {
    const prompt = ($("codePromptInput")?.value || $("algoPresetSelect")?.value || "binary search").trim();
    const lang = $("codeLangSelect")?.value || "python";

    const titleEl = $("codeDisplayTitle");
    const badgeEl = $("codeComplexityBadge");
    const codeEl  = $("codeSnippetArea");
    const explEl  = $("codeExplText");
    const termEl  = $("codeTerminalOutput");

    if (titleEl) titleEl.textContent = "Synthesizing code…";
    if (codeEl) codeEl.textContent = "# Synthesizing algorithm via VAANI Intelligent Engine…";

    const res = await API.generateCode(prompt, lang);
    if (res) {
      currentCode = res.code;
      if (titleEl) titleEl.textContent = res.title;
      if (badgeEl) badgeEl.textContent = res.complexity;
      if (codeEl)  codeEl.textContent  = res.code;
      if (explEl)  explEl.textContent  = res.explanation;
      if (termEl)  termEl.innerHTML = '<span class="term-dim">Click "▶ Run Code" to execute this snippet in real-time.</span>';
    }
  }

  async function runCurrentCode() {
    const termEl = $("codeTerminalOutput");
    const codeToRun = currentCode || $("codeSnippetArea")?.textContent || "";

    if (!codeToRun.trim()) {
      if (termEl) termEl.innerHTML = '<span class="term-err">No code available to execute.</span>';
      return;
    }

    if (termEl) termEl.innerHTML = '<span class="term-dim">⚡ Executing Python subprocess…</span>';

    const res = await API.runCode(codeToRun);
    if (res) {
      if (res.success) {
        Voice.playChime("done");
        if (termEl) {
          termEl.innerHTML = `
            <div class="term-success">✓ Process finished successfully (Exit Code 0) · Execution Time: ${res.runtime_ms} ms</div>
            <pre class="term-body">${escapeHtml(res.output)}</pre>`;
        }
      } else {
        Voice.playChime("error");
        if (termEl) {
          termEl.innerHTML = `
            <div class="term-err">✗ Execution Error (Exit Code ${res.exit_code}) · ${res.runtime_ms} ms</div>
            <pre class="term-body err">${escapeHtml(res.error || res.output || "Error executing code")}</pre>`;
        }
      }
    } else {
      if (termEl) termEl.innerHTML = '<span class="term-err">Server communication error.</span>';
    }
  }

  function render() {
    if (!currentCode) generateCurrent();
  }

  function escapeHtml(str) {
    const d = document.createElement("div");
    d.textContent = str || "";
    return d.innerHTML;
  }

  return { init, render, generateCurrent, runCurrentCode };
})();
