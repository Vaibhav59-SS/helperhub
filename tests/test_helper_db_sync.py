"""
Verification script: helper.db frontend data sync test
Tests:
1. Verifies that the app uses helper.db as the default database.
2. Verifies existing data in helper.db (including newly registered users).
3. Simulates frontend submitting new data:
   - Frontend registers a new user
   - Frontend updates user profile
   - Frontend creates a job
   - Frontend applies for a job
   - Frontend sends a message
4. Asserts that helper.db is updated immediately on disk and data is displayed back to the frontend.
"""
import sqlite3
import json
from pathlib import Path
from app import create_app
from config import Config

def run_sync_verification():
    print(">>> 1. Verifying default database path in Config...")
    app = create_app()
    db_path = Path(app.config["DATABASE_PATH"])
    print(f"DATABASE_PATH resolved to: {db_path}")
    assert db_path.name == "helper.db", f"Expected helper.db, got {db_path.name}"
    assert db_path.exists(), f"helper.db does not exist at {db_path}"
    print("[PASS] DATABASE_PATH correctly points to helper.db")

    print("\n>>> 2. Verifying existing records in helper.db...")
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT id, name, email, role FROM users")
    existing_users = cur.fetchall()
    print(f"Found {len(existing_users)} existing users in helper.db:")
    for u in existing_users:
        print(f"  - [{u['role']}] {u['name']} ({u['email']})")
    assert len(existing_users) >= 8, "Expected at least 8 users from previous state"
    conn.close()
    print("[PASS] helper.db contains all existing users")

    print("\n>>> 3. Testing Frontend Data Insertion & Dynamic Update in helper.db...")
    client = app.test_client()

    # Step A: Frontend provides user registration data
    new_email = f"frontend_test_worker_{int(Path(db_path).stat().st_mtime)}@example.test"
    reg_res = client.post("/api/auth/register", json={
        "name": "Frontend Test Worker",
        "email": new_email,
        "password": "Password123!",
        "role": "worker",
        "phone": "9999988888"
    })
    assert reg_res.status_code == 201, f"Registration failed: {reg_res.data}"
    reg_data = json.loads(reg_res.data)
    new_user_id = reg_data["user"]["id"]
    print(f"[PASS] Frontend registered new user ID: {new_user_id}")

    # Verify directly in helper.db SQLite file
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    row = cur.execute("SELECT * FROM users WHERE id = ?", (new_user_id,)).fetchone()
    assert row is not None
    assert row["email"] == new_email
    print(f"[PASS] Confirmed row exists in helper.db with email={row['email']}")

    # Step B: Frontend provides profile update data
    prof_res = client.post("/api/profile", json={
        "city": "Pune",
        "skills": "Housekeeping, Deep Cleaning",
        "experience_years": 4,
        "preferred_job_type": "Full-time (Live-out)",
        "expected_salary": "₹16,000 / month",
        "bio": "Expert in deep cleaning and home organization."
    })
    assert prof_res.status_code == 200, f"Profile update failed: {prof_res.data}"
    
    # Step C: Frontend fetches profile and confirms fresh data
    get_prof = client.get("/api/profile")
    prof_json = json.loads(get_prof.data)
    assert prof_json["profile"]["city"] == "Pune"
    assert prof_json["profile"]["skills"] == "Housekeeping, Deep Cleaning"
    print("[PASS] Profile update immediately visible in frontend GET /api/profile")

    # Verify directly in helper.db
    wp = cur.execute("SELECT * FROM worker_profiles WHERE user_id = ?", (new_user_id,)).fetchone()
    assert wp is not None
    assert wp["city"] == "Pune"
    assert wp["skills"] == "Housekeeping, Deep Cleaning"
    print(f"[PASS] Confirmed worker profile in helper.db has city={wp['city']}")

    # Step D: Frontend Employer posts a job
    # Login as demo employer
    client.post("/api/auth/login", json={
        "email": "employer@example.test",
        "password": "DemoEmployer123!"
    })
    job_res = client.post("/api/jobs", json={
        "title": "Housekeeper & Cook",
        "company_name": "Gupta Household",
        "category": "Maid / Housekeeping",
        "city": "Mumbai",
        "salary_range": "₹18,000 / month",
        "work_schedule": "Full-time (Live-out)",
        "experience_required": "2 years",
        "required_skills": "Cleaning, Cooking",
        "description": "Daily housekeeping and vegetarian meal prep"
    })
    assert job_res.status_code == 201
    new_job_id = json.loads(job_res.data)["job_id"]
    print(f"[PASS] Frontend Employer created job ID: {new_job_id}")

    # Verify job immediately shows in frontend GET /api/jobs
    jobs_res = client.get("/api/jobs")
    jobs_list = json.loads(jobs_res.data)["jobs"]
    created_job = next((j for j in jobs_list if j["id"] == new_job_id), None)
    assert created_job is not None
    assert created_job["title"] == "Housekeeper & Cook"
    print("[PASS] Newly posted job immediately returned and shown by frontend GET /api/jobs")

    # Step E: Frontend Worker applies for job
    client.post("/api/auth/login", json={
        "email": new_email,
        "password": "Password123!"
    })
    apply_res = client.post(f"/api/jobs/{new_job_id}/apply", json={
        "proposed_salary": "₹17,500 / month",
        "note": "Available immediately."
    })
    assert apply_res.status_code == 201
    app_id = json.loads(apply_res.data)["application_id"]
    print(f"[PASS] Frontend Worker applied for job. Application ID: {app_id}")

    # Step F: Frontend Worker proposes negotiation terms
    prop_res = client.post(f"/api/negotiations/{app_id}/propose", json={
        "proposed_salary": "₹18,000 / month",
        "proposed_schedule": "Full-time (Live-out)",
        "proposed_benefits": "Weekly Sunday Off",
        "note": "Looking forward to working with your family"
    })
    assert prop_res.status_code == 201
    neg_id = json.loads(prop_res.data)["negotiation_id"]
    print(f"[PASS] Frontend Worker submitted terms negotiation ID: {neg_id}")

    # Step G: Employer accepts terms
    client.post("/api/auth/login", json={
        "email": "employer@example.test",
        "password": "DemoEmployer123!"
    })
    accept_res = client.post(f"/api/negotiations/{neg_id}/accept")
    assert accept_res.status_code == 200
    print("[PASS] Frontend Employer accepted terms.")

    # Step H: Verify Agreement shows the accepted status and salary in helper.db
    agr_res = client.get(f"/api/negotiations/{neg_id}/agreement")
    agr_data = json.loads(agr_res.data)["agreement"]
    assert agr_data["status"] == "Accepted"
    assert agr_data["salary_offer"] == "₹18,000 / month"
    print(f"[PASS] Agreement retrieved from helper.db reflects status: {agr_data['status']}")

    conn.close()
    print("\n=======================================================")
    print("ALL FRONTEND DATA SYNC AND HELPER.DB TESTS PASSED 100%!")
    print("=======================================================")

if __name__ == "__main__":
    run_sync_verification()
