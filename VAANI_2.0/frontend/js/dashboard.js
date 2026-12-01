/**
 * dashboard.js  —  VAANI 2.0  |  Analytics Dashboard
 * =====================================================
 * Fetches real command-history data from GET /api/analytics and
 * renders it using Chart.js 4.4.0 (loaded from CDN in index.html).
 *
 * Charts rendered (as described in Chapter 5.1.6 of the report):
 *   1. 7-day Activity Line Chart   (cyan gradient fill)
 *   2. Top-Intent Doughnut Chart   (8-color palette)
 *
 * Stat cards:
 *   Total Commands | Success Rate | Avg Response Time | Languages Used
 *
 * Recent Commands table:
 *   Last 10 commands with intent tag, language, success badge, latency.
 */
const Dashboard = (() => {
  let activityChart = null;
  let intentChart   = null;

  function $id(id) { return document.getElementById(id); }

  // ── Main render (called every time the Dashboard tab is activated) ──────────
  async function render() {
    const data = await API.analytics();
    if (!data) {
      $id("statTotal").textContent = "—";
      return;
    }

    // ── Stat cards ────────────────────────────────────────────────────────────
    $id("statTotal").textContent   = data.total_commands;
    $id("statSuccess").textContent = data.success_rate + "%";
    $id("statLatency").textContent = data.avg_response_time_ms + " ms";
    $id("statLangs").textContent   = data.language_breakdown.length;

    // ── Charts ────────────────────────────────────────────────────────────────
    _renderActivity(data.daily_activity);
    _renderIntents(data.top_intents);
    _renderTable(data.recent_commands);
  }

  // ── 7-day Line Chart ─────────────────────────────────────────────────────────
  function _renderActivity(daily) {
    const canvas = $id("activityChart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (activityChart) activityChart.destroy();

    activityChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: daily.map(d => d.date.slice(5)),   // "MM-DD"
        datasets: [{
          label: "Commands",
          data:  daily.map(d => d.count),
          borderColor:     "#38bdf8",
          backgroundColor: (ctx2) => {
            const gradient = ctx2.chart.ctx.createLinearGradient(0, 0, 0, 220);
            gradient.addColorStop(0,   "rgba(56,189,248,0.30)");
            gradient.addColorStop(1,   "rgba(56,189,248,0.02)");
            return gradient;
          },
          tension: 0.4,
          fill:    true,
          pointBackgroundColor: "#818cf8",
          pointRadius:          5,
          pointHoverRadius:     7,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: {
            ticks: { color: "#94a3b8", font: { size: 11 } },
            grid:  { color: "rgba(255,255,255,0.05)" },
          },
          y: {
            beginAtZero: true,
            ticks: { color: "#94a3b8", stepSize: 1, font: { size: 11 } },
            grid:  { color: "rgba(255,255,255,0.05)" },
          },
        },
      },
    });
  }

  // ── Top-Intent Doughnut ───────────────────────────────────────────────────────
  const PALETTE = [
    "#38bdf8","#818cf8","#34d399","#fbbf24",
    "#f87171","#a78bfa","#2dd4bf","#f472b6",
  ];

  function _renderIntents(topIntents) {
    const canvas = $id("intentChart");
    if (!canvas) return;

    // Remove old empty-state message if present
    const es = canvas.parentElement.querySelector(".empty-state");
    if (es) es.remove();

    if (!topIntents.length) {
      canvas.style.display = "none";
      const msg = document.createElement("div");
      msg.className = "empty-state";
      msg.innerHTML = "No commands logged yet.<br>Try the <strong>Assistant</strong> tab!";
      canvas.parentElement.appendChild(msg);
      return;
    }
    canvas.style.display = "";

    const ctx2 = canvas.getContext("2d");
    if (intentChart) intentChart.destroy();

    intentChart = new Chart(ctx2, {
      type: "doughnut",
      data: {
        labels:   topIntents.map(i => i.intent_type),
        datasets: [{
          data:            topIntents.map(i => i.cnt),
          backgroundColor: PALETTE,
          borderColor:     "#05070a",
          borderWidth:     2,
          hoverOffset:     6,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "60%",
        plugins: {
          legend: {
            position: "right",
            labels: {
              color:    "#94a3b8",
              boxWidth: 12,
              padding:  10,
              font:     { size: 11 },
            },
          },
        },
      },
    });
  }

  // ── Recent Commands Table ──────────────────────────────────────────────────
  function _renderTable(rows) {
    const tbody = $id("recentBody");
    tbody.innerHTML = "";

    if (!rows || !rows.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state" style="padding:20px">No activity yet — try a command in the Assistant tab.</td></tr>`;
      return;
    }

    rows.forEach(r => {
      const tr   = document.createElement("tr");
      const time = new Date(r.timestamp).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
      const successBadge = r.success
        ? `<span class="tag">✓ ok</span>`
        : `<span class="tag fail">✗ failed</span>`;
      tr.innerHTML = `
        <td>${_esc(r.command_text)}</td>
        <td><span class="tag">${r.intent_type || "—"}</span></td>
        <td>${r.language}</td>
        <td>${successBadge}</td>
        <td>${r.response_time_ms} ms · ${time}</td>`;
      tbody.appendChild(tr);
    });
  }

  function _esc(s) {
    const d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  return { render };
})();
