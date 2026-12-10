import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
IS_READONLY_FS = IS_VERCEL or not os.access(BASE_DIR, os.W_OK)

if not IS_VERCEL:
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

class Config:
    BASE_DIR = BASE_DIR
    IS_VERCEL = IS_VERCEL
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-in-production-helperhub-2026")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = IS_VERCEL

    # Database Configuration (SQLite default; /tmp/helper.db on Vercel/read-only FS, helper.db locally)
    DB_ENGINE = os.environ.get("DB_ENGINE", "sqlite").lower()
    _env_db = os.environ.get("DATABASE_PATH")
    if _env_db and not IS_READONLY_FS:
        DATABASE_PATH = Path(_env_db) if Path(_env_db).is_absolute() else (BASE_DIR / _env_db)
    elif IS_READONLY_FS:
        DATABASE_PATH = Path(_env_db) if (_env_db and Path(_env_db).is_absolute() and str(_env_db).startswith("/tmp")) else Path("/tmp/helper.db")
    else:
        DATABASE_PATH = BASE_DIR / "helper.db"
    
    # MySQL Server Credentials (used for MySQL Workbench & MySQL connections)
    MYSQL_HOST = os.environ.get("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", 3306))
    MYSQL_USER = os.environ.get("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "1234")  # Empty by default for XAMPP; or "root", "1234", etc.
    MYSQL_DB = os.environ.get("MYSQL_DB", "helperhub_db")

    _env_upload = os.environ.get("UPLOAD_FOLDER")
    if _env_upload and not IS_READONLY_FS:
        UPLOAD_FOLDER = Path(_env_upload) if Path(_env_upload).is_absolute() else (BASE_DIR / _env_upload)
    elif IS_READONLY_FS:
        UPLOAD_FOLDER = Path(_env_upload) if (_env_upload and Path(_env_upload).is_absolute() and str(_env_upload).startswith("/tmp")) else Path("/tmp/uploads/documents")
    else:
        UPLOAD_FOLDER = BASE_DIR / "uploads" / "documents"
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # 8 MB
    ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}
    
    # Roles
    ROLES = ("worker", "employer", "admin")
    
    # Categories for job marketplace
    JOB_CATEGORIES = [
        "Maid / Housekeeping",
        "Cook / Chef",
        "Babysitter / Nanny",
        "Elderly Care",
        "Driver",
        "Gardener",
        "All-Rounder Domestic Help",
        "Patient Caregiver",
        "Other"
    ]
    
    # Schedules
    WORK_SCHEDULES = [
        "Full-time (Live-in)",
        "Full-time (Live-out)",
        "Part-time (Morning)",
        "Part-time (Evening)",
        "Hourly / On-demand",
        "Flexible"
    ]
    
    # Document Review Statuses
    DOCUMENT_STATUSES = {
        "Pending": "Pending Review",
        "In Review": "Under Review",
        "Verified": "Document Accepted by Administrator",
        "Needs Follow-up": "Needs Follow-up / Resubmission Required"
    }
    
    # Application Statuses
    APPLICATION_STATUSES = [
        "Applied",
        "Under Review",
        "Shortlisted",
        "Accepted",
        "Rejected",
        "Withdrawn"
    ]
    
    # Video KYC Appointment Statuses
    APPOINTMENT_STATUSES = [
        "Requested",
        "Approved",
        "Rejected",
        "Completed",
        "Cancelled"
    ]


class TestConfig(Config):
    TESTING = True
    DATABASE_PATH = BASE_DIR / "instance" / "test_helperhub.sqlite3"
    UPLOAD_FOLDER = BASE_DIR / "instance" / "test_uploads"
    SECRET_KEY = "test-secret-key-testing-only"
    WTF_CSRF_ENABLED = False
