"""Registration categories, OTP extraction, and strong password generation."""

from backend.app.services import job_signup_otp, job_signup_playbooks, job_signup_service, job_source_instructions


def test_registration_category_from_login_flags():
    assert job_source_instructions.registration_required_from_instructions(
        {"login_required_to_search": False, "login_required_to_apply": True}
    )
    assert job_source_instructions.registration_category_from_instructions(
        {"login_required_to_search": False, "login_required_to_apply": True}
    ) == "required"
    assert not job_source_instructions.registration_required_from_instructions(
        {"login_required_to_search": False, "login_required_to_apply": False}
    )
    assert job_source_instructions.registration_category_from_instructions(
        {"login_required_to_search": False, "login_required_to_apply": False}
    ) == "not_required"


def test_strong_password_has_classes_and_length():
    pw = job_signup_service.generate_strong_password(20)
    assert len(pw) == 20
    assert any(c.isupper() for c in pw)
    assert any(c.islower() for c in pw)
    assert any(c.isdigit() for c in pw)
    assert any(c in "!@#$%^&*()-_=+" for c in pw)
    # Uniqueness across calls
    assert job_signup_service.generate_strong_password(20) != pw


def test_extract_otp_prefers_verification_context():
    text = "Hello\nYour verification code is 482913\nThanks"
    assert job_signup_otp.extract_otp(text) == "482913"


def test_pick_otp_from_naukri_mail():
    messages = [
        {
            "subject": "Naukri OTP",
            "from": {"email": "noreply@naukri.com", "name": "Naukri"},
            "body_text": "Your OTP is 554433 for login",
        }
    ]
    assert job_signup_otp.pick_otp_from_messages("naukri", messages) == "554433"


def test_naukri_and_linkedin_playbooks_automatable():
    naukri = job_signup_playbooks.playbook_for("naukri")
    linkedin = job_signup_playbooks.playbook_for("linkedin")
    facebook = job_signup_playbooks.playbook_for("facebook-jobs")
    assert naukri is not None and not naukri.assisted_only
    assert linkedin is not None and not linkedin.assisted_only
    assert facebook is not None and not facebook.assisted_only
    keys = job_signup_playbooks.automatable_keys()
    assert "naukri" in keys
    assert "linkedin" in keys
    assert "facebook-jobs" in keys
