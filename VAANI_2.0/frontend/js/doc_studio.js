/**
 * doc_studio.js  —  VAANI 2.0  |  Autonomous Document Studio Controller
 * ======================================================================
 * Powers the interactive Document Studio:
 *   • Visual PPT, Excel, and PDF generator forms
 *   • Real-time files gallery with type filters (All, PPTX, XLSX, PDF)
 *   • 1-Click Download, Browser Preview, and Copy Link triggers
 */
const DocStudio = (() => {

  let currentFilter = "all";

  function init() {
    // PPT generator form submit
    const pptBtn = document.getElementById("pptGenBtn");
    if (pptBtn) {
      pptBtn.addEventListener("click", async () => {
        const topicInput = document.getElementById("pptTopicInput");
        const slidesInput = document.getElementById("pptSlidesInput");
        const topic = (topicInput?.value || "").trim();
        const slides = parseInt(slidesInput?.value || "4", 10);
        if (!topic) {
          alert("Please specify a topic for the presentation.");
          return;
        }
        pptBtn.disabled = true;
        pptBtn.textContent = "⚙️ Generating...";
        try {
          const res = await API.generatePPT({ topic, num_slides: slides });
          if (res && res.success) {
            topicInput.value = "";
            render();
            Voice.playChime("done");
          } else {
            alert("Error generating PPT: " + (res?.error || "Unknown error"));
          }
        } finally {
          pptBtn.disabled = false;
          pptBtn.textContent = "⚡ Create Presentation";
        }
      });
    }

    // Excel generator form submit
    const xlsxBtn = document.getElementById("xlsxGenBtn");
    if (xlsxBtn) {
      xlsxBtn.addEventListener("click", async () => {
        const topicInput = document.getElementById("xlsxTopicInput");
        const headersInput = document.getElementById("xlsxHeadersInput");
        const topic = (topicInput?.value || "").trim();
        const headersRaw = (headersInput?.value || "").trim();
        const headers = headersRaw ? headersRaw.split(",").map(h => h.trim()) : null;
        if (!topic) {
          alert("Please specify a topic for the spreadsheet.");
          return;
        }
        xlsxBtn.disabled = true;
        xlsxBtn.textContent = "⚙️ Generating...";
        try {
          const res = await API.generateExcel({ topic, headers });
          if (res && res.success) {
            topicInput.value = "";
            if (headersInput) headersInput.value = "";
            render();
            Voice.playChime("done");
          } else {
            alert("Error generating Excel: " + (res?.error || "Unknown error"));
          }
        } finally {
          xlsxBtn.disabled = false;
          xlsxBtn.textContent = "⚡ Create Spreadsheet";
        }
      });
    }

    // PDF generator form submit
    const pdfBtn = document.getElementById("pdfGenBtn");
    if (pdfBtn) {
      pdfBtn.addEventListener("click", async () => {
        const topicInput = document.getElementById("pdfTopicInput");
        const topic = (topicInput?.value || "").trim();
        if (!topic) {
          alert("Please specify a topic for the PDF report.");
          return;
        }
        pdfBtn.disabled = true;
        pdfBtn.textContent = "⚙️ Generating...";
        try {
          const res = await API.generatePDF({ topic });
          if (res && res.success) {
            topicInput.value = "";
            render();
            Voice.playChime("done");
          } else {
            alert("Error generating PDF: " + (res?.error || "Unknown error"));
          }
        } finally {
          pdfBtn.disabled = false;
          pdfBtn.textContent = "⚡ Create PDF Report";
        }
      });
    }

    // Gallery Filter Tabs
    const filterBtns = document.querySelectorAll(".doc-filter-btn");
    filterBtns.forEach(btn => {
      btn.addEventListener("click", () => {
        filterBtns.forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentFilter = btn.dataset.filter || "all";
        render();
      });
    });

    render();
  }

  async function render() {
    const listEl = document.getElementById("docGalleryList");
    if (!listEl) return;

    const docs = await API.listDocuments() || [];
    listEl.innerHTML = "";

    const filtered = docs.filter(d => {
      if (currentFilter === "all") return true;
      return (d.file_type || "").toLowerCase() === currentFilter.toLowerCase();
    });

    // Update Doc Count Badge
    const badge = document.getElementById("docCountBadge");
    if (badge) badge.textContent = `${docs.length} Files`;

    if (!filtered.length) {
      listEl.innerHTML = `
        <div class="empty-state" style="grid-column: 1 / -1;">
          No generated documents found.<br>
          Say <em>"Create a PPT on Artificial Intelligence"</em>, <em>"Make an Excel sheet for monthly expenses"</em>, or use the quick wizards above.
        </div>`;
      return;
    }

    filtered.forEach(doc => {
      const type = (doc.file_type || "file").toLowerCase();
      let icon = "📄";
      let tagClass = "tag";
      let typeLabel = "DOCUMENT";

      if (type === "pptx") {
        icon = "📙";
        tagClass = "doc-tag pptx";
        typeLabel = "POWERPOINT";
      } else if (type === "xlsx") {
        icon = "📗";
        tagClass = "doc-tag xlsx";
        typeLabel = "EXCEL SHEET";
      } else if (type === "pdf") {
        icon = "📕";
        tagClass = "doc-tag pdf";
        typeLabel = "PDF REPORT";
      }

      const card = document.createElement("div");
      card.className = "doc-card";
      card.innerHTML = `
        <div class="doc-card-top">
          <div class="doc-icon-wrap ${type}">${icon}</div>
          <div class="doc-card-info">
            <span class="${tagClass}">${typeLabel}</span>
            <div class="doc-card-title">${escapeHtml(doc.title || doc.filename)}</div>
            <div class="doc-card-meta">Topic: ${escapeHtml(doc.topic || "General")} · ${doc.file_size_kb || 0} KB</div>
          </div>
        </div>
        <div class="doc-card-foot">
          <span class="doc-date">${doc.created_at || ""}</span>
          <div class="doc-card-actions">
            <a href="${doc.file_url}" download class="doc-btn primary" title="Download File">⬇ Download</a>
            <a href="${doc.file_url}" target="_blank" class="doc-btn secondary" title="Open in New Tab">👁 View</a>
            <button class="doc-btn icon-only danger delete-doc-btn" data-id="${doc.id}" title="Delete Document">🗑</button>
          </div>
        </div>
      `;

      card.querySelector(".delete-doc-btn").addEventListener("click", async () => {
        if (confirm("Delete this document?")) {
          await API.deleteDocument(doc.id);
          render();
        }
      });

      listEl.appendChild(card);
    });
  }

  function escapeHtml(str) {
    const d = document.createElement("div");
    d.textContent = str;
    return d.innerHTML;
  }

  return { init, render };
})();
