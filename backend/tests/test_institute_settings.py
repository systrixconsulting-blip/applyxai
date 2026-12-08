"""Campus settings: custom domain request and frontend theme."""

import pytest
from sqlalchemy import func, select

from backend.app.core.errors import AppError
from backend.app.models import (
    DomainVerificationStatus,
    Institute,
    InstituteDomain,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    User,
)
from backend.app.services import institute_service
from backend.app.services.workspace import user_payload


def _campus(db):
    user = User(email="dean@example.com", password_hash="x")
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([user, institute])
    db.commit()
    return user, institute


def test_save_settings_stores_theme_and_requests_custom_domain(db):
    user, institute = _campus(db)
    institute_service.save_settings(db, institute, {
        "frontend_theme": "forest",
        "custom_domain": "Students.Harbor.edu.in",
    }, actor=user)
    db.commit()
    db.refresh(institute)
    assert institute.settings["frontend_theme"] == "forest"
    assert institute.settings["custom_domain"] == "students.harbor.edu.in"
    domain = db.scalar(select(InstituteDomain).where(InstituteDomain.hostname == "students.harbor.edu.in"))
    assert domain is not None
    assert domain.institute_id == institute.id
    assert domain.is_active is False
    assert domain.verification_status == DomainVerificationStatus.PENDING

    institute_service.save_settings(db, institute, {
        "custom_domain": "students.harbor.edu.in",
        "frontend_theme": "forest",
    }, actor=user)
    db.commit()
    count = db.scalar(
        select(func.count()).select_from(InstituteDomain).where(
            InstituteDomain.hostname == "students.harbor.edu.in",
        )
    )
    assert count == 1


def test_clearing_custom_domain_keeps_the_registered_name(db):
    user, institute = _campus(db)
    institute_service.save_settings(db, institute, {"custom_domain": "harbor.edu.in"}, actor=user)
    institute_service.save_settings(db, institute, {"custom_domain": ""}, actor=user)
    db.commit()
    db.refresh(institute)
    assert institute.settings["custom_domain"] == ""
    assert db.scalar(select(InstituteDomain).where(InstituteDomain.hostname == "harbor.edu.in")) is not None


def test_platform_hostname_and_unknown_theme_are_rejected(db):
    user, institute = _campus(db)
    with pytest.raises(AppError) as domain:
        institute_service.save_settings(db, institute, {"custom_domain": "campus.applyxai.com"}, actor=user)
    assert domain.value.code == "NOT_CUSTOM_DOMAIN"
    with pytest.raises(AppError) as theme:
        institute_service.save_settings(db, institute, {"frontend_theme": "rainbow"}, actor=user)
    assert theme.value.code == "THEME_UNKNOWN"


def test_white_label_settings_are_stored_and_published_on_the_session(db):
    user, institute = _campus(db)
    institute_service.save_settings(db, institute, {
        "white_label_enabled": True,
        "brand_name": "  Harbor   Campus ",
        "logo_url": "https://cdn.harbor.edu.in/logo.png",
        "hide_platform_name": True,
        "support_email": "Help@Harbor.edu.in",
    }, actor=user)
    db.commit()
    db.refresh(institute)
    assert institute.settings["white_label_enabled"] is True
    assert institute.settings["brand_name"] == "Harbor Campus"
    assert institute.settings["logo_url"] == "https://cdn.harbor.edu.in/logo.png"
    assert institute.settings["hide_platform_name"] is True
    assert institute.settings["support_email"] == "help@harbor.edu.in"
    db.add(InstituteMember(
        institute_id=institute.id, user_id=user.id, role=InstituteMemberRole.ADMIN, status="active",
    ))
    db.commit()
    published = user_payload(db, user)["white_label"]
    assert published["enabled"] is True
    assert published["brand_name"] == "Harbor Campus"
    assert published["logo_url"] == "https://cdn.harbor.edu.in/logo.png"
    assert published["hide_platform_name"] is True
    assert published["support_email"] == "help@harbor.edu.in"


def test_campus_links_cover_subdomain_custom_subdomain_and_custom_domain(db):
    from backend.app.services import domain_service

    user, institute = _campus(db)
    institute_service.save_settings(db, institute, {"custom_domain": "students.harbor.edu.in"}, actor=user)
    domain_service.register_domain(db, user, institute.id, "harbor.applyxai.com")
    domain_service.register_domain(db, user, institute.id, "harbor.edu.in")
    db.commit()
    links = institute_service.campus_links(db, institute)
    assert links == {
        "subdomain": "https://harbor.applyxai.com",
        "custom_subdomain": "https://students.harbor.edu.in",
        "custom_domain": "https://harbor.edu.in",
    }


def test_white_label_falls_back_to_the_campus_name(db):
    _user, institute = _campus(db)
    institute_service.save_settings(db, institute, {"white_label_enabled": True, "brand_name": ""})
    published = institute_service.white_label_of(institute)
    assert published is not None
    assert published["brand_name"] == "Harbor"


