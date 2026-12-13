"""Seed vadithya449 / abc coaching institute with 10 full rows per campus list entity."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from backend.app.core.database import SessionLocal
from backend.app.models.campus_os import (
    InstituteAssessment,
    InstituteAssessmentQuestion,
    InstituteBatch,
    InstituteCertificate,
    InstituteCertificateTemplate,
    InstituteCourse,
    InstituteDocument,
    InstituteEvent,
    InstituteFeePlan,
    InstituteLiveClass,
    InstituteLocation,
    InstituteMediaAsset,
    InstituteParentLink,
    InstituteReferralCode,
    InstituteSocialAccount,
    InstituteSocialPost,
    InstituteStudentFee,
    InstituteTrainer,
)
from backend.app.models.enums import AssignmentStatus
from backend.app.models.institute import Institute, InstituteAssignment
from backend.app.models.institute_contact import InstituteContactRequest
from backend.app.models.user import User, UserProfile
from backend.app.core.security import hash_password

INSTITUTE_ID = uuid.UUID("fbd5a6a5-04dd-44d3-b102-542e341da1c6")
OWNER_EMAIL = "vadithya449@gmail.com"
TARGET = 10


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _count(db, model) -> int:
    return int(db.scalar(select(func.count()).select_from(model).where(model.institute_id == INSTITUTE_ID)) or 0)


def _ensure_students(db, institute: Institute) -> list[InstituteAssignment]:
    rows = list(db.scalars(
        select(InstituteAssignment).where(InstituteAssignment.institute_id == INSTITUTE_ID)
        .order_by(InstituteAssignment.created_at.asc())
    ).all())
    need = max(0, TARGET - len(rows))
    first_names = ["Asha", "Rahul", "Diya", "Karan", "Isha", "Nikhil", "Pooja", "Aditya", "Sneha", "Varun",
                   "Anvi", "Harsh", "Kiara", "Yash", "Tara"]
    last_names = ["Patel", "Sharma", "Reddy", "Nair", "Gupta", "Khan", "Joshi", "Das", "Iyer", "Mehta"]
    for i in range(need):
        idx = len(rows) + i + 1
        email = f"student{idx:02d}.abc@applyxai.test"
        user = db.scalar(select(User).where(User.email == email))
        phone = f"+9198765{10000 + idx}"
        if user is None:
            user = User(
                email=email,
                password_hash=hash_password("Student@123"),
                first_name=first_names[i % len(first_names)],
                last_name=last_names[i % len(last_names)],
                is_verified=True,
                is_active=True,
            )
            db.add(user)
            db.flush()
            db.add(UserProfile(
                user_id=user.id,
                phone=phone,
                headline="Campus student",
                summary="Dummy seeded student for institute list demos.",
                skills=["Python", "SQL", "Communication"],
                preferred_locations=[["Hyderabad", "Bengaluru", "Pune", "Chennai", "Mumbai"][i % 5]],
                experience_years=0,
            ))
            db.flush()
        row = InstituteAssignment(
            institute_id=institute.id,
            student_user_id=user.id,
            candidate_email=email,
            invited_by_user_id=None,
            status=AssignmentStatus.ACTIVE,
            accepted_at=_now(),
            note=f"Dummy campus student #{idx} for list UI demos.",
            details={
                "education": "B.Tech CSE",
                "batch": f"2026-{idx:02d}",
                "city": ["Hyderabad", "Bengaluru", "Pune", "Chennai", "Mumbai"][i % 5],
                "skills": ["Python", "SQL", "Communication", "React"][: 2 + (i % 3)],
                "phone": phone,
            },
        )
        db.add(row)
        rows.append(row)
    db.flush()
    return list(db.scalars(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == INSTITUTE_ID,
            InstituteAssignment.student_user_id.is_not(None),
        )
    ).all())


def _ensure_locations(db, institute: Institute) -> list[InstituteLocation]:
    rows = list(db.scalars(select(InstituteLocation).where(InstituteLocation.institute_id == INSTITUTE_ID)).all())
    cities = [
        ("Madhapur Campus", "Hyderabad", "Telangana", "500081", "Road No 2, Hitec City"),
        ("Gachibowli Hub", "Hyderabad", "Telangana", "500032", "Financial District"),
        ("Koramangala Center", "Bengaluru", "Karnataka", "560034", "80 Feet Road"),
        ("Whitefield Lab", "Bengaluru", "Karnataka", "560066", "ITPL Main Road"),
        ("Hinjewadi Studio", "Pune", "Maharashtra", "411057", "Phase 1"),
        ("Baner Learning Hub", "Pune", "Maharashtra", "411045", "Baner Road"),
        ("OMR Classroom", "Chennai", "Tamil Nadu", "600119", "Sholinganallur"),
        ("Andheri West Wing", "Mumbai", "Maharashtra", "400053", "Lokhandwala"),
        ("Salt Lake Block", "Kolkata", "West Bengal", "700091", "Sector V"),
        ("Civil Lines Annex", "Delhi", "Delhi", "110054", "Near Metro"),
    ]
    for i in range(max(0, TARGET - len(rows))):
        idx = len(rows) + i
        name, city, state, pin, line = cities[idx % len(cities)]
        if any(r.name == name and r.city == city for r in rows):
            name = f"{name} {idx + 1}"
        row = InstituteLocation(
            institute_id=institute.id,
            name=name,
            address_line=line,
            city=city,
            state=state,
            postal_code=pin,
            phone=f"+9140{2000000 + idx}",
            is_primary=(len(rows) + i == 0),
            hostname="",
            status="active",
        )
        db.add(row)
        rows.append(row)
    db.flush()
    return list(db.scalars(select(InstituteLocation).where(InstituteLocation.institute_id == INSTITUTE_ID)).all())


def _ensure_batches(db, institute: Institute, courses: list[InstituteCourse], locations: list[InstituteLocation]) -> list[InstituteBatch]:
    rows = list(db.scalars(select(InstituteBatch).where(InstituteBatch.institute_id == INSTITUTE_ID)).all())
    for i in range(max(0, TARGET - len(rows))):
        course = courses[i % len(courses)] if courses else None
        loc = locations[i % len(locations)] if locations else None
        start = _now() + timedelta(days=7 * i)
        row = InstituteBatch(
            institute_id=institute.id,
            course_id=course.id if course else uuid.uuid4(),
            location_id=loc.id if loc else None,
            name=f"Batch {chr(65 + (i % 26))}-{2026}-{i + 1:02d}",
            starts_on=start,
            ends_on=start + timedelta(days=90),
            status=["upcoming", "ongoing", "upcoming", "completed"][i % 4],
        )
        db.add(row)
        rows.append(row)
    db.flush()
    return rows


def _ensure_live_classes(db, institute: Institute, courses, trainers, batches) -> None:
    if _count(db, InstituteLiveClass) >= TARGET:
        return
    titles = [
        "Orientation & tooling setup",
        "Live coding clinic",
        "Resume bullet workshop",
        "Mock interview round 1",
        "System design intro",
        "SQL drills with mentors",
        "Portfolio demo night",
        "Company drive briefing",
        "Soft skills circle",
        "Capstone mid-review",
    ]
    existing = _count(db, InstituteLiveClass)
    for i in range(TARGET - existing):
        idx = existing + i
        start = _now() + timedelta(days=idx, hours=10)
        row = InstituteLiveClass(
            institute_id=institute.id,
            course_id=courses[idx % len(courses)].id if courses else None,
            batch_id=batches[idx % len(batches)].id if batches else None,
            trainer_id=trainers[idx % len(trainers)].id if trainers else None,
            title=titles[idx % len(titles)],
            starts_at=start,
            ends_at=start + timedelta(hours=1, minutes=30),
            join_url=f"https://zoom.example/j/{100000 + idx}",
            status=["scheduled", "scheduled", "completed", "cancelled"][idx % 4],
            agenda=(
                f"Full agenda for {titles[idx % len(titles)]}.\n"
                f"1) Warm-up quiz (10 min)\n2) Concept walkthrough (30 min)\n"
                f"3) Hands-on exercise (35 min)\n4) Q&A and homework (15 min).\n"
                f"Bring laptop, charger, and your latest project README."
            ),
            meeting_mode=["online", "offline", "hybrid"][idx % 3],
            invitee_user_ids=[],
        )
        db.add(row)
    db.flush()


def _ensure_assessments(db, institute: Institute, courses, trainers) -> None:
    if _count(db, InstituteAssessment) >= TARGET:
        return
    titles = [
        "Foundations checkpoint",
        "SQL mid-term",
        "Frontend UI quiz",
        "Backend API test",
        "Aptitude sprint",
        "Behavioral STAR quiz",
        "Cloud basics exam",
        "QA scenario paper",
        "Capstone readiness",
        "Final placement mock test",
    ]
    existing = _count(db, InstituteAssessment)
    for i in range(TARGET - existing):
        idx = existing + i
        row = InstituteAssessment(
            institute_id=institute.id,
            course_id=courses[idx % len(courses)].id if courses else None,
            trainer_id=trainers[idx % len(trainers)].id if trainers else None,
            assessment_code=f"ASM-{2026}-{idx + 1:03d}",
            assessment_type=["quiz", "exam", "practice"][idx % 3],
            category=["Technical", "Aptitude", "Soft skills"][idx % 3],
            difficulty=["easy", "medium", "hard"][idx % 3],
            title=titles[idx % len(titles)],
            instructions=(
                f"Complete {titles[idx % len(titles)]} without external help. "
                f"You have timed sections. Review answers before submit. "
                f"Negative marking is off. Contact mentors if the proctor link fails."
            ),
            pass_percent=50 + (idx % 4) * 5,
            time_limit_minutes=30 + (idx % 5) * 10,
            max_attempts=1 + (idx % 2),
            total_marks=20,
            shuffle_questions=True,
            is_published=idx % 2 == 0,
            status=["draft", "published", "published", "archived"][idx % 4],
            starts_at=_now() - timedelta(days=1),
            ends_at=_now() + timedelta(days=14 + idx),
            details={"tags": ["campus", "dummy"], "weightage": "graded"},
        )
        db.add(row)
        db.flush()
        for qn in range(1, 5):
            db.add(InstituteAssessmentQuestion(
                institute_id=institute.id,
                assessment_id=row.id,
                title=f"Q{qn}",
                question_type="mcq",
                prompt=f"Dummy question {qn} for {row.title}: pick the best answer.",
                choices=[
                    {"id": "a", "text": "Option A — correct conceptual answer"},
                    {"id": "b", "text": "Option B — common distractor"},
                    {"id": "c", "text": "Option C — incomplete answer"},
                    {"id": "d", "text": "Option D — unrelated"},
                ],
                correct_choice_ids=["a"],
                points=5,
                sort_order=qn,
                details={},
            ))
    db.flush()


def _ensure_events(db, institute: Institute, locations) -> None:
    if _count(db, InstituteEvent) >= TARGET:
        return
    titles = [
        ("Campus hiring drive — IT services", "placement"),
        ("Alumni mentor AMA", "community"),
        ("Hackathon weekend", "competition"),
        ("Women in tech meetup", "community"),
        ("Resume clinic open day", "workshop"),
        ("Startup founder talk", "talk"),
        ("Cloud lab demo day", "workshop"),
        ("Parent orientation evening", "orientation"),
        ("Open source contribution day", "workshop"),
        ("Final showcase & awards", "showcase"),
    ]
    existing = _count(db, InstituteEvent)
    for i in range(TARGET - existing):
        idx = existing + i
        title, etype = titles[idx % len(titles)]
        start = _now() + timedelta(days=3 + idx * 2, hours=16)
        slug = f"event-{idx + 1:02d}-{etype}"
        row = InstituteEvent(
            institute_id=institute.id,
            location_id=locations[idx % len(locations)].id if locations else None,
            event_code=f"EVT-{idx + 1:03d}",
            event_type=etype,
            category="Campus",
            slug=slug,
            title=title,
            summary=f"Join ABC Coaching for {title.lower()} with mentors, partners, and students.",
            body_html=(
                f"<p>{title} brings students, mentors, and hiring partners together.</p>"
                f"<h2>Agenda</h2><ul><li>Welcome & goals</li><li>Main session</li>"
                f"<li>Breakout mentoring</li><li>Networking</li></ul>"
                f"<h2>Who should attend</h2><p>Active campus students and recent alumni.</p>"
                f"<h2>What to bring</h2><p>Resume PDF, laptop, and one project demo link.</p>"
            ),
            cover_url=["/institute-hero.jpg", "/interview-prep.jpg", "/resume-studio.jpg"][idx % 3],
            meeting_url=f"https://meet.example/abc-{idx + 1}" if idx % 2 == 0 else "",
            venue=locations[idx % len(locations)].name if locations else "Main campus",
            starts_at=start,
            ends_at=start + timedelta(hours=3),
            capacity=40 + idx * 5,
            status=["draft", "published", "published", "cancelled"][idx % 4],
            is_published=idx % 4 != 0,
            details={"rsvp_required": True, "dress_code": "smart casual", "partners": ["ApplyXAI", "Local HR"]},
        )
        db.add(row)
    db.flush()


def _ensure_fee_plans_and_fees(db, institute: Institute, courses, students) -> None:
    plans = list(db.scalars(select(InstituteFeePlan).where(InstituteFeePlan.institute_id == INSTITUTE_ID)).all())
    for i in range(max(0, TARGET - len(plans))):
        course = courses[i % len(courses)] if courses else None
        plan = InstituteFeePlan(
            institute_id=institute.id,
            course_id=course.id if course else None,
            name=f"{course.title if course else 'Program'} fee plan {i + 1}",
            total_cents=4990000 + i * 250000,
            currency="INR",
            installment_count=1 + (i % 4),
            status="active",
        )
        db.add(plan)
        plans.append(plan)
    db.flush()

    if _count(db, InstituteStudentFee) >= TARGET or not students:
        return
    existing = _count(db, InstituteStudentFee)
    labels = ["Admission fee", "Tuition installment 1", "Tuition installment 2", "Lab fee", "Exam fee",
              "Placement support", "Hostel deposit", "Library fee", "Certification fee", "Transport fee"]
    for i in range(TARGET - existing):
        idx = existing + i
        student = students[idx % len(students)]
        plan = plans[idx % len(plans)]
        status = ["due", "paid", "overdue", "due", "refunded"][idx % 5]
        row = InstituteStudentFee(
            institute_id=institute.id,
            fee_plan_id=plan.id,
            user_id=student.student_user_id,
            course_id=plan.course_id,
            label=labels[idx % len(labels)],
            amount_cents=1500000 + idx * 100000,
            currency="INR",
            due_at=_now() + timedelta(days=7 * (idx - 3)),
            paid_at=_now() - timedelta(days=2) if status == "paid" else None,
            refunded_cents=50000 if status == "refunded" else 0,
            refund_note="Partial goodwill refund" if status == "refunded" else "",
            status=status,
        )
        db.add(row)
    db.flush()


def _ensure_certificates(db, institute: Institute, courses, students) -> None:
    tmpl = db.scalar(select(InstituteCertificateTemplate).where(
        InstituteCertificateTemplate.institute_id == INSTITUTE_ID
    ).limit(1))
    if tmpl is None:
        tmpl = InstituteCertificateTemplate(
            institute_id=institute.id,
            name="ABC Default",
            title_line="Certificate of Completion",
            subtitle="Awarded for successfully completing the programme",
            signatory_name="Campus Director",
            signatory_title="ABC Coaching",
            body_html="<p>This certifies that the student completed all required modules.</p>",
            is_default=True,
            status="active",
        )
        db.add(tmpl)
        db.flush()
    if _count(db, InstituteCertificate) >= TARGET or not students:
        return
    existing = _count(db, InstituteCertificate)
    for i in range(TARGET - existing):
        idx = existing + i
        student = students[idx % len(students)]
        course = courses[idx % len(courses)] if courses else None
        su = db.get(User, student.student_user_id) if student.student_user_id else None
        student_name = f"{su.first_name} {su.last_name}".strip() if su else student.candidate_email
        code = f"ABC{secrets.token_hex(4).upper()}"
        row = InstituteCertificate(
            institute_id=institute.id,
            template_id=tmpl.id,
            course_id=course.id if course else None,
            user_id=student.student_user_id,
            public_code=code,
            certificate_number=f"CERT-2026-{idx + 1:04d}",
            student_name=student_name,
            course_title=course.title if course else "Campus Programme",
            grade=["A", "A-", "B+", "Distinction"][idx % 4],
            score_percent=70 + (idx % 25),
            completion_date=(_now() - timedelta(days=idx * 3)).date().isoformat(),
            validity="Lifetime",
            batch_name=f"Batch-{idx + 1:02d}",
            trainer_name="Mentor Desk",
            duration_text="4 months",
            skills_text="Problem solving, collaboration, delivery",
            remarks="Issued for demo catalogue coverage.",
            issued_at=_now() - timedelta(days=idx),
            status="issued" if idx % 5 else "revoked",
            revoke_reason="Demo revoke sample" if idx % 5 == 0 else "",
            content_hash=secrets.token_hex(16),
            details={"issuer": "ABC Coaching", "dummy": True},
        )
        if row.status == "revoked":
            row.revoked_at = _now()
        db.add(row)
    db.flush()


def _ensure_referrals(db, institute: Institute) -> None:
    if _count(db, InstituteReferralCode) >= TARGET:
        return
    existing = _count(db, InstituteReferralCode)
    partners = ["EduBridge", "SkillHub", "CampusLink", "HireNow", "LearnLab",
                "NextStep", "CareerNest", "CodeCircle", "MentorMap", "FutureForge"]
    for i in range(TARGET - existing):
        idx = existing + i
        db.add(InstituteReferralCode(
            institute_id=institute.id,
            code=f"ABC{idx + 1:02d}{secrets.token_hex(2).upper()}",
            label=f"{partners[idx % len(partners)]} partner code",
            partner_name=partners[idx % len(partners)],
            uses=idx * 3,
            is_active=idx % 4 != 0,
        ))
    db.flush()


def _ensure_social(db, institute: Institute, owner: User) -> None:
    accounts = list(db.scalars(select(InstituteSocialAccount).where(
        InstituteSocialAccount.institute_id == INSTITUTE_ID
    )).all())
    networks = ["linkedin", "instagram", "facebook", "x"]
    for i, network in enumerate(networks):
        if any(a.network == network for a in accounts):
            continue
        accounts.append(InstituteSocialAccount(
            institute_id=institute.id,
            network=network,
            account_name=f"ABC Coaching {network.title()}",
            external_id=f"demo-{network}-{i}",
            status="connected",
            connected_by_user_id=owner.id,
        ))
        db.add(accounts[-1])
    db.flush()

    if _count(db, InstituteSocialPost) >= TARGET:
        return
    existing = _count(db, InstituteSocialPost)
    bodies = [
        "Applications open for our Full Stack cohort — seats limited.",
        "Mentor tip of the week: rewrite resume bullets with metrics.",
        "Photo dump from yesterday's mock interview clinic.",
        "Congratulations to students shortlisted at IT services drives.",
        "Weekend hackathon registrations close Friday.",
        "New blog: SQL interview patterns for analyst roles.",
        "Parents orientation is next Thursday at Madhapur campus.",
        "Cloud lab demos are live this Saturday.",
        "Alumni AMA with a product engineer — RSVP now.",
        "Showcase night awards: project of the month announced.",
    ]
    for i in range(TARGET - existing):
        idx = existing + i
        db.add(InstituteSocialPost(
            institute_id=institute.id,
            created_by_user_id=owner.id,
            body=bodies[idx % len(bodies)] + " #ABCCoaching #CampusPlacements",
            variants={"linkedin": bodies[idx % len(bodies)], "instagram": bodies[idx % len(bodies)]},
            media_urls=["/institute-hero.jpg"] if idx % 2 == 0 else [],
            scheduled_at=_now() + timedelta(days=idx) if idx % 3 == 0 else None,
            status=["draft", "pending_approval", "approved", "published", "failed"][idx % 5],
        ))
    db.flush()


def _ensure_docs_and_parents(db, institute: Institute, students) -> None:
    if not students:
        return
    if _count(db, InstituteDocument) < TARGET:
        existing = _count(db, InstituteDocument)
        types = ["id_proof", "marksheet", "resume", "offer_letter", "fee_receipt",
                 "photo", "address_proof", "internship", "certificate", "other"]
        for i in range(TARGET - existing):
            idx = existing + i
            student = students[idx % len(students)]
            su = db.get(User, student.student_user_id) if student.student_user_id else None
            sname = f"{su.first_name} {su.last_name}".strip() if su else student.candidate_email
            db.add(InstituteDocument(
                institute_id=institute.id,
                user_id=student.student_user_id,
                title=f"{types[idx % len(types)].replace('_', ' ').title()} — {sname}",
                description=f"Uploaded dummy {types[idx % len(types)]} for roster demos and vault filters.",
                doc_type=types[idx % len(types)],
                file_url=["/resume-studio.jpg", "/interview-prep.jpg", "/institute-hero.jpg"][idx % 3],
                status=["active", "active", "archived", "expired"][idx % 4],
                issued_on=(_now() - timedelta(days=30 * idx)).date().isoformat(),
                expires_on=(_now() + timedelta(days=365 - 10 * idx)).date().isoformat() if idx % 3 else "",
                visibility=["staff", "student", "parent", "all"][idx % 4],
                details={"file_name": f"doc-{idx + 1}.pdf", "tags": ["dummy", types[idx % len(types)]], "notes": "Seeded for UI"},
            ))
        db.flush()

    if _count(db, InstituteParentLink) < TARGET:
        existing = _count(db, InstituteParentLink)
        for i in range(TARGET - existing):
            idx = existing + i
            student = students[idx % len(students)]
            su = db.get(User, student.student_user_id) if student.student_user_id else None
            sname = f"{su.first_name} {su.last_name}".strip() if su else student.candidate_email
            db.add(InstituteParentLink(
                institute_id=institute.id,
                student_user_id=student.student_user_id,
                guardian_name=f"Guardian {idx + 1} of {sname}",
                guardian_email=f"parent{idx + 1:02d}.abc@applyxai.test",
                guardian_phone=f"+9199000{10000 + idx}",
                relationship=["father", "mother", "guardian", "other"][idx % 4],
                access_token=secrets.token_hex(16),
                status=["active", "active", "revoked", "active"][idx % 4],
                details={"city": "Hyderabad", "is_primary_contact": idx % 2 == 0, "notify_email": True},
            ))
        db.flush()


def _ensure_media(db, institute: Institute, owner: User) -> None:
    assets = [
        ("Campus facade", "/gallery/campus-facade.jpg"),
        ("Classroom session", "/gallery/classroom-session.jpg"),
        ("Computer lab", "/gallery/computer-lab.jpg"),
        ("Student workshop", "/gallery/student-workshop.jpg"),
        ("Mentor coaching", "/gallery/mentor-coaching.jpg"),
        ("Interview prep", "/gallery/interview-prep.jpg"),
        ("Library study", "/gallery/library-study.jpg"),
        ("Campus corridor", "/gallery/campus-corridor.jpg"),
        ("Group project", "/gallery/group-project.jpg"),
        ("Placement day", "/gallery/placement-day.jpg"),
        ("Coding lab", "/gallery/coding-lab.jpg"),
        ("Graduation moment", "/gallery/graduation-moment.jpg"),
    ]
    rows = list(db.scalars(
        select(InstituteMediaAsset).where(InstituteMediaAsset.institute_id == institute.id)
        .order_by(InstituteMediaAsset.sort_order.asc(), InstituteMediaAsset.created_at.asc())
    ).all())
    # Refresh existing rows onto unique real public assets.
    for idx, row in enumerate(rows[: len(assets)]):
        title, url = assets[idx]
        row.kind = "image"
        row.url = url
        row.title = title
        row.alt = f"{title} — ABC Coaching campus gallery"
        row.sort_order = idx
        row.is_public = True
        if not row.uploaded_by_user_id:
            row.uploaded_by_user_id = owner.id
    existing = len(rows)
    if existing >= TARGET:
        db.flush()
        return
    for i in range(TARGET - existing):
        idx = existing + i
        title, url = assets[idx % len(assets)]
        db.add(InstituteMediaAsset(
            institute_id=institute.id,
            kind="image",
            url=url,
            title=title if idx < len(assets) else f"{title} #{idx + 1}",
            alt=f"{title} — ABC Coaching campus gallery",
            sort_order=idx,
            is_public=True,
            uploaded_by_user_id=owner.id,
        ))
    db.flush()


def _ensure_pipeline(db, institute: Institute, students: list[InstituteAssignment]) -> None:
    """10 applications / interviews / offers for campus students."""
    if not students:
        return
    from backend.app.models import Application, Job
    from backend.app.models.candidate_pipeline import CandidateInterview, CandidateOffer
    from backend.app.models.enums import ApplicationStatus

    user_ids = [s.student_user_id for s in students if s.student_user_id]
    app_count = int(db.scalar(select(func.count()).select_from(Application).where(Application.user_id.in_(user_ids))) or 0)
    if app_count < TARGET:
        for i in range(TARGET - app_count):
            idx = app_count + i
            student = students[idx % len(students)]
            title = ["Software Engineer", "Data Analyst", "QA Engineer", "DevOps Associate", "UI Designer"][idx % 5]
            company = ["Infosys", "TCS", "Wipro", "Accenture", "Freshworks", "Zoho", "Amazon", "Flipkart", "Razorpay", "Swiggy"][idx % 10]
            job = Job(
                external_id=f"abc-demo-job-{idx + 1}-{secrets.token_hex(3)}",
                platform="manual",
                title=title,
                company=company,
                location=["Hyderabad", "Bengaluru", "Pune", "Chennai", "Remote"][idx % 5],
                job_url=f"https://jobs.example/abc/{idx + 1}",
                description=(
                    f"{title} at {company}. Dummy campus placement JD #{idx + 1} for ABC Coaching demos. "
                    f"Responsibilities include delivery, collaboration, and continuous learning. "
                    f"Required skills: communication, problem solving, and role fundamentals."
                ),
                responsibilities="Own assigned work, collaborate with mentors, ship weekly demos.",
                required_skills=["Communication", "Problem solving", "Git"],
                preferred_skills=["SQL", "Python"],
                employment_type="full_time",
                work_setting="hybrid",
                experience_level="entry",
                listing_status="active",
                industry="IT Services",
                company_key=company.lower(),
                title_key=title.lower(),
            )
            db.add(job)
            db.flush()
            status = [
                ApplicationStatus.APPLIED, ApplicationStatus.QUEUED, ApplicationStatus.FAILED,
                ApplicationStatus.SKIPPED, ApplicationStatus.APPLIED,
            ][idx % 5]
            db.add(Application(
                user_id=student.student_user_id,
                job_id=job.id,
                status=status,
                applied_at=_now() - timedelta(days=idx) if status == ApplicationStatus.APPLIED else None,
                failure_reason="Demo failure" if status == ApplicationStatus.FAILED else "",
            ))
        db.flush()

    int_count = int(db.scalar(select(func.count()).select_from(CandidateInterview).where(
        CandidateInterview.user_id.in_(user_ids)
    )) or 0)
    if int_count < TARGET:
        for i in range(TARGET - int_count):
            idx = int_count + i
            student = students[idx % len(students)]
            db.add(CandidateInterview(
                user_id=student.student_user_id,
                job_title=["Software Engineer", "Analyst", "QA"][idx % 3],
                company=["Infosys", "TCS", "Wipro", "Zoho", "Freshworks"][idx % 5],
                round_name=["HR", "Technical 1", "Technical 2", "Manager"][idx % 4],
                mode=["video", "phone", "onsite", "assessment"][idx % 4],
                status=["scheduled", "completed", "cancelled", "no_show"][idx % 4],
                scheduled_at=_now() + timedelta(days=idx - 2, hours=11),
                interviewer=f"Interviewer {idx + 1}",
                location_or_link="https://meet.example/interview" if idx % 2 == 0 else "Hyderabad campus",
                notes=f"Dummy interview #{idx + 1} for campus pipeline list demos.",
            ))
        db.flush()

    off_count = int(db.scalar(select(func.count()).select_from(CandidateOffer).where(
        CandidateOffer.user_id.in_(user_ids)
    )) or 0)
    if off_count < TARGET:
        for i in range(TARGET - off_count):
            idx = off_count + i
            student = students[idx % len(students)]
            db.add(CandidateOffer(
                user_id=student.student_user_id,
                job_title=["Graduate Engineer", "Analyst", "Associate Consultant"][idx % 3],
                company=["Infosys", "TCS", "Accenture", "Cognizant", "Capgemini"][idx % 5],
                status=["offered", "negotiating", "accepted", "declined", "withdrawn"][idx % 5],
                compensation=f"₹{4 + idx % 6}.5 LPA",
                offered_on=(_now() - timedelta(days=idx)).date(),
                joining_on=(_now() + timedelta(days=30 + idx)).date() if idx % 2 == 0 else None,
                notes=f"Dummy offer #{idx + 1} seeded for institute offers page.",
            ))
        db.flush()


def _ensure_enquiries(db, institute: Institute) -> None:
    existing = int(db.scalar(select(func.count()).select_from(InstituteContactRequest).where(
        InstituteContactRequest.institute_id == INSTITUTE_ID
    )) or 0)
    if existing >= TARGET:
        return
    subjects = [
        "Interested in Full Stack cohort",
        "Need fee installment details",
        "Parent wants campus tour",
        "Transfer from another institute",
        "Corporate training enquiry",
        "Scholarship eligibility",
        "Weekend batch availability",
        "Placement support for alumni",
        "Hostel and transport options",
        "Custom company drive booking",
    ]
    stages = ["new", "contacted", "qualified", "enrolled", "lost", "read", "archived", "new", "contacted", "qualified"]
    for i in range(TARGET - existing):
        idx = existing + i
        db.add(InstituteContactRequest(
            institute_id=institute.id,
            name=f"Lead {idx + 1} Prospect",
            email=f"lead{idx + 1:02d}@example.com",
            phone=f"+9198{20000000 + idx}",
            subject=subjects[idx % len(subjects)],
            message=(
                f"{subjects[idx % len(subjects)]}. "
                f"Please share syllabus PDF, upcoming batch dates, and counselor callback slot. "
                f"Preferred city: {['Hyderabad', 'Bengaluru', 'Pune'][idx % 3]}."
            ),
            status=stages[idx % len(stages)],
            hostname="abc-coaching.applyxai.test",
            source_ip="127.0.0.1",
        ))
    db.flush()


def main() -> None:
    db = SessionLocal()
    try:
        institute = db.get(Institute, INSTITUTE_ID)
        if institute is None:
            raise SystemExit(f"Institute {INSTITUTE_ID} not found")
        owner = db.scalar(select(User).where(User.email == OWNER_EMAIL))
        if owner is None:
            raise SystemExit(f"Owner {OWNER_EMAIL} not found")

        students = _ensure_students(db, institute)
        locations = _ensure_locations(db, institute)
        courses = list(db.scalars(select(InstituteCourse).where(InstituteCourse.institute_id == INSTITUTE_ID)).all())
        trainers = list(db.scalars(select(InstituteTrainer).where(InstituteTrainer.institute_id == INSTITUTE_ID)).all())
        if len(courses) < TARGET or len(trainers) < TARGET:
            print("NOTE: courses/trainers below 10 — run scripts/seed_abc_campus_catalog.py first if needed.")

        batches = _ensure_batches(db, institute, courses, locations)
        _ensure_live_classes(db, institute, courses, trainers, batches)
        _ensure_assessments(db, institute, courses, trainers)
        _ensure_events(db, institute, locations)
        _ensure_fee_plans_and_fees(db, institute, courses, students)
        _ensure_certificates(db, institute, courses, students)
        _ensure_referrals(db, institute)
        _ensure_social(db, institute, owner)
        _ensure_docs_and_parents(db, institute, students)
        _ensure_media(db, institute, owner)
        _ensure_enquiries(db, institute)
        _ensure_pipeline(db, institute, students)

        db.commit()

        print(f"Seeded dummy campus data for {OWNER_EMAIL} / {institute.name}")
        checks = [
            ("students", InstituteAssignment),
            ("locations", InstituteLocation),
            ("courses", InstituteCourse),
            ("trainers", InstituteTrainer),
            ("batches", InstituteBatch),
            ("live_classes", InstituteLiveClass),
            ("assessments", InstituteAssessment),
            ("events", InstituteEvent),
            ("fee_plans", InstituteFeePlan),
            ("student_fees", InstituteStudentFee),
            ("certificates", InstituteCertificate),
            ("referrals", InstituteReferralCode),
            ("social_posts", InstituteSocialPost),
            ("documents", InstituteDocument),
            ("parent_links", InstituteParentLink),
            ("media", InstituteMediaAsset),
        ]
        for label, model in checks:
            print(f"  {label}: {_count(db, model)}")
        enq = db.scalar(select(func.count()).select_from(InstituteContactRequest).where(
            InstituteContactRequest.institute_id == INSTITUTE_ID
        ))
        print(f"  enquiries: {enq}")
        from backend.app.models import Application
        from backend.app.models.candidate_pipeline import CandidateInterview, CandidateOffer
        uids = [s.student_user_id for s in students if s.student_user_id]
        if uids:
            print(f"  applications: {db.scalar(select(func.count()).select_from(Application).where(Application.user_id.in_(uids)))}")
            print(f"  interviews: {db.scalar(select(func.count()).select_from(CandidateInterview).where(CandidateInterview.user_id.in_(uids)))}")
            print(f"  offers: {db.scalar(select(func.count()).select_from(CandidateOffer).where(CandidateOffer.user_id.in_(uids)))}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
