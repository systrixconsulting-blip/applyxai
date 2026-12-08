from __future__ import annotations

import imaplib
from email.message import EmailMessage

import pytest

from backend.app.core.config import settings
from backend.tests.conftest import csrf_headers
from backend.app.services import gmail_vault_service, mail_apply_service, mailbox_service
from backend.tests.test_job_brief import agent, alice  # noqa: F401  (shared fixtures)


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "x" * 40)


def _mail(subject, sender, body, html=False, attachment=None):
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"], msg["Date"] = subject, sender, "jobs@gmail.com", "Fri, 04 Dec 2026 10:00:00 +0000"
    if html:
        msg.set_content("x")
        msg.clear_content()
        msg.set_content(body, subtype="html")
    else:
        msg.set_content(body)
    if attachment:
        msg.add_attachment(b"%PDF-1.4", maintype="application", subtype="pdf", filename=attachment)
    return msg.as_bytes()


class FakeImap:
    MESSAGES = {
        b"1": _mail("Welcome to Acme", "Acme HR <hr@acme.com>", "Hello there"),
        b"2": _mail("Verify your account", "no-reply@portal.com", "<p>Your code is <b>123456</b></p>", html=True),
        b"3": _mail("Interview invite", "Bob <bob@acme.com>", "Please see attached", attachment="agenda.pdf"),
    }

    def __init__(self):
        self.selected = None
        self.seen_peek = []

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren \\Sent) "/" "[Gmail]/Sent Mail"']

    def select(self, name, readonly=False):
        assert readonly is True
        self.selected = name
        return "OK", [b"3"]

    def uid(self, command, *args):
        if command == "SEARCH":
            return "OK", [b" ".join(self.MESSAGES)]
        uid, spec = args
        self.seen_peek.append(spec)
        assert "PEEK" in spec
        out = []
        for u in uid.split(","):
            raw = self.MESSAGES[u.encode()]
            if "HEADER.FIELDS" in spec:
                head = raw.split(b"\n\n", 1)[0] + b"\r\n\r\n"
                out.append((f"{u} (UID {u} FLAGS (\\Seen) BODY[HEADER.FIELDS (FROM)] {{{len(head)}}}".encode(), head))
            else:
                out.append((f"{u} (UID {u} FLAGS () BODY[] {{{len(raw)}}}".encode(), raw))
            out.append(b")")
        return "OK", out

    def logout(self):
        return "BYE", []


@pytest.fixture
def imap(monkeypatch):
    fake = FakeImap()
    monkeypatch.setattr(mailbox_service, "_connect", lambda address, password: fake)
    return fake


def _configure(db, alice):  # noqa: F811
    gmail_vault_service.store_gmail(db, alice.user.id, "jobs-alice@gmail.com", "abcdefghijklmnop")
    db.commit()


def test_mailbox_needs_a_configured_gmail(alice, agent):  # noqa: F811
    r = agent.get(f"/api/internal/portals/mailbox/{alice.user.id}/messages")
    assert r.status_code == 409 and r.json()["error"]["code"] == "MAILBOX_NOT_CONFIGURED"


def test_lists_newest_first_and_never_marks_mail_read(alice, agent, db, imap):  # noqa: F811
    _configure(db, alice)
    data = agent.get(f"/api/internal/portals/mailbox/{alice.user.id}/messages").json()["data"]
    assert data["account"] == "jobs-alice@gmail.com" and data["total"] == 3
    assert [m["uid"] for m in data["items"]] == ["3", "2", "1"]
    first = data["items"][2]
    assert first["subject"] == "Welcome to Acme" and first["from"] == {"name": "Acme HR", "email": "hr@acme.com"}
    assert imap.selected == '"INBOX"'
    assert all("PEEK" in spec for spec in imap.seen_peek)


def test_sent_folder_uses_the_gmail_special_use_name(alice, agent, db, imap):  # noqa: F811
    _configure(db, alice)
    agent.get(f"/api/internal/portals/mailbox/{alice.user.id}/messages?folder=sent")
    assert imap.selected == '"[Gmail]/Sent Mail"'
    assert agent.get(f"/api/internal/portals/mailbox/{alice.user.id}/messages?folder=nope").status_code == 422


