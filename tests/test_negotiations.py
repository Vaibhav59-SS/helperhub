import io
from pathlib import Path
from tests.conftest import login_client
from export_to_mysql import export_sqlite_to_mysql

def test_company_profile_update(client):
    login_client(client, "employer@example.test", "DemoEmployer123!")
    res = client.post("/employer/profile", data={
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
    assert res.status_code == 200
    assert b"updated successfully" in res.data.lower()

def test_company_job_post_and_view(client):
    login_client(client, "employer@example.test", "DemoEmployer123!")
    res = client.post("/jobs/new", data={
        "title": "Facility Housekeeper",
        "company_name": "Apex Facility Services",
        "category": "Maid / Housekeeping",
        "city": "Mumbai",
        "salary_range": "\u20b922,000 / month",
        "work_schedule": "Full-time (Live-out)",
        "required_skills": "Deep Cleaning, Dusting",
        "description": "Commercial and residential cleaning assistants needed."
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"Facility Housekeeper" in res.data

    # Anonymous or worker viewing job details
    client.post("/logout")
    res_view = client.get("/jobs/1")
    assert res_view.status_code == 200
    assert b"Apex Facility Services" in res_view.data

def test_two_way_negotiation_full_flow(client):
    # 1. Employer creates job
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Executive Chef",
        "company_name": "Gourmet Staffing Ltd",
        "category": "Cook / Chef",
        "city": "Mumbai",
        "salary_range": "\u20b925,000 / month",
        "work_schedule": "Full-time (Live-out)",
        "description": "Chef needed for continental meals."
    })
    client.post("/logout")

    # 2. Worker applies
    login_client(client, "worker@example.test", "DemoWorker123!")
    client.post("/jobs/1/apply", data={
        "proposed_salary": "\u20b928,000 / month",
        "note": "Experienced continental chef."
    })

    # 3. Worker proposes negotiation offer
    res_prop = client.post("/negotiate/1/propose", data={
        "salary_offer": "\u20b928,000 / month",
        "work_schedule": "9:00 AM - 5:00 PM",
        "joining_date": "2026-11-15",
        "benefits_terms": "Sundays off, Travel allowance",
        "notes": "Looking forward to working with Gourmet Staffing."
    }, follow_redirects=True)
    assert res_prop.status_code == 200
    assert b"submitted successfully" in res_prop.data
    client.post("/logout")

    # 4. Employer counter-offers
    login_client(client, "employer@example.test", "DemoEmployer123!")
    res_counter = client.post("/negotiate/1/propose", data={
        "salary_offer": "\u20b926,000 / month",
        "work_schedule": "9:00 AM - 5:00 PM",
        "joining_date": "2026-11-15",
        "benefits_terms": "Sundays off, Annual bonus, Lunch on duty",
        "notes": "We can offer \u20b926,000 with full meal perks."
    }, follow_redirects=True)
    assert res_counter.status_code == 200
    client.post("/logout")

    # 5. Worker accepts employer's counter-offer (negotiation id 2)
    login_client(client, "worker@example.test", "DemoWorker123!")
    res_accept = client.post("/negotiate/2/accept", follow_redirects=True)
    assert res_accept.status_code == 200
    assert b"agreed to the terms" in res_accept.data.lower()

    # 6. Worker views formal employment agreement slip
    res_slip = client.get("/negotiations/2/agreement")
    assert res_slip.status_code == 200
    assert b"employment agreement" in res_slip.data.lower()
    assert b"26,000" in res_slip.data
    assert b"Gourmet Staffing" in res_slip.data

def test_negotiation_decline_flow(client):
    # 1. Employer creates job
    login_client(client, "employer@example.test", "DemoEmployer123!")
    client.post("/jobs/new", data={
        "title": "Elderly Care Assistant",
        "company_name": "Apex Facility Services",
        "category": "Elderly Care",
        "city": "Mumbai",
        "salary_range": "\u20b915,000 / month",
        "work_schedule": "Part-time (Morning)",
        "description": "Morning elder care support."
    })
    client.post("/logout")

    # 2. Worker applies
    login_client(client, "worker@example.test", "DemoWorker123!")
    client.post("/jobs/1/apply", data={"note": "Applying."})

    # 3. Worker proposes negotiation offer
    client.post("/negotiate/1/propose", data={
        "salary_offer": "\u20b935,000 / month",
        "notes": "Expected higher pay."
    })
    client.post("/logout")

    # 4. Employer declines offer
    login_client(client, "employer@example.test", "DemoEmployer123!")
    res_dec = client.post("/negotiate/1/decline", follow_redirects=True)
    assert res_dec.status_code == 200
    assert b"offer declined" in res_dec.data.lower()

def test_export_to_mysql_creates_valid_dump(app, tmp_path):
    output_file = tmp_path / "dump.sql"
    db_path = app.config["DATABASE_PATH"]
    res = export_sqlite_to_mysql(db_path, output_file)
    assert res is True
    assert output_file.exists()
    content = output_file.read_text(encoding="utf-8")
    assert "helperhub_db" in content
    assert "INSERT INTO `users`" in content
