import base64

from app.services.parser_service import EmailParser


def part(mime, text, **extra):
    data = base64.urlsafe_b64encode(
        text if isinstance(text, bytes) else text.encode()
    ).decode()
    return {"mimeType": mime, "body": {"data": data}, **extra}


def test_finds_text_nested_beside_an_attachment():
    payload = {
        "mimeType": "multipart/mixed",
        "body": {},
        "parts": [
            {
                "mimeType": "multipart/alternative",
                "body": {},
                "parts": [part("text/plain", "Adobe is hiring"), part("text/html", "<p>x</p>")],
            },
            {"mimeType": "application/pdf", "filename": "jd.pdf", "body": {"attachmentId": "a"}},
        ],
    }
    assert EmailParser.get_body(payload) == "Adobe is hiring"


def test_html_only_mail_keeps_the_link_behind_a_button():
    payload = part("text/html", '<style>p{}</style><a href="https://recruit.thapar.edu/jobs/1">Apply</a>')
    body = EmailParser.get_body(payload)
    assert "p{}" not in body
    assert EmailParser.extract_links(body) == ["https://recruit.thapar.edu/jobs/1"]


def test_bad_bytes_do_not_stop_the_sync():
    assert "hiring" in EmailParser.get_body(part("text/plain", b"\xff hiring"))


def test_links_drop_surrounding_punctuation():
    text = "See <https://recruit.thapar.edu/jobs/2>, or (https://example.com/a)."
    assert EmailParser.extract_links(text) == [
        "https://recruit.thapar.edu/jobs/2",
        "https://example.com/a",
    ]