def test_white_label_rejects_unsafe_logo_and_email(db):
    user, institute = _campus(db)
    with pytest.raises(AppError) as logo:
        institute_service.save_settings(db, institute, {"logo_url": "http://cdn.harbor.edu.in/logo.png"}, actor=user)
    assert logo.value.code == "LOGO_URL_INVALID"
    with pytest.raises(AppError) as mail:
        institute_service.save_settings(db, institute, {"support_email": "not-an-email"}, actor=user)
    assert mail.value.code == "SUPPORT_EMAIL_INVALID"


def test_campus_mailbox_is_stored_encrypted_and_used_for_candidate_mail(db, monkeypatch):
    monkeypatch.setattr("backend.app.core.config.settings.SECRET_KEY", "x" * 32)
    _user, institute = _campus(db)
    institute_service.save_settings(db, institute, {
        "smtp_enabled": True,
        "smtp_host": "SMTP.Harbor.edu.in",
        "smtp_port": 465,
        "smtp_username": "mailer@harbor.edu.in",
        "smtp_from_address": "Students@Harbor.edu.in",
        "smtp_password": "mailbox-secret",
    })
    db.commit()
    db.refresh(institute)
    assert institute.settings["smtp_host"] == "smtp.harbor.edu.in"
    assert institute.settings["smtp_from_address"] == "students@harbor.edu.in"
    assert institute.settings["smtp_password_encrypted"] not in ("", "mailbox-secret")
    assert "mailbox-secret" not in institute.settings["smtp_password_encrypted"]

    published = institute_service.public_settings(institute)
    assert published["smtp_password_configured"] is True
    assert published["smtp_port"] == 465
    assert "smtp_password" not in published
    assert "smtp_password_encrypted" not in published
    assert "mailbox-secret" not in str(published)

    from backend.app.services.email_service import ConsoleEmailSender, SmtpEmailSender, get_email_sender

    sender = get_email_sender(db, institute)
    assert isinstance(sender, SmtpEmailSender)
    assert sender._smtp.host == "smtp.harbor.edu.in"
    assert sender._smtp.port == 465
    assert sender._smtp.password == "mailbox-secret"

    institute_service.save_settings(db, institute, {"brand_name": "Harbor"})
    db.refresh(institute)
    assert institute_service.public_settings(institute)["smtp_password_configured"] is True
    assert get_email_sender(db, institute)._smtp.password == "mailbox-secret"

    institute_service.save_settings(db, institute, {"smtp_enabled": False})
    assert isinstance(get_email_sender(db, institute), ConsoleEmailSender)


def test_campus_mailbox_rejects_a_bad_host_and_from_address(db):
    _user, institute = _campus(db)
    with pytest.raises(AppError) as host:
        institute_service.save_settings(db, institute, {"smtp_host": "not a host"})
    assert host.value.code == "SMTP_HOST_INVALID"
    with pytest.raises(AppError) as sender:
        institute_service.save_settings(db, institute, {"smtp_from_address": "not-an-email"})
    assert sender.value.code == "SMTP_FROM_INVALID"


def test_home_page_layout_is_stored_and_unknown_layouts_are_rejected(db):
    user, institute = _campus(db)
    institute_service.save_settings(db, institute, {"site_layout": "spotlight", "frontend_theme": "rose"}, actor=user)
    db.commit()
    db.refresh(institute)
    assert institute.settings["site_layout"] == "spotlight"
    assert institute_service.site_layout_of(institute) == "spotlight"
    with pytest.raises(AppError) as caught:
        institute_service.save_settings(db, institute, {"site_layout": "neon"}, actor=user)
    assert caught.value.code == "LAYOUT_UNKNOWN"


def test_reserved_hostname_is_not_taken_from_another_campus(db):
    user, institute = _campus(db)
    other = Institute(name="Other", email="other@example.com", status=InstituteStatus.ACTIVE)
    db.add(other)
    db.commit()
    institute_service.save_settings(db, other, {"custom_domain": "shared.edu.in"}, actor=user)
    with pytest.raises(AppError) as caught:
        institute_service.save_settings(db, institute, {"custom_domain": "shared.edu.in"}, actor=user)
    assert caught.value.code == "HOSTNAME_RESERVED"


def test_managed_students_get_auto_white_label_even_when_toggle_is_off(db):
    _user, institute = _campus(db)
    institute.settings = {
        **(institute.settings or {}),
        "white_label_enabled": False,
        "brand_name": "",
        "logo_url": f"/api/institute/logo/{institute.id}/mark.png",
    }
    db.commit()
    staff = institute_service.white_label_of(institute)
    assert staff["enabled"] is False
    student = institute_service.white_label_of(institute, for_managed_student=True)
    assert student["enabled"] is True
    assert student["brand_name"] == "Harbor"
    assert student["hide_platform_name"] is True
    assert student["logo_url"].startswith("/api/institute/logo/")
