"""
HelperHub Standalone Test Suite (Standard Library unittest)
Can be executed with: python run_tests.py
Does not require external pytest dependency.
"""
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from app import create_app
from database import init_db, get_db
from config import TestConfig

class HelperHubTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.test_db = Path(self.temp_dir) / "test.sqlite3"
        self.test_uploads = Path(self.temp_dir) / "uploads"
        self.test_uploads.mkdir(parents=True, exist_ok=True)

        class CustomConfig(TestConfig):
            DATABASE_PATH = self.test_db
            UPLOAD_FOLDER = self.test_uploads
            TESTING = True
            WTF_CSRF_ENABLED = False

        self.app = create_app(CustomConfig)
        self.client = self.app.test_client()

        with self.app.app_context():
            init_db(self.test_db)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def login(self, email, password):
        return self.client.post("/login", data={"email": email, "password": password}, follow_redirects=True)

    # 1. Application starts successfully
    def test_01_app_starts(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"HelperHub", res.data)

    # 2. Database initializes successfully
    def test_02_database_initializes(self):
        with self.app.app_context():
            db = get_db(self.test_db)
            admin = db.execute("SELECT * FROM users WHERE email = 'admin@example.test'").fetchone()
            self.assertIsNotNone(admin)
            self.assertEqual(admin["role"], "admin")

    # 3. Worker registration works
    def test_03_worker_registration(self):
        res = self.client.post("/register", data={
            "name": "Sunita Patil",
            "email": "sunita@example.test",
            "role": "worker",
            "phone": "9800011111",
            "password": "Password123!",
            "confirm_password": "Password123!"
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Sunita Patil", res.data)

    # 4. Employer registration works
    def test_04_employer_registration(self):
        res = self.client.post("/register", data={
            "name": "Karan Malhotra",
            "email": "karan@example.test",
            "role": "employer",
            "phone": "9800022222",
            "password": "Password123!",
            "confirm_password": "Password123!"
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Karan Malhotra", res.data)

    # 5. Login and logout work
    def test_05_login_logout(self):
        res = self.login("worker@example.test", "DemoWorker123!")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Ramesh Sharma", res.data)

        res_logout = self.client.post("/logout", follow_redirects=True)
        self.assertEqual(res_logout.status_code, 200)
        self.assertIn(b"signed out", res_logout.data.lower())

    # 6. Invalid login handled correctly
    def test_06_invalid_login(self):
        res = self.login("worker@example.test", "WrongPassword123!")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Invalid email or password", res.data)

    # 7. Role restrictions work
    def test_07_role_restrictions(self):
        self.login("worker@example.test", "DemoWorker123!")
        res = self.client.get("/jobs/new")
        self.assertEqual(res.status_code, 403)

        res_admin = self.client.get("/admin")
        self.assertEqual(res_admin.status_code, 403)

    # 8. Employer can create a job
    def test_08_employer_can_create_job(self):
        self.login("employer@example.test", "DemoEmployer123!")
        res = self.client.post("/jobs/new", data={
            "title": "Full-time Cook",
            "category": "Cook / Chef",
            "city": "Mumbai",
            "salary_range": "₹20,000 / month",
            "work_schedule": "Full-time (Live-out)",
            "required_skills": "Cooking",
            "description": "Family cook needed."
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Full-time Cook", res.data)

    # 9. Worker can search and view jobs
    def test_09_worker_search_view_jobs(self):
        self.login("employer@example.test", "DemoEmployer123!")
        self.client.post("/jobs/new", data={
            "title": "Driver Needed",
            "category": "Driver",
            "city": "Pune",
            "description": "City driver."
        })
        self.client.post("/logout")

        res = self.client.get("/jobs?q=Driver")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Driver Needed", res.data)

    # 10. Worker can apply for a job
    def test_10_worker_apply(self):
        self.login("employer@example.test", "DemoEmployer123!")
        self.client.post("/jobs/new", data={
            "title": "Elderly Care Assistant",
            "category": "Elderly Care",
            "city": "Mumbai",
            "description": "Elder care support."
        })
        self.client.post("/logout")

        self.login("worker@example.test", "DemoWorker123!")
        res = self.client.post("/jobs/1/apply", data={
            "proposed_salary": "₹16,000",
            "note": "Experienced caregiver."
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)

    # 11. Duplicate applications are prevented
    def test_11_duplicate_applications_prevented(self):
        self.login("employer@example.test", "DemoEmployer123!")
        self.client.post("/jobs/new", data={
            "title": "Maid",
            "category": "Maid / Housekeeping",
            "city": "Mumbai",
            "description": "Cleaning help."
        })
        self.client.post("/logout")

        self.login("worker@example.test", "DemoWorker123!")
        self.client.post("/jobs/1/apply", data={"note": "First application."})
        res2 = self.client.post("/jobs/1/apply", data={"note": "Second attempt."}, follow_redirects=True)
        self.assertIn(b"already", res2.data.lower())

    # 12. Employer can view applications for their jobs
    def test_12_employer_view_applications(self):
        self.login("employer@example.test", "DemoEmployer123!")
        self.client.post("/jobs/new", data={
            "title": "Gardener Needed",
            "category": "Gardener",
            "city": "Mumbai",
            "description": "Garden pruning."
        })
        self.client.post("/logout")

        self.login("worker@example.test", "DemoWorker123!")
        self.client.post("/jobs/1/apply", data={"note": "Gardening experience."})
        self.client.post("/logout")

        self.login("employer@example.test", "DemoEmployer123!")
        res = self.client.get("/employer/dashboard")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Ramesh Sharma", res.data)

    # 13. Employer can update application status
    def test_13_employer_update_application_status(self):
        self.login("employer@example.test", "DemoEmployer123!")
        self.client.post("/jobs/new", data={
            "title": "Housekeeper",
            "category": "Maid / Housekeeping",
            "city": "Mumbai",
            "description": "Housekeeper."
        })
        self.client.post("/logout")

        self.login("worker@example.test", "DemoWorker123!")
        self.client.post("/jobs/1/apply", data={"note": "Housekeeping worker."})
        self.client.post("/logout")

        self.login("employer@example.test", "DemoEmployer123!")
        res = self.client.post("/employer/applications/1/status", data={"status": "Shortlisted"}, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Shortlisted", res.data)

    # 14. Authorized users can exchange messages
    def test_14_authorized_messaging(self):
        self.login("employer@example.test", "DemoEmployer123!")
        self.client.post("/jobs/new", data={
            "title": "Cook Role",
            "category": "Cook / Chef",
            "city": "Mumbai",
            "description": "Cook."
        })
        self.client.post("/logout")

        self.login("worker@example.test", "DemoWorker123!")
        self.client.post("/jobs/1/apply", data={"note": "Applying."})

        # Worker messages employer
        res = self.client.post("/messages/3", data={
            "body": "Hello, I am interested in discussing the salary.",
            "salary_proposal": "₹18,000"
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Message sent", res.data)

    # 15. Unauthorized users cannot access conversations
    def test_15_unauthorized_messaging_blocked(self):
        # Register unrelated worker
        self.client.post("/register", data={
            "name": "Stranger",
            "email": "stranger@example.test",
            "role": "worker",
            "phone": "9876543298",
            "password": "Password123!",
            "confirm_password": "Password123!"
        })
        # Try to message employer without application
        res = self.client.get("/messages/3")
        self.assertEqual(res.status_code, 403)

    # 16. Worker can upload an allowed document
    def test_16_allowed_document_upload(self):
        self.login("worker@example.test", "DemoWorker123!")
        pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
        data = {
            "document_type": "Aadhaar / ID Card (Masked)",
            "consent": "yes",
            "note": "Ref 1234",
            "document": (io.BytesIO(pdf_bytes), "sample.pdf")
        }
        res = self.client.post("/verification", data=data, content_type="multipart/form-data", follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Document uploaded successfully", res.data)

    # 17. Invalid file uploads are rejected
    def test_17_invalid_upload_rejected(self):
        self.login("worker@example.test", "DemoWorker123!")
        data = {
            "document_type": "Driving License",
            "consent": "yes",
            "document": (io.BytesIO(b"MZ executable"), "app.exe")
        }
        res = self.client.post("/verification", data=data, content_type="multipart/form-data", follow_redirects=True)
        self.assertIn(b"Unsupported file format", res.data)

    # 18. Uploaded documents are stored without encryption
    def test_18_unencrypted_storage(self):
        self.login("worker@example.test", "DemoWorker123!")
        raw_pdf = b"%PDF-1.4 Plain Unencrypted Data Payload."
        data = {
            "document_type": "Police Clearance Certificate",
            "consent": "yes",
            "document": (io.BytesIO(raw_pdf), "clearance.pdf")
        }
        self.client.post("/verification", data=data, content_type="multipart/form-data")

        with self.app.app_context():
            db = get_db(self.test_db)
            doc = db.execute("SELECT storage_filename FROM documents ORDER BY id DESC LIMIT 1").fetchone()
            self.assertIsNotNone(doc)
            file_path = Path(self.test_uploads) / doc["storage_filename"]
            self.assertTrue(file_path.exists())
            content = file_path.read_bytes()
            # Must be plain unencrypted original content
            self.assertTrue(content.startswith(b"%PDF-1.4"))
            self.assertIn(b"Plain Unencrypted Data Payload", content)

    # 19. Unauthorized users cannot download private documents
    def test_19_unauthorized_download_blocked(self):
        self.login("worker@example.test", "DemoWorker123!")
        pdf_bytes = b"%PDF-1.4 Sample ID"
        self.client.post("/verification", data={
            "document_type": "PAN Card (Masked)",
            "consent": "yes",
            "document": (io.BytesIO(pdf_bytes), "pan.pdf")
        }, content_type="multipart/form-data")
        self.client.post("/logout")

        # Employer tries to download worker document
        self.login("employer@example.test", "DemoEmployer123!")
        res = self.client.get("/worker/documents/1/download")
        self.assertEqual(res.status_code, 403)

    # 20. Administrator can review a document
    def test_20_admin_review_document(self):
        self.login("worker@example.test", "DemoWorker123!")
        pdf_bytes = b"%PDF-1.4 Test Doc"
        self.client.post("/verification", data={
            "document_type": "Driving License",
            "consent": "yes",
            "document": (io.BytesIO(pdf_bytes), "dl.pdf")
        }, content_type="multipart/form-data")
        self.client.post("/logout")

        self.login("admin@example.test", "DemoAdmin123!")
        res = self.client.post("/admin/documents/1/review", data={
            "status": "Verified",
            "review_note": "Manually verified by admin."
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Verified", res.data)

    # 21. Worker can see the review status
    def test_21_worker_sees_review_status(self):
        self.login("worker@example.test", "DemoWorker123!")
        pdf_bytes = b"%PDF-1.4 Test Certificate"
        self.client.post("/verification", data={
            "document_type": "Prior Experience Certificate",
            "consent": "yes",
            "document": (io.BytesIO(pdf_bytes), "cert.pdf")
        }, content_type="multipart/form-data")
        self.client.post("/logout")

        self.login("admin@example.test", "DemoAdmin123!")
        self.client.post("/admin/documents/1/review", data={
            "status": "Verified",
            "review_note": "Experience confirmed."
        })
        self.client.post("/logout")

        self.login("worker@example.test", "DemoWorker123!")
        res = self.client.get("/verification")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Verified", res.data)
        self.assertIn(b"Experience confirmed", res.data)

    # 22. Appointment requests work
    def test_22_appointment_requests(self):
        self.login("worker@example.test", "DemoWorker123!")
        res = self.client.post("/video-kyc", data={
            "appointment_date": "2026-11-20",
            "time_slot": "Morning (10:00 AM - 12:00 PM)",
            "worker_notes": "Speaks Marathi",
            "consent": "yes"
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Requested", res.data)

        # Cancel appointment
        res_cancel = self.client.post("/worker/video-kyc/1/cancel", follow_redirects=True)
        self.assertEqual(res_cancel.status_code, 200)
        self.assertIn(b"cancelled", res_cancel.data.lower())

    # 23. Notifications are visible to correct user
    def test_23_notifications_visibility(self):
        self.login("employer@example.test", "DemoEmployer123!")
        self.client.post("/jobs/new", data={
            "title": "Babysitter Needed",
            "category": "Babysitter / Nanny",
            "city": "Mumbai",
            "description": "Nanny."
        })
        self.client.post("/logout")

        self.login("worker@example.test", "DemoWorker123!")
        self.client.post("/jobs/1/apply", data={"note": "Nanny application."})

        # Worker should not see employer's notification
        res_worker = self.client.get("/notifications")
        self.assertNotIn(b"New Candidate Application", res_worker.data)
        self.client.post("/logout")

        # Employer should see notification
        self.login("employer@example.test", "DemoEmployer123!")
        res_emp = self.client.get("/notifications")
        self.assertIn(b"New Candidate Application", res_emp.data)

    # 24. Forms work on mobile-sized screens
    def test_24_mobile_viewport(self):
        res = self.client.get("/register")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'name="viewport"', res.data)
        self.assertIn(b'class="form-control"', res.data)

    # 25. Unknown routes display friendly 404 page
    def test_25_friendly_404(self):
        res = self.client.get("/non-existent-page-demo")
        self.assertEqual(res.status_code, 404)
        self.assertIn(b"404", res.data)
        self.assertIn(b"Page Not Found", res.data)

    # 26. Employer can update company profile
    def test_26_company_profile_update(self):
        self.login("employer@example.test", "DemoEmployer123!")
        res = self.client.post("/employer/profile", data={
            "company_or_household": "Apex Facility Services Ltd",
            "company_type": "Staffing Agency / Enterprise",
            "industry": "Corporate Facility & Residential Staffing",
            "website": "https://apexfacility.example.test",
            "contact_person": "Vikram Roy",
            "phone": "9876512345",
            "city": "Mumbai",
            "address": "Corporate Park, Mumbai",
            "about": "Premier domestic staffing company.",
            "benefits_offered": "Health insurance, PF/ESI, Weekly off."
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"updated successfully", res.data.lower())

    # 27. Company can post job with company name and branding
    def test_27_company_job_posting(self):
        self.login("employer@example.test", "DemoEmployer123!")
        res = self.client.post("/jobs/new", data={
            "title": "Facility Housekeeper",
            "company_name": "Apex Facility Services",
            "category": "Maid / Housekeeping",
            "city": "Mumbai",
            "salary_range": "₹22,000 / month",
            "work_schedule": "Full-time (Live-out)",
            "required_skills": "Deep Cleaning, Dusting",
            "description": "Commercial and residential cleaning assistants needed."
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Facility Housekeeper", res.data)

        # Worker views job details and sees company name
        self.client.post("/logout")
        res_view = self.client.get("/jobs/1")
        self.assertEqual(res_view.status_code, 200)
        self.assertIn(b"Apex Facility Services", res_view.data)

    # 28. Two-way salary negotiation, counter-offer, acceptance, and agreement slip
    def test_28_two_way_negotiation_and_agreement(self):
        # 1. Employer creates job
        self.login("employer@example.test", "DemoEmployer123!")
        self.client.post("/jobs/new", data={
            "title": "Senior Chef",
            "company_name": "Gourmet Staffing Ltd",
            "category": "Cook / Chef",
            "city": "Mumbai",
            "salary_range": "₹25,000 / month",
            "work_schedule": "Full-time (Live-out)",
            "description": "Chef needed for continental meals."
        })
        self.client.post("/logout")

        # 2. Worker applies
        self.login("worker@example.test", "DemoWorker123!")
        self.client.post("/jobs/1/apply", data={
            "proposed_salary": "₹28,000 / month",
            "note": "Experienced continental chef."
        })

        # 3. Worker proposes negotiation offer
        res_prop = self.client.post("/negotiate/1/propose", data={
            "salary_offer": "₹28,000 / month",
            "work_schedule": "9:00 AM - 5:00 PM",
            "joining_date": "2026-11-15",
            "benefits_terms": "Sundays off, Travel allowance",
            "notes": "Looking forward to working with Gourmet Staffing."
        }, follow_redirects=True)
        self.assertEqual(res_prop.status_code, 200)
        self.assertIn(b"submitted successfully", res_prop.data)
        self.client.post("/logout")

        # 4. Employer logs in, views negotiation, and makes counter-offer
        self.login("employer@example.test", "DemoEmployer123!")
        res_counter = self.client.post("/negotiate/1/propose", data={
            "salary_offer": "₹26,000 / month",
            "work_schedule": "9:00 AM - 5:00 PM",
            "joining_date": "2026-11-15",
            "benefits_terms": "Sundays off, Annual bonus, Lunch on duty",
            "notes": "We can offer ₹26,000 with full meal perks."
        }, follow_redirects=True)
        self.assertEqual(res_counter.status_code, 200)
        self.client.post("/logout")

        # 5. Worker accepts employer's counter-offer (negotiation id 2)
        self.login("worker@example.test", "DemoWorker123!")
        res_accept = self.client.post("/negotiate/2/accept", follow_redirects=True)
        self.assertEqual(res_accept.status_code, 200)
        self.assertIn(b"agreed to the terms", res_accept.data.lower())

        # 6. Worker views formal employment agreement slip
        res_slip = self.client.get("/negotiations/2/agreement")
        self.assertEqual(res_slip.status_code, 200)
        self.assertIn(b"employment agreement", res_slip.data.lower())
        self.assertIn(b"26,000", res_slip.data)
        self.assertIn(b"Gourmet Staffing", res_slip.data)

    # 29. Export to MySQL utility test
    def test_29_export_to_mysql(self):
        from export_to_mysql import export_sqlite_to_mysql
        test_out = Path(self.temp_dir) / "test_mysql_dump.sql"
        success = export_sqlite_to_mysql(self.test_db, test_out)
        self.assertTrue(success)
        self.assertTrue(test_out.exists())
        content = test_out.read_text(encoding="utf-8")
        self.assertIn("helperhub_db", content)
        self.assertIn("INSERT INTO `users`", content)

    # 30. Name rejects digits and special symbols
    def test_30_name_rejects_digits_and_symbols(self):
        # Digits in name
        res_digits = self.client.post("/register", data={
            "name": "Ramesh123",
            "email": "digits_unit@example.test",
            "role": "worker",
            "phone": "9800055555",
            "password": "Password123!",
            "confirm_password": "Password123!"
        }, follow_redirects=True)
        self.assertIn(b"cannot contain special symbols or digits", res_digits.data)

        # Symbols in name
        res_sym = self.client.post("/register", data={
            "name": "Ramesh@Sharma",
            "email": "symbol_unit@example.test",
            "role": "worker",
            "phone": "9800055555",
            "password": "Password123!",
            "confirm_password": "Password123!"
        }, follow_redirects=True)
        self.assertIn(b"cannot contain special symbols or digits", res_sym.data)

    # 31. Mobile number restricted strictly to 10 digits
    def test_31_mobile_strictly_10_digits(self):
        # Less than 10 digits
        res_short = self.client.post("/register", data={
            "name": "Suresh Kumar",
            "email": "short_phone_unit@example.test",
            "role": "worker",
            "phone": "987654321",
            "password": "Password123!",
            "confirm_password": "Password123!"
        }, follow_redirects=True)
        self.assertIn(b"Mobile number must be exactly 10 digits", res_short.data)

        # More than 10 digits
        res_long = self.client.post("/register", data={
            "name": "Suresh Kumar",
            "email": "long_phone_unit@example.test",
            "role": "worker",
            "phone": "98765432101",
            "password": "Password123!",
            "confirm_password": "Password123!"
        }, follow_redirects=True)
        self.assertIn(b"Mobile number must be exactly 10 digits", res_long.data)

        # Non-numeric characters
        res_alpha = self.client.post("/register", data={
            "name": "Suresh Kumar",
            "email": "alpha_phone_unit@example.test",
            "role": "worker",
            "phone": "98765abcde",
            "password": "Password123!",
            "confirm_password": "Password123!"
        }, follow_redirects=True)
        self.assertIn(b"Mobile number must be exactly 10 digits", res_alpha.data)

if __name__ == "__main__":
    unittest.main(verbosity=2)
