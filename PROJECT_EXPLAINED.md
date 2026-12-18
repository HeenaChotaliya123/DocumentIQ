# 📄 DocumentIQ — Complete Project Explanation

> A comprehensive Q&A style guide to understanding the upgraded **DocumentIQ** hybrid Data + AI platform — written for both beginners and technical readers.

---

## TABLE OF CONTENTS

1. [Simple Explanation (For Everyone)](#-part-1-simple-explanation-for-everyone)
2. [Technical Explanation (For Developers)](#-part-2-technical-explanation-for-developers)
3. [Features Deep Dive](#-part-3-features-deep-dive)
4. [Tech Stack Explained](#-part-4-tech-stack-explained)
5. [Strengths of the Project](#-part-5-strengths-of-the-project)
6. [Current Limitations](#-part-6-current-limitations)
7. [Future Goals (Realistic)](#-part-7-future-goals-realistic)
8. [Quick Summary Table](#-quick-summary-table)

---

## 🟢 PART 1: SIMPLE EXPLANATION (For Everyone)

---

### Q: What is DocumentIQ in plain English?

**A:** Imagine you run a small business and receive dozens of invoices (bills from suppliers) every month — some as clean digital PDFs, some in weird layouts, and some as scanned PDFs or phone photos (PNG/JPG). Normally, you would have to:
- Open every file one by one
- Manually read the invoice number, date, vendor name, tax, and total amount
- Type all of it into an Excel spreadsheet
- Double-check that the numbers add up and spot duplicate or unusual bills
- Build charts and summaries yourself

**DocumentIQ automates the entire workflow.**

You drag and drop up to 10 invoices at once onto the website. DocumentIQ reads simple digital PDFs instantly with fast rules, automatically calls **Google Gemini AI** only when a layout is unusual or the file is a scan/image, checks the math, flags anything suspicious for your review, categorizes the spend, and updates an interactive dashboard with AI-written monthly insights.

---

### Q: Who would use this?

**A:** DocumentIQ is built for:
- **Small business owners** who want to track supplier bills and category spending automatically
- **Finance and operations teams** digitizing mixed digital and scanned invoices
- **Accountants** who need clean CSV exports, anomaly alerts, and an approval trail before numbers hit reports
- **Anyone** tired of typing invoice fields into spreadsheets by hand

---

### Q: What does the user actually do step by step?

**A:**

1. **Open the website** in your browser (`http://localhost:5173`).
2. **Drag and drop up to 10 invoices** (PDF, PNG, or JPG, up to 5 MB each) into the upload box.
3. **Watch the live progress bar** as files are processed one by one (already-uploaded files are detected automatically and loaded from cache in milliseconds).
4. **Check the Dashboard:**
   - Invoices that pass all math and field checks are **Auto Approved** and immediately update your KPI cards, charts, and **AI Monthly Insights** card.
   - Any invoice with missing fields, bad dates, or mismatched line items is held out of totals and shown in an amber notice: *"N invoices pending review (amount not included)"*.
5. **Open "Needs Review"** (when any invoice is flagged):
   - See the original PDF/image side by side with the extracted fields and the exact reason it was flagged.
   - Fix any field or category if needed, then click **Save & Approve** — its amount immediately enters your dashboard totals and charts.
6. **Download a CSV** anytime for Excel or accounting software, or delete unwanted records.

---

### Q: What information does it pull out of invoices?

**A:** DocumentIQ extracts:

| Field | Example |
|---|---|
| Vendor Name | Acme Corporation |
| Invoice Number | INV-2025-101 |
| Invoice Date | 2025-01-15 |
| Due Date | 2025-02-15 |
| Vendor Address | 123 Innovation Drive, San Francisco, CA |
| Line Items | Description, Qty, Unit Price, Amount |
| Tax Amount | $42.50 |
| Total Amount | $542.50 |
| Currency | USD |
| Category (auto-assigned) | Software / Office / Travel / Utilities / Services / Other |

---

### Q: Where does the data go after it is extracted?

**A:** All structured invoice records, upload job progress, daily rate-limit counters, and cached AI summaries are saved in **MongoDB** (either locally via MongoDB Community Server / Docker or in the cloud via MongoDB Atlas). Your data stays saved even if you close the browser or restart the servers.

---

### Q: What does the dashboard show?

**A:**
- **Approved-only KPI cards:** Approved Invoices count, Total Amount, Total Tax, and Unique Vendors (plus a pending-review banner whenever flagged invoices exist).
- **AI Monthly Insights card:** Executive headline and 3–4 concise takeaways written by Gemini from aggregated metrics only.
- **Monthly Spend Trend** (area chart), **Spend by Vendor** (bar chart), and **Spend by Category** (color-coded bar chart).
- **Recent Invoices table:** Shows date, invoice #, extraction method (`REGEX` or `AI`) + confidence %, vendor, anomaly warning pills, category badge, approval status (`Auto Approved`, `Approved`, `Needs Review`), tax, total, and actions.

---

---

## 🔵 PART 2: TECHNICAL EXPLANATION (For Developers)

---

### Q: What is the overall architecture of DocumentIQ?

**A:** DocumentIQ uses a **hybrid Data + AI 3-tier architecture**:

```
[ React + Vite Frontend (Tailwind CSS v4, Recharts, Axios) ]
                          ↕  REST API (JSON + Multipart Upload)
[ Python / FastAPI Backend ]
   ├── file_utils.py      → Magic-byte verification, SHA-256 hash, daily cap, preview storage
   ├── upload_queue.py    → Sequential BackgroundTasks worker + per-file job progress
   ├── parser.py          → Hybrid router: pdfplumber + regex first → Gemini fallback
   ├── gemini_service.py  → google-genai structured JSON & vision + 429 exponential backoff
   ├── validator.py       → Rule checks, confidence score (0-1), auto_approved vs needs_review
   └── insights.py        → Categorization, Pandas anomalies, aggregated-only AI summary
                          ↕  PyMongo
[ MongoDB (invoices, upload_jobs, daily_usage, insights_cache) ]
```

---

### Q: How does the hybrid extraction router work technically?

**A:** Instead of calling an LLM blindly on every document, `backend/parser.py` follows a **rules-first, AI-fallback** design:

1. **File Validation & Cache (`file_utils.py` & `routes.py`):**
   - Verifies real file magic bytes (`%PDF-`, PNG `\x89PNG...`, JPEG `\xff\xd8\xff`) + structural parsing (`pdfplumber` / Pillow).
   - Enforces max **10 files/batch**, **5 MB/file**, **10 pages/invoice**, and configurable `DAILY_UPLOAD_LIMIT`.
   - Computes `SHA-256` of the raw bytes. If `file_hash` already exists in MongoDB `invoices`, returns the cached record immediately without calling Gemini.
2. **Digital PDF Text + Regex (`parser.py`):**
   - Extracts text via `pdfplumber` and tries prioritized regex patterns for `invoice_number`, `date`, `due_date`, `vendor_name`, `vendor_address`, `tax_amount`, and `total_amount`.
   - Runs `get_missing_key_fields()`: if `invoice_number`, `date`, `vendor_name`, and `total_amount > 0` are all resolved, skips Gemini completely and sets `extraction_method = "regex"`.
3. **Gemini Fallback (`gemini_service.py`):**
   - Triggered when regex misses any key field, when a PDF has no selectable text (scanned PDF), or when the upload is a PNG/JPG image.
   - Sends trimmed text (capped at `12,000` chars) or PNG-rendered page images (`page.to_image(resolution=150)`) to Gemini using **structured JSON output mode** (`response_mime_type="application/json"`, `response_schema=GeminiInvoiceSchema`).
   - Validates the JSON strictly with Pydantic (`parse_gemini_json`), handling invalid JSON safely.
   - Retries transient `429` errors with exponential backoff (`1.5s, 3s, 6s`); if daily quota is exhausted (`GeminiQuotaExhaustedError`), automatically falls back to regex-only mode for text PDFs with a clear warning banner.
4. **Standardization & Validation (`validator.py`):**
   - Normalizes scalars with Pandas (`pd.to_numeric`, `.strip()`, `NaN` → `None`).
   - Checks required fields, date parsing (`MM/DD/YYYY` + `DD/MM/YYYY`), positive amounts (`0 <= tax < total`), and line-item arithmetic (`sum(line_items) ≈ subtotal or total`).
   - Produces `confidence` (`0.0`–`1.0`), `status` (`"auto_approved"` if `>= 0.80` and no critical errors, else `"needs_review"`), and `validation_reasons`.

---

### Q: What endpoints does the FastAPI backend expose?

**A:** Defined in `backend/routes.py` under `/api`:

| HTTP Method | Endpoint | What it does |
|---|---|---|
| `POST` | `/api/upload` | Single PDF/PNG/JPG upload with real-type check, limits, SHA-256 cache, and hybrid extraction |
| `POST` | `/api/upload/batch` | Accepts up to 10 files and queues sequential background processing (`BackgroundTasks`) |
| `GET` | `/api/upload/jobs/{job_id}` | Returns batch progress (`processed_files / total_files`, per-file status, quota warnings) |
| `GET` | `/api/invoices` | Returns all invoices (newest first), normalized for backward compatibility |
| `GET` | `/api/invoices/{id}/file` | Serves the saved PDF/image inline (`Content-Disposition: inline`) for the review preview |
| `PATCH` | `/api/invoices/{id}` | Saves user field/category edits (`corrected_by_user=True`), sets `status="approved"`, refreshes anomalies |
| `GET` | `/api/metrics` | Aggregates KPIs, vendor/category/monthly breakdowns for **approved invoices only** + `pending_review_count` |
| `GET` | `/api/insights/summary` | Returns cached Gemini monthly summary generated from aggregated numbers only (`?refresh=true` supported) |
| `DELETE` | `/api/invoices/{id}` | Deletes an invoice by `ObjectId` and refreshes anomaly flags |
| `GET` | `/api/export/csv` | Streams all invoice records as `invoices_export.csv` |

---

### Q: How is the MongoDB document structured, and are old records safe?

**A:** Yes! `backend/database.py` provides `normalize_invoice_doc(doc)` so legacy records missing any newer field automatically receive safe defaults when read:

```json
{
  "_id": "ObjectId",
  "invoice_number": "INV-2025-101",
  "date": "2025-01-15",
  "due_date": "2025-02-15",
  "vendor_name": "Acme Corporation",
  "vendor_address": "123 Innovation Drive, San Francisco, CA",
  "tax_amount": 42.5,
  "total_amount": 542.5,
  "line_items": [
    { "description": "Cloud Server Subscription", "quantity": 1, "unit_price": 500.0, "amount": 500.0 }
  ],
  "currency": "USD",
  "file_hash": "sha256_hex_string",
  "extraction_method": "regex",
  "confidence": 0.95,
  "status": "auto_approved",
  "category": "Software",
  "anomaly_flags": [],
  "corrected_by_user": false,
  "validation_reasons": [],
  "filename": "std_01_acme.pdf",
  "uploaded_at": "2026-12-18T07:15:00"
}
```

MongoDB also maintains 4 collections:
- `invoices` — extracted invoice records (indexed on `file_hash`, `status`, `uploaded_at`)
- `upload_jobs` — batch job & per-file progress state
- `daily_usage` — per-user daily upload counters `(user_id, YYYY-MM-DD)`
- `insights_cache` — cached Gemini monthly summaries keyed by SHA-256 of aggregated metrics

---

### Q: How do AI Insights, Categorization, and Anomaly Detection work?

**A:** Implemented in `backend/insights.py`:

1. **Auto-Categorization:** Fixed categories `Office`, `Travel`, `Software`, `Utilities`, `Services`, `Other`. Keyword rules match vendor names and item descriptions first; if still `"Other"`, Gemini classifies using **only** `vendor_name` and item descriptions (never full invoice text or totals).
2. **Pandas Anomaly Detection (`detect_anomalies`):**
   - **Duplicate invoice numbers:** Groups by normalized `invoice_number` (`count > 1`, ignoring `"UNKNOWN"`).
   - **Vendor amount outliers:** Computes **leave-one-out z-score** per vendor (`z > 2.0`, or `> 2.0x` baseline when prior variance is zero) so a single extreme bill doesn't mask itself.
   - **Monthly spend spikes:** Compares each month's spend against the median and std of other months (`> 2.0x` median and `> 1.5` std above mean).
3. **Privacy-Safe AI Summary (`generate_monthly_ai_summary`):**
   - Sends **only** aggregated numbers (`total_invoices`, `total_amount`, `monthly_trend`, top 5 vendors, `category_breakdown`, and anomaly counts by type) to Gemini — **never** raw invoices, line items, or addresses.
   - Caches the result in `insights_cache` by aggregate hash and falls back to a deterministic Pandas summary if Gemini is unavailable.

---

### Q: How is the project structured (file by file)?

**A:**

```
DocumentIQ/
├── backend/
│   ├── main.py             → FastAPI app initialization & CORS middleware
│   ├── routes.py           → All 10 REST API endpoints
│   ├── parser.py           → Hybrid router (pdfplumber + regex → Gemini fallback)
│   ├── gemini_service.py   → Gemini structured JSON extraction, vision, categorization & summary
│   ├── validator.py        → Field/date/amount/line-item validation & confidence scoring
│   ├── insights.py         → Auto-categorization, Pandas anomalies & cached AI summary
│   ├── file_utils.py       → Real magic-byte check, SHA-256 hashing, daily cap & preview storage
│   ├── upload_queue.py     → Sequential multi-file background queue worker
│   ├── database.py         → PyMongo connection, indexes & legacy doc normalization
│   ├── models.py           → Pydantic schemas (InvoiceData, InvoiceResponse, InvoiceUpdateRequest, MetricsResponse)
│   ├── generate_mocks.py   → Sample PDF generator for dashboard testing
│   ├── .env.example        → Env template (MONGO_URL, DB_NAME, GEMINI_API_KEY, GEMINI_MODEL, DAILY_UPLOAD_LIMIT)
│   └── requirements.txt    → Python dependencies
│
├── evaluation/
│   ├── evaluate.py         → Benchmarks Regex-Only vs Hybrid accuracy & writes results_summary.md
│   ├── generate_samples.py → Generates 8 multi-format sample invoices (digital, non-standard, PNG, scanned PDF)
│   └── ground_truth.json   → Ground-truth labels for evaluation
│
├── frontend/
│   ├── src/
│   │   ├── api/api.js                 → Axios API client
│   │   ├── App.jsx                    → Router (/ Dashboard, /review Needs Review) & pending badge sync
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx          → Main analytics & upload page
│   │   │   └── NeedsReview.jsx        → Split-screen preview, flag reasons, edit & approve UI
│   │   └── components/
│   │       ├── Layout.jsx             → Header & navigation with pending review count badge
│   │       ├── FileUpload.jsx         → Multi-file drag-and-drop with progress bar & per-file badges
│   │       ├── DashboardStats.jsx     → Approved-only KPI cards & pending review banner
│   │       ├── AISummaryCard.jsx      → Aggregated Gemini monthly insights card
│   │       ├── TrendChart.jsx         → Recharts AreaChart (monthly), BarChart (vendor & category)
│   │       └── TransactionsTable.jsx  → Invoices table with status, category & anomaly pills
│   └── package.json
│
├── docker-compose.yml      → Optional local MongoDB container
└── .gitignore              → Excludes venv, node_modules, .env, mock_invoices, uploads
```

---

---

## 🟡 PART 3: FEATURES DEEP DIVE

---

### Feature 1: Multi-File Upload, Guardrails & Progress Queue
- `FileUpload.jsx` accepts up to 10 files (`.pdf`, `.png`, `.jpg`, `.jpeg`), max 5 MB each.
- Backend verifies real file headers (`%PDF-`, PNG, JPEG) and PDF page count (`<= 10` pages), rejecting spoofed extensions.
- Sequential `BackgroundTasks` queue processes files one at a time, updating `upload_jobs` in MongoDB while the UI polls every 700ms for the progress bar and per-file badges (`Queued`, `Processing`, `Processed`, `Cached`, `Failed`).

### Feature 2: Hybrid Extraction + Quota Resilience
- Standard digital invoices resolve locally with `pdfplumber` + regex (`extraction_method = "regex"`, $0 AI cost).
- Non-standard PDFs, scanned PDFs (rendered to PNG via `pdfplumber`), and image uploads route to Gemini structured JSON (`extraction_method = "ai"`).
- `429` rate limits trigger exponential backoff retries; daily quota exhaustion cleanly falls back to regex-only mode for text PDFs with a visible warning.

### Feature 3: SHA-256 Caching
- Every file is hashed before processing; duplicate uploads return the stored MongoDB record (`"cached": true`) without consuming Gemini calls or duplicating database entries.

### Feature 4: Validation & Human-in-the-Loop "Needs Review"
- Every record receives a confidence score (`0.0`–`1.0`) and `validation_reasons`.
- Flagged invoices (`status = "needs_review"`) are excluded from dashboard totals and charts until a human reviews the inline PDF/image preview, edits any field/category, and clicks **Save & Approve** (`status = "approved"`, `corrected_by_user = True`).

### Feature 5: Analytics, Categorization, Anomalies & AI Summary
- **DashboardStats** shows approved totals + `"N invoices pending review (amount not included)"` link.
- **TrendChart** renders Monthly Spend Trend, Top Vendors, and Spend by Category (`Office`, `Travel`, `Software`, `Utilities`, `Services`, `Other`).
- **TransactionsTable** surfaces Pandas anomaly pills (duplicates, vendor z-score outliers, monthly spend spikes).
- **AISummaryCard** displays cached Gemini insights generated exclusively from aggregated metrics.

### Feature 6: Evaluation Benchmark (`/evaluation`)
- `python evaluation/evaluate.py` runs both **Regex-Only** and **Hybrid** modes across digital, non-standard, PNG, and scanned invoices against `ground_truth.json`, outputting a field-level accuracy table and resume-ready summary in `evaluation/results_summary.md`.

---

---

## 🔧 PART 4: TECH STACK EXPLAINED

- **Python 3.10+ & FastAPI:** High-performance REST backend with Pydantic validation, `BackgroundTasks`, and automatic Swagger `/docs`.
- **pdfplumber & Pillow:** Digital PDF text extraction, PDF-to-PNG page rendering for scanned PDFs, and real image format verification.
- **Google Gemini (`google-genai`):** Structured JSON output (`response_schema`), multimodal vision for scanned/image invoices, category fallback, and aggregated monthly summaries.
- **Pandas:** Scalar cleaning, approved-only KPI/vendor/category/monthly aggregations, and statistical anomaly detection (leave-one-out z-scores & spend spikes).
- **MongoDB & PyMongo:** Persistent storage across `invoices`, `upload_jobs`, `daily_usage`, and `insights_cache`, with automatic legacy-schema normalization.
- **React 19, Vite, React Router, Tailwind CSS v4, Recharts & Axios:** Responsive glassmorphic UI with Dashboard (`/`) and Needs Review (`/review`) pages.

---

---

## 💪 PART 5: STRENGTHS OF THE PROJECT

1. **Cost & Latency Optimization:** Fast regex handles standard invoices at zero AI cost; Gemini runs only when needed.
2. **Defense in Depth:** Real magic-byte file verification, size/page/daily limits, SHA-256 caching, and 429 retry + regex fallback.
3. **Trustworthy Analytics:** Validation checks + human-in-the-loop review prevent bad extractions from corrupting financial totals.
4. **Privacy-Aware AI Insights:** Monthly AI summaries receive only aggregated numbers — never raw invoices or vendor addresses.
5. **Quantifiable Impact:** Dedicated `/evaluation` suite measures Regex-Only vs Hybrid field-level accuracy objectively.
6. **Backward-Compatible Schema:** `normalize_invoice_doc()` lets legacy MongoDB documents coexist seamlessly with upgraded records.

---

---

## ⚠️ PART 6: CURRENT LIMITATIONS

1. **No User Authentication Yet:** Daily caps identify callers via an optional `X-User-Id` header or client IP rather than full JWT/OAuth login.
2. **Single-Process Background Queue:** Uses FastAPI `BackgroundTasks` (great for single-instance/portfolio scale, whereas multi-worker production would use Celery/Redis).
3. **Local Preview File Storage:** Uploaded files for the Needs Review preview are stored in `backend/uploads/` rather than cloud object storage (S3/GCS).
4. **No Table Pagination Yet:** `/api/invoices` currently returns all records at once (fine for dozens/hundreds of invoices, would need pagination at thousands).
5. **Limited to PDF, PNG, JPG:** Word (`.docx`) and Excel (`.xlsx`) invoice imports are not implemented.
6. **No Backend Dockerfile / Cloud Hosting Config Yet:** Only MongoDB has a `docker-compose.yml` for local setup.

---

---

## 🚀 PART 7: FUTURE GOALS (Realistic)

1. **User Authentication & Multi-Tenancy:** Add JWT/OAuth accounts so each organization has isolated invoices, review queues, and budgets.
2. **Cloud Object Storage & Distributed Queue:** Move `backend/uploads/` to S3/GCS and `upload_queue.py` to Redis + Celery/RQ for horizontal scaling.
3. **Search, Filters & Pagination:** Server-side pagination (`?page=1&limit=20`) and filtering by vendor, category, status, and date range.
4. **Multi-Currency Conversion:** Normalize mixed-currency invoices (`USD`, `INR`, `EUR`, `GBP`) into a single reporting currency using exchange rates.
5. **Production Deployment:** Add a backend `Dockerfile` and deploy backend (Render/Railway) + frontend (Vercel) + MongoDB Atlas.

---

---

## 📊 QUICK SUMMARY TABLE

| Category | Details |
|---|---|
| **Project Type** | Full-Stack Hybrid Data + AI Web Application |
| **Primary Purpose** | Automated PDF/Image Invoice Extraction, Review & Spend Analytics |
| **Backend** | Python 3.10+, FastAPI, pdfplumber, Pandas, Pillow, PyMongo |
| **AI Integration** | Google Gemini (`google-genai`, structured JSON & vision, env-configured) |
| **Extraction Pipeline** | Regex-first router + Gemini fallback + SHA-256 cache + 429 retry/fallback |
| **Validation & Trust** | Confidence score (`0-1`), `needs_review` workflow, approved-only dashboard totals |
| **Insights** | 6 spend categories, Pandas anomaly detection, aggregated-only Gemini monthly summary |
| **Frontend** | React (Vite), React Router, Tailwind CSS v4, Recharts, Axios |
| **Database** | MongoDB (Local / Docker / Atlas) |
| **Benchmarking** | `/evaluation/evaluate.py` (Regex-Only vs Hybrid field-level accuracy) |

---

*Document prepared for: DocumentIQ Portfolio Project by Heena*  
*Last updated: December 2026*
