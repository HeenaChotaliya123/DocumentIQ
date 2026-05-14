# DocumentIQ — Document Data Extraction & Analytics Platform

> Automated PDF invoice processing platform that extracts structured data from unstructured documents and visualizes it through an interactive analytics dashboard.

![Tech Stack](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![MongoDB](https://img.shields.io/badge/MongoDB-4EA94B?style=for-the-badge&logo=mongodb&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)

---

## What is DocumentIQ?

Manual document processing requires extracting data from PDFs and invoices into spreadsheets. **DocumentIQ** automates this entire workflow:

- Upload any PDF invoice via a drag-and-drop interface
- The backend automatically extracts key fields using `pdfplumber` and rule-based regex parsing
- Structured data is stored in **MongoDB Atlas**
- The React dashboard visualizes all data through charts, tables, and summary metrics
- Export all records as a **CSV** file with one click

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, pdfplumber, Pandas |
| Frontend | React (Vite), Tailwind CSS, Recharts |
| Database | MongoDB (Atlas) |
| API | RESTful API (Axios) |

---

## Features

- **Drag & Drop PDF Upload** — Upload invoices directly from your browser
- **Automated Data Extraction** — Extracts Invoice Number, Date, Due Date, Vendor Name, Vendor Address, Tax Amount, and Total Amount
- **MongoDB Storage** — All structured records stored persistently in the cloud
- **Analytics Dashboard** — Summary metric cards, Monthly Spend Area Chart, Vendor Spend Bar Chart
- **Data Table** — Full list of all extracted invoices with delete support
- **CSV Export** — Download all records as a spreadsheet

---

## Project Structure

```
DocumentIQ/
├── backend/
│   ├── main.py              # FastAPI application entry point
│   ├── routes.py            # REST API endpoints
│   ├── parser.py            # pdfplumber + Pandas extraction engine
│   ├── database.py          # MongoDB connection
│   ├── models.py            # Pydantic data models
│   ├── generate_mocks.py    # Mock PDF invoice generator
│   └── requirements.txt     # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── api/api.js              # Axios API service
│   │   ├── pages/Dashboard.jsx     # Main dashboard page
│   │   └── components/
│   │       ├── FileUpload.jsx
│   │       ├── DashboardStats.jsx
│   │       ├── TransactionsTable.jsx
│   │       └── TrendChart.jsx
│   └── package.json
├── docker-compose.yml       # MongoDB local setup (optional)
└── .gitignore
```

---

## Getting Started

### Prerequisites
- Python 3.10+ (64-bit)
- Node.js 18+
- A MongoDB Atlas account (free) — [Sign up here](https://www.mongodb.com/cloud/atlas/register)

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/DocumentIQ.git
cd DocumentIQ
```

### 2. Configure the Database

Create a `.env` file inside the `backend/` folder:

```env
MONGO_URL=mongodb+srv://<username>:<password>@cluster0.xxxxx.mongodb.net/?appName=Cluster0
DB_NAME=documentiq
```

Replace with your own MongoDB Atlas connection string.

### 3. Start the Backend

```powershell
cd backend
py -3.10 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

The API will be running at **`http://localhost:8000`**
API documentation available at **`http://localhost:8000/docs`**

### 4. Start the Frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

The dashboard will be running at **`http://localhost:5173`**

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/upload` | Upload a PDF and extract invoice data |
| `GET` | `/api/invoices` | Get all stored invoices |
| `GET` | `/api/metrics` | Get aggregated analytics metrics |
| `DELETE` | `/api/invoices/{id}` | Delete a specific invoice |
| `GET` | `/api/export/csv` | Export all invoices as CSV |

---

## Generating Mock Invoices (for Testing)

To generate 5 sample PDF invoices for testing the extraction pipeline:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python generate_mocks.py
```

The PDFs will be saved to `backend/mock_invoices/`.

---

## Screenshots

> Upload a PDF → Data is extracted automatically → Dashboard updates in real time

---

## Author

**Heena** — Built as part of a full-stack portfolio project showcasing document intelligence and data analytics.
