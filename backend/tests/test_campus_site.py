"""Public campus brochure on an institute hostname."""

from backend.app.models import (
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
    Institute,
    InstituteDomain,
    InstituteStatus,
)


def _campus(db, *, name, hostname, status, settings, phone=""):
    institute = Institute(
        name=name,
        email=f"{hostname.split('.')[0]}@example.com",
        phone=phone,
        institute_type="COACHING",
        gstin="29ABCDE1234F1Z5",
        status=status,
        settings=settings,
    )
    db.add(institute)
    db.flush()
    db.add(InstituteDomain(
        institute_id=institute.id,
        hostname=hostname,
        domain_type=DomainType.PLATFORM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.NOT_REQUIRED,
        routing_status=DomainRoutingStatus.NOT_CONFIGURED,
        ssl_status=DomainSslStatus.PENDING,
        is_active=False,
    ))
    db.commit()
    return institute


def test_pending_campus_host_returns_the_institute_site(api, db):
    _campus(
        db,
        name="ABC Coaching",
        hostname="abc-coaching.applyxai.com",
        status=InstituteStatus.PENDING,
        phone="9990001111",
        settings={
            "frontend_theme": "violet",
            "site_layout": "studio",
            "white_label_enabled": True,
            "brand_name": "ABC Campus",
            "support_email": "help@abc.test",
            "hide_platform_name": True,
            "logo_url": "javascript:alert(1)",
            "invite_note": "private",
        },
    )
    response = api.get("http://abc-coaching.applyxai.com/api/site/campus")
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["display_name"] == "ABC Campus"
    assert body["name"] == "ABC Coaching"
    assert body["theme"] == "violet"
    assert body["layout"] == "studio"
    assert body["hostname"] == "abc-coaching.applyxai.com"
    assert body["support_email"] == "help@abc.test"
    assert body["phone"] == "9990001111"
    assert body["logo_url"] == ""
    assert body["hide_platform_name"] is True
    assert body["setup_pending"] is True
    assert "gstin" not in body
    assert "invite_note" not in body
    assert "settings" not in body


def test_unknown_and_closed_hosts_are_not_a_campus(api, db):
    _campus(
        db,
        name="Closed Campus",
        hostname="closed-campus.applyxai.com",
        status=InstituteStatus.CLOSED,
        settings={},
    )
    closed = api.get("http://closed-campus.applyxai.com/api/site/campus")
    unknown = api.get("http://missing.applyxai.com/api/site/campus")
    platform = api.get("/api/site/campus")
    assert closed.status_code == 404
    assert unknown.status_code == 404
    assert platform.status_code == 404


def test_active_campus_uses_its_own_name_when_white_label_is_off(api, db):
    _campus(
        db,
        name="abc coaching",
        hostname="harbor-campus.applyxai.com",
        status=InstituteStatus.ACTIVE,
        settings={"frontend_theme": "ocean", "white_label_enabled": False, "brand_name": "Hidden Brand"},
    )
    response = api.get("http://harbor-campus.applyxai.com/api/site/campus")
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["display_name"] == "abc coaching"
    assert body["theme"] == "ocean"
    assert body["setup_pending"] is False
    assert body["suspended"] is False
    assert body["hide_platform_name"] is True
    assert body["login_brand"]["display_name"] == "Hidden Brand"
    assert body["login_brand"]["theme"] == "ocean"
    assert body["login_brand"]["hide_platform_name"] is True


def test_campus_login_brand_for_seat_email(api, db):
    from backend.app.models import AssignmentStatus, InstituteAssignment

    institute = _campus(
        db,
        name="Skill Hub",
        hostname="skill-hub.applyxai.com",
        status=InstituteStatus.ACTIVE,
        settings={
            "frontend_theme": "forest",
            "white_label_enabled": False,
            "brand_name": "Skill Hub Careers",
            "logo_url": "/api/institute/logo/demo.png",
        },
    )
    db.add(InstituteAssignment(
        institute_id=institute.id,
        candidate_email="student@skillhub.test",
        status=AssignmentStatus.ACTIVE,
    ))
    db.commit()

    found = api.get("/api/site/campus-login-brand", params={"email": "student@skillhub.test"})
    assert found.status_code == 200, found.text
    brand = found.json()["data"]["brand"]
    assert brand["display_name"] == "Skill Hub Careers"
    assert brand["theme"] == "forest"
    assert brand["logo_url"] == "/api/institute/logo/demo.png"
    assert brand["hide_platform_name"] is True

    missing = api.get("/api/site/campus-login-brand", params={"email": "nobody@example.com"})
    assert missing.status_code == 200
    assert missing.json()["data"]["brand"] is None
