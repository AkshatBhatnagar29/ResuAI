from datetime import datetime

from app.graph.nodes.validate_url import validate_url_node
from app.graph.router import ats_router
from app.scheduler import email_scheduler


def test_deadline_reaches_the_calendar_without_a_resume():
    assert ats_router({"status": "ATS_MATCH_SKIPPED", "job_id": 4}) == "calendar_sync"
    assert ats_router({"status": "ATS_MATCH_FAILED", "job_id": None}) == "finish"


def test_only_the_recruitsage_host_is_scraped(monkeypatch):
    monkeypatch.setattr("app.graph.nodes.validate_url.update_email_stage", lambda *a: None)

    def valid(url):
        return validate_url_node({"email_id": 1, "recruitsage_url": url, "errors": []})["url_valid"]

    assert valid("https://recruit.thapar.edu:443/jobs/1")
    assert not valid("https://evil-recruit.thapar.edu/jobs/1")
    assert not valid("https://recruit.thapar.edu.evil.com/")


def test_failing_email_backs_off(monkeypatch):
    monkeypatch.setattr(email_scheduler, "_retries", {})
    assert email_scheduler._retry_is_due(1)
    email_scheduler._schedule_retry(1)
    assert not email_scheduler._retry_is_due(1)
    first = email_scheduler._retries[1][1]
    email_scheduler._schedule_retry(1)
    assert email_scheduler._retries[1][1] > first
    for _ in range(20):
        email_scheduler._schedule_retry(1)
    wait = email_scheduler._retries[1][1] - datetime.now()
    assert wait <= email_scheduler.MAX_RETRY_DELAY
