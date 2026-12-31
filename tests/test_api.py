"""API tests against a real PostgreSQL. Set TEST_DATABASE_URL to run them."""

import os
from datetime import datetime, timedelta

import pymupdf
import pytest

TEST_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set")


@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    import app.api.resume as resume_api
    import app.main as main
    import app.services.resume_service as resume_service
    from app.database.base import Base
    from app.database.dependencies import get_db
    from app.schemas.ats_match import ATSMatchResult
    from app.schemas.parsed_resume import ParsedResume
    from app.services.service_container import ServiceContainer

    engine = create_engine(TEST_URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)

    class FakeLLM:
        def parse_resume(self, text):
            return ParsedResume(name="Riya", email="r@example.edu", phone=None)

        def match_resume_job(self, parsed_resume, parsed_job):
            if parsed_job["company"] == "Broken":
                raise RuntimeError("LLM down")
            return ATSMatchResult(
                overall_score=72, skill_score=80, experience_score=60,
                education_score=90, keyword_score=70, certification_score=0,
            )

    monkeypatch.setattr(ServiceContainer, "groq_service", FakeLLM())
    monkeypatch.setattr(resume_api, "SessionLocal", session)
    monkeypatch.setattr(resume_service, "UPLOAD_DIR", tmp_path)

    def override():
        db = session()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[get_db] = override
    # Not used as a context manager, so startup (Gmail, scheduler) never runs.
    client = TestClient(main.app, raise_server_exceptions=False)
    yield client, session, tmp_path
    main.app.dependency_overrides.clear()
    engine.dispose()


def make_pdf(text="Resume text about Python and SQL projects. " * 10):
    doc = pymupdf.open()
    doc.new_page().insert_textbox((50, 50, 500, 700), text)
    return doc.tobytes()


def upload(client, content, user_id=1, name="riya.pdf"):
    return client.post(
        f"/resumes/upload/{user_id}",
        files={"file": (name, content, "application/pdf")},
    )


def add_user(client):
    return client.post("/users", json={"name": "Riya", "email": "r@example.edu"})


def add_job(session, n=1, **fields):
    from app.models.emails import Email
    from app.models.job import Job

    with session() as db:
        email = Email(gmail_message_id=f"m{n}", links=[])
        db.add(email)
        db.flush()
        job = Job(email_id=email.id, **fields)
        db.add(job)
        db.commit()
        return job.id


def test_upload_keeps_the_file_name_and_scores_every_job(env):
    client, session, _ = env
    add_user(client)
    add_job(session, 1, company="Broken", skills_required=["SQL"])
    add_job(session, 2, company="Adobe", skills_required=["SQL"])

    response = upload(client, make_pdf())
    assert response.status_code == 200
    assert response.json()["resume"]["file_name"] == "riya.pdf"

    matches = client.get("/ats/resume/1").json()
    assert [(m["job_id"], m["overall_score"]) for m in matches] == [(2, 72)]


def test_unreadable_pdf_is_a_400_and_keeps_the_old_resume(env):
    client, _, folder = env
    add_user(client)
    upload(client, make_pdf())

    assert upload(client, b"%PDF-garbage", name="bad.pdf").status_code == 400
    assert upload(client, make_pdf("short"), name="scan.pdf").status_code == 400

    [resume] = client.get("/resumes/").json()
    assert resume["file_name"] == "riya.pdf" and resume["parsed_resume"]
    assert len(list(folder.iterdir())) == 1


def test_replacing_and_deleting_a_resume_removes_the_pdf(env):
    client, _, folder = env
    add_user(client)
    upload(client, make_pdf())
    upload(client, make_pdf(), name="v2.pdf")
    assert len(list(folder.iterdir())) == 1

    assert client.delete("/resumes/1").status_code == 200
    assert list(folder.iterdir()) == []


def test_upload_for_an_unknown_user_is_a_404(env):
    client, _, folder = env
    assert upload(client, make_pdf(), user_id=99).status_code == 404
    assert list(folder.iterdir()) == []


def test_jobs_with_null_lists_and_odd_limits(env):
    client, session, _ = env
    deadline = datetime.now() + timedelta(days=3)
    add_job(
        session, company="Adobe", batch="2026, 2027", skills_required=None,
        application_deadline=deadline.strftime("%d %B %Y"),
    )
    [job] = client.get("/jobs/").json()
    assert job["skills_required"] == []
    assert job["deadline_at"].startswith(deadline.strftime("%Y-%m-%dT23:59"))
    assert client.get("/jobs/latest?limit=-1").status_code == 422
    assert len(client.get("/jobs/search?batch=2027").json()) == 1


def test_calendar_sync_without_a_date_explains_itself(env):
    client, session, _ = env
    job_id = add_job(session, company="Sprinklr", application_deadline="ASAP")
    response = client.post(f"/calendar/sync/{job_id}")
    assert response.status_code == 404
    assert "ASAP" in response.json()["detail"]


def test_log_pages_escape_email_subjects(env, monkeypatch, tmp_path):
    import app.main as main

    client, _, _ = env
    monkeypatch.setattr(main, "LOGS_DIR", tmp_path)
    (tmp_path / "app.out.log").write_text("subject='<script>alert(1)</script>'")
    for page in ("/logs", "/status"):
        assert "<script>" not in client.get(page).text
