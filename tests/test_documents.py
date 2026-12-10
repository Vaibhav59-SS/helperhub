import io
from pathlib import Path
import pytest
from tests.conftest import login_client

def test_worker_can_upload_allowed_document(client, app):
    """Test 16: Worker can upload an allowed PDF/PNG/JPG document."""
    login_client(client, "worker@example.test", "DemoWorker123!")

    # Valid PDF content (starts with %PDF)
    pdf_content = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
    data = {
        "document_type": "Aadhaar / ID Card (Masked)",
        "consent": "yes",
        "note": "Reference ends 4321",
        "document": (io.BytesIO(pdf_content), "id_card.pdf")
    }

    response = client.post("/verification", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert response.status_code == 200
    assert b"Document uploaded successfully" in response.data or b"queued for manual review" in response.data

def test_invalid_file_uploads_rejected(client):
    """Test 17: Disallowed extensions or executable files are rejected."""
    login_client(client, "worker@example.test", "DemoWorker123!")

    # Attempt to upload .exe file
    exe_content = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff"
    data = {
        "document_type": "Driving License",
        "consent": "yes",
        "document": (io.BytesIO(exe_content), "malware.exe")
    }
    res = client.post("/verification", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert b"Unsupported file format" in res.data or b"Use a PDF" in res.data or b"error" in res.data.lower()

    # Attempt to upload .txt disguised as .pdf (signature mismatch)
    fake_pdf = b"This is plain text without pdf magic bytes."
    data2 = {
        "document_type": "Driving License",
        "consent": "yes",
        "document": (io.BytesIO(fake_pdf), "fake.pdf")
    }
    res2 = client.post("/verification", data=data2, content_type="multipart/form-data", follow_redirects=True)
    assert b"does not match" in res2.data.lower() or b"error" in res2.data.lower()

def test_uploaded_document_stored_without_encryption(client, app):
    """Test 18: Uploaded documents are stored as ordinary plain files, not encrypted."""
    login_client(client, "worker@example.test", "DemoWorker123!")

    pdf_magic = b"%PDF-1.5 Sample unencrypted document payload for verification."
    data = {
        "document_type": "Police Clearance Certificate",
        "consent": "yes",
        "document": (io.BytesIO(pdf_magic), "police_clearance.pdf")
    }
    client.post("/verification", data=data, content_type="multipart/form-data")

    # Inspect file directly on server disk in upload folder
    with app.app_context():
        from database import get_db
        db = get_db(app.config["DATABASE_PATH"])
        doc = db.execute("SELECT storage_filename FROM documents ORDER BY id DESC LIMIT 1").fetchone()
        assert doc is not None

        file_path = Path(app.config["UPLOAD_FOLDER"]) / doc["storage_filename"]
        assert file_path.exists()

        disk_bytes = file_path.read_bytes()
        # Verify the raw bytes on disk contain the plain original PDF header without encryption
        assert disk_bytes.startswith(b"%PDF-1.5")
        assert b"Sample unencrypted document payload" in disk_bytes

def test_unauthorized_user_cannot_download_private_documents(client):
    """Test 19: Users cannot download another user's private documents."""
    # Worker 1 uploads document
    login_client(client, "worker@example.test", "DemoWorker123!")
    pdf_content = b"%PDF-1.4\nTest Document Content"
    client.post("/verification", data={
        "document_type": "Driving License",
        "consent": "yes",
        "document": (io.BytesIO(pdf_content), "license.pdf")
    }, content_type="multipart/form-data")
    client.post("/logout")

    # Employer tries to download worker's document directly via worker download route
    login_client(client, "employer@example.test", "DemoEmployer123!")
    res_emp = client.get("/worker/documents/1/download")
    assert res_emp.status_code == 403

    # Anonymous user tries to download
    client.post("/logout")
    res_anon = client.get("/worker/documents/1/download")
    assert res_anon.status_code in (302, 401, 403)

def test_admin_can_review_document_and_worker_sees_status(client):
    """Test 20 & 21: Admin reviews document and worker sees updated review decision."""
    # Worker uploads document
    login_client(client, "worker@example.test", "DemoWorker123!")
    pdf_content = b"%PDF-1.4\nTest Certificate"
    client.post("/verification", data={
        "document_type": "Prior Experience Certificate",
        "consent": "yes",
        "document": (io.BytesIO(pdf_content), "cert.pdf")
    }, content_type="multipart/form-data")
    client.post("/logout")

    # Admin reviews document
    login_client(client, "admin@example.test", "DemoAdmin123!")
    res_review = client.post("/admin/documents/1/review", data={
        "status": "Verified",
        "review_note": "Document verified against experience record."
    }, follow_redirects=True)
    assert res_review.status_code == 200
    assert b"Verified" in res_review.data
    client.post("/logout")

    # Worker views dashboard / verification center
    login_client(client, "worker@example.test", "DemoWorker123!")
    res_worker = client.get("/verification")
    assert res_worker.status_code == 200
    assert b"Verified" in res_worker.data
    assert b"Document verified against experience record" in res_worker.data
