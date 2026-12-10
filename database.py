import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from flask import g, current_app
from werkzeug.security import generate_password_hash
from config import Config

def utcnow():
    """Return ISO 8601 formatted UTC timestamp."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def get_db(db_path=None):
    """Get database connection for current request or standalone."""
    if db_path is None:
        if current_app:
            db_path = current_app.config.get("DATABASE_PATH", Config.DATABASE_PATH)
        else:
            db_path = Config.DATABASE_PATH
            
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if not db_path.exists():
        init_db(db_path)
    
    if "db" not in g:
        conn = sqlite3.connect(str(db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        g.db = conn
    return g.db

def close_db(e=None):
    """Close the database connection at the end of the request and checkpoint WAL."""
    conn = g.pop("db", None)
    if conn is not None:
        try:
            conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
        except Exception:
            pass
        conn.close()

def _add_column_if_missing(conn, table_name, column_name, column_def):
    """Safely add a column to an existing table if it doesn't already exist."""
    cursor = conn.cursor()
    cursor.execute(f"PRAGMA table_info({table_name});")
    existing_columns = [row[1] for row in cursor.fetchall()]
    if column_name not in existing_columns:
        try:
            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def};")
            conn.commit()
        except sqlite3.OperationalError:
            pass

def init_db(db_path=None):
    """Initialize or upgrade database schema and seed essential demo records safely."""
    if db_path is None:
        if current_app:
            db_path = current_app.config.get("DATABASE_PATH", Config.DATABASE_PATH)
        else:
            db_path = Config.DATABASE_PATH
            
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    
    schema_file = Config.BASE_DIR / "schema.sql"
    if schema_file.exists():
        sql_content = schema_file.read_text(encoding="utf-8")
        raw_statements = [stmt.strip() for stmt in sql_content.split(";") if stmt.strip()]
        for stmt in raw_statements:
            # Strip SQL comments
            non_comment_lines = [l for l in stmt.splitlines() if not l.strip().startswith("--")]
            cleaned = "\n".join(non_comment_lines).strip()
            if cleaned.upper().startswith("CREATE TABLE") or cleaned.upper().startswith("PRAGMA"):
                try:
                    conn.execute(cleaned)
                except sqlite3.OperationalError:
                    pass
        conn.commit()
        
    # Safely migrate existing tables if columns were missing
    _add_column_if_missing(conn, "users", "phone", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "users", "is_active", "INTEGER NOT NULL DEFAULT 1")
    
    _add_column_if_missing(conn, "worker_profiles", "phone", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "worker_profiles", "preferred_job_type", "TEXT NOT NULL DEFAULT 'Full-time (Live-out)'")
    _add_column_if_missing(conn, "worker_profiles", "expected_salary", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "worker_profiles", "profile_photo", "TEXT NOT NULL DEFAULT ''")
    
    _add_column_if_missing(conn, "employer_profiles", "company_type", "TEXT NOT NULL DEFAULT 'Company / Business'")
    _add_column_if_missing(conn, "employer_profiles", "industry", "TEXT NOT NULL DEFAULT 'Domestic Staffing & Facility Services'")
    _add_column_if_missing(conn, "employer_profiles", "website", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "employer_profiles", "benefits_offered", "TEXT NOT NULL DEFAULT ''")

    _add_column_if_missing(conn, "jobs", "company_name", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "jobs", "category", "TEXT NOT NULL DEFAULT 'Other'")
    _add_column_if_missing(conn, "jobs", "required_skills", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "jobs", "work_schedule", "TEXT NOT NULL DEFAULT 'Full-time'")
    _add_column_if_missing(conn, "jobs", "experience_required", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "jobs", "deadline", "TEXT NOT NULL DEFAULT ''")
    
    _add_column_if_missing(conn, "applications", "updated_at", f"TEXT NOT NULL DEFAULT '{utcnow()}'")
    _add_column_if_missing(conn, "messages", "is_read", "INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(conn, "messages", "job_id", "INTEGER REFERENCES jobs(id) ON DELETE SET NULL")
    
    # Now run CREATE INDEX statements
    if schema_file.exists():
        for stmt in raw_statements:
            non_comment_lines = [l for l in stmt.splitlines() if not l.strip().startswith("--")]
            cleaned = "\n".join(non_comment_lines).strip()
            if cleaned.upper().startswith("CREATE INDEX"):
                try:
                    conn.execute(cleaned)
                except sqlite3.OperationalError:
                    pass
        conn.commit()
    
    # Migrate any legacy 'submitted' application status to 'Applied'
    conn.execute("UPDATE applications SET status = 'Applied' WHERE status = 'submitted'")
    conn.commit()
    
    # Seed or ensure Demo Admin Account
    admin = conn.execute("SELECT * FROM users WHERE email = 'admin@example.test'").fetchone()
    if not admin:
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role, phone, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            ("Demo Reviewer", "admin@example.test", generate_password_hash("DemoAdmin123!"), "admin", "9876500000", utcnow())
        )
        conn.commit()
    else:
        # Ensure admin password is reset to known DemoAdmin123! and active
        conn.execute(
            "UPDATE users SET password_hash = ?, is_active = 1 WHERE email = 'admin@example.test'",
            (generate_password_hash("DemoAdmin123!"),)
        )
        conn.commit()
        
    # Seed or ensure Demo Worker Account
    worker = conn.execute("SELECT * FROM users WHERE email = 'worker@example.test'").fetchone()
    if not worker:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role, phone, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            ("Ramesh Sharma", "worker@example.test", generate_password_hash("DemoWorker123!"), "worker", "9876543210", utcnow())
        )
        worker_id = cur.lastrowid
        conn.execute(
            """INSERT INTO worker_profiles (user_id, phone, city, skills, experience_years, preferred_job_type, expected_salary, bio, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (worker_id, "9876543210", "Mumbai", "Cooking, Housekeeping, Patient Care", 5, "Full-time (Live-out)", "₹18,000 / month",
             "Experienced and reliable domestic helper with 5+ years of verified household assistance.", utcnow())
        )
        conn.commit()
        
    # Seed or ensure Demo Employer Account
    employer = conn.execute("SELECT * FROM users WHERE email = 'employer@example.test'").fetchone()
    if not employer:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role, phone, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            ("Anjali Gupta", "employer@example.test", generate_password_hash("DemoEmployer123!"), "employer", "9876512345", utcnow())
        )
        employer_id = cur.lastrowid
        conn.execute(
            """INSERT INTO employer_profiles (user_id, company_or_household, contact_person, phone, city, address, about, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (employer_id, "Gupta Household", "Anjali Gupta", "9876512345", "Mumbai", "Bandra West, Mumbai",
             "Looking for punctual, dedicated domestic support for our family home.", utcnow())
        )
        conn.commit()
        
    conn.close()

def add_notification(user_id, title, message, link=""):
    """Helper to insert an in-app notification for a user."""
    db = get_db()
    db.execute(
        "INSERT INTO notifications (user_id, title, message, link, is_read, created_at) VALUES (?, ?, ?, ?, 0, ?)",
        (user_id, title, message, link, utcnow())
    )
    db.commit()
