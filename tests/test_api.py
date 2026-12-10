import json
import pytest

def test_api_status_endpoint(client):
    """Verify that /api/status returns healthy json status and configuration."""
    response = client.get("/api/status")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["status"] == "online"
    assert "roles" in data
    assert "worker" in data["roles"]
    assert "employer" in data["roles"]
    assert "categories" in data
    assert len(data["categories"]) > 0

def test_api_jobs_endpoint(client):
    """Verify that /api/jobs returns active job listings."""
    response = client.get("/api/jobs")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert "jobs" in data
    assert isinstance(data["jobs"], list)

def test_api_auth_lifecycle(client):
    """Verify login, session check (/api/auth/me), and logout via REST API."""
    # 1. Unauthenticated me
    res = client.get("/api/auth/me")
    assert res.status_code == 200
    data = json.loads(res.data)
    assert data["authenticated"] is False

    # 2. Login as worker
    res = client.post("/api/auth/login", json={
        "email": "worker@example.test",
        "password": "DemoWorker123!"
    })
    assert res.status_code == 200
    data = json.loads(res.data)
    assert data["success"] is True
    assert data["user"]["role"] == "worker"

    # 3. Authenticated me
    res = client.get("/api/auth/me")
    assert res.status_code == 200
    data = json.loads(res.data)
    assert data["authenticated"] is True
    assert data["user"]["email"] == "worker@example.test"

    # 4. Logout
    res = client.post("/api/auth/logout")
    assert res.status_code == 200
    data = json.loads(res.data)
    assert data["success"] is True

    # 5. Verify logged out
    res = client.get("/api/auth/me")
    data = json.loads(res.data)
    assert data["authenticated"] is False

def test_api_negotiation_full_cycle(client):
    """Verify creating job, applying with proposed salary, counter-proposals, and acceptance via REST API."""
    # 1. Employer logs in and creates a job via REST API
    client.post("/api/auth/login", json={
        "email": "employer@example.test",
        "password": "DemoEmployer123!"
    })
    create_res = client.post("/api/jobs", json={
        "title": "Executive Chef",
        "company_name": "Apex Facilities",
        "category": "Cook / Chef",
        "city": "Mumbai",
        "salary_range": "₹22,000 / month",
        "work_schedule": "Full-time (Live-out)",
        "experience_required": "2 years",
        "required_skills": "Cooking, Hygiene",
        "description": "Looking for private chef"
    })
    assert create_res.status_code == 201
    job_id = json.loads(create_res.data)["job_id"]
    client.post("/api/auth/logout")

    # 2. Worker logs in
    client.post("/api/auth/login", json={
        "email": "worker@example.test",
        "password": "DemoWorker123!"
    })

    # 3. Worker browses jobs
    jobs_res = client.get("/api/jobs")
    jobs = json.loads(jobs_res.data)["jobs"]
    assert any(j["id"] == job_id for j in jobs)

    # 4. Worker applies with proposed salary
    apply_res = client.post(f"/api/jobs/{job_id}/apply", json={
        "proposed_salary": "₹24,000 / month",
        "note": "Available to start next Monday"
    })
    assert apply_res.status_code == 201

    # 5. Worker checks applications list
    apps_res = client.get("/api/applications")
    assert apps_res.status_code == 200
    apps = json.loads(apps_res.data)["applications"]
    my_app = next(a for a in apps if a["job_id"] == job_id)
    app_id = my_app["id"]

    # 6. Worker submits another proposal / counter-term
    prop_res = client.post(f"/api/negotiations/{app_id}/propose", json={
        "proposed_salary": "₹24,500 / month",
        "proposed_schedule": "Full-time (Live-out)",
        "proposed_benefits": "PF, ESI, Paid Sunday Off",
        "note": "Including weekend evening duty"
    })
    assert prop_res.status_code == 201

    # 7. Worker logs out, Employer logs in to review negotiation
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "employer@example.test",
        "password": "DemoEmployer123!"
    })

    # 8. Employer inspects negotiation history
    neg_res = client.get(f"/api/negotiations/{app_id}")
    assert neg_res.status_code == 200
    thread = json.loads(neg_res.data)["negotiations"]
    assert len(thread) >= 1

    # 9. Employer accepts the offer
    latest_neg_id = thread[-1]["id"]
    accept_res = client.post(f"/api/negotiations/{latest_neg_id}/accept")
    assert accept_res.status_code == 200
    accept_data = json.loads(accept_res.data)
    assert accept_data["success"] is True

    # 10. Verify official binding agreement can be fetched
    agree_res = client.get(f"/api/negotiations/{latest_neg_id}/agreement")
    assert agree_res.status_code == 200
    agree_data = json.loads(agree_res.data)
    assert agree_data["agreement"]["status"] == "Accepted"

