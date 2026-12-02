from types import SimpleNamespace

from evaluation.dataset_loader import load_email_rows


class FakeQuery:
    def __init__(self, rows):
        self.rows = rows

    def order_by(self, *args, **kwargs):
        return self

    def filter(self, *args, **kwargs):
        return self

    def offset(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def all(self):
        return self.rows


class FakeSession:
    def query(self, model):
        return FakeQuery([
            SimpleNamespace(id=1, gmail_message_id="m1", subject="Role", sender="Recruiter", body="Hello", processed=False, created_at=None),
            SimpleNamespace(id=2, gmail_message_id="m2", subject="Event", sender="Invite", body="Talk", processed=False, created_at=None),
        ])


def test_load_email_rows_reads_only_dataset(monkeypatch):
    monkeypatch.setattr("evaluation.dataset_loader.SessionLocal", lambda: FakeSession())

    rows = load_email_rows(limit=1, offset=1)
    assert len(rows) == 2
    assert rows[0].subject == "Role"
    assert rows[1].subject == "Event"
