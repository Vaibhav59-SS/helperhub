import pytest
from tests.conftest import login_client

def test_role_restrictions_enforced(client):
    """Test 7: Users cannot access actions not permitted by their role."""
    # Worker tries to post a job -> 403 Forbidden
    login_client(client, "worker@example.test", "DemoWorker123!")
    res_worker = client.get("/jobs/new")
    assert res_worker.status_code == 403

    # Worker tries to access Admin console -> 403 Forbidden
    res_admin = client.get("/admin")
    assert res_admin.status_code == 403
    client.post("/logout")

    # Employer tries to upload worker verification -> 403 Forbidden
    login_client(client, "employer@example.test", "DemoEmployer123!")
    res_emp = client.get("/verification")
    assert res_emp.status_code == 403

    # Employer tries to access Admin console -> 403 Forbidden
    res_admin2 = client.get("/admin")
    assert res_admin2.status_code == 403

def test_messaging_authorized_and_unauthorized(client):
    """Test 14 & 15: Authorized messaging works; unauthorized messaging is blocked."""
    # Register an unrelated third-party worker
    client.post("/register", data={
        "name": "Unrelated Worker",
        "email": "unrelated@example.test",
        "role": "worker",
        "phone": "9876543299",
        "password": "Password123!",
        "confirm_password": "Password123!"
    })
    client.post("/logout")

    # Employer posts job
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Cooking Help",
        "category": "Cook / Chef",
        "city": "Mumbai",
        "description": "Daily meals."
    })
    client.post("/logout")

    # Worker applies for job
    login_client(client, "worker@example.test", "DemoWorker123!")
    client.post("/jobs/1/apply", data={"note": "I would like to apply."})

    # Worker can send message to employer (authorized via application)
    res_msg = client.post("/messages/3", data={
        "body": "Hello, I applied for your cooking job. Can we discuss timings?",
        "salary_proposal": "₹18,000"
    }, follow_redirects=True)
    assert res_msg.status_code == 200
    assert b"Message sent" in res_msg.data
    client.post("/logout")

    # Unrelated worker tries to message the employer without applying -> 403 Forbidden
    login_client(client, "unrelated@example.test", "Password123!")
    res_unauth = client.get("/messages/3")
    assert res_unauth.status_code == 403

def test_video_kyc_appointments(client):
    """Test 22: Video KYC appointment requests can be booked and cancelled."""
    login_client(client, "worker@example.test", "DemoWorker123!")

    # Book appointment
    res = client.post("/video-kyc", data={
        "appointment_date": "2026-11-15",
        "time_slot": "Morning (10:00 AM - 12:00 PM)",
        "worker_notes": "Speaks Hindi & English",
        "consent": "yes"
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"Requested" in res.data or b"appointment request saved" in res.data.lower()

    # Cancel appointment
    res_cancel = client.post("/worker/video-kyc/1/cancel", follow_redirects=True)
    assert res_cancel.status_code == 200
    assert b"cancelled" in res_cancel.data.lower()

def test_notifications_recipient_isolation(client):
    """Test 23: Notifications are visible only to their intended recipient."""
    # Worker applies for Employer's job -> generates notification for employer
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Driver Position",
        "category": "Driver",
        "city": "Mumbai",
        "description": "City driving."
    })
    client.post("/logout")

    login_client(client, "worker@example.test", "DemoWorker123!")
    client.post("/jobs/1/apply", data={"note": "Driving application."})

    # Worker checks notifications (should NOT see employer's notification)
    res_worker = client.get("/notifications")
    assert b"New Candidate Application" not in res_worker.data
    client.post("/logout")

    # Employer checks notifications (should see notification)
    login_client(client, "employer@example.test", "DemoEmployer123!")
    res_emp = client.get("/notifications")
    assert b"New Candidate Application" in res_emp.data
    assert b"Driver Position" in res_emp.data

def test_mobile_responsive_forms(client):
    """Test 24: Forms contain proper responsive viewport meta tag and form controls."""
    res_reg = client.get("/register")
    assert res_reg.status_code == 200
    assert b'name="viewport"' in res_reg.data
    assert b'class="form-control"' in res_reg.data
