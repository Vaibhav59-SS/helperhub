# HelperHub – Domestic Helper Job Portal

HelperHub is a full-stack domestic helper job portal built using **Python Flask**, **SQLite**, **HTML5**, **CSS3**, and **JavaScript** (enhanced with **Bootstrap 5**). It is designed as a college final-year B.Tech Computer Science capstone project demonstration.

HelperHub connects:
1. **Workers** seeking domestic employment opportunities (cooks, housekeepers, babysitters, elderly care assistants, drivers, gardeners).
2. **Employers** (households and family residences) needing reliable, background-checked domestic helpers.
3. **Administrators** managing platform users, job moderation, manual document inspection, and video verification appointment requests.

---

## Key Features

### 1. Worker Capabilities
- **Registration & Authentication:** Secure signup with password confirmation, role validation, and Werkzeug password hashing.
- **Worker Profile:** Manage full name, phone number, city, domestic skills, years of experience, preferred schedule, expected salary, and bio.
- **Job Search & Filters:** Search jobs by keywords, domestic category, city, and work schedule with sorting options.
- **Job Details & Application:** Review full job specifications and apply with cover note and proposed salary (with duplicate application prevention).
- **Application Tracking:** Real-time application statuses (`Applied`, `Under Review`, `Shortlisted`, `Accepted`, `Rejected`, `Withdrawn`) with withdrawal capability for eligible applications.
- **Salary Negotiation:** Internal messaging system enabling direct compensation discussions without automatically overwriting official job budgets.
- **Document Verification Center:** Upload supporting documents (Aadhaar / ID Card, PAN, Police Clearance, Driving License, Experience Certificates) for manual administrative review.
- **Video KYC Appointments:** Schedule appointment placeholders for manual video verification and track status.
- **In-App Notifications:** Real-time notifications for application status changes, new messages, and document review decisions.

### 2. Employer Capabilities
- **Employer Dashboard:** Centralized overview of active job postings, application metrics, and candidate reviews.
- **Job Posting & Management:** Create, edit, close, reopen, or delete domestic job listings with categories, location, salary ranges, work schedule, required skills, and deadlines.
- **Candidate Review:** Inspect applicants, contact details, skills, experience, and document verification status.
- **Application Decisions:** Update candidate status to `Under Review`, `Shortlisted`, `Accepted`, or `Rejected` with automatic candidate notification.
- **Direct Messaging:** Secure, authorized messaging restricted to connected applicants.

### 3. Administrator Capabilities
- **System Metrics:** Real-time counters for registered workers, employers, jobs, active listings, applications, pending document reviews, and appointment requests.
- **Document Review Console:** Inspect worker-submitted documents through protected authenticated routes (`/admin/documents/<id>/view`).
- **Review Decisions:** Update document status (`Pending`, `In Review`, `Verified`, `Needs Follow-up`) with internal reviewer notes and timestamps.
- **User Management:** View all user accounts, roles, registration dates, and toggle account activation status (`Active` / `Disabled`).
- **Job Moderation:** Review all platform job postings and close inappropriate or reported listings.
- **Video KYC Management:** Approve or reject appointment requests and assign meeting instructions.

### 4. Accessibility & Voice Assistant
- **Voice Assistant:** Built using the browser **Web Speech API** (`SpeechRecognition` and `SpeechSynthesis`).
- Supports voice commands: `"open jobs"`, `"open profile"`, `"open applications"`, `"open messages"`, `"open dashboard"`, `"search for [query]"`, and audio readout of page guidance.
- Runs entirely in the client browser (no audio data is sent to external cloud servers).

---

## Technical Stack & Architecture

- **Backend:** Python 3.10+ & Flask 3.x
- **Database:** SQLite 3 with `PRAGMA foreign_keys = ON;` and WAL mode enabled
- **Security:**
  - Password hashing with Werkzeug (Scrypt)
  - Parameterized SQL queries throughout to eliminate SQL injection
  - Session-based CSRF protection for all POST requests
  - Role-Based Access Control (RBAC) via custom `@roles()` and `@login_required` decorators
- **Document Storage:**
  - Ordinary unencrypted file storage in a private directory (`uploads/documents/`) outside the public web root
  - Random UUID-based internal filenames (`doc_<worker_id>_<token>.<ext>`) to prevent path traversal
  - File signature / magic bytes validation (PDF, PNG, JPG, JPEG) to reject disguised executable files
  - Protected download/view routes requiring authentication and authorization
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5.3, Bootstrap Icons

---

## Project Structure

