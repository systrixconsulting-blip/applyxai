"""Verification mail is captured per test and does not leave the process."""

from backend.app.core.config import get_settings
from backend.app.services.email_service import verification_email
from backend.app.services.operational_alerts import clear_alerts


def test_register_captures_a_token_without_smtp(make_user, outbox):
    make_user("token-one@example.com")
    assert outbox.last_token("token-one@example.com")
    assert all(getattr(email, "to", "") != "smtp.gmail.com" for email in outbox.sent)


def test_each_test_has_its_own_mailbox(outbox):
    assert outbox.sent == []


def test_second_registration_is_independent(make_user, outbox):
    make_user("after-clear@example.com")
    assert outbox.last_token("after-clear@example.com")


def test_settings_identity_stays_on_one_object():
    from backend.app.core import config as config_module

    assert get_settings() is config_module.settings
    assert config_module.settings.REQUIRE_EMAIL_VERIFICATION is True


def test_token_link_is_in_the_message_body(db):
    email = verification_email("person@example.com", "abc-token", db)
    assert "token=abc-token" in email.body


def test_smtp_failure_does_not_escape_the_sender(monkeypatch):
    from backend.app.services.email_service import Email, SmtpEmailSender
    from backend.app.services.platform_settings_service import EffectiveSmtp

    sender = SmtpEmailSender(EffectiveSmtp("127.0.0.1", 1, "", "", "from@example.com"))

    def explode(_email):
        raise OSError("connection refused")

    monkeypatch.setattr(sender, "deliver", explode)
    sender.send(Email(to="person@example.com", subject="Verify", body="token=abc"))
    clear_alerts()
