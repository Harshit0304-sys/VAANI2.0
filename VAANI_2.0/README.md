# VAANI 2.0 — AI Voice Assistant & Engineering Studio
### Virtual Artificial Assistant for Natural Interaction
**Parul Institute of Technology, Department of Computer Science & Engineering | AY 2024-2025**

---

## 🌟 Executive Overview
**VAANI 2.0** is an autonomous AI Voice Assistant and Engineering Studio developed as a **B.Tech CSE Final Year Major Project**. It features continuous multi-lingual speech recognition, an **Autonomous Document Studio** (generating PowerPoint presentations, Excel workbooks with formulas, and PDF reports), a **CSE Code & Algorithm Execution Sandbox**, a **50+ CSE Viva Knowledge Base**, real-time **System Hardware Telemetry**, and a complete **Productivity Suite** with 1-click PDF export.

---

## 🚀 How to Run (3 Steps)

### Windows
1. Make sure **Python 3.8+** is installed → [python.org](https://www.python.org/downloads/)
2. Double-click **`Start_VAANI.bat`**
3. Google Chrome opens automatically at `http://127.0.0.1:3000` → click **"Start VAANI"** → select **Allow** for microphone!

### Mac / Linux
```bash
bash Start_VAANI.sh
```
Then open `http://127.0.0.1:3000` in Google Chrome or Microsoft Edge.

---

## 🌟 Complete Working Features (B.Tech CSE Major Project Suite)

### 1. 📁 Autonomous Document Studio (PowerPoint, Excel, PDF)
- **PowerPoint Presentations (`.pptx`)**:
  - Powered by `python-pptx` (16:9 widescreen layout, dark cyber theme, structured title slides, bullet cards, speaker notes, and instant download cards).
  - *Voice Commands*:
    - *"Create a PPT on Artificial Intelligence with 4 slides"*
    - *"Make a presentation on Cloud Computing"*
    - *"Create a PPT on Database Management Systems"*
- **Excel Spreadsheets (`.xlsx`)**:
  - Powered by `openpyxl` (dark styled headers, alternating zebra stripes, thin cell borders, auto-calculated column widths, and automated `=SUM(...)` / `=AVERAGE(...)` formulas).
  - *Voice Commands*:
    - *"Create an Excel sheet for monthly project budget"*
    - *"Make spreadsheet for student examination marks with columns Name, OS, DBMS, Total"*
- **Technical PDF Reports (`.pdf`)**:
  - Powered by `reportlab` (publication-grade multi-page report, styled headers, executive summaries, structured data tables, and dynamic `Page X of Y` footers).
  - *Voice Commands*:
    - *"Create a PDF report on Cybersecurity Architecture"*
    - *"Generate PDF document for Operating Systems"*
- **Dedicated Document Studio UI**:
  - 1-click generators, live file previews, and a document archive gallery with direct download and view links.

---

### 2. 💻 CSE Code & Algorithm Studio with Live Execution Sandbox
- **Instant Algorithm Synthesis**: Generates well-commented code in Python, C++, Java, and JavaScript with time and space complexity breakdowns (Binary Search, QuickSort, MergeSort, Dijkstra, BFS/DFS, Linked Lists, Dynamic Programming, Fibonacci).
- **Live Code Execution Sandbox**: Executes Python snippets directly in an isolated backend subprocess with real-time runtime tracking (ms), stdout capture, and error handling.
- *Voice Commands*:
  - *"Write python code for binary search"*
  - *"Generate code for quicksort"*
  - *"Run code"* / *"Execute script"*

---

### 3. 🧠 50+ Offline CSE Viva Knowledge Base & Q&A Brain
- Offline TF-IDF semantic matching engine covering core B.Tech CSE subjects:
  - **Operating Systems**: Virtual Memory, Deadlocks (Coffman conditions), Paging vs Segmentation, Process vs Thread, Semaphores.
  - **DBMS**: ACID properties, Normalization (1NF to BCNF), Indexing (B-Trees), SQL vs NoSQL, Primary vs Foreign Keys.
  - **Computer Networks**: 7 OSI Layers, TCP vs UDP, DNS Resolution, HTTP vs HTTPS, IP vs MAC addressing.
  - **Data Structures & Algorithms**: Big-O Notation, Binary Search, QuickSort, Dynamic Programming, Dijkstra's Algorithm.
  - **Software Engineering & OOP**: 4 OOP Pillars, Polymorphism, REST API principles, SOLID design principles.
  - **AI / Machine Learning**: Supervised vs Unsupervised Learning, Overfitting prevention, Deep Learning architectures.
  - **Cloud & Security**: Zero Trust, Symmetric vs Asymmetric Encryption, Docker vs Virtual Machines.
- *Voice Questions*:
  - *"What is virtual memory?"*
  - *"Explain ACID properties in DBMS"*
  - *"Difference between TCP and UDP"*
  - *"What is a deadlock and its conditions?"*
  - *"What is polymorphism?"*

---

### 4. ⚡ System Hardware Telemetry & Diagnostics
- **Live Topbar HUD**: Continuous polling of CPU load %, RAM usage %, free Disk space, Operating System, Python version, and system uptime.
- *Voice Commands*:
  - *"System status"*
  - *"Check CPU and RAM"*

---

### 5. 📝 Productivity Suite with 1-Click PDF Export
- **Voice Notes**: Say *"Add a note finish final year project report"* / *"Show my notes"*.
- **Numbered Tasks**: Say *"Add task prepare viva slides"*, *"Show tasks"*, or *"Complete task 1"*.
- **Time Reminders**: Say *"Remind me to submit project at 5 pm"* (with desktop push notifications & chime alarms).
- **1-Click PDF Export**: Say *"Export notes to PDF"* or click the **"📄 Export PDF"** button in the Notes tab to generate a downloadable summary report.

---

### 6. 🌐 Multilingual Voice Engine (17 Languages) & Analytics Dashboard
- Supports English (India/US), Hindi, Gujarati, Marathi, Tamil, Telugu, Spanish, French, German, Japanese, and more.
- Anti-echo audio ducking and heartbeat watchdog ensuring continuous listening without stalling.
- Live Analytics Dashboard with real-time Chart.js graphs displaying command history and accuracy statistics.

---

## 📁 Project Structure

```
VAANI_2.0/
├── Start_VAANI.bat            ← Windows 1-click launcher
├── Start_VAANI.sh             ← Linux/Mac launcher
├── README.md                  ← Comprehensive documentation & viva guide
│
├── backend/
│   ├── server.py              ← Threading HTTP server + 24 REST API endpoints
│   ├── generator.py           ← Autonomous PPTX, XLSX & PDF document engines
│   ├── database.py            ← SQLite database layer (10 tables, WAL mode)
│   ├── knowledge_base.py      ← Offline TF-IDF vectorizer + 50+ CSE Q&A Brain
│   ├── generated/             ← Auto-saved .pptx, .xlsx, .pdf files
│   └── vaani.db               ← Local SQLite database
│
└── frontend/
    ├── index.html             ← Single-page application shell (6 Workspace Tabs)
    ├── css/
    │   └── style.css          ← Dark glassmorphism styling & terminal aesthetics
    └── js/
        ├── api.js             ← Backend REST API client
        ├── voice.js           ← SpeechRecognition lifecycle & Web Audio synthesizer
        ├── commands.js        ← 30+ NLU intent parser & rich chat cards
        ├── doc_studio.js      ← Document Studio UI & gallery controller
        ├── code_studio.js     ← CSE Code Studio & execution sandbox controller
        ├── modules.js         ← Notes, Tasks, Reminders UI handlers
        ├── dashboard.js       ← Chart.js analytics engine
        └── app.js             ← Main coordinator & HUD telemetry poller
```

---

*Submitted By: Smit Vaghasiya · Henil Patel · Harshit Singh Kushwah · Aadarsh Arya*  
*Guided By: Ms. Sweety Patel | Department of Computer Science & Engineering, Parul Institute of Technology*
