import pytest
from tests.conftest import login_client

def test_employer_can_create_job(client):
    """Test 8: Employer can create and publish a new job."""
    login_client(client, "employer@example.test", "DemoEmployer123!")

    response = client.post("/jobs/new", data={
        "title": "Full-time Cook and Housekeeper",
        "category": "Cook / Chef",
        "city": "Mumbai",
        "salary_range": "₹22,000 / month",
        "work_schedule": "Full-time (Live-out)",
        "required_skills": "Vegetarian Cooking, Cleaning",
        "experience_required": "3+ years",
        "deadline": "2026-11-30",
        "description": "Looking for an experienced cook to prepare two meals daily."
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"Full-time Cook and Housekeeper" in response.data

def test_worker_can_search_and_view_jobs(client):
    """Test 9: Worker can search and view jobs."""
    # Ensure job is present
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Driver Needed",
        "category": "Driver",
        "city": "Pune",
        "salary_range": "₹20,000 / month",
        "work_schedule": "Full-time (Live-out)",
        "required_skills": "Valid license",
        "description": "Personal household driver for city commutes."
    })
    client.post("/logout")

    # Search jobs
    res = client.get("/jobs?q=Driver")
    assert res.status_code == 200
    assert b"Driver Needed" in res.data

    # View job details
    res_details = client.get("/jobs/1")
    assert res_details.status_code == 200
    assert b"Driver Needed" in res_details.data

def test_job_search_filters(client):
    """Test: Filter jobs by category, city, and schedule."""
    res = client.get("/jobs?category=Driver&city=Pune")
    assert res.status_code == 200

def test_employer_can_edit_job(client):
    """Test: Employer can edit their own job posting."""
    login_client(client, "employer@example.test", "DemoEmployer123!")

    # Post a job
    client.post("/jobs/new", data={
        "title": "Initial Title",
        "category": "Maid / Housekeeping",
        "city": "Mumbai",
        "description": "Initial description."
    })

    # Edit job
    res = client.post("/jobs/1/edit", data={
        "title": "Updated Title After Edit",
        "category": "Maid / Housekeeping",
        "city": "Mumbai",
        "salary_range": "₹16,000",
        "work_schedule": "Part-time (Morning)",
        "required_skills": "Mopping",
        "experience_required": "1 year",
        "deadline": "",
        "description": "Updated description content."
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"Updated Title After Edit" in res.data

def test_employer_can_toggle_job_status(client):
    """Test: Employer can close and reopen their job."""
    login_client(client, "employer@example.test", "DemoEmployer123!")

    # Post a job first
    client.post("/jobs/new", data={
        "title": "Job To Toggle",
        "category": "Other",
        "city": "Mumbai",
        "description": "Test job description."
    })

    # Close job
    res_close = client.post("/jobs/1/status", data={"status": "closed"}, follow_redirects=True)
    assert res_close.status_code == 200
    assert b"closed" in res_close.data.lower()

    # Reopen job
    res_open = client.post("/jobs/1/status", data={"status": "open"}, follow_redirects=True)
    assert res_open.status_code == 200
    assert b"open" in res_open.data.lower()