```
HelperHub/
│
├── App.py                   # Main Flask application and route handlers
├── config.py                # Application configuration & constants
├── database.py              # SQLite connection, schema migration & seed data
├── schema.sql               # Relational database schema with foreign keys & indexes
├── requirements.txt         # Python package dependencies
├── run_tests.py             # Standalone test runner (Python standard library unittest)
├── .env.example             # Template for local environment variables
├── .gitignore               # Git ignore rules for virtualenvs, databases & uploads
├── README.md                # Project documentation and setup guide
│
├── instance/                # Instance temporary folder
│   └── .gitkeep
│
├── uploads/                 # Private upload storage outside public web directory
│   └── documents/           # Unencrypted worker documents (Aadhaar, PAN, Certificates)
│       └── .gitkeep
│
├── static/
│   ├── css/
│   │   └── style.css        # Professional custom stylesheet
│   └── js/
│       └── app.js           # Client scripts & Web Speech API Voice Assistant
│
├── templates/
│   ├── base.html            # Master layout with responsive navbar, voice assistant & footer
│   ├── home.html            # Landing page with hero, stats, How It Works & safety notice
│   ├── login.html           # Sign in page with 1-click demo credential fillers
│   ├── register.html        # Registration with role toggle and password confirmation
│   ├── worker_dashboard.html# Worker hub with applications, documents & messages
│   ├── employer_dashboard.html # Employer hub with job management & applicant review
│   ├── admin_dashboard.html # Administrator console with document reviews & moderation
│   ├── jobs.html            # Marketplace with search, category/city/schedule filters
│   ├── job_details.html     # Detailed job page with salary application form
│   ├── create_job.html      # Create & edit job posting form
│   ├── profile.html         # Worker profile editing
│   ├── employer_profile.html# Employer profile editing
│   ├── applications.html    # Dedicated application tracking with withdrawal action
│   ├── messages.html        # Chat thread with salary negotiation highlighting
│   ├── verification.html    # Document upload center for workers
│   ├── document_review.html # Dedicated full-page admin document review
│   ├── video_kyc.html       # Video KYC appointment scheduler
│   ├── notifications.html   # User notifications center
│   ├── about.html           # Project background & technical architecture
│   ├── contact.html         # Contact and feedback channel
│   └── error.html           # User-friendly 400, 403, 404, 500 error pages
│
└── tests/
    ├── conftest.py          # Pytest fixtures with isolated temporary database & uploads
    ├── test_auth.py         # Registration, password validation, login, logout, 404
    ├── test_jobs.py         # Job creation, editing, closing, reopening, searching
    ├── test_applications.py # Applying, duplicate prevention, status updates, withdrawals
    ├── test_documents.py    # Unencrypted uploads, format checks, authorization, admin reviews
    └── test_permissions.py  # Role restrictions, message isolation, video KYC, notifications
```

---

## Windows Setup Instructions

### Prerequisites
- Windows 10 or 11
- Python 3.10 or newer (tested with Python 3.14.3)
- Windows PowerShell

### Step 1: Open PowerShell in Project Directory
Navigate to the project folder:
```powershell
cd C:\Users\surya\OneDrive\Desktop\Project
```

### Step 2: Create and Activate Virtual Environment
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```
*(If PowerShell restricts script execution, run: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`)*

### Step 3: Install Required Dependencies
```powershell
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables (Optional)
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```

### Step 5: Initialize SQLite Database
Initialize tables, indexes, and seed demo accounts:
```powershell
python -c "import database; database.init_db(); print('Database ready!')"
```

### Step 6: Start the Application
Run via `App.py`:
```powershell
python App.py
```

### Step 7: Access in Browser
Open your web browser and go to:
```
http://127.0.0.1:5000/
```

---

## Demo Accounts

HelperHub comes pre-configured with demo accounts for evaluation. On the `/login` page, you can click the **One-Click Demo Credentials** buttons to instantly fill in any account.

| Role | Email | Password | Purpose |
|---|---|---|---|
| **Administrator** | `admin@example.test` | `DemoAdmin123!` | Access `/admin` console, inspect documents, review KYC |
| **Worker** | `worker@example.test` | `DemoWorker123!` | Worker dashboard, apply for jobs, upload IDs |
| **Employer** | `employer@example.test` | `DemoEmployer123!` | Employer dashboard, post jobs, review candidates |

*Existing project accounts created during development (e.g. `suryawanshi.s.vaibhav@gmail.com` and `shreyasshinkar@gmail.com`) and their existing jobs are fully preserved in `helper.db`.*

---

## How Document Upload and Manual Review Work

1. **Upload:** A domestic worker selects their document type (e.g., Masked Aadhaar, Police Clearance Certificate) and uploads a PDF or image file (PNG, JPG, JPEG, max 8 MB).
2. **File Validation:** The server verifies the file extension and inspects the file header bytes (magic numbers) to reject disguised executable files or HTML.
3. **Unencrypted Storage:** The file is saved as an **ordinary, unencrypted file** inside `uploads/documents/` using a randomized filename (`doc_<user_id>_<token>.<ext>`) to prevent directory traversal and naming collisions.
4. **Metadata Recording:** SQLite records original filename, storage filename, file size, mime type, upload timestamp, and sets status to `Pending`.
5. **Admin Inspection:** An authenticated administrator accesses `/admin` and clicks **Open File**. The server serves the file through an authorized route (`/admin/documents/<id>/view`).
6. **Decision & Notification:** The administrator assigns a decision (`Pending`, `In Review`, `Verified`, or `Needs Follow-up`) with internal review notes. An in-app notification is automatically delivered to the worker.
7. **Worker Visibility:** The worker sees the updated review status and reviewer notes on their dashboard and `/verification` page.

