import pytest
from tests.conftest import login_client

def test_app_starts(client):
    """Test 1: Application starts successfully and renders landing page."""
    response = client.get("/")
    assert response.status_code == 200
    assert b"HelperHub" in response.data

def test_database_initialization(app):
    """Test 2: Database initializes with seed accounts."""
    with app.app_context():
        from database import get_db
        db = get_db(app.config["DATABASE_PATH"])
        admin = db.execute("SELECT * FROM users WHERE email = 'admin@example.test'").fetchone()
        assert admin is not None
        assert admin["role"] == "admin"

def test_worker_registration(client):
    """Test 3: Worker registration works with password confirmation."""
    response = client.post("/register", data={
        "name": "Sunita Patil",
        "email": "sunita@example.test",
        "role": "worker",
        "phone": "9800011111",
        "password": "Password123!",
        "confirm_password": "Password123!"
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"Sunita Patil" in response.data

def test_employer_registration(client):
    """Test 4: Employer registration works."""
    response = client.post("/register", data={
        "name": "Karan Malhotra",
        "email": "karan@example.test",
        "role": "employer",
        "phone": "9800022222",
        "password": "Password123!",
        "confirm_password": "Password123!"
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"Karan Malhotra" in response.data

def test_login_and_logout(client):
    """Test 5: Login and logout work correctly."""
    # Login as demo worker
    res = login_client(client, "worker@example.test", "DemoWorker123!")
    assert res.status_code == 200
    assert b"Ramesh Sharma" in res.data

    # Logout
    res_logout = client.post("/logout", follow_redirects=True)
    assert res_logout.status_code == 200
    assert b"signed out" in res_logout.data.lower()

def test_invalid_login(client):
    """Test 6: Invalid login is handled gracefully."""
    res = login_client(client, "worker@example.test", "WrongPassword!")
    assert res.status_code == 200
    assert b"Invalid email or password" in res.data

def test_duplicate_registration_prevented(client):
    """Test: Duplicate email addresses are rejected."""
    # Register first time
    client.post("/register", data={
        "name": "Duplicate Test",
        "email": "duplicate@example.test",
        "role": "worker",
        "phone": "9800033333",
        "password": "Password123!",
        "confirm_password": "Password123!"
    })
    # Log out so session is clear
    client.post("/logout")

    # Try registering again with same email
    res2 = client.post("/register", data={
        "name": "Duplicate Test Two",
        "email": "duplicate@example.test",
        "role": "worker",
        "phone": "9800033334",
        "password": "Password123!",
        "confirm_password": "Password123!"
    }, follow_redirects=True)
    assert b"already exists" in res2.data.lower()

def test_password_mismatch(client):
    """Test: Passwords that do not match are rejected."""
    res = client.post("/register", data={
        "name": "Mismatch Test",
        "email": "mismatch@example.test",
        "role": "worker",
        "phone": "9800044444",
        "password": "Password123!",
        "confirm_password": "DifferentPassword!"
    }, follow_redirects=True)
    assert b"do not match" in res.data.lower()

def test_name_validation_rejects_digits(client):
    """Test: Registration rejects names containing digits."""
    res = client.post("/register", data={
        "name": "Ramesh123",
        "email": "digits_name@example.test",
        "role": "worker",
        "phone": "9800055555",
        "password": "Password123!",
        "confirm_password": "Password123!"
    }, follow_redirects=True)
    assert b"cannot contain special symbols or digits" in res.data

def test_name_validation_rejects_special_symbols(client):
    """Test: Registration rejects names containing special symbols."""
    for bad_name in ["John@Doe", "Sunita#Patil", "Worker_Name", "Anita-Roy!"]:
        res = client.post("/register", data={
            "name": bad_name,
            "email": f"bad_name_{abs(hash(bad_name))}@example.test",
            "role": "worker",
            "phone": "9800055555",
            "password": "Password123!",
            "confirm_password": "Password123!"
        }, follow_redirects=True)
        assert b"cannot contain special symbols or digits" in res.data

def test_mobile_validation_rejects_non_10_digits(client):
    """Test: Registration rejects mobile numbers not exactly 10 digits."""
    # Too short (9 digits)
    res_short = client.post("/register", data={
        "name": "Valid Name",
        "email": "short_phone@example.test",
        "role": "worker",
        "phone": "987654321",
        "password": "Password123!",
        "confirm_password": "Password123!"
    }, follow_redirects=True)
    assert b"Mobile number must be exactly 10 digits" in res_short.data

    # Too long (11 digits)
    res_long = client.post("/register", data={
        "name": "Valid Name",
        "email": "long_phone@example.test",
        "role": "worker",
        "phone": "98765432100",
        "password": "Password123!",
        "confirm_password": "Password123!"
    }, follow_redirects=True)
    assert b"Mobile number must be exactly 10 digits" in res_long.data

    # Contains letters or symbols
    res_chars = client.post("/register", data={
        "name": "Valid Name",
        "email": "chars_phone@example.test",
        "role": "worker",
        "phone": "+9198765432",
        "password": "Password123!",
        "confirm_password": "Password123!"
    }, follow_redirects=True)
    assert b"Mobile number must be exactly 10 digits" in res_chars.data

def test_unknown_route_404(client):
    """Test 25: Unknown routes display friendly 404 error page."""
    res = client.get("/nonexistent-page-url-xyz")
    assert res.status_code == 404
    assert b"404" in res.data
    assert b"Page Not Found" in res.data
