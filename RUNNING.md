# DocumentIQ — Running the Project

Follow these steps to set up and run the DocumentIQ project locally.

---

## Prerequisites
- **Python 3.10+**
- **Node.js 18+**
- **MongoDB Atlas** database connection string (or a local MongoDB instance)

---

## 1. Backend Setup

1. Open your terminal and navigate to the `backend` directory:
   ```bash
   cd backend
   ```

2. Create a Python virtual environment:
   ```bash
   python -m venv venv
   ```

3. Activate the virtual environment:
   * **PowerShell:**
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
   * **Command Prompt (CMD):**
     ```cmd
     .\venv\Scripts\activate.bat
     ```
   * **macOS / Linux:**
     ```bash
     source venv/bin/activate
     ```

4. Install the backend dependencies:
   ```bash
   pip install -r requirements.txt
   ```

5. Configure your environment variables:
   Create a file named `.env` inside the `backend/` folder and add the following keys (replace with your actual MongoDB credentials):
   ```env
   MONGO_URL=mongodb+srv://<username>:<password>@cluster0.xxxxx.mongodb.net/?appName=Cluster0
   DB_NAME=documentiq
   ```

6. Run the FastAPI backend server:
   ```bash
   uvicorn main:app --reload
   ```
   * The backend API server starts at: `http://localhost:8000`
   * Interactive API docs: `http://localhost:8000/docs`

7. *(Optional)* Generate sample PDF invoices for testing:
   ```bash
   python generate_mocks.py
   ```
   This will output mock invoice files to `backend/mock_invoices/`.

---

## 2. Frontend Setup

1. Open a new terminal window/tab and navigate to the `frontend` directory:
   ```bash
   cd frontend
   ```

2. Install the web dependencies:
   ```bash
   npm install
   ```

3. Run the frontend development server:
   ```bash
   npm run dev
   ```
   * The React development server starts at: `http://localhost:5173`
