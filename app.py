import os
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from flask import (
    Flask, abort, flash, g, jsonify, redirect, render_template,
    request, send_file, session, url_for
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import Config
from database import get_db, close_db, init_db, add_notification, utcnow

def create_app(config_class=Config):
    """Application factory for HelperHub."""
    app = Flask(
        __name__,
        template_folder=str(Config.BASE_DIR / "templates"),
        static_folder=str(Config.BASE_DIR / "static"),
    )
    app.config.from_object(config_class)
    if app.config.get("IS_VERCEL"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "fallback-secret-key-helperhub-2026")
    
    # Ensure upload directory exists outside static directory (fallback to /tmp on read-only hosts)
    upload_dir = Path(app.config["UPLOAD_FOLDER"])
    try:
        upload_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        fallback_uploads = Path("/tmp/uploads/documents")
        fallback_uploads.mkdir(parents=True, exist_ok=True)
        app.config["UPLOAD_FOLDER"] = fallback_uploads

    # Automatically initialize and migrate database schema on startup
    with app.app_context():
        try:
            init_db(app.config.get("DATABASE_PATH"))
        except Exception as e:
            app.logger.warning(f"Database auto-init notice: {e}")
    
    # Teardown database connection
    app.teardown_appcontext(close_db)
    
    # -------------------------------------------------------------
    # Helper Functions & Decorators
    # -------------------------------------------------------------
    def login_required(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not g.user:
                flash("Please sign in to access this page.", "info")
                return redirect(url_for("login", next=request.path))
            return fn(*args, **kwargs)
        return wrapped

    def roles(*allowed_roles):
        def decorator(fn):
            @wraps(fn)
            @login_required
            def wrapped(*args, **kwargs):
                if g.user["role"] not in allowed_roles:
                    abort(403)
                return fn(*args, **kwargs)
            return wrapped
        return decorator

    def validate_file_signature(file_stream, ext):
        """Validate file header bytes to prevent disguised executables or HTML."""
        pos = file_stream.tell()
        file_stream.seek(0)
        header = file_stream.read(16)
        file_stream.seek(pos)
        
        ext = ext.lower()
        if ext == "pdf":
            return header.startswith(b"%PDF")
        elif ext == "png":
            return header.startswith(b"\x89PNG")
        elif ext in ("jpg", "jpeg"):
            return header.startswith(b"\xff\xd8\xff")
        return False

    # -------------------------------------------------------------
    # Request Hooks & Context Processors
    # -------------------------------------------------------------
    @app.before_request
    def load_user_and_check_csrf():
        user_id = session.get("user_id")
        if user_id:
            db = get_db()
            user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if user:
                if not user["is_active"]:
                    session.clear()
                    flash("Your account has been deactivated by an administrator. Please contact support.", "error")
                    return redirect(url_for("login"))
                g.user = user
            else:
                session.clear()
                g.user = None
        else:
            g.user = None

        # Handle CORS preflight requests
        if request.method == "OPTIONS":
            response = app.make_default_options_response()
            origin = request.headers.get("Origin")
            if origin:
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Allow-Credentials"] = "true"
                response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRFToken, Authorization, X-Requested-With"
                response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            return response

        # CSRF Protection for state-changing requests
        if request.method in ("POST", "PUT", "DELETE"):
            if request.path.startswith("/api/"):
                return  # Exclude REST API endpoints from form CSRF token requirement
            # If testing with CSRF disabled
            if app.config.get("TESTING") and not app.config.get("WTF_CSRF_ENABLED", True):
                return
            session_csrf = session.get("csrf_token")
            form_csrf = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
            if not session_csrf or form_csrf != session_csrf:
                abort(400, description="Invalid or missing security token (CSRF). Please refresh and try again.")

    @app.after_request
    def add_cors_headers(response):
        origin = request.headers.get("Origin")
        if origin:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRFToken, Authorization, X-Requested-With"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        else:
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRFToken, Authorization, X-Requested-With"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"

        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    @app.context_processor
    def inject_globals():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(32)
            
        unread_notifications = 0
        unread_messages = 0
        current_user = getattr(g, "user", None)
        if current_user:
            db = get_db()
            n_row = db.execute(
                "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0",
                (current_user["id"],)
            ).fetchone()
            unread_notifications = n_row["cnt"] if n_row else 0

            m_row = db.execute(
                "SELECT COUNT(*) AS cnt FROM messages WHERE recipient_id = ? AND is_read = 0",
                (current_user["id"],)
            ).fetchone()
            unread_messages = m_row["cnt"] if m_row else 0

        return {
            "csrf_token": session["csrf_token"],
            "current_user": current_user,
            "unread_notifications": unread_notifications,
            "unread_messages": unread_messages,
            "job_categories": Config.JOB_CATEGORIES,
            "work_schedules": Config.WORK_SCHEDULES,
            "document_statuses": Config.DOCUMENT_STATUSES,
            "application_statuses": Config.APPLICATION_STATUSES,
            "appointment_statuses": Config.APPOINTMENT_STATUSES,
        }

    # -------------------------------------------------------------
    # Public & Authentication Routes
    # -------------------------------------------------------------
    @app.route("/")
    def home():
        db = get_db()
        recent_jobs = db.execute(
            """SELECT j.*, u.name AS employer_name
               FROM jobs j
               JOIN users u ON u.id = j.employer_id
               WHERE j.status = 'open'
               ORDER BY j.created_at DESC
               LIMIT 6"""
        ).fetchall()
        
        stats = {
            "total_workers": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'worker'").fetchone()["cnt"],
            "total_employers": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'employer'").fetchone()["cnt"],
            "total_jobs": db.execute("SELECT COUNT(*) AS cnt FROM jobs WHERE status = 'open'").fetchone()["cnt"],
        }
        return render_template("home.html", recent_jobs=recent_jobs, stats=stats)

    @app.route("/about")
    def about():
        return render_template("about.html")

    @app.route("/contact", methods=["GET", "POST"])
    def contact():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            message = request.form.get("message", "").strip()
            if not name or not email or not message:
                flash("Please fill in all required fields.", "error")
            else:
                flash("Thank you for reaching out! In this demo environment, your message has been logged.", "success")
                return redirect(url_for("contact"))
        return render_template("contact.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user:
            return redirect(url_for("dashboard"))
            
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            role = request.form.get("role", "").strip()
            phone = request.form.get("phone", "").strip()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            # Validation
            if not name or len(name) > 100:
                flash("Please enter a valid full name (maximum 100 characters).", "error")
            elif not re.fullmatch(r"[A-Za-z\s]+", name):
                flash("Full name cannot contain special symbols or digits. Only alphabetic letters and spaces are allowed.", "error")
            elif not phone or not re.fullmatch(r"\d{10}", phone):
                flash("Mobile number must be exactly 10 digits and contain only numbers.", "error")
            elif "@" not in email or len(email) > 120:
                flash("Please enter a valid email address.", "error")
            elif role not in ("worker", "employer"):
                flash("Please select a valid role (Worker or Employer).", "error")
            elif len(password) < 8:
                flash("Password must be at least 8 characters long.", "error")
            elif password != confirm_password:
                flash("Passwords do not match. Please verify and retype.", "error")
            else:
                db = get_db()
                existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
                if existing:
                    flash("An account with this email address already exists. Please sign in.", "error")
                else:
                    try:
                        cur = db.execute(
                            """INSERT INTO users (name, email, password_hash, role, phone, is_active, created_at)
                               VALUES (?, ?, ?, ?, ?, 1, ?)""",
                            (name, email, generate_password_hash(password), role, phone, utcnow())
                        )
                        user_id = cur.lastrowid

                        # Initialize empty profile record
                        if role == "worker":
                            db.execute(
                                """INSERT INTO worker_profiles (user_id, phone, updated_at)
                                   VALUES (?, ?, ?)""",
                                (user_id, phone, utcnow())
                            )
                        elif role == "employer":
                            db.execute(
                                """INSERT INTO employer_profiles (user_id, contact_person, phone, updated_at)
                                   VALUES (?, ?, ?, ?)""",
                                (user_id, name, phone, utcnow())
                            )
                        db.commit()

                        # Automatically sign in
                        session.clear()
                        session["user_id"] = user_id
                        session["csrf_token"] = secrets.token_hex(32)
                        
                        add_notification(user_id, "Welcome to HelperHub!", "Your account has been created. Complete your profile to get started.", url_for("profile" if role == "worker" else "employer_profile"))
                        flash(f"Welcome to HelperHub, {name}! Your {role.capitalize()} account was created.", "success")
                        return redirect(url_for("dashboard"))
                    except sqlite3.IntegrityError:
                        flash("An account with this email already exists.", "error")

        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            db = get_db()
            user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            if user and check_password_hash(user["password_hash"], password):
                if not user["is_active"]:
                    flash("This account is currently disabled. Please contact the administrator.", "error")
                    return render_template("login.html")
                    
                session.clear()
                session["user_id"] = user["id"]
                session["csrf_token"] = secrets.token_hex(32)
                flash(f"Welcome back, {user['name']}!", "success")
                next_url = request.args.get("next")
                if next_url and next_url.startswith("/"):
                    return redirect(next_url)
                return redirect(url_for("dashboard"))
            else:
                flash("Invalid email or password. Please try again.", "error")

        return render_template("login.html")

    @app.route("/logout", methods=["GET", "POST"])
    def logout():
        session.clear()
        flash("You have been signed out successfully.", "info")
        return redirect(url_for("home"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        if g.user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        elif g.user["role"] == "employer":
            return redirect(url_for("employer_dashboard"))
        return redirect(url_for("worker_dashboard"))

    # -------------------------------------------------------------
    # Worker Dashboard & Profile Routes
    # -------------------------------------------------------------
    @app.route("/worker/dashboard")
    @roles("worker")
    def worker_dashboard():
        db = get_db()
        user_id = g.user["id"]
        profile = db.execute("SELECT * FROM worker_profiles WHERE user_id = ?", (user_id,)).fetchone()
        
        # Applications with job and employer details
        applications = db.execute(
            """SELECT a.*, j.title, j.city, j.salary_range, j.company_name, u.name AS employer_name, u.id AS employer_id
               FROM applications a
               JOIN jobs j ON j.id = a.job_id
               JOIN users u ON u.id = j.employer_id
               WHERE a.worker_id = ?
               ORDER BY a.created_at DESC""",
            (user_id,)
        ).fetchall()
        
        # Summary counts
        app_counts = {
            "total": len(applications),
            "applied": sum(1 for a in applications if a["status"] == "Applied"),
            "under_review": sum(1 for a in applications if a["status"] == "Under Review"),
            "shortlisted": sum(1 for a in applications if a["status"] == "Shortlisted"),
            "accepted": sum(1 for a in applications if a["status"] == "Accepted"),
            "rejected": sum(1 for a in applications if a["status"] == "Rejected"),
        }
        
        # Recent documents
        documents = db.execute(
            "SELECT * FROM documents WHERE worker_id = ? ORDER BY created_at DESC LIMIT 5",
            (user_id,)
        ).fetchall()
        
        # Recent video appointments
        appointments = db.execute(
            "SELECT * FROM video_appointments WHERE worker_id = ? ORDER BY created_at DESC LIMIT 5",
            (user_id,)
        ).fetchall()

        # Recent conversations
        conversations = db.execute(
            """SELECT m.*, u.name AS sender_name
               FROM messages m
               JOIN users u ON u.id = m.sender_id
               WHERE m.recipient_id = ?
               ORDER BY m.created_at DESC
               LIMIT 5""",
            (user_id,)
        ).fetchall()

        return render_template(
            "worker_dashboard.html",
            profile=profile,
            applications=applications,
            app_counts=app_counts,
            documents=documents,
            appointments=appointments,
            conversations=conversations
        )

    @app.route("/worker/profile", methods=["GET", "POST"])
    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
        if g.user["role"] == "employer":
            return redirect(url_for("employer_profile"))
        if g.user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))

        db = get_db()
        user_id = g.user["id"]
        profile = db.execute("SELECT * FROM worker_profiles WHERE user_id = ?", (user_id,)).fetchone()

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()
            city = request.form.get("city", "").strip()
            skills = request.form.get("skills", "").strip()
            preferred_job_type = request.form.get("preferred_job_type", "Full-time (Live-out)").strip()
            expected_salary = request.form.get("expected_salary", "").strip()
            bio = request.form.get("bio", "").strip()

            try:
                exp_years = max(0, min(60, int(request.form.get("experience_years", 0))))
            except ValueError:
                exp_years = 0

            if not name:
                flash("Name cannot be empty.", "error")
            elif not re.fullmatch(r"[A-Za-z\s]+", name):
                flash("Name cannot contain special symbols or digits. Only alphabetic letters and spaces are allowed.", "error")
            elif phone and not re.fullmatch(r"\d{10}", phone):
                flash("Mobile number must be exactly 10 digits and contain only numbers.", "error")
            else:
                db.execute("UPDATE users SET name = ?, phone = ? WHERE id = ?", (name, phone, user_id))
                db.execute(
                    """INSERT INTO worker_profiles (user_id, phone, city, skills, experience_years, preferred_job_type, expected_salary, bio, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(user_id) DO UPDATE SET
                           phone = excluded.phone,
                           city = excluded.city,
                           skills = excluded.skills,
                           experience_years = excluded.experience_years,
                           preferred_job_type = excluded.preferred_job_type,
                           expected_salary = excluded.expected_salary,
                           bio = excluded.bio,
                           updated_at = excluded.updated_at""",
                    (user_id, phone, city, skills[:500], exp_years, preferred_job_type[:100], expected_salary[:100], bio[:2000], utcnow())
                )
                db.commit()
                flash("Your profile information has been saved successfully.", "success")
                return redirect(url_for("profile"))

        return render_template("profile.html", profile=profile)

    @app.route("/worker/applications")
    @app.route("/applications")
    @login_required
    def applications():
        db = get_db()
        if g.user["role"] == "worker":
            status_filter = request.args.get("status", "")
            query = """SELECT a.*, j.title, j.city, j.salary_range, j.category, j.company_name, u.name AS employer_name, u.id AS employer_id
                       FROM applications a
                       JOIN jobs j ON j.id = a.job_id
                       JOIN users u ON u.id = j.employer_id
                       WHERE a.worker_id = ?"""
            params = [g.user["id"]]
            if status_filter:
                query += " AND a.status = ?"
                params.append(status_filter)
            query += " ORDER BY a.created_at DESC"
            apps = db.execute(query, params).fetchall()
            return render_template("applications.html", applications=apps, status_filter=status_filter, role="worker")
        elif g.user["role"] == "employer":
            return redirect(url_for("employer_dashboard"))
        return redirect(url_for("admin_dashboard"))

    @app.route("/worker/applications/<int:app_id>/withdraw", methods=["POST"])
    @roles("worker")
    def withdraw_application(app_id):
        db = get_db()
        app_record = db.execute(
            """SELECT a.*, j.title, j.employer_id
               FROM applications a
               JOIN jobs j ON j.id = a.job_id
               WHERE a.id = ? AND a.worker_id = ?""",
            (app_id, g.user["id"])
        ).fetchone()

        if not app_record:
            abort(404)

        if app_record["status"] in ("Accepted", "Withdrawn"):
            flash(f"This application is already {app_record['status']} and cannot be withdrawn.", "error")
            return redirect(url_for("applications"))

        db.execute("UPDATE applications SET status = 'Withdrawn', updated_at = ? WHERE id = ?", (utcnow(), app_id))
        db.commit()

        # Notify the employer
        add_notification(
            app_record["employer_id"],
            "Application Withdrawn",
            f"{g.user['name']} has withdrawn their application for '{app_record['title']}'.",
            url_for("employer_dashboard")
        )
        flash("Your application has been withdrawn.", "info")
        return redirect(url_for("applications"))

    # -------------------------------------------------------------
    # Document Upload & Manual Verification (NO ENCRYPTION)
    # -------------------------------------------------------------
    @app.route("/worker/verification", methods=["GET", "POST"])
    @app.route("/verification", methods=["GET", "POST"])
    @roles("worker")
    def verification():
        db = get_db()
        user_id = g.user["id"]

        if request.method == "POST":
            doc_type = request.form.get("document_type", "").strip()
            consent = request.form.get("consent")
            note = request.form.get("note", "").strip()[:500]

            if not consent:
                flash("Consent is required to submit documents for manual review.", "error")
                return redirect(url_for("verification"))

            if doc_type not in (
                "Aadhaar / ID Card (Masked)",
                "PAN Card (Masked)",
                "Police Clearance Certificate",
                "Driving License",
                "Prior Experience Certificate",
                "Other Supporting Document"
            ):
                flash("Please select a valid document type.", "error")
                return redirect(url_for("verification"))

            uploaded_file = request.files.get("document")
            if not uploaded_file or not uploaded_file.filename:
                flash("Please select a file to upload.", "error")
                return redirect(url_for("verification"))

            original_filename = secure_filename(uploaded_file.filename)
            if not original_filename or "." not in original_filename:
                flash("Invalid filename. File must have an extension.", "error")
                return redirect(url_for("verification"))

            ext = original_filename.rsplit(".", 1)[1].lower()
            if ext not in Config.ALLOWED_EXTENSIONS:
                flash("Unsupported file format. Please upload PDF, PNG, JPG, or JPEG.", "error")
                return redirect(url_for("verification"))

            # Validate header bytes / file signature
            if not validate_file_signature(uploaded_file.stream, ext):
                flash("File content does not match its extension. Please upload a genuine PDF or image.", "error")
                return redirect(url_for("verification"))

            # Check file size (max 8 MB)
            uploaded_file.seek(0, os.SEEK_END)
            file_size = uploaded_file.tell()
            uploaded_file.seek(0)
            if file_size > Config.MAX_CONTENT_LENGTH:
                flash("File size exceeds 8 MB maximum limit.", "error")
                return redirect(url_for("verification"))
            if file_size == 0:
                flash("Uploaded file is empty.", "error")
                return redirect(url_for("verification"))

            # Generate random unguessable storage filename
            # STORED AS ORDINARY UNENCRYPTED FILE in private upload directory outside static
            random_key = secrets.token_hex(20)
            storage_filename = f"doc_{user_id}_{random_key}.{ext}"
            target_path = Path(app.config["UPLOAD_FOLDER"]) / storage_filename

            # Save plain unencrypted file
            uploaded_file.save(target_path)

            mime_type = "application/pdf" if ext == "pdf" else f"image/{ext}"

            # Insert metadata into SQLite
            db.execute(
                """INSERT INTO documents (worker_id, document_type, original_filename, storage_filename, file_size, mime_type, status, review_note, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?)""",
                (user_id, doc_type, original_filename, storage_filename, file_size, mime_type, note, utcnow())
            )
            db.commit()

            # Notify all administrators
            admins = db.execute("SELECT id FROM users WHERE role = 'admin'").fetchall()
            for admin in admins:
                add_notification(
                    admin["id"],
                    "New Document Upload",
                    f"{g.user['name']} uploaded a {doc_type} for manual review.",
                    url_for("admin_dashboard")
                )

            flash("Document uploaded successfully. It is stored for manual administrator review. Please note this is not an official government verification.", "success")
            return redirect(url_for("verification"))

        # Fetch worker's documents
        documents = db.execute(
            "SELECT * FROM documents WHERE worker_id = ? ORDER BY created_at DESC",
            (user_id,)
        ).fetchall()
        return render_template("verification.html", documents=documents)

    @app.route("/worker/documents/<int:doc_id>/download")
    @login_required
    def download_worker_document(doc_id):
        """Worker can download their own document."""
        db = get_db()
        doc = db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not doc:
            abort(404)
        if doc["worker_id"] != g.user["id"] and g.user["role"] != "admin":
            abort(403)

        file_path = Path(app.config["UPLOAD_FOLDER"]) / doc["storage_filename"]
        if not file_path.exists():
            abort(404, description="Document file not found on disk.")

        return send_file(
            file_path,
            as_attachment=True,
            download_name=doc["original_filename"],
            mimetype=doc["mime_type"]
        )

    # -------------------------------------------------------------
    # Video KYC Appointment Placeholder Routes
    # -------------------------------------------------------------
    @app.route("/worker/video-kyc", methods=["GET", "POST"])
    @app.route("/video-kyc", methods=["GET", "POST"])
    @roles("worker")
    def video_kyc():
        db = get_db()
        user_id = g.user["id"]

        if request.method == "POST":
            date = request.form.get("appointment_date", "").strip()
            slot = request.form.get("time_slot", "").strip()
            notes = request.form.get("worker_notes", "").strip()[:500]
            consent = request.form.get("consent")

            if not consent:
                flash("Please check the consent box to proceed.", "error")
                return redirect(url_for("video_kyc"))
            if not date or not slot:
                flash("Please select both a date and a preferred time slot.", "error")
                return redirect(url_for("video_kyc"))

            db.execute(
                """INSERT INTO video_appointments (worker_id, appointment_date, time_slot, worker_notes, status, created_at)
                   VALUES (?, ?, ?, ?, 'Requested', ?)""",
                (user_id, date, slot, notes, utcnow())
            )
            db.commit()

            # Notify admins
            admins = db.execute("SELECT id FROM users WHERE role = 'admin'").fetchall()
            for admin in admins:
                add_notification(
                    admin["id"],
                    "Video KYC Requested",
                    f"{g.user['name']} requested a Video KYC appointment for {date} ({slot}).",
                    url_for("admin_dashboard")
                )

            flash("Video KYC appointment request saved. Reminder: This schedules an appointment placeholder. No biometric check or automated verification is performed.", "success")
            return redirect(url_for("video_kyc"))

        appointments = db.execute(
            "SELECT * FROM video_appointments WHERE worker_id = ? ORDER BY created_at DESC",
            (user_id,)
        ).fetchall()
        return render_template("video_kyc.html", appointments=appointments)

    @app.route("/worker/video-kyc/<int:appt_id>/cancel", methods=["POST"])
    @roles("worker")
    def cancel_video_kyc(appt_id):
        db = get_db()
        appt = db.execute("SELECT * FROM video_appointments WHERE id = ? AND worker_id = ?", (appt_id, g.user["id"])).fetchone()
        if not appt:
            abort(404)
        if appt["status"] in ("Completed", "Cancelled", "Rejected"):
            flash(f"Appointment is already {appt['status']}.", "info")
            return redirect(url_for("video_kyc"))

        db.execute("UPDATE video_appointments SET status = 'Cancelled' WHERE id = ?", (appt_id,))
        db.commit()
        flash("Your appointment request has been cancelled.", "info")
        return redirect(url_for("video_kyc"))

    # -------------------------------------------------------------
    # Employer Dashboard & Job Management Routes
    # -------------------------------------------------------------
    @app.route("/employer/dashboard")
    @roles("employer")
    def employer_dashboard():
        db = get_db()
        employer_id = g.user["id"]
        profile = db.execute("SELECT * FROM employer_profiles WHERE user_id = ?", (employer_id,)).fetchone()

        # Jobs posted by this employer
        jobs = db.execute(
            """SELECT j.*,
                      (SELECT COUNT(*) FROM applications WHERE job_id = j.id) AS applicant_count
               FROM jobs j
               WHERE j.employer_id = ?
               ORDER BY j.created_at DESC""",
            (employer_id,)
        ).fetchall()

        # Applications received for this employer's jobs
        applications = db.execute(
            """SELECT a.*, j.title AS job_title, w.name AS worker_name, w.email AS worker_email, w.phone AS worker_phone,
                      p.city AS worker_city, p.skills AS worker_skills, p.experience_years, p.preferred_job_type,
                      (SELECT status FROM documents WHERE worker_id = w.id ORDER BY created_at DESC LIMIT 1) AS doc_status,
                      (SELECT id FROM negotiations WHERE application_id = a.id AND status = 'Accepted' ORDER BY id DESC LIMIT 1) AS accepted_neg_id,
                      (SELECT status FROM negotiations WHERE application_id = a.id ORDER BY id DESC LIMIT 1) AS latest_neg_status
               FROM applications a
               JOIN jobs j ON j.id = a.job_id
               JOIN users w ON w.id = a.worker_id
               LEFT JOIN worker_profiles p ON p.user_id = w.id
               WHERE j.employer_id = ?
               ORDER BY a.created_at DESC""",
            (employer_id,)
        ).fetchall()

        stats = {
            "total_jobs": len(jobs),
            "active_jobs": sum(1 for j in jobs if j["status"] == "open"),
            "closed_jobs": sum(1 for j in jobs if j["status"] in ("closed", "filled")),
            "total_applicants": len(applications),
            "shortlisted": sum(1 for a in applications if a["status"] == "Shortlisted"),
            "accepted": sum(1 for a in applications if a["status"] == "Accepted"),
        }

        return render_template(
            "employer_dashboard.html",
            jobs=jobs,
            applications=applications,
            stats=stats,
            profile=profile
        )

    @app.route("/employer/profile", methods=["GET", "POST"])
    @roles("employer")
    def employer_profile():
        db = get_db()
        employer_id = g.user["id"]
        profile = db.execute("SELECT * FROM employer_profiles WHERE user_id = ?", (employer_id,)).fetchone()

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            contact_person = request.form.get("contact_person", "").strip()
            if not name and contact_person:
                name = contact_person
            elif not contact_person and name:
                contact_person = name

            company_or_household = request.form.get("company_or_household", "").strip()
            company_type = request.form.get("company_type", "Company / Business").strip()
            industry = request.form.get("industry", "Domestic Staffing & Facility Services").strip()
            website = request.form.get("website", "").strip()
            phone = request.form.get("phone", "").strip()
            city = request.form.get("city", "").strip()
            address = request.form.get("address", "").strip()
            about = request.form.get("about", "").strip()
            benefits_offered = request.form.get("benefits_offered", "").strip()

            if not name:
                flash("Contact name is required.", "error")
            elif not re.fullmatch(r"[A-Za-z\s]+", name):
                flash("Contact name cannot contain special symbols or digits. Only letters and spaces are allowed.", "error")
            elif phone and not re.fullmatch(r"\d{10}", phone):
                flash("Mobile number must be exactly 10 digits and contain only numbers.", "error")
            else:
                db.execute("UPDATE users SET name = ?, phone = ? WHERE id = ?", (name, phone, employer_id))
                db.execute(
                    """INSERT INTO employer_profiles (user_id, company_or_household, company_type, industry, website, contact_person, phone, city, address, about, benefits_offered, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(user_id) DO UPDATE SET
                           company_or_household = excluded.company_or_household,
                           company_type = excluded.company_type,
                           industry = excluded.industry,
                           website = excluded.website,
                           contact_person = excluded.contact_person,
                           phone = excluded.phone,
                           city = excluded.city,
                           address = excluded.address,
                           about = excluded.about,
                           benefits_offered = excluded.benefits_offered,
                           updated_at = excluded.updated_at""",
                    (employer_id, company_or_household[:150], company_type[:100], industry[:150], website[:200], contact_person[:100], phone[:30], city[:100], address[:255], about[:2000], benefits_offered[:2000], utcnow())
                )
                db.commit()
                flash("Company / Employer profile updated successfully.", "success")
                return redirect(url_for("employer_profile"))

        return render_template("employer_profile.html", profile=profile)

    @app.route("/jobs/new", methods=["GET", "POST"])
    @roles("employer")
    def new_job():
        db = get_db()
        profile = db.execute("SELECT * FROM employer_profiles WHERE user_id = ?", (g.user["id"],)).fetchone()
        default_company = profile["company_or_household"] if profile and profile["company_or_household"] else g.user["name"]

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            company_name = request.form.get("company_name", "").strip() or default_company
            category = request.form.get("category", "Other").strip()
            city = request.form.get("city", "").strip()
            salary_range = request.form.get("salary_range", "").strip()
            work_schedule = request.form.get("work_schedule", "Full-time").strip()
            required_skills = request.form.get("required_skills", "").strip()
            experience_required = request.form.get("experience_required", "").strip()
            deadline = request.form.get("deadline", "").strip()
            description = request.form.get("description", "").strip()

            if not title or len(title) > 120:
                flash("Please enter a valid job title (maximum 120 characters).", "error")
            elif not city or len(city) > 100:
                flash("Please enter a city / location.", "error")
            elif not description or len(description) > 4000:
                flash("Please provide job details (up to 4,000 characters).", "error")
            else:
                db.execute(
                    """INSERT INTO jobs (employer_id, company_name, title, category, city, description, required_skills, salary_range, work_schedule, experience_required, deadline, status, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)""",
                    (g.user["id"], company_name[:150], title, category, city, description, required_skills[:500], salary_range[:100], work_schedule[:50], experience_required[:100], deadline[:50], utcnow())
                )
                db.commit()
                flash("Job posted successfully! It is now active on the marketplace.", "success")
                return redirect(url_for("employer_dashboard"))

        return render_template("create_job.html", mode="create", job={"company_name": default_company})

    @app.route("/jobs/<int:job_id>/edit", methods=["GET", "POST"])
    @roles("employer")
    def edit_job(job_id):
        db = get_db()
        job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not job:
            abort(404)
        if job["employer_id"] != g.user["id"]:
            abort(403)

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            company_name = request.form.get("company_name", "").strip() or job["company_name"]
            category = request.form.get("category", "Other").strip()
            city = request.form.get("city", "").strip()
            salary_range = request.form.get("salary_range", "").strip()
            work_schedule = request.form.get("work_schedule", "Full-time").strip()
            required_skills = request.form.get("required_skills", "").strip()
            experience_required = request.form.get("experience_required", "").strip()
            deadline = request.form.get("deadline", "").strip()
            description = request.form.get("description", "").strip()

            if not title or len(title) > 120:
                flash("Please enter a valid job title.", "error")
            elif not city:
                flash("Please enter a valid city.", "error")
            elif not description:
                flash("Please enter job details.", "error")
            else:
                db.execute(
                    """UPDATE jobs SET
                           title = ?, company_name = ?, category = ?, city = ?, description = ?,
                           required_skills = ?, salary_range = ?, work_schedule = ?,
                           experience_required = ?, deadline = ?
                       WHERE id = ?""",
                    (title, company_name[:150], category, city, description, required_skills[:500], salary_range[:100], work_schedule[:50], experience_required[:100], deadline[:50], job_id)
                )
                db.commit()
                flash("Job posting updated successfully.", "success")
                return redirect(url_for("employer_dashboard"))

        return render_template("create_job.html", mode="edit", job=job)

    @app.route("/jobs/<int:job_id>/status", methods=["POST"])
    @roles("employer")
    def toggle_job_status(job_id):
        db = get_db()
        job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not job:
            abort(404)
        if job["employer_id"] != g.user["id"]:
            abort(403)

        new_status = request.form.get("status")
        if new_status not in ("open", "closed", "filled"):
            abort(400)

        db.execute("UPDATE jobs SET status = ? WHERE id = ?", (new_status, job_id))
        db.commit()
        flash(f"Job status updated to '{new_status.capitalize()}'.", "success")
        return redirect(url_for("employer_dashboard"))

    @app.route("/jobs/<int:job_id>/delete", methods=["POST"])
    @roles("employer")
    def delete_job(job_id):
        db = get_db()
        job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not job:
            abort(404)
        if job["employer_id"] != g.user["id"]:
            abort(403)

        # Check if applications exist
        app_count = db.execute("SELECT COUNT(*) AS cnt FROM applications WHERE job_id = ?", (job_id,)).fetchone()["cnt"]
        if app_count > 0:
            flash("Jobs with existing candidate applications cannot be deleted to maintain application history. You can close the job instead.", "error")
            return redirect(url_for("employer_dashboard"))

        db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        db.commit()
        flash("Job posting has been removed.", "info")
        return redirect(url_for("employer_dashboard"))

    @app.route("/employer/applications/<int:app_id>/status", methods=["POST"])
    @roles("employer")
    def update_application_status(app_id):
        db = get_db()
        app_record = db.execute(
            """SELECT a.*, j.title, j.employer_id, w.id AS worker_id, w.name AS worker_name
               FROM applications a
               JOIN jobs j ON j.id = a.job_id
               JOIN users w ON w.id = a.worker_id
               WHERE a.id = ?""",
            (app_id,)
        ).fetchone()

        if not app_record:
            abort(404)
        if app_record["employer_id"] != g.user["id"]:
            abort(403)

        new_status = request.form.get("status")
        if new_status not in Config.APPLICATION_STATUSES:
            abort(400)

        db.execute("UPDATE applications SET status = ?, updated_at = ? WHERE id = ?", (new_status, utcnow(), app_id))
        db.commit()

        # Notify worker
        add_notification(
            app_record["worker_id"],
            "Application Status Update",
            f"Your application for '{app_record['title']}' was marked as '{new_status}'.",
            url_for("applications")
        )

        flash(f"Updated status for {app_record['worker_name']} to {new_status}.", "success")
        return redirect(url_for("employer_dashboard"))

    # -------------------------------------------------------------
    # Job Marketplace & Application Flow
    # -------------------------------------------------------------
    @app.route("/jobs")
    def jobs():
        db = get_db()
        query = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        city = request.args.get("city", "").strip()
        schedule = request.args.get("schedule", "").strip()
        sort_by = request.args.get("sort", "newest")

        sql = """SELECT j.*, u.name AS employer_name, ep.company_type, ep.industry
                 FROM jobs j
                 JOIN users u ON u.id = j.employer_id
                 LEFT JOIN employer_profiles ep ON ep.user_id = u.id
                 WHERE j.status = 'open'"""
        params = []

        if query:
            sql += " AND (j.title LIKE ? OR j.city LIKE ? OR j.description LIKE ? OR j.required_skills LIKE ? OR j.company_name LIKE ?)"
            wildcard = f"%{query}%"
            params.extend([wildcard, wildcard, wildcard, wildcard, wildcard])

        if category:
            sql += " AND j.category = ?"
            params.append(category)

        if city:
            sql += " AND j.city LIKE ?"
            params.append(f"%{city}%")

        if schedule:
            sql += " AND j.work_schedule = ?"
            params.append(schedule)

        if sort_by == "oldest":
            sql += " ORDER BY j.created_at ASC"
        else:
            sql += " ORDER BY j.created_at DESC"

        job_rows = db.execute(sql, params).fetchall()

        # Unique cities for filter dropdown
        cities = [r["city"] for r in db.execute("SELECT DISTINCT city FROM jobs WHERE status = 'open' AND city != '' ORDER BY city").fetchall()]

        return render_template(
            "jobs.html",
            jobs=job_rows,
            q=query,
            selected_category=category,
            selected_city=city,
            selected_schedule=schedule,
            selected_sort=sort_by,
            cities=cities
        )

    @app.route("/jobs/<int:job_id>")
    def job_details(job_id):
        db = get_db()
        job = db.execute(
            """SELECT j.*, u.name AS employer_name, u.email AS employer_email, ep.about AS employer_about,
                      ep.company_type, ep.industry, ep.website, ep.address AS employer_address, ep.benefits_offered
               FROM jobs j
               JOIN users u ON u.id = j.employer_id
               LEFT JOIN employer_profiles ep ON ep.user_id = u.id
               WHERE j.id = ?""",
            (job_id,)
        ).fetchone()

        if not job:
            abort(404)

        user_application = None
        if g.user and g.user["role"] == "worker":
            user_application = db.execute(
                "SELECT * FROM applications WHERE job_id = ? AND worker_id = ?",
                (job_id, g.user["id"])
            ).fetchone()

        return render_template("job_details.html", job=job, user_application=user_application)

    @app.route("/jobs/<int:job_id>/apply", methods=["POST"])
    @roles("worker")
    def apply_job(job_id):
        db = get_db()
        job = db.execute("SELECT * FROM jobs WHERE id = ? AND status = 'open'", (job_id,)).fetchone()
        if not job:
            flash("This job is no longer accepting applications.", "error")
            return redirect(url_for("jobs"))

        note = request.form.get("note", "").strip()[:1000]
        proposed_salary = request.form.get("proposed_salary", "").strip()[:100]

        existing = db.execute(
            "SELECT id FROM applications WHERE job_id = ? AND worker_id = ?",
            (job_id, g.user["id"])
        ).fetchone()
        if existing:
            flash("You have already submitted an application for this position.", "info")
            return redirect(url_for("job_details", job_id=job_id))

        try:
            db.execute(
                """INSERT INTO applications (job_id, worker_id, note, proposed_salary, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'Applied', ?, ?)""",
                (job_id, g.user["id"], note, proposed_salary, utcnow(), utcnow())
            )
            db.commit()

            # Notify employer
            add_notification(
                job["employer_id"],
                "New Candidate Application",
                f"{g.user['name']} applied for '{job['title']}'.",
                url_for("employer_dashboard")
            )

            flash("Your application has been submitted successfully! You can communicate and negotiate salary with the employer in Messages.", "success")
        except sqlite3.IntegrityError:
            flash("You have already applied for this job.", "info")

        return redirect(url_for("job_details", job_id=job_id))

    # -------------------------------------------------------------
    # Messaging & Salary Negotiation Routes
    # -------------------------------------------------------------
    @app.route("/messages")
    @login_required
    def conversations_list():
        db = get_db()
        user_id = g.user["id"]

        # Find all authorized counterparts connected by applications
        if g.user["role"] == "worker":
            partners = db.execute(
                """SELECT DISTINCT u.id, u.name, u.email, u.role, j.title AS job_title
                   FROM applications a
                   JOIN jobs j ON j.id = a.job_id
                   JOIN users u ON u.id = j.employer_id
                   WHERE a.worker_id = ?""",
                (user_id,)
            ).fetchall()
        elif g.user["role"] == "employer":
            partners = db.execute(
                """SELECT DISTINCT u.id, u.name, u.email, u.role, j.title AS job_title
                   FROM applications a
                   JOIN jobs j ON j.id = a.job_id
                   JOIN users u ON u.id = a.worker_id
                   WHERE j.employer_id = ?""",
                (user_id,)
            ).fetchall()
        else:
            # Admin can view all recent conversations
            partners = db.execute(
                """SELECT DISTINCT u.id, u.name, u.email, u.role, 'Admin Support' AS job_title
                   FROM users u
                   WHERE u.id != ? AND u.role IN ('worker', 'employer')
                   LIMIT 10""",
                (user_id,)
            ).fetchall()

        conversations = []
        for p in partners:
            last_msg = db.execute(
                """SELECT body, salary_proposal, created_at, sender_id
                   FROM messages
                   WHERE (sender_id = ? AND recipient_id = ?) OR (sender_id = ? AND recipient_id = ?)
                   ORDER BY created_at DESC LIMIT 1""",
                (user_id, p["id"], p["id"], user_id)
            ).fetchone()

            unread = db.execute(
                "SELECT COUNT(*) AS cnt FROM messages WHERE sender_id = ? AND recipient_id = ? AND is_read = 0",
                (p["id"], user_id)
            ).fetchone()["cnt"]

            conversations.append({
                "partner": p,
                "last_message": last_msg,
                "unread_count": unread
            })

        return render_template("messages.html", mode="list", conversations=conversations, other=None, messages=[])

    @app.route("/messages/<int:other_id>", methods=["GET", "POST"])
    @login_required
    def messages(other_id):
        db = get_db()
        user_id = g.user["id"]

        if other_id == user_id:
            abort(404)

        other = db.execute("SELECT * FROM users WHERE id = ?", (other_id,)).fetchone()
        if not other:
            abort(404)

        # Authorization: Must be connected via application (or admin)
        if g.user["role"] != "admin" and other["role"] != "admin":
            connected = db.execute(
                """SELECT 1 FROM applications a
                   JOIN jobs j ON j.id = a.job_id
                   WHERE (a.worker_id = ? AND j.employer_id = ?)
                      OR (a.worker_id = ? AND j.employer_id = ?)
                   LIMIT 1""",
                (user_id, other_id, other_id, user_id)
            ).fetchone()
            if not connected:
                flash("Direct messaging is restricted to workers and employers who share an active job application.", "error")
                abort(403)

        if request.method == "POST":
            body = request.form.get("body", "").strip()
            salary_proposal = request.form.get("salary_proposal", "").strip()

            if not body:
                flash("Message body cannot be empty.", "error")
            elif len(body) > 2000:
                flash("Message is too long (maximum 2,000 characters).", "error")
            else:
                db.execute(
                    """INSERT INTO messages (sender_id, recipient_id, body, salary_proposal, is_read, created_at)
                       VALUES (?, ?, ?, ?, 0, ?)""",
                    (user_id, other_id, body, salary_proposal[:100], utcnow())
                )
                db.commit()

                # Notify recipient
                add_notification(
                    other_id,
                    f"New Message from {g.user['name']}",
                    body[:80] + ("..." if len(body) > 80 else ""),
                    url_for("messages", other_id=user_id)
                )

                flash("Message sent.", "success")
                return redirect(url_for("messages", other_id=other_id))

        # Mark incoming messages as read
        db.execute(
            "UPDATE messages SET is_read = 1 WHERE sender_id = ? AND recipient_id = ?",
            (other_id, user_id)
        )
        db.commit()

        # Load conversation thread
        thread = db.execute(
            """SELECT m.*, u.name AS sender_name
               FROM messages m
               JOIN users u ON u.id = m.sender_id
               WHERE (m.sender_id = ? AND m.recipient_id = ?)
                  OR (m.sender_id = ? AND m.recipient_id = ?)
               ORDER BY m.created_at ASC""",
            (user_id, other_id, other_id, user_id)
        ).fetchall()

        # Fetch active negotiation & history between user and other_id
        active_negotiation = db.execute(
            """SELECT n.*, j.title AS job_title
               FROM negotiations n
               JOIN jobs j ON j.id = n.job_id
               WHERE (n.employer_id = ? AND n.worker_id = ?)
                  OR (n.employer_id = ? AND n.worker_id = ?)
               ORDER BY n.created_at DESC LIMIT 1""",
            (user_id, other_id, other_id, user_id)
        ).fetchone()

        negotiation_history = db.execute(
            """SELECT n.*, u.name AS sender_name
               FROM negotiations n
               JOIN users u ON u.id = n.sender_id
               WHERE (n.employer_id = ? AND n.worker_id = ?)
                  OR (n.employer_id = ? AND n.worker_id = ?)
               ORDER BY n.created_at DESC""",
            (user_id, other_id, other_id, user_id)
        ).fetchall()

        app_relation = db.execute(
            """SELECT a.id, a.job_id, a.status, j.title, j.salary_range,
                      COALESCE(NULLIF(j.company_name, ''), ep.company_or_household, e.name) AS company_name
               FROM applications a
               JOIN jobs j ON j.id = a.job_id
               JOIN users e ON e.id = j.employer_id
               LEFT JOIN employer_profiles ep ON ep.user_id = e.id
               WHERE (a.worker_id = ? AND j.employer_id = ?)
                  OR (a.worker_id = ? AND j.employer_id = ?)
               ORDER BY a.created_at DESC LIMIT 1""",
            (user_id, other_id, other_id, user_id)
        ).fetchone()

        return render_template(
            "messages.html",
            mode="chat",
            other=other,
            messages=thread,
            messages_json=[dict(m) for m in thread],
            conversations=[],
            active_negotiation=active_negotiation,
            negotiation_history=negotiation_history,
            app_relation=app_relation
        )

    # -------------------------------------------------------------
    # Two-Way Salary & Terms Negotiation Hub
    # -------------------------------------------------------------
    @app.route("/negotiate/<int:application_id>/propose", methods=["POST"])
    @login_required
    def propose_negotiation(application_id):
        db = get_db()
        app_record = db.execute(
            """SELECT a.*, j.title, j.employer_id, j.company_name,
                      w.id AS worker_id, w.name AS worker_name,
                      e.id AS employer_id, e.name AS employer_name
               FROM applications a
               JOIN jobs j ON j.id = a.job_id
               JOIN users w ON w.id = a.worker_id
               JOIN users e ON e.id = j.employer_id
               WHERE a.id = ?""",
            (application_id,)
        ).fetchone()

        if not app_record:
            abort(404)

        if g.user["id"] not in (app_record["worker_id"], app_record["employer_id"]):
            abort(403)

        salary_offer = request.form.get("salary_offer", "").strip()
        work_schedule = request.form.get("work_schedule", "").strip()
        joining_date = request.form.get("joining_date", "").strip()
        benefits_terms = request.form.get("benefits_terms", "").strip()
        notes = request.form.get("notes", "").strip()

        if not salary_offer:
            flash("Please specify the offered / expected compensation.", "error")
            other_id = app_record["employer_id"] if g.user["id"] == app_record["worker_id"] else app_record["worker_id"]
            return redirect(url_for("messages", other_id=other_id))

        # Mark any previous pending offer as Countered
        db.execute(
            "UPDATE negotiations SET status = 'Countered', updated_at = ? WHERE application_id = ? AND status = 'Pending'",
            (utcnow(), application_id)
        )

        # Insert new negotiation proposal
        db.execute(
            """INSERT INTO negotiations (
                   application_id, job_id, employer_id, worker_id, sender_id,
                   proposed_by_role, salary_offer, work_schedule, joining_date,
                   benefits_terms, notes, status, created_at, updated_at
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?)""",
            (
                application_id, app_record["job_id"], app_record["employer_id"],
                app_record["worker_id"], g.user["id"], g.user["role"],
                salary_offer[:100], work_schedule[:100], joining_date[:50],
                benefits_terms[:500], notes[:1000], utcnow(), utcnow()
            )
        )

        recipient_id = app_record["employer_id"] if g.user["id"] == app_record["worker_id"] else app_record["worker_id"]

        # Post offer summary to chat thread
        offer_msg = f"📋 Formal Terms Proposal: {salary_offer}"
        if work_schedule:
            offer_msg += f" • Schedule: {work_schedule}"
        if joining_date:
            offer_msg += f" • Joining: {joining_date}"
        if benefits_terms:
            offer_msg += f" • Benefits: {benefits_terms}"
        if notes:
            offer_msg += f"\nRemark: {notes}"

        db.execute(
            """INSERT INTO messages (sender_id, recipient_id, job_id, body, salary_proposal, is_read, created_at)
               VALUES (?, ?, ?, ?, ?, 0, ?)""",
            (g.user["id"], recipient_id, app_record["job_id"], offer_msg, salary_offer[:100], utcnow())
        )
        db.commit()

        # Notify recipient
        role_label = "Company" if g.user["role"] == "employer" else "Candidate"
        add_notification(
            recipient_id,
            f"New Compensation Offer from {g.user['name']}",
            f"{role_label} proposed {salary_offer} for '{app_record['title']}'. Review and respond.",
            url_for("messages", other_id=g.user["id"])
        )

        flash("Negotiation offer / counter-proposal submitted successfully.", "success")
        return redirect(url_for("messages", other_id=recipient_id))

    @app.route("/negotiate/<int:negotiation_id>/accept", methods=["POST"])
    @login_required
    def accept_negotiation(negotiation_id):
        db = get_db()
        n = db.execute(
            """SELECT n.*, j.title, w.name AS worker_name, e.name AS employer_name
               FROM negotiations n
               JOIN jobs j ON j.id = n.job_id
               JOIN users w ON w.id = n.worker_id
               JOIN users e ON e.id = n.employer_id
               WHERE n.id = ?""",
            (negotiation_id,)
        ).fetchone()

        if not n:
            abort(404)

        # Verification: Only the recipient of the offer can accept
        is_recipient = (n["proposed_by_role"] == "employer" and g.user["id"] == n["worker_id"]) or \
                       (n["proposed_by_role"] == "worker" and g.user["id"] == n["employer_id"])

        if not is_recipient and g.user["role"] != "admin":
            abort(403)

        if n["status"] != "Pending":
            flash("This offer has already been resolved.", "info")
            other_id = n["employer_id"] if g.user["id"] == n["worker_id"] else n["worker_id"]
            return redirect(url_for("messages", other_id=other_id))

        # Accept negotiation
        db.execute("UPDATE negotiations SET status = 'Accepted', updated_at = ? WHERE id = ?", (utcnow(), negotiation_id))

        # Update application to Accepted with the agreed salary
        db.execute(
            "UPDATE applications SET status = 'Accepted', proposed_salary = ?, updated_at = ? WHERE id = ?",
            (n["salary_offer"], utcnow(), n["application_id"])
        )

        other_id = n["employer_id"] if g.user["id"] == n["worker_id"] else n["worker_id"]

        # Insert celebratory message in chat
        congrats_msg = f"🤝 Formal Offer Accepted! Both parties agreed on compensation of {n['salary_offer']}. Official employment agreement has been generated."
        db.execute(
            """INSERT INTO messages (sender_id, recipient_id, job_id, body, salary_proposal, is_read, created_at)
               VALUES (?, ?, ?, ?, ?, 0, ?)""",
            (g.user["id"], other_id, n["job_id"], congrats_msg, n["salary_offer"], utcnow())
        )
        db.commit()

        # Notify both parties
        add_notification(
            n["sender_id"],
            "Offer Accepted!",
            f"{g.user['name']} accepted your terms for '{n['title']}' ({n['salary_offer']}).",
            url_for("view_agreement", negotiation_id=negotiation_id)
        )
        add_notification(
            g.user["id"],
            "Agreement Confirmed",
            f"You finalized terms for '{n['title']}' at {n['salary_offer']}.",
            url_for("view_agreement", negotiation_id=negotiation_id)
        )

        flash("Congratulations! You have agreed to the terms. An official employment agreement has been generated.", "success")
        return redirect(url_for("view_agreement", negotiation_id=negotiation_id))

    @app.route("/negotiate/<int:negotiation_id>/decline", methods=["POST"])
    @login_required
    def decline_negotiation(negotiation_id):
        db = get_db()
        n = db.execute("SELECT * FROM negotiations WHERE id = ?", (negotiation_id,)).fetchone()
        if not n:
            abort(404)

        is_recipient = (n["proposed_by_role"] == "employer" and g.user["id"] == n["worker_id"]) or \
                       (n["proposed_by_role"] == "worker" and g.user["id"] == n["employer_id"])

        if not is_recipient and g.user["role"] != "admin":
            abort(403)

        db.execute("UPDATE negotiations SET status = 'Declined', updated_at = ? WHERE id = ?", (utcnow(), negotiation_id))
        db.commit()

        other_id = n["employer_id"] if g.user["id"] == n["worker_id"] else n["worker_id"]
        add_notification(
            n["sender_id"],
            "Offer Declined",
            f"{g.user['name']} declined the offer of {n['salary_offer']}. You may submit a counter-offer.",
            url_for("messages", other_id=g.user["id"])
        )

        flash("Offer declined. You may submit a revised counter-offer or continue discussion in messages.", "info")
        return redirect(url_for("messages", other_id=other_id))

    @app.route("/negotiations/<int:negotiation_id>/agreement")
    @login_required
    def view_agreement(negotiation_id):
        db = get_db()
        n = db.execute(
            """SELECT n.*, a.note AS application_note,
                      j.title AS job_title, j.category, j.city AS job_city, j.description AS job_description,
                      COALESCE(NULLIF(j.company_name, ''), ep.company_or_household, e.name) AS company_name,
                      ep.company_type, ep.industry, ep.address AS company_address, ep.contact_person, ep.phone AS company_phone,
                      w.name AS worker_name, w.email AS worker_email, w.phone AS worker_phone,
                      wp.city AS worker_city, wp.skills AS worker_skills, wp.experience_years
               FROM negotiations n
               JOIN applications a ON a.id = n.application_id
               JOIN jobs j ON j.id = n.job_id
               JOIN users e ON e.id = n.employer_id
               LEFT JOIN employer_profiles ep ON ep.user_id = e.id
               JOIN users w ON w.id = n.worker_id
               LEFT JOIN worker_profiles wp ON wp.user_id = w.id
               WHERE n.id = ?""",
            (negotiation_id,)
        ).fetchone()

        if not n:
            abort(404)

        if g.user["id"] not in (n["employer_id"], n["worker_id"]) and g.user["role"] != "admin":
            abort(403)

        return render_template("agreement.html", agreement=n)

    # -------------------------------------------------------------
    # Administrator Dashboard & Document Reviews
    # -------------------------------------------------------------
    @app.route("/admin")
    @app.route("/admin/dashboard")
    @roles("admin")
    def admin_dashboard():
        db = get_db()
        stats = {
            "total_workers": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'worker'").fetchone()["cnt"],
            "total_employers": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'employer'").fetchone()["cnt"],
            "total_jobs": db.execute("SELECT COUNT(*) AS cnt FROM jobs").fetchone()["cnt"],
            "active_jobs": db.execute("SELECT COUNT(*) AS cnt FROM jobs WHERE status = 'open'").fetchone()["cnt"],
            "total_applications": db.execute("SELECT COUNT(*) AS cnt FROM applications").fetchone()["cnt"],
            "pending_documents": db.execute("SELECT COUNT(*) AS cnt FROM documents WHERE status = 'Pending'").fetchone()["cnt"],
            "completed_documents": db.execute("SELECT COUNT(*) AS cnt FROM documents WHERE status = 'Verified'").fetchone()["cnt"],
            "pending_kyc": db.execute("SELECT COUNT(*) AS cnt FROM video_appointments WHERE status = 'Requested'").fetchone()["cnt"],
        }

        # Users list
        users = db.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()

        # All jobs
        jobs = db.execute(
            """SELECT j.*, u.name AS employer_name
               FROM jobs j
               JOIN users u ON u.id = j.employer_id
               ORDER BY j.created_at DESC LIMIT 20"""
        ).fetchall()

        # Documents for manual review
        documents = db.execute(
            """SELECT d.*, u.name AS worker_name, u.email AS worker_email, r.name AS reviewer_name
               FROM documents d
               JOIN users u ON u.id = d.worker_id
               LEFT JOIN users r ON r.id = d.reviewed_by
               ORDER BY d.created_at DESC"""
        ).fetchall()

        # Video KYC appointments
        appointments = db.execute(
            """SELECT va.*, u.name AS worker_name, u.email AS worker_email, u.phone AS worker_phone
               FROM video_appointments va
               JOIN users u ON u.id = va.worker_id
               ORDER BY va.created_at DESC"""
        ).fetchall()

        return render_template(
            "admin_dashboard.html",
            stats=stats,
            users=users,
            jobs=jobs,
            documents=documents,
            appointments=appointments
        )

    @app.route("/admin/users/<int:user_id>/toggle-status", methods=["POST"])
    @roles("admin")
    def toggle_user_status(user_id):
        if user_id == g.user["id"]:
            flash("You cannot deactivate your own administrator account.", "error")
            return redirect(url_for("admin_dashboard"))

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            abort(404)

        new_status = 0 if user["is_active"] else 1
        db.execute("UPDATE users SET is_active = ? WHERE id = ?", (new_status, user_id))
        db.commit()

        status_text = "reactivated" if new_status == 1 else "deactivated"
        flash(f"User account '{user['name']}' has been {status_text}.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/document/<int:doc_id>")
    @app.route("/admin/documents/<int:doc_id>/view")
    @roles("admin")
    def admin_view_document(doc_id):
        """Administrator opens unencrypted document through authenticated route."""
        db = get_db()
        doc = db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not doc:
            abort(404)

        file_path = Path(app.config["UPLOAD_FOLDER"]) / doc["storage_filename"]
        if not file_path.exists():
            abort(404, description="Document file missing from server storage.")

        # Send unencrypted file for manual inspection
        return send_file(
            file_path,
            as_attachment=False,
            download_name=doc["original_filename"],
            mimetype=doc["mime_type"]
        )

    @app.route("/admin/documents/<int:doc_id>/review", methods=["GET", "POST"])
    @roles("admin")
    def review_document(doc_id):
        db = get_db()
        doc = db.execute(
            """SELECT d.*, u.name AS worker_name, u.email AS worker_email
               FROM documents d
               JOIN users u ON u.id = d.worker_id
               WHERE d.id = ?""",
            (doc_id,)
        ).fetchone()
        if not doc:
            abort(404)

        if request.method == "POST":
            new_status = request.form.get("status")
            review_note = request.form.get("review_note", "").strip()[:1000]

            if new_status not in Config.DOCUMENT_STATUSES:
                abort(400)

            db.execute(
                """UPDATE documents
                   SET status = ?, review_note = ?, reviewed_by = ?, reviewed_at = ?
                   WHERE id = ?""",
                (new_status, review_note, g.user["id"], utcnow(), doc_id)
            )
            db.commit()

            # Notify worker
            add_notification(
                doc["worker_id"],
                "Document Review Updated",
                f"Your document '{doc['document_type']}' status was updated to: {new_status}.",
                url_for("verification")
            )

            flash(f"Document status updated to '{new_status}'. Manual inspection saved.", "success")
            return redirect(url_for("admin_dashboard"))

        return render_template("document_review.html", doc=doc)

    @app.route("/admin/jobs/<int:job_id>/status", methods=["POST"])
    @roles("admin")
    def admin_job_status(job_id):
        db = get_db()
        job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not job:
            abort(404)

        new_status = request.form.get("status")
        if new_status not in ("open", "closed", "filled"):
            abort(400)

        db.execute("UPDATE jobs SET status = ? WHERE id = ?", (new_status, job_id))
        db.commit()
        flash(f"Moderation update: Job #{job_id} is now '{new_status}'.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/video-kyc/<int:appt_id>/status", methods=["POST"])
    @roles("admin")
    def review_video_kyc(appt_id):
        db = get_db()
        appt = db.execute("SELECT * FROM video_appointments WHERE id = ?", (appt_id,)).fetchone()
        if not appt:
            abort(404)

        new_status = request.form.get("status")
        admin_notes = request.form.get("admin_notes", "").strip()[:500]
        instructions = request.form.get("meeting_instructions", "").strip()[:500]

        if new_status not in Config.APPOINTMENT_STATUSES:
            abort(400)

        db.execute(
            """UPDATE video_appointments
               SET status = ?, admin_notes = ?, meeting_instructions = ?, reviewed_by = ?, reviewed_at = ?
               WHERE id = ?""",
            (new_status, admin_notes, instructions, g.user["id"], utcnow(), appt_id)
        )
        db.commit()

        # Notify worker
        add_notification(
            appt["worker_id"],
            "Video KYC Appointment Update",
            f"Your Video KYC appointment has been marked as '{new_status}'.",
            url_for("video_kyc")
        )

        flash(f"Video appointment #{appt_id} updated to '{new_status}'.", "success")
        return redirect(url_for("admin_dashboard"))

    # -------------------------------------------------------------
    # Notifications Center
    # -------------------------------------------------------------
    @app.route("/notifications")
    @login_required
    def notifications():
        db = get_db()
        notifs = db.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC",
            (g.user["id"],)
        ).fetchall()
        return render_template("notifications.html", notifications=notifs)

    @app.route("/notifications/read-all", methods=["POST"])
    @login_required
    def mark_all_notifications_read():
        db = get_db()
        db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (g.user["id"],))
        db.commit()
        flash("All notifications marked as read.", "info")
        return redirect(url_for("notifications"))

    @app.route("/notifications/<int:notif_id>/read")
    @login_required
    def read_notification(notif_id):
        db = get_db()
        notif = db.execute("SELECT * FROM notifications WHERE id = ? AND user_id = ?", (notif_id, g.user["id"])).fetchone()
        if not notif:
            abort(404)
        db.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notif_id,))
        db.commit()
        if notif["link"]:
            return redirect(notif["link"])
        return redirect(url_for("notifications"))

    # =============================================================
    # REST API ENDPOINTS
    # =============================================================
    @app.route("/api/status")
    def api_status():
        return jsonify({
            "status": "online",
            "app": "HelperHub REST API",
            "timestamp": utcnow(),
            "roles": list(Config.ROLES),
            "categories": Config.JOB_CATEGORIES,
            "schedules": Config.WORK_SCHEDULES
        })

    @app.route("/api/auth/me")
    def api_auth_me():
        if not g.user:
            return jsonify({"authenticated": False, "user": None})
        user_data = {
            "id": g.user["id"],
            "name": g.user["name"],
            "email": g.user["email"],
            "role": g.user["role"],
            "phone": g.user["phone"]
        }
        return jsonify({"authenticated": True, "user": user_data})

    @app.route("/api/auth/login", methods=["POST"])
    def api_auth_login():
        data = request.get_json(silent=True) or request.form
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""

        if not email or not password:
            return jsonify({"success": False, "error": "Email and password are required"}), 400

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            return jsonify({"success": False, "error": "Invalid email or password"}), 401

        if not user["is_active"]:
            return jsonify({"success": False, "error": "Account deactivated by administrator"}), 403

        session.clear()
        session["user_id"] = user["id"]
        session["csrf_token"] = secrets.token_hex(32)

        return jsonify({
            "success": True,
            "user": {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
                "role": user["role"],
                "phone": user["phone"]
            }
        })

    @app.route("/api/auth/logout", methods=["POST"])
    def api_auth_logout():
        session.clear()
        return jsonify({"success": True, "message": "Signed out successfully"})

    @app.route("/api/auth/register", methods=["POST"])
    def api_auth_register():
        data = request.get_json(silent=True) or request.form
        name = (data.get("name") or "").strip()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        role = (data.get("role") or "worker").strip().lower()
        phone = (data.get("phone") or "").strip()

        if not name or not email or not password:
            return jsonify({"success": False, "error": "Name, email, and password are required"}), 400

        if not re.fullmatch(r"[A-Za-z\s]+", name):
            return jsonify({"success": False, "error": "Full name cannot contain special symbols or digits. Only letters and spaces are allowed"}), 400

        if not phone or not re.fullmatch(r"\d{10}", phone):
            return jsonify({"success": False, "error": "Mobile number must be exactly 10 digits and contain only numbers"}), 400

        if role not in Config.ROLES:
            return jsonify({"success": False, "error": "Invalid role"}), 400

        db = get_db()
        existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return jsonify({"success": False, "error": "An account with this email already exists"}), 409

        pw_hash = generate_password_hash(password)
        cur = db.execute(
            "INSERT INTO users (name, email, password_hash, role, phone, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            (name, email, pw_hash, role, phone, utcnow())
        )
        user_id = cur.lastrowid

        if role == "worker":
            db.execute(
                "INSERT INTO worker_profiles (user_id, phone, updated_at) VALUES (?, ?, ?)",
                (user_id, phone, utcnow())
            )
        elif role == "employer":
            db.execute(
                "INSERT INTO employer_profiles (user_id, contact_person, phone, updated_at) VALUES (?, ?, ?, ?)",
                (user_id, name, phone, utcnow())
            )
        db.commit()

        session.clear()
        session["user_id"] = user_id
        session["csrf_token"] = secrets.token_hex(32)

        return jsonify({
            "success": True,
            "user": {
                "id": user_id,
                "name": name,
                "email": email,
                "role": role,
                "phone": phone
            }
        }), 201

    @app.route("/api/jobs")
    def api_jobs():
        db = get_db()
        query = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        city = request.args.get("city", "").strip()
        schedule = request.args.get("schedule", "").strip()
        sort_by = request.args.get("sort", "newest")

        sql = """SELECT j.*, u.name AS employer_name, ep.company_type, ep.industry, ep.website
                 FROM jobs j
                 JOIN users u ON u.id = j.employer_id
                 LEFT JOIN employer_profiles ep ON ep.user_id = u.id
                 WHERE j.status = 'open'"""
        params = []

        if query:
            sql += " AND (j.title LIKE ? OR j.city LIKE ? OR j.description LIKE ? OR j.required_skills LIKE ? OR j.company_name LIKE ?)"
            wildcard = f"%{query}%"
            params.extend([wildcard, wildcard, wildcard, wildcard, wildcard])

        if category:
            sql += " AND j.category = ?"
            params.append(category)

        if city:
            sql += " AND j.city LIKE ?"
            params.append(f"%{city}%")

        if schedule:
            sql += " AND j.work_schedule = ?"
            params.append(schedule)

        if sort_by == "oldest":
            sql += " ORDER BY j.created_at ASC"
        else:
            sql += " ORDER BY j.created_at DESC"

        job_rows = [dict(r) for r in db.execute(sql, params).fetchall()]
        return jsonify({"jobs": job_rows})

    @app.route("/api/jobs/<int:job_id>")
    def api_job_detail(job_id):
        db = get_db()
        job = db.execute(
            """SELECT j.*, u.name AS employer_name, u.email AS employer_email, ep.about AS employer_about,
                      ep.company_type, ep.industry, ep.website, ep.address AS employer_address, ep.benefits_offered
               FROM jobs j
               JOIN users u ON u.id = j.employer_id
               LEFT JOIN employer_profiles ep ON ep.user_id = u.id
               WHERE j.id = ?""",
            (job_id,)
        ).fetchone()

        if not job:
            return jsonify({"error": "Job not found"}), 404

        user_app = None
        if g.user and g.user["role"] == "worker":
            row = db.execute("SELECT * FROM applications WHERE job_id = ? AND worker_id = ?", (job_id, g.user["id"])).fetchone()
            if row:
                user_app = dict(row)

        return jsonify({"job": dict(job), "user_application": user_app})

    @app.route("/api/jobs", methods=["POST"])
    @roles("employer")
    def api_create_job():
        data = request.get_json(silent=True) or request.form
        title = (data.get("title") or "").strip()
        if not title:
            return jsonify({"success": False, "error": "Job title is required"}), 400

        company_name = (data.get("company_name") or "").strip()
        category = (data.get("category") or "Other").strip()
        city = (data.get("city") or "Mumbai").strip()
        salary_range = (data.get("salary_range") or "").strip()
        work_schedule = (data.get("work_schedule") or "Full-time").strip()
        experience_required = (data.get("experience_required") or "").strip()
        required_skills = (data.get("required_skills") or "").strip()
        deadline = (data.get("deadline") or "").strip()
        description = (data.get("description") or "").strip()

        db = get_db()
        cur = db.execute(
            """INSERT INTO jobs (employer_id, company_name, title, category, city, description, required_skills, salary_range, work_schedule, experience_required, deadline, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)""",
            (g.user["id"], company_name, title, category, city, description, required_skills, salary_range, work_schedule, experience_required, deadline, utcnow())
        )
        db.commit()
        return jsonify({"success": True, "job_id": cur.lastrowid}), 201

    @app.route("/api/jobs/<int:job_id>/apply", methods=["POST"])
    @roles("worker")
    def api_apply_job(job_id):
        db = get_db()
        job = db.execute("SELECT * FROM jobs WHERE id = ? AND status = 'open'", (job_id,)).fetchone()
        if not job:
            return jsonify({"success": False, "error": "Job is no longer open"}), 404

        data = request.get_json(silent=True) or request.form
        proposed_salary = (data.get("proposed_salary") or "").strip()
        note = (data.get("note") or "").strip()

        existing = db.execute("SELECT id FROM applications WHERE job_id = ? AND worker_id = ?", (job_id, g.user["id"])).fetchone()
        if existing:
            return jsonify({"success": False, "error": "Already applied for this position"}), 409

        cur = db.execute(
            """INSERT INTO applications (job_id, worker_id, proposed_salary, note, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, 'Applied', ?, ?)""",
            (job_id, g.user["id"], proposed_salary, note, utcnow(), utcnow())
        )
        db.commit()

        add_notification(
            job["employer_id"],
            "New Candidate Application",
            f"{g.user['name']} applied for '{job['title']}'.",
            url_for("employer_dashboard")
        )

        return jsonify({"success": True, "application_id": cur.lastrowid}), 201

    @app.route("/api/applications")
    @login_required
    def api_applications():
        db = get_db()
        if g.user["role"] == "worker":
            rows = db.execute(
                """SELECT a.*, j.title, j.city, j.salary_range, j.category, j.company_name, u.name AS employer_name
                   FROM applications a
                   JOIN jobs j ON j.id = a.job_id
                   JOIN users u ON u.id = j.employer_id
                   WHERE a.worker_id = ?
                   ORDER BY a.created_at DESC""",
                (g.user["id"],)
            ).fetchall()
            return jsonify({"applications": [dict(r) for r in rows]})
        else:
            rows = db.execute(
                """SELECT a.*, j.title AS job_title, w.name AS worker_name, w.email AS worker_email, w.phone AS worker_phone,
                          p.city AS worker_city, p.skills AS worker_skills, p.experience_years
                   FROM applications a
                   JOIN jobs j ON j.id = a.job_id
                   JOIN users w ON w.id = a.worker_id
                   LEFT JOIN worker_profiles p ON p.user_id = w.id
                   WHERE j.employer_id = ?
                   ORDER BY a.created_at DESC""",
                (g.user["id"],)
            ).fetchall()
            return jsonify({"applications": [dict(r) for r in rows]})

    @app.route("/api/negotiations/<int:app_id>")
    @login_required
    def api_negotiation_info(app_id):
        db = get_db()
        app_record = db.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        if not app_record:
            return jsonify({"error": "Application not found"}), 404

        history = [dict(r) for r in db.execute("SELECT * FROM negotiations WHERE application_id = ? ORDER BY id ASC", (app_id,)).fetchall()]
        active = None
        for h in reversed(history):
            if h["status"] in ("Pending", "Accepted"):
                active = h
                break

        return jsonify({
            "application_id": app_id,
            "active_negotiation": active,
            "history": history,
            "negotiations": history
        })

    @app.route("/api/negotiations/<int:app_id>/propose", methods=["POST"])
    @login_required
    def api_propose_negotiation(app_id):
        db = get_db()
        app_record = db.execute(
            """SELECT a.*, j.employer_id, j.title
               FROM applications a
               JOIN jobs j ON j.id = a.job_id
               WHERE a.id = ?""",
            (app_id,)
        ).fetchone()

        if not app_record:
            return jsonify({"success": False, "error": "Application not found"}), 404

        if g.user["id"] not in (app_record["worker_id"], app_record["employer_id"]):
            return jsonify({"success": False, "error": "Unauthorized"}), 403

        data = request.get_json(silent=True) or request.form
        salary_offer = (data.get("salary_offer") or data.get("proposed_salary") or "").strip()
        work_schedule = (data.get("work_schedule") or data.get("proposed_schedule") or "").strip()
        joining_date = (data.get("joining_date") or data.get("start_date") or "").strip()
        benefits_terms = (data.get("benefits_terms") or data.get("proposed_benefits") or "").strip()
        notes = (data.get("notes") or data.get("note") or "").strip()

        if not salary_offer:
            return jsonify({"success": False, "error": "Salary offer is required"}), 400

        # Mark previous pending offers as Countered
        db.execute(
            "UPDATE negotiations SET status = 'Countered', updated_at = ? WHERE application_id = ? AND status = 'Pending'",
            (utcnow(), app_id)
        )

        cur = db.execute(
            """INSERT INTO negotiations (
                   application_id, job_id, employer_id, worker_id, sender_id,
                   proposed_by_role, salary_offer, work_schedule, joining_date,
                   benefits_terms, notes, status, created_at, updated_at
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?)""",
            (
                app_id, app_record["job_id"], app_record["employer_id"],
                app_record["worker_id"], g.user["id"], g.user["role"],
                salary_offer, work_schedule, joining_date, benefits_terms, notes,
                utcnow(), utcnow()
            )
        )
        db.commit()

        recipient_id = app_record["employer_id"] if g.user["id"] == app_record["worker_id"] else app_record["worker_id"]
        add_notification(
            recipient_id,
            "Terms Proposal Received",
            f"{g.user['name']} proposed terms ({salary_offer}) for '{app_record['title']}'.",
            url_for("messages", other_id=g.user["id"])
        )

        return jsonify({"success": True, "negotiation_id": cur.lastrowid}), 201

    @app.route("/api/negotiations/<int:negotiation_id>/accept", methods=["POST"])
    @login_required
    def api_accept_negotiation(negotiation_id):
        db = get_db()
        n = db.execute(
            """SELECT n.*, j.title, w.name AS worker_name, e.name AS employer_name
               FROM negotiations n
               JOIN jobs j ON j.id = n.job_id
               JOIN users w ON w.id = n.worker_id
               JOIN users e ON e.id = n.employer_id
               WHERE n.id = ?""",
            (negotiation_id,)
        ).fetchone()

        if not n:
            return jsonify({"success": False, "error": "Negotiation not found"}), 404

        is_recipient = (n["proposed_by_role"] == "employer" and g.user["id"] == n["worker_id"]) or \
                       (n["proposed_by_role"] == "worker" and g.user["id"] == n["employer_id"])

        if not is_recipient and g.user["role"] != "admin":
            return jsonify({"success": False, "error": "Unauthorized"}), 403

        if n["status"] != "Pending":
            return jsonify({"success": False, "error": "Offer already resolved"}), 400

        db.execute("UPDATE negotiations SET status = 'Accepted', updated_at = ? WHERE id = ?", (utcnow(), negotiation_id))
        db.execute(
            "UPDATE applications SET status = 'Accepted', proposed_salary = ?, updated_at = ? WHERE id = ?",
            (n["salary_offer"], utcnow(), n["application_id"])
        )
        db.commit()

        return jsonify({"success": True, "message": "Offer accepted successfully", "negotiation_id": negotiation_id})

    @app.route("/api/negotiations/<int:negotiation_id>/agreement")
    @login_required
    def api_get_agreement(negotiation_id):
        db = get_db()
        n = db.execute(
            """SELECT n.*, a.note AS application_note,
                      j.title AS job_title, j.category, j.city AS job_city, j.description AS job_description,
                      COALESCE(NULLIF(j.company_name, ''), ep.company_or_household, e.name) AS company_name,
                      ep.company_type, ep.industry, ep.address AS company_address, ep.contact_person, ep.phone AS company_phone,
                      w.name AS worker_name, w.email AS worker_email, w.phone AS worker_phone,
                      wp.city AS worker_city, wp.skills AS worker_skills, wp.experience_years
               FROM negotiations n
               JOIN applications a ON a.id = n.application_id
               JOIN jobs j ON j.id = n.job_id
               JOIN users e ON e.id = n.employer_id
               LEFT JOIN employer_profiles ep ON ep.user_id = e.id
               JOIN users w ON w.id = n.worker_id
               LEFT JOIN worker_profiles wp ON wp.user_id = w.id
               WHERE n.id = ?""",
            (negotiation_id,)
        ).fetchone()

        if not n:
            return jsonify({"error": "Agreement not found"}), 404

        if g.user["id"] not in (n["employer_id"], n["worker_id"]) and g.user["role"] != "admin":
            return jsonify({"error": "Unauthorized"}), 403

        return jsonify({"agreement": dict(n)})

    @app.route("/api/profile", methods=["GET", "POST", "PUT"])
    @login_required
    def api_profile():
        db = get_db()
        if request.method in ("POST", "PUT"):
            data = request.get_json(silent=True) or request.form
            name = (data.get("name") or g.user["name"]).strip()
            phone = (data.get("phone") or g.user["phone"]).strip()

            if name and not re.fullmatch(r"[A-Za-z\s]+", name):
                return jsonify({"success": False, "error": "Name cannot contain special symbols or digits. Only letters and spaces are allowed"}), 400
            if phone and not re.fullmatch(r"\d{10}", phone):
                return jsonify({"success": False, "error": "Mobile number must be exactly 10 digits and contain only numbers"}), 400

            db.execute("UPDATE users SET name = ?, phone = ? WHERE id = ?", (name, phone, g.user["id"]))

            if g.user["role"] == "worker":
                city = (data.get("city") or "").strip()
                skills = (data.get("skills") or "").strip()
                try:
                    experience_years = int(data.get("experience_years", 0))
                except (ValueError, TypeError):
                    experience_years = 0
                preferred_job_type = (data.get("preferred_job_type") or "Full-time (Live-out)").strip()
                expected_salary = (data.get("expected_salary") or "").strip()
                bio = (data.get("bio") or "").strip()

                existing = db.execute("SELECT user_id FROM worker_profiles WHERE user_id = ?", (g.user["id"],)).fetchone()
                if existing:
                    db.execute(
                        """UPDATE worker_profiles SET phone = ?, city = ?, skills = ?, experience_years = ?,
                                  preferred_job_type = ?, expected_salary = ?, bio = ?, updated_at = ?
                           WHERE user_id = ?""",
                        (phone, city, skills, experience_years, preferred_job_type, expected_salary, bio, utcnow(), g.user["id"])
                    )
                else:
                    db.execute(
                        """INSERT INTO worker_profiles (user_id, phone, city, skills, experience_years, preferred_job_type, expected_salary, bio, updated_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (g.user["id"], phone, city, skills, experience_years, preferred_job_type, expected_salary, bio, utcnow())
                    )
            elif g.user["role"] == "employer":
                company_or_household = (data.get("company_or_household") or "").strip()
                company_type = (data.get("company_type") or "Company / Business").strip()
                industry = (data.get("industry") or "Domestic Staffing & Facility Services").strip()
                website = (data.get("website") or "").strip()
                contact_person = (data.get("contact_person") or name).strip()
                city = (data.get("city") or "").strip()
                address = (data.get("address") or "").strip()
                about = (data.get("about") or "").strip()
                benefits_offered = (data.get("benefits_offered") or "").strip()

                existing = db.execute("SELECT user_id FROM employer_profiles WHERE user_id = ?", (g.user["id"],)).fetchone()
                if existing:
                    db.execute(
                        """UPDATE employer_profiles SET company_or_household = ?, company_type = ?, industry = ?,
                                  website = ?, contact_person = ?, phone = ?, city = ?, address = ?, about = ?,
                                  benefits_offered = ?, updated_at = ?
                           WHERE user_id = ?""",
                        (company_or_household, company_type, industry, website, contact_person, phone, city, address, about, benefits_offered, utcnow(), g.user["id"])
                    )
                else:
                    db.execute(
                        """INSERT INTO employer_profiles (user_id, company_or_household, company_type, industry, website, contact_person, phone, city, address, about, benefits_offered, updated_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (g.user["id"], company_or_household, company_type, industry, website, contact_person, phone, city, address, about, benefits_offered, utcnow())
                    )

            db.commit()

        # Fetch fresh profile from helper.db
        user_row = db.execute("SELECT id, name, email, role, phone, created_at FROM users WHERE id = ?", (g.user["id"],)).fetchone()
        profile_data = {}
        if g.user["role"] == "worker":
            p = db.execute("SELECT * FROM worker_profiles WHERE user_id = ?", (g.user["id"],)).fetchone()
            if p:
                profile_data = dict(p)
        elif g.user["role"] == "employer":
            p = db.execute("SELECT * FROM employer_profiles WHERE user_id = ?", (g.user["id"],)).fetchone()
            if p:
                profile_data = dict(p)

        return jsonify({
            "success": True,
            "user": dict(user_row) if user_row else None,
            "profile": profile_data
        })

    @app.route("/api/applications/<int:app_id>/status", methods=["POST"])
    @roles("employer", "admin")
    def api_update_application_status(app_id):
        db = get_db()
        app_record = db.execute(
            """SELECT a.*, j.title, j.employer_id, w.name AS worker_name
               FROM applications a
               JOIN jobs j ON j.id = a.job_id
               JOIN users w ON w.id = a.worker_id
               WHERE a.id = ?""",
            (app_id,)
        ).fetchone()

        if not app_record:
            return jsonify({"success": False, "error": "Application not found"}), 404

        if g.user["role"] != "admin" and app_record["employer_id"] != g.user["id"]:
            return jsonify({"success": False, "error": "Unauthorized"}), 403

        data = request.get_json(silent=True) or request.form
        new_status = (data.get("status") or "").strip()
        if new_status not in Config.APPLICATION_STATUSES:
            return jsonify({"success": False, "error": f"Invalid status. Allowed: {Config.APPLICATION_STATUSES}"}), 400

        db.execute("UPDATE applications SET status = ?, updated_at = ? WHERE id = ?", (new_status, utcnow(), app_id))
        db.commit()

        add_notification(
            app_record["worker_id"],
            "Application Status Update",
            f"Your application status for '{app_record['title']}' changed to '{new_status}'.",
            url_for("applications")
        )

        return jsonify({"success": True, "application_id": app_id, "status": new_status})

    @app.route("/api/negotiations/<int:negotiation_id>/decline", methods=["POST"])
    @login_required
    def api_decline_negotiation(negotiation_id):
        db = get_db()
        n = db.execute(
            """SELECT n.*, j.title, w.name AS worker_name, e.name AS employer_name
               FROM negotiations n
               JOIN jobs j ON j.id = n.job_id
               JOIN users w ON w.id = n.worker_id
               JOIN users e ON e.id = n.employer_id
               WHERE n.id = ?""",
            (negotiation_id,)
        ).fetchone()

        if not n:
            return jsonify({"success": False, "error": "Negotiation not found"}), 404

        is_recipient = (n["proposed_by_role"] == "employer" and g.user["id"] == n["worker_id"]) or \
                       (n["proposed_by_role"] == "worker" and g.user["id"] == n["employer_id"])

        if not is_recipient and g.user["role"] != "admin":
            return jsonify({"success": False, "error": "Unauthorized"}), 403

        if n["status"] != "Pending":
            return jsonify({"success": False, "error": "Offer already resolved"}), 400

        db.execute("UPDATE negotiations SET status = 'Declined', updated_at = ? WHERE id = ?", (utcnow(), negotiation_id))
        db.commit()

        other_id = n["employer_id"] if g.user["id"] == n["worker_id"] else n["worker_id"]
        add_notification(
            other_id,
            "Offer Declined",
            f"{g.user['name']} declined the offer terms for '{n['title']}'.",
            url_for("messages", other_id=g.user["id"])
        )

        return jsonify({"success": True, "negotiation_id": negotiation_id, "status": "Declined"})

    @app.route("/api/jobs/<int:job_id>", methods=["PUT"])
    @roles("employer", "admin")
    def api_update_job(job_id):
        db = get_db()
        job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not job:
            return jsonify({"success": False, "error": "Job not found"}), 404

        if g.user["role"] != "admin" and job["employer_id"] != g.user["id"]:
            return jsonify({"success": False, "error": "Unauthorized"}), 403

        data = request.get_json(silent=True) or request.form
        title = (data.get("title") or job["title"]).strip()
        company_name = (data.get("company_name") or job["company_name"]).strip()
        category = (data.get("category") or job["category"]).strip()
        city = (data.get("city") or job["city"]).strip()
        salary_range = (data.get("salary_range") or job["salary_range"]).strip()
        work_schedule = (data.get("work_schedule") or job["work_schedule"]).strip()
        experience_required = (data.get("experience_required") or job["experience_required"]).strip()
        required_skills = (data.get("required_skills") or job["required_skills"]).strip()
        deadline = (data.get("deadline") or job["deadline"]).strip()
        description = (data.get("description") or job["description"]).strip()

        db.execute(
            """UPDATE jobs SET title = ?, company_name = ?, category = ?, city = ?, salary_range = ?,
                      work_schedule = ?, experience_required = ?, required_skills = ?, deadline = ?,
                      description = ?
               WHERE id = ?""",
            (title, company_name, category, city, salary_range, work_schedule, experience_required, required_skills, deadline, description, job_id)
        )
        db.commit()

        updated_job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return jsonify({"success": True, "job": dict(updated_job)})

    @app.route("/api/jobs/<int:job_id>/status", methods=["POST"])
    @roles("employer", "admin")
    def api_toggle_job_status(job_id):
        db = get_db()
        job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not job:
            return jsonify({"success": False, "error": "Job not found"}), 404

        if g.user["role"] != "admin" and job["employer_id"] != g.user["id"]:
            return jsonify({"success": False, "error": "Unauthorized"}), 403

        data = request.get_json(silent=True) or request.form
        new_status = data.get("status")
        if not new_status:
            new_status = "closed" if job["status"] == "open" else "open"

        if new_status not in ("open", "closed", "filled"):
            return jsonify({"success": False, "error": "Invalid status"}), 400

        db.execute("UPDATE jobs SET status = ? WHERE id = ?", (new_status, job_id))
        db.commit()
        return jsonify({"success": True, "job_id": job_id, "status": new_status})

    @app.route("/api/messages", methods=["GET", "POST"])
    @login_required
    def api_messages():
        db = get_db()
        if request.method == "POST":
            data = request.get_json(silent=True) or request.form
            recipient_id = data.get("recipient_id") or data.get("other_id")
            body = (data.get("body") or data.get("message") or "").strip()
            salary_proposal = (data.get("salary_proposal") or "").strip()
            job_id = data.get("job_id")

            if not recipient_id or not body:
                return jsonify({"success": False, "error": "Recipient and message body are required"}), 400

            try:
                recipient_id = int(recipient_id)
            except (ValueError, TypeError):
                return jsonify({"success": False, "error": "Invalid recipient ID"}), 400

            recipient = db.execute("SELECT id, name FROM users WHERE id = ?", (recipient_id,)).fetchone()
            if not recipient:
                return jsonify({"success": False, "error": "Recipient not found"}), 404

            now = utcnow()
            cur = db.execute(
                """INSERT INTO messages (sender_id, recipient_id, job_id, body, salary_proposal, is_read, created_at)
                   VALUES (?, ?, ?, ?, ?, 0, ?)""",
                (g.user["id"], recipient_id, job_id, body, salary_proposal, now)
            )
            db.commit()

            add_notification(
                recipient_id,
                "New Message",
                f"{g.user['name']} sent you a message.",
                url_for("messages", other_id=g.user["id"])
            )

            return jsonify({
                "success": True,
                "message_id": cur.lastrowid,
                "message": {
                    "id": cur.lastrowid,
                    "sender_id": g.user["id"],
                    "recipient_id": recipient_id,
                    "job_id": job_id,
                    "body": body,
                    "salary_proposal": salary_proposal,
                    "is_read": 0,
                    "created_at": now,
                    "sender_name": g.user["name"]
                }
            }), 201

        # GET messages
        other_id = request.args.get("other_id")
        if other_id:
            try:
                other_id = int(other_id)
            except (ValueError, TypeError):
                return jsonify({"error": "Invalid other_id"}), 400

            # Mark unread messages from other user as read
            db.execute(
                "UPDATE messages SET is_read = 1 WHERE recipient_id = ? AND sender_id = ?",
                (g.user["id"], other_id)
            )
            db.commit()

            rows = db.execute(
                """SELECT m.*, s.name AS sender_name, r.name AS recipient_name
                   FROM messages m
                   JOIN users s ON s.id = m.sender_id
                   JOIN users r ON r.id = m.recipient_id
                   WHERE (m.sender_id = ? AND m.recipient_id = ?)
                      OR (m.sender_id = ? AND m.recipient_id = ?)
                   ORDER BY m.created_at ASC""",
                (g.user["id"], other_id, other_id, g.user["id"])
            ).fetchall()
            return jsonify({"messages": [dict(r) for r in rows]})
        else:
            # Return active conversation partners
            rows = db.execute(
                """SELECT DISTINCT
                       CASE WHEN m.sender_id = ? THEN m.recipient_id ELSE m.sender_id END AS contact_id,
                       u.name AS contact_name, u.email AS contact_email, u.role AS contact_role,
                       MAX(m.created_at) AS last_activity,
                       SUM(CASE WHEN m.recipient_id = ? AND m.is_read = 0 THEN 1 ELSE 0 END) AS unread_count
                   FROM messages m
                   JOIN users u ON u.id = CASE WHEN m.sender_id = ? THEN m.recipient_id ELSE m.sender_id END
                   WHERE m.sender_id = ? OR m.recipient_id = ?
                   GROUP BY contact_id
                   ORDER BY last_activity DESC""",
                (g.user["id"], g.user["id"], g.user["id"], g.user["id"], g.user["id"])
            ).fetchall()
            return jsonify({"conversations": [dict(r) for r in rows]})

    @app.route("/api/notifications")
    @login_required
    def api_notifications():
        db = get_db()
        rows = db.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
            (g.user["id"],)
        ).fetchall()
        return jsonify({"notifications": [dict(r) for r in rows]})

    @app.route("/api/notifications/<int:notif_id>/read", methods=["POST"])
    @login_required
    def api_mark_notification_read(notif_id):
        db = get_db()
        db.execute("UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?", (notif_id, g.user["id"]))
        db.commit()
        return jsonify({"success": True, "notification_id": notif_id})

    @app.route("/api/notifications/mark-all-read", methods=["POST"])
    @login_required
    def api_mark_all_notifications_read():
        db = get_db()
        db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (g.user["id"],))
        db.commit()
        return jsonify({"success": True})

    # -------------------------------------------------------------
    # Error Handlers
    # -------------------------------------------------------------
    @app.errorhandler(400)
    def bad_request_error(e):
        return render_template("error.html", code=400, title="Bad Request", message=str(getattr(e, "description", "The request could not be processed."))), 400

    @app.errorhandler(403)
    def forbidden_error(e):
        return render_template("error.html", code=403, title="Access Forbidden", message="You do not have permission to view this page or perform this action."), 403

    @app.errorhandler(404)
    def not_found_error(e):
        return render_template("error.html", code=404, title="Page Not Found", message="The requested resource or page could not be found."), 404

    @app.errorhandler(500)
    def internal_error(e):
        app.logger.error(f"Internal Server Error: {e}", exc_info=True)
        msg = f"A server error occurred: {getattr(e, 'description', str(e))}"
        try:
            return render_template("error.html", code=500, title="Internal Server Error", message=msg), 500
        except Exception:
            return f"<h1>500 Internal Server Error</h1><p>{msg}</p>", 500

    return app

# Main entrypoint
app = create_app()

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "True").lower() in ("true", "1")
    app.run(host="127.0.0.1", port=port, debug=debug_mode)