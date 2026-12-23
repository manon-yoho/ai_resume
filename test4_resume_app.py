import io, json
from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from resume_app import app, get_llm

GOOD = json.dumps({"skills": ["Python", "SQL"], "score": 80, "reasoning": "Good match"})
client = TestClient(app)

@pytest.fixture
def llm():
    mock = MagicMock(return_value=GOOD)
    app.dependency_overrides[get_llm] = lambda: mock
    yield mock
    app.dependency_overrides.clear()

def post(name="cv.txt", data=b"Python and SQL developer"):
    return client.post("/analyze", files={"file": (name, data)})

def test_success(llm):
    r = post()
    assert r.status_code == 200
    assert r.json()["skills"] == ["Python", "SQL"]
    assert llm.call_count == 1

def test_invalid_json_then_success(llm):
    llm.side_effect = ["not json", GOOD]
    r = post()
    assert r.status_code == 200
    assert r.json()["score"] == 80
    assert llm.call_count == 2

def test_empty_file(llm):
    assert post(data=b"").status_code == 400
    llm.assert_not_called()

def test_wrong_type(llm):
    assert post(name="photo.png", data=b"abc").status_code == 415
    llm.assert_not_called()

def test_always_invalid_json(llm):
    llm.return_value = "nope"
    assert post().status_code == 502
    assert llm.call_count == 3

def test_broken_pdf(llm):
    assert post(name="cv.pdf", data=b"not a pdf").status_code == 400

def test_pdf_without_text(llm):
    writer, buf = PdfWriter(), io.BytesIO()
    writer.add_blank_page(width=200, height=200)
    writer.write(buf)
    assert post(name="cv.pdf", data=buf.getvalue()).status_code == 400
