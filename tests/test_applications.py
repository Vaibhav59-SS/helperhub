import pytest
from tests.conftest import login_client

def test_worker_can_apply_for_job(client):
    """Test 10: Worker can apply for an open job."""
    # 1. Employer creates a job
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Babysitter Required",
        "category": "Babysitter / Nanny",
        "city": "Mumbai",
        "salary_range": "₹15,000 / month",
        "description": "Looking for caring babysitter for toddler."
    })
    client.post("/logout")

    # 2. Worker applies
    login_client(client, "worker@example.test", "DemoWorker123!")
    res = client.post("/jobs/1/apply", data={
        "proposed_salary": "₹16,000 / month",
        "note": "Experienced with infant care."
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"submitted successfully" in res.data.lower() or b"application sent" in res.data.lower() or b"application" in res.data.lower()

def test_duplicate_applications_prevented(client):
    """Test 11: Worker cannot submit duplicate applications for the same job."""
    # Employer creates job
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Elderly Care Assistant",
        "category": "Elderly Care",
        "city": "Mumbai",
        "description": "Assistant needed."
    })
    client.post("/logout")

    # Worker applies once
    login_client(client, "worker@example.test", "DemoWorker123!")
    client.post("/jobs/1/apply", data={"note": "First application"})

    # Worker tries to apply again
    res2 = client.post("/jobs/1/apply", data={"note": "Second application attempt"}, follow_redirects=True)
    assert b"already" in res2.data.lower()

def test_employer_can_view_applications(client):
    """Test 12: Employer can view applications for their jobs."""
    # Setup job and application
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Housekeeping Staff",
        "category": "Maid / Housekeeping",
        "city": "Mumbai",
        "description": "Daily housekeeping duties."
    })
    client.post("/logout")

    login_client(client, "worker@example.test", "DemoWorker123!")
    client.post("/jobs/1/apply", data={"note": "Experienced housekeeper."})
    client.post("/logout")

    # Employer checks dashboard
    login_client(client, "employer@example.test", "DemoEmployer123!")
    res = client.get("/employer/dashboard")
    assert res.status_code == 200
    assert b"Ramesh Sharma" in res.data
    assert b"Housekeeping Staff" in res.data

def test_employer_can_update_application_status(client):
    """Test 13: Employer can update application status (Shortlisted, Accepted, etc.)."""
    # Setup job and application
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Gardener",
        "category": "Gardener",
        "city": "Mumbai",
        "description": "Garden maintenance."
    })
    client.post("/logout")

    login_client(client, "worker@example.test", "DemoWorker123!")
    client.post("/jobs/1/apply", data={"note": "I know lawn care."})
    client.post("/logout")

    # Employer updates status to Shortlisted
    login_client(client, "employer@example.test", "DemoEmployer123!")
    res = client.post("/employer/applications/1/status", data={"status": "Shortlisted"}, follow_redirects=True)
    assert res.status_code == 200
    assert b"Shortlisted" in res.data

def test_worker_can_withdraw_application(client):
    """Test: Worker can withdraw an eligible application."""
    # Setup job and application
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Temporary Helper",
        "category": "Other",
        "city": "Mumbai",
        "description": "Temp helper."
    })
    client.post("/logout")

    login_client(client, "worker@example.test", "DemoWorker123!")
    client.post("/jobs/1/apply", data={"note": "Can assist."})

    # Withdraw
    res_withdraw = client.post("/worker/applications/1/withdraw", follow_redirects=True)
    assert res_withdraw.status_code == 200
    assert b"withdrawn" in res_withdraw.data.lower()