### Important Ethical & Legal Disclaimer
- **Manual Review Only:** Manual inspection by an administrator is an internal check to verify document readability and profile match.
- **No Official Government Verification:** The application **does not** connect to UIDAI, income tax (PAN), or state police databases. It does not represent manual review as official government clearance.

---

## Running Automated Tests

All 25 core workflows are tested across two runners:

### Option 1: Standalone Runner (No external pytest needed)
Uses Python's standard library `unittest`:
```powershell
python run_tests.py
```

### Option 2: Pytest Suite
```powershell
python -m pytest tests -v
```

### Test Suite Coverage
1. `test_01_app_starts`: Application starts and serves landing page (HTTP 200).
2. `test_02_database_initializes`: Database tables and seed records initialize.
3. `test_03_worker_registration`: Worker signup with password validation.
4. `test_04_employer_registration`: Employer signup.
5. `test_05_login_logout`: Authentication and session clearance.
6. `test_06_invalid_login`: Graceful handling of bad credentials.
7. `test_07_role_restrictions`: RBAC prevents workers from posting jobs and non-admins from opening `/admin`.
8. `test_08_employer_can_create_job`: Employers can post domestic jobs.
9. `test_09_worker_search_view_jobs`: Search and job details view.
10. `test_10_worker_apply`: Applying for jobs with salary proposals.
11. `test_11_duplicate_applications_prevented`: Rejection of duplicate applications for the same job.
12. `test_12_employer_view_applications`: Employers can inspect candidate applications.
13. `test_13_employer_update_application_status`: Shortlisting, accepting, or rejecting applicants.
14. `test_14_authorized_messaging`: Connected workers and employers can exchange messages.
15. `test_15_unauthorized_messaging_blocked`: Unconnected parties cannot message each other.
16. `test_16_allowed_document_upload`: Uploading valid PDF/PNG/JPG files.
17. `test_17_invalid_upload_rejected`: Rejecting `.exe` files and signature mismatches.
18. `test_18_unencrypted_storage`: Documents stored as plain unencrypted files on disk.
19. `test_19_unauthorized_download_blocked`: Users cannot download others' private files.
20. `test_20_admin_review_document`: Administrators can update document decisions.
21. `test_21_worker_sees_review_status`: Workers see updated review status in portal.
22. `test_22_appointment_requests`: Video KYC scheduling and cancellation.
23. `test_23_notifications_visibility`: Notifications isolated to intended recipients.
24. `test_24_mobile_viewport`: Mobile-responsive viewport and form controls.
25. `test_25_friendly_404`: Clean custom 404 error page.

---

## Common Errors & Solutions

- **Port 5000 Already in Use:**
  If another process is using port 5000, specify a different port:
  ```powershell
  $env:PORT = "5001"
  python App.py
  ```
- **Execution Policy Error in PowerShell:**
  Run:
  ```powershell
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
  ```
- **Microphone Denied in Voice Assistant:**
  Click the camera/mic icon in the browser address bar and allow microphone permissions for `http://127.0.0.1:5000/`. Recommended browsers: Google Chrome or Microsoft Edge.

---

## Deploying to GitHub & Vercel

This repository is configured for serverless deployment on **Vercel** via `api/index.py` and `vercel.json`.

### 1. Push to GitHub
```powershell
git add .
git commit -m "Prepare HelperHub for GitHub and Vercel deployment"
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

### 2. Deploy on Vercel
1. Go to [vercel.com](https://vercel.com), click **Add New... -> Project**, and import your GitHub repository.
2. Keep the default Framework Preset (**Other**) — Vercel automatically detects `vercel.json`, `api/index.py`, and `requirements.txt`.
3. *(Recommended)* In **Project Settings -> Environment Variables**, set `FLASK_SECRET_KEY` to a strong random string.
4. Click **Deploy**. Any future `git push` to `main` will automatically redeploy.

> **Serverless Storage Note:** On Vercel (`VERCEL=1`), the project directory is read-only, so `config.py` automatically stores the SQLite database at `/tmp/helper.db` and uploads under `/tmp/uploads/documents`. Demo accounts (`admin@example.test`, `worker@example.test`, `employer@example.test`) are seeded automatically on startup. Because Vercel `/tmp` is ephemeral across cold starts and serverless instances, use an external managed database and object storage for persistent production data.