def test_message_detail_turns_html_into_text_and_lists_attachments(alice, agent, db, imap):  # noqa: F811
    _configure(db, alice)
    html_msg = agent.get(f"/api/internal/portals/mailbox/{alice.user.id}/messages/2").json()["data"]
    assert "123456" in html_msg["body"] and "<b>" not in html_msg["body"]
    with_file = agent.get(f"/api/internal/portals/mailbox/{alice.user.id}/messages/3").json()["data"]
    assert with_file["attachments"][0]["name"] == "agenda.pdf"
    assert agent.get(f"/api/internal/portals/mailbox/{alice.user.id}/messages/abc").status_code == 422


def test_a_candidate_not_assigned_to_the_agent_is_off_limits(alice, agent, db, imap, make_user):  # noqa: F811
    _configure(db, alice)
    other = make_user("other@example.com")
    del other
    from sqlalchemy import select
    from backend.app.models import User
    stranger = db.scalar(select(User).where(User.email == "other@example.com"))
    assert agent.get(f"/api/internal/portals/mailbox/{stranger.id}/messages").status_code in (403, 404)


def test_a_rejected_app_password_and_a_handed_over_gmail_are_explained(alice, agent, db, monkeypatch):  # noqa: F811
    _configure(db, alice)

    def reject(address, password):
        raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")

    monkeypatch.setattr(mailbox_service, "_connect", reject)
    r = agent.get(f"/api/internal/portals/mailbox/{alice.user.id}/messages")
    assert r.status_code == 502 and r.json()["error"]["code"] == "MAILBOX_AUTH_FAILED"
    gmail_vault_service.handover(db, alice.user.id, actor_user_id=agent.user.id)
    db.commit()
    r = agent.get(f"/api/internal/portals/mailbox/{alice.user.id}/messages")
    assert r.status_code == 409 and r.json()["error"]["code"] == "MAILBOX_REVOKED"


def test_sent_application_mail_keeps_its_text_for_the_outbox(alice, agent, db, monkeypatch):  # noqa: F811
    sent = []

    class Sender:
        def deliver(self, email):
            sent.append(email)

    _configure(db, alice)
    monkeypatch.setattr(mail_apply_service, "candidate_sender", lambda _db, _candidate_id: Sender())
    mail_apply_service.send_mail_apply(
        db, candidate=alice.user, job=None, to_email="hr@acme.com", subject="Application for QA", body="Dear team",
        resume_id=None, resume_bytes=b"pdf", resume_filename="alice.pdf",
    )
    db.commit()
    items = agent.get(f"/api/internal/portals/mail-history?candidate_id={alice.user.id}").json()["data"]["items"]
    assert items[0]["body"] == "Dear team" and items[0]["attachment_name"] == "alice.pdf" and items[0]["status"] == "sent"
    assert sent and "ApplyXAI" not in sent[0].body  # the candidate's own words, not branded platform mail


def test_applications_go_out_through_the_candidates_gmail_never_the_platform(alice, agent, db, monkeypatch):  # noqa: F811
    refused = agent.post("/api/internal/portals/mail-apply", json={
        "candidate_id": str(alice.user.id), "to_email": "hr@acme.com", "subject": "Application", "body": "Dear team",
    }, headers=csrf_headers(agent))
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "MAILBOX_NOT_CONFIGURED"
    _configure(db, alice)
    seen = {}

    class FakeSmtp:
        def __init__(self, host, port, timeout=0, context=None):
            seen["host"], seen["port"] = host, port

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def login(self, user, password):
            seen["login"] = user

        def send_message(self, message):
            seen["from"], seen["to"] = message["From"], message["To"]

    monkeypatch.setattr("backend.app.services.email_service.smtplib.SMTP_SSL", FakeSmtp)
    done = agent.post("/api/internal/portals/mail-apply", json={
        "candidate_id": str(alice.user.id), "to_email": "hr@acme.com", "subject": "Application", "body": "Dear team",
    }, headers=csrf_headers(agent))
    assert done.status_code == 200 and done.json()["data"]["status"] == "sent", done.text
    assert seen["host"] == "smtp.gmail.com" and seen["port"] == 465
    assert seen["login"] == seen["from"] == "jobs-alice@gmail.com" and seen["to"] == "hr@acme.com"
    options = agent.get(f"/api/internal/portals/mail-apply/options?candidate_id={alice.user.id}").json()["data"]
    assert options["gmail"]["configured"] is True and options["resumes"] == []
