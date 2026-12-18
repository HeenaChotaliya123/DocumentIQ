# DocumentIQ — Hybrid AI Document Extraction & Analytics Platform

> Hybrid **Data + AI** invoice processing platform: fast rule-based extraction first (`pdfplumber` + regex), Gemini structured JSON & vision fallback for non-standard/scanned PDFs and images, automated validation with human-in-the-loop review, and Pandas + Gemini analytics.

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![MongoDB](https://img.shields.io/badge/MongoDB-4EA94B?style=for-the-badge&logo=mongodb&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)

---

## What is DocumentIQ?

Manual invoice entry is slow and brittle. Pure-LLM extraction on every page is expensive and unnecessary for standard layouts. **DocumentIQ** combines both into a reliable hybrid pipeline:

- **Rules First (Speed & Zero AI Cost):** Extracts text from digital PDFs with `pdfplumber` and parses standard fields using regex.
- **Gemini AI Fallback (Accuracy & Vision):** Automatically falls back to the Gemini API (structured JSON mode) when any key field is missing, or when the upload is a scanned PDF or PNG/JPG image.
- **Trust & Validation:** Validates required fields, calendar dates, positive amounts, and line-item arithmetic to assign a confidence score (`0.0`–`1.0`) and route low-confidence records to a **Needs Review** queue.
- **Guardrails & Caching:** Verifies real magic-byte file types, enforces size/page/daily limits, deduplicates via SHA-256 hashing, and processes multi-file batches sequentially in a background queue with 429 retry/regex fallback.
- **Analytics & AI Insights:** Aggregates approved invoices in Pandas for spend trends, vendor/category breakdowns, anomaly detection, and a privacy-safe Gemini monthly summary built strictly from aggregated numbers.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.10+, FastAPI, pdfplumber, Pandas, Pillow, PyMongo |
| AI Extraction & Insights | Google Gemini API (`google-genai`, structured JSON output) |
| Frontend | React (Vite), React Router, Tailwind CSS v4, Recharts, Axios |
| Database | MongoDB (Local Community Server, Docker, or MongoDB Atlas) |

---

## Hybrid Extraction Flow

```
Upload (PDF/PNG/JPG, <=5MB, <=10 pages, <=10 files/batch)
   │
   ├─► Real file-type check + Daily user cap + SHA-256 cache hit? ──► Return stored record
   │
   ▼
pdfplumber + Regex Extraction
   │
   ├─► All key fields present? ──► extraction_method = "regex"
   │
   └─► Missing fields / Scanned PDF / Image ──► Gemini Structured JSON ──► extraction_method = "ai"
                                                 (429 retry + regex-only fallback if quota exhausted)
   │
   ▼
Validation & Confidence (0.0–1.0) + Auto-Categorization + Pandas Anomaly Flags
   │
   ├─► confidence >= 0.80 & checks pass ──► status = "auto_approved" ──► Dashboard Totals & Charts
   │
   └─► flagged / low confidence ──► status = "needs_review" ──► Needs Review UI (Preview, Edit, Approve)
```

---

## Features

- **Multi-File Batch Upload & Progress Bar:** Upload up to 10 PDF/PNG/JPG invoices at once (max 5 MB, 10 pages/file) with sequential background processing and live per-file status badges.
- **SHA-256 Deduplication:** Re-uploading an already-processed file returns the cached MongoDB record without calling Gemini.
- **Needs Review Queue:** Split-screen PDF/image preview, flagged validation reasons, confidence score, and editable fields (**Save & Approve** sets `status = "approved"` and tracks `corrected_by_user`).
- **Approved-Only Analytics:** Dashboard KPIs and charts include only `auto_approved` + user-`approved` invoices, with a clear banner showing how many invoices remain pending review.
- **Auto-Categorization & Spend by Category:** Classifies invoices into `Office`, `Travel`, `Software`, `Utilities`, `Services`, or `Other`.
- **Pandas Anomaly Detection:** Flags duplicate invoice numbers, vendor amount outliers (leave-one-out z-score), and monthly spend spikes.
- **AI Monthly Insights Card:** Gemini generates concise monthly insights from aggregated numbers only (never raw invoices), cached by aggregate hash with a deterministic fallback.
- **CSV Export & Evaluation Suite:** One-click CSV export and an `/evaluation` benchmark comparing regex-only vs hybrid accuracy.

---

## Project Structure

```
DocumentIQ/
├── backend/
│   ├── main.py              # FastAPI application entry point & CORS
│   ├── routes.py            # REST API endpoints (upload, batch, review, metrics, insights, CSV)
│   ├── parser.py            # Hybrid router (pdfplumber + regex -> Gemini fallback)
│   ├── gemini_service.py    # Gemini structured JSON extraction, vision & insights
│   ├── validator.py         # Validation rules, confidence scoring & review reasons
│   ├── insights.py          # Categorization, Pandas anomaly rules & cached AI summary
│   ├── file_utils.py        # Magic-byte validation, SHA-256 hashing, daily cap & preview storage
│   ├── upload_queue.py      # Sequential multi-file background queue
│   ├── database.py          # MongoDB connection, indexes & legacy doc normalization
│   ├── models.py            # Pydantic request/response schemas
│   ├── generate_mocks.py    # Sample PDF invoice generator
│   ├── .env.example         # Environment variable template
│   └── requirements.txt     # Python dependencies
├── evaluation/
│   ├── evaluate.py          # Field-level benchmark: regex-only vs hybrid pipeline
│   ├── generate_samples.py  # Generates standard, non-standard, PNG & scanned test invoices
│   └── ground_truth.json    # Ground-truth labels for evaluation
├── frontend/
│   ├── src/
│   │   ├── api/api.js                 # Axios API client
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx          # Main analytics & upload dashboard
│   │   │   └── NeedsReview.jsx        # Flagged invoice preview, edit & approval UI
│   │   └── components/
│   │       ├── Layout.jsx             # Top navigation with live pending review badge
│   │       ├── FileUpload.jsx         # Multi-file drag-and-drop with progress bar
│   │       ├── DashboardStats.jsx     # Approved KPI cards & pending review banner
│   │       ├── AISummaryCard.jsx      # Aggregated Gemini monthly insights card
│   │       ├── TrendChart.jsx         # Monthly trend, vendor & category charts
│   │       └── TransactionsTable.jsx  # Invoice table with status, category & anomaly pills
│   └── package.json
├── docker-compose.yml       # Optional local MongoDB container
└── .gitignore
```

---

## Getting Started

### Prerequisites
- **Python 3.10+** (64-bit)
- **Node.js 18+**
- **MongoDB** (local Community Server, Docker via `docker-compose.yml`, or MongoDB Atlas)
- **Google Gemini API Key** ([Google AI Studio](https://aistudio.google.com/apikey))

### 1. Clone the Repository

```bash
git clone https://github.com/HeenaChotaliya123/DocumentIQ.git
cd DocumentIQ
```

### 2. Configure Environment Variables

Create `backend/.env` using `backend/.env.example` as a template:

```env
MONGO_URL=mongodb://localhost:27017
DB_NAME=documentiq
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
DAILY_UPLOAD_LIMIT=50
```

| Variable | Purpose |
|---|---|
| `MONGO_URL` | MongoDB connection URI (local or Atlas) |
| `DB_NAME` | MongoDB database name (default: `documentiq`) |
| `GEMINI_API_KEY` | Gemini API key (loaded from env, never hardcoded) |
| `GEMINI_MODEL` | Gemini model ID, e.g. `gemini-2.5-flash` |
| `DAILY_UPLOAD_LIMIT` | Per-user daily upload cap enforced by the backend |

### 3. Start the Backend

```powershell
cd backend
py -3.10 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

- API server: **`http://127.0.0.1:8000`**
- Interactive Swagger docs: **`http://127.0.0.1:8000/docs`**

### 4. Start the Frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

- Dashboard URL: **`http://localhost:5173`**

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/upload` | Upload a single PDF/PNG/JPG invoice (validated, cached, extracted) |
| `POST` | `/api/upload/batch` | Queue up to 10 invoices for sequential background processing |
| `GET` | `/api/upload/jobs/{job_id}` | Poll overall and per-file progress for a batch upload job |
| `GET` | `/api/invoices` | List all stored invoices (normalized for backward compatibility) |
| `GET` | `/api/invoices/{id}/file` | Serve stored PDF/image inline for review preview |
| `PATCH` | `/api/invoices/{id}` | Edit extracted fields/category and approve (`status = "approved"`) |
| `GET` | `/api/metrics` | Aggregated Pandas metrics for approved invoices + `pending_review_count` |
| `GET` | `/api/insights/summary` | Cached Gemini monthly insights from aggregated numbers only (`?refresh=true` to regenerate) |
| `DELETE` | `/api/invoices/{id}` | Delete an invoice and refresh anomaly flags |
| `GET` | `/api/export/csv` | Export all invoice records as CSV |

---

## Generating Mock Invoices & Running Evaluation

### Generate Mock Invoices (for Dashboard Testing)
```powershell
cd backend
.\venv\Scripts\Activate.ps1
python generate_mocks.py
```
Creates 5 sample PDFs in `backend/mock_invoices/`.

### Run Extraction Evaluation (Regex-Only vs Hybrid)
From the repository root with the backend virtual environment active:

```powershell
.\backend\venv\Scripts\Activate.ps1
python evaluation/evaluate.py
```

Auto-generates 8 multi-format sample invoices (standard PDFs, non-standard layout PDFs, PNG image, and scanned image-only PDF) if missing, compares field-level accuracy against `evaluation/ground_truth.json`, prints a Markdown table, and writes `evaluation/results_summary.md`.

---

## Author

**Heena Chotaliya** — Full-stack portfolio project showcasing hybrid document intelligence, validation pipelines, and data analytics.