def test_api_auth_register_validation(client):
    """Verify REST API registration enforces 10-digit mobile number and alphabetic name."""
    # 1. Invalid name with special symbols or digits
    res_bad_name = client.post("/api/auth/register", json={
        "name": "Ramesh123!",
        "email": "api_bad_name@example.test",
        "phone": "9876543210",
        "password": "Password123!"
    })
    assert res_bad_name.status_code == 400
    assert "letters and spaces" in json.loads(res_bad_name.data)["error"]

    # 2. Invalid phone (less than 10 digits)
    res_short_phone = client.post("/api/auth/register", json={
        "name": "Ramesh Sharma",
        "email": "api_short_phone@example.test",
        "phone": "98765432",
        "password": "Password123!"
    })
    assert res_short_phone.status_code == 400
    assert "10 digits" in json.loads(res_short_phone.data)["error"]

    # 3. Invalid phone with country code or characters
    res_plus_phone = client.post("/api/auth/register", json={
        "name": "Ramesh Sharma",
        "email": "api_plus_phone@example.test",
        "phone": "+919876543210",
        "password": "Password123!"
    })
    assert res_plus_phone.status_code == 400
    assert "10 digits" in json.loads(res_plus_phone.data)["error"]

    # 4. Valid registration
    res_valid = client.post("/api/auth/register", json={
        "name": "Anil Kumar",
        "email": "api_valid_user@example.test",
        "phone": "9876543210",
        "password": "Password123!",
        "role": "worker"
    })
    assert res_valid.status_code == 201
    valid_data = json.loads(res_valid.data)
    assert valid_data["success"] is True
    assert valid_data["user"]["phone"] == "9876543210"

def test_api_realtime_messages(client):
    """Verify that /api/messages supports live messaging without page reloads."""
    from tests.conftest import login_client

    # 1. Employer posts a job
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Housekeeping & Cleaning",
        "category": "Housekeeper",
        "city": "Mumbai",
        "description": "Daily housekeeping duties."
    })
    client.post("/logout")

    # 2. Worker applies for job 1 to establish communication channel
    login_client(client, "worker@example.test", "DemoWorker123!")
    client.post("/jobs/1/apply", data={"note": "Applying to connect for chat."})

    # 3. Worker sends message to employer (ID 3)
    res = client.post("/api/messages", json={
        "recipient_id": 3,
        "body": "Hello Employer, I would like to negotiate the start date.",
        "salary_proposal": "₹22,000"
    })
    assert res.status_code == 201
    data = json.loads(res.data)
    assert data["success"] is True
    assert "message" in data
    assert data["message"]["body"] == "Hello Employer, I would like to negotiate the start date."
    assert data["message"]["salary_proposal"] == "₹22,000"
    msg_id = data["message_id"]

    # 4. Worker queries /api/messages?other_id=3
    res_get = client.get("/api/messages?other_id=3")
    assert res_get.status_code == 200
    get_data = json.loads(res_get.data)
    assert "messages" in get_data
    assert any(m["id"] == msg_id for m in get_data["messages"])

    # 5. Logout worker and login employer
    client.post("/logout")
    login_client(client, "employer@example.test", "DemoEmployer123!")

    # 6. Employer queries /api/messages?other_id=2 (should receive worker's message)
    res_emp = client.get("/api/messages?other_id=2")
    assert res_emp.status_code == 200
    emp_data = json.loads(res_emp.data)
    matching = [m for m in emp_data["messages"] if m["id"] == msg_id]
    assert len(matching) == 1
    assert matching[0]["sender_name"] == "Ramesh Sharma"

    # 7. Employer replies via /api/messages without reload
    res_reply = client.post("/api/messages", json={
        "recipient_id": 2,
        "body": "Hi Ramesh, that works for us. Please confirm Monday."
    })
    assert res_reply.status_code == 201
    reply_data = json.loads(res_reply.data)
    assert reply_data["success"] is True

    # 8. Check rendered template includes react root & scripts
    res_page = client.get("/messages/2")
    assert res_page.status_code == 200
    page_text = res_page.data.decode("utf-8")
    assert 'id="react-chat-root"' in page_text
    assert 'id="initial-messages-data"' in page_text
    assert 'chat-react.js' in page_text

