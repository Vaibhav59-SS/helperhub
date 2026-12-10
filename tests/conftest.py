import os
import shutil
import tempfile
import pytest
from pathlib import Path

from app import create_app
from database import init_db
from config import TestConfig

@pytest.fixture
def app():
    # Create temp directory for test database and uploads
    temp_dir = tempfile.mkdtemp()
    test_db = Path(temp_dir) / "test.sqlite3"
    test_uploads = Path(temp_dir) / "uploads"
    test_uploads.mkdir(parents=True, exist_ok=True)

    class CustomTestConfig(TestConfig):
        DATABASE_PATH = test_db
        UPLOAD_FOLDER = test_uploads
        TESTING = True
        WTF_CSRF_ENABLED = False

    app = create_app(CustomTestConfig)

    with app.app_context():
        init_db(test_db)
        yield app

    # Cleanup temp directory
    shutil.rmtree(temp_dir, ignore_errors=True)

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def runner(app):
    return app.test_cli_runner()

def login_client(client, email, password):
    return client.post("/login", data={"email": email, "password": password}, follow_redirects=True)
