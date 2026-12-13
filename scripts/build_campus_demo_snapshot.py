"""Build the committed dummy-data snapshot without needing a live template institute.

Writes ``backend/app/data/campus_demo_snapshot.json``.
To refresh from a live campus instead, use ``export_campus_demo_snapshot.py``.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.services.campus_demo_snapshot import SNAPSHOT_VERSION, write_snapshot_file

BRAND = "{{brand_name}}"
NAME = "{{institute_name}}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def build() -> dict:
    now = _now()
    settings = {
        "site_seo_title": f"{BRAND} | Careers & training",
        "site_headline": f"Build your career with {BRAND}",
        "site_tagline": (
            f"{BRAND} helps students gain job-ready skills, interview confidence, "
            "and placement support from mentors who know the market."
        ),
        "site_banner_url": "/institute-hero.jpg",
        "site_cta_label": "Explore courses",
        "site_cta_url": "/courses",
        "site_highlights_title": "Why students choose us",
        "site_highlight_1_title": "Mentor-led learning",
        "site_highlight_1_body": f"Live sessions and projects guided by {BRAND} mentors.",
        "site_highlight_2_title": "Placement focus",
        "site_highlight_2_body": "Resume studio, mocks, and hiring-partner drives.",
        "site_highlight_3_title": "Job-ready skills",
        "site_highlight_3_body": "Practical stacks employers ask for in interviews.",
        "site_advantages_title": f"The {BRAND} advantage",
        "site_advantages_body": (
            f"From first class to offer letter, {BRAND} keeps training tied to real hiring outcomes."
        ),
        "site_advantage_1_title": "Industry projects",
        "site_advantage_1_body": "Ship portfolio work that interviewers can review.",
        "site_advantage_1_image": "/institute-hero.jpg",
        "site_advantage_2_title": "Interview lab",
        "site_advantage_2_body": "Mock rounds with feedback before you meet companies.",
        "site_advantage_2_image": "/interview-prep.jpg",
        "site_advantage_3_title": "Career desk",
        "site_advantage_3_body": "Guidance on roles, packages, and offer decisions.",
        "site_advantage_3_image": "/resume-studio.jpg",
        "site_placements_title": "Recent placements",
        "site_placements_intro": f"Sample outcomes from {BRAND} learners (dummy data).",
        "site_placements": [
            {"name": "Asha Patel", "photo": "", "company": "Infosys", "location": "Hyderabad", "package": "4.5 LPA", "designation": "Systems Engineer"},
            {"name": "Rahul Sharma", "photo": "", "company": "TCS", "location": "Bengaluru", "package": "5.2 LPA", "designation": "Developer"},
            {"name": "Diya Reddy", "photo": "", "company": "Wipro", "location": "Pune", "package": "4.8 LPA", "designation": "Analyst"},
            {"name": "Karan Mehta", "photo": "", "company": "Accenture", "location": "Chennai", "package": "5.0 LPA", "designation": "Associate"},
            {"name": "Isha Nair", "photo": "", "company": "Cognizant", "location": "Hyderabad", "package": "4.6 LPA", "designation": "Programmer Analyst"},
            {"name": "Nikhil Gupta", "photo": "", "company": "Capgemini", "location": "Mumbai", "package": "5.5 LPA", "designation": "Consultant"},
            {"name": "Pooja Joshi", "photo": "", "company": "Deloitte", "location": "Bengaluru", "package": "6.0 LPA", "designation": "Analyst"},
            {"name": "Aditya Das", "photo": "", "company": "IBM", "location": "Pune", "package": "5.8 LPA", "designation": "Associate Developer"},
            {"name": "Sneha Iyer", "photo": "", "company": "Mindtree", "location": "Chennai", "package": "4.9 LPA", "designation": "Engineer"},
            {"name": "Varun Khan", "photo": "", "company": "Tech Mahindra", "location": "Hyderabad", "package": "4.7 LPA", "designation": "Software Engineer"},
        ],
        "site_reviews_title": "Student stories",
        "site_reviews_intro": f"What learners say about {BRAND} (sample quotes).",
        "site_reviews": [
            {"quote": f"The mentors at {BRAND} made interviews feel familiar before the real rounds.", "name": "Karan Mehta", "detail": "Full-stack cohort", "photo": ""},
            {"quote": "Projects were practical — I could talk through my portfolio with confidence.", "name": "Isha Nair", "detail": "Data analytics cohort", "photo": ""},
            {"quote": "Placement desk stayed with me until I had a clear offer decision.", "name": "Nikhil Gupta", "detail": "Cloud cohort", "photo": ""},
            {"quote": f"Weekly reviews at {BRAND} kept me accountable.", "name": "Pooja Joshi", "detail": "QA cohort", "photo": ""},
            {"quote": "Mock panels mirrored what companies actually asked.", "name": "Aditya Das", "detail": "Career launchpad", "photo": ""},
        ],
        "site_steps_title": "How it works",
        "site_step_1": "Pick a programme that matches your goal.",
        "site_step_2": "Train with mentors, projects, and weekly reviews.",
        "site_step_3": "Prepare for interviews and join campus hiring drives.",
        "site_contact_title": f"Talk to {BRAND}",
        "site_contact_note": "Sample contact block — update with your real desk details.",
        "site_contact_email": "admissions@example.com",
        "site_contact_phone": "+91 90000 00000",
        "site_contact_address": f"{BRAND} Learning Hub, Hitec City, Hyderabad",
        "site_contact_hours": "Mon–Sat · 9:00–18:30",
        "site_contact_cta_label": "Request a callback",
        "site_copyright": f"© {now.year} {BRAND}. All rights reserved.",
        "site_courses_title": "Programmes",
        "site_courses_intro": f"Sample courses published for the {BRAND} campus site.",
        "site_gallery_title": "Campus moments",
        "site_gallery_intro": "Replace these with your own photos anytime.",
        "site_gallery_item_ids": ["media:0", "media:1", "media:2", "media:3", "media:4"],
        "site_features_title": "Built for outcomes",
        "site_features_eyebrow": "Campus OS",
        "site_features_body": f"{BRAND} combines training, assessments, and placement workflows in one place.",
        "site_features": [
            {"title": "Live classes", "body": "Schedule sessions and share join links.", "icon": "video"},
            {"title": "Assessments", "body": "Quizzes and practice papers with feedback.", "icon": "clipboard"},
            {"title": "Placement desk", "body": "Track drives, offers, and student readiness.", "icon": "briefcase"},
            {"title": "Certificates", "body": "Issue completion certificates from templates.", "icon": "award"},
            {"title": "Batch tracker", "body": "Attendance and progress in one view.", "icon": "users"},
        ],
        "site_how_title": "Your path with us",
        "site_how_eyebrow": "Journey",
        "site_how_body": f"A simple path from enquiry to offer at {BRAND}.",
        "site_how_steps": [
            {"title": "Enquire", "body": "Share your goal and background.", "icon": "mail", "image": ""},
            {"title": "Train", "body": "Join batches, projects, and mentor reviews.", "icon": "book", "image": ""},
            {"title": "Get placed", "body": "Mocks, drives, and offer support.", "icon": "trophy", "image": ""},
        ],
        "site_about_title": f"About {BRAND}",
        "site_about_eyebrow": "Our story",
        "site_about_body": (
            f"{BRAND} is a sample campus profile. Replace this copy with your mission, "
            "faculty strengths, and the outcomes you promise students."
        ),
        "site_about_mission": f"Help every {BRAND} learner become interview-ready.",
        "site_about_vision": "A trusted campus brand for skills that employers hire for.",
        "site_about_image": "/institute-hero.jpg",
        "site_about_highlights_title": "What we stand for",
        "site_about_highlights": [
            {"title": "Practice first", "body": "Labs and projects every week."},
            {"title": "Mentor access", "body": "Ask questions outside class hours."},
            {"title": "Honest guidance", "body": "Clear feedback on readiness and offers."},
        ],
        "site_about_stats": [
            {"label": "Programmes", "value": "10+"},
            {"label": "Mentors", "value": "10+"},
            {"label": "Hiring partners", "value": "25+"},
        ],
        "site_about_story_title": f"Why {BRAND} exists",
        "site_about_story_body": (
            "This is dummy narrative. Update it with how you started, who you serve, "
            "and what makes your campus different."
        ),
        "site_about_story_image": "/institute-hero.jpg",
        "site_about_cta_label": "Contact admissions",
        "site_about_cta_url": "/contact",
        "site_about_cta_body": "We reply within one business day.",
        "site_interview_title": "Interview preparation",
        "site_interview_eyebrow": "Get ready",
        "site_interview_body": f"{BRAND} runs mock and live interview practice before drives.",
        "site_interview_image": "/interview-prep.jpg",
        "site_interview_visual_label": "Practice room",
        "site_interview_mock_title": "Mock interviews",
        "site_interview_mock_body": "Timed rounds with scorecards and mentor notes.",
        "site_interview_mock_points": ["HR and technical rounds", "Feedback within 24 hours", "Retry after coaching"],
        "site_interview_live_title": "Live hiring drills",
        "site_interview_live_body": "Panel-style sessions that mirror campus drives.",
        "site_interview_live_points": ["Group discussions", "Case prompts", "Offer negotiation basics"],
        "site_interview_highlights": [
            {"label": "Format", "text": "Online or on-campus"},
            {"label": "Length", "text": "45–60 minutes"},
        ],
    }

    locations = []
    cities = [
        ("Hitec City", "Hyderabad", "Telangana", "500081", "Road No 2, Hitec City", "+914040000001"),
        ("Koramangala", "Bengaluru", "Karnataka", "560034", "80 Feet Road", "+918040000002"),
        ("Hinjewadi", "Pune", "Maharashtra", "411057", "Phase 1", "+912040000003"),
        ("OMR", "Chennai", "Tamil Nadu", "600119", "Sholinganallur", "+914440000004"),
        ("Andheri West", "Mumbai", "Maharashtra", "400053", "Lokhandwala", "+912240000005"),
        ("Gachibowli", "Hyderabad", "Telangana", "500032", "Financial District", "+914040000006"),
        ("Whitefield", "Bengaluru", "Karnataka", "560066", "ITPL Main Road", "+918040000007"),
        ("Baner", "Pune", "Maharashtra", "411045", "Baner Road", "+912040000008"),
        ("Salt Lake", "Kolkata", "West Bengal", "700091", "Sector V", "+913340000009"),
        ("Civil Lines", "Delhi", "Delhi", "110054", "Near Metro", "+911140000010"),
    ]
    for i, (label, city, state, pin, line, phone) in enumerate(cities):
        locations.append({
            "_id": f"locations:{i}",
            "name": f"{BRAND} — {label}",
            "address_line": line,
            "city": city,
            "state": state,
            "postal_code": pin,
            "phone": phone,
            "is_primary": i == 0,
            "hostname": "",
            "status": "active",
        })

    people = [
        ("Ananya", "Rao", "Lead Full-Stack Mentor", "Python, React, system design for campus interviews."),
        ("Vikram", "Singh", "Data Mentor", "SQL, analytics storytelling, and case interviews."),
        ("Meera", "Iyer", "Cloud & DevOps Mentor", "AWS basics, CI/CD labs, and infrastructure demos."),
        ("Arjun", "Das", "Career Coach", "Resume bullets, behavioral rounds, and offer decisions."),
        ("Sara", "Khan", "QA Mentor", "Test design, automation intro, and bug reporting."),
        ("Rohan", "Patel", "Frontend Mentor", "Accessible UI, React patterns, and portfolio critiques."),
        ("Neha", "Sharma", "Backend Mentor", "APIs, databases, and production debugging habits."),
        ("Kabir", "Ali", "Aptitude Coach", "Quant drills and logical reasoning for drives."),
        ("Tara", "Menon", "Communication Coach", "GD, storytelling, and client-facing confidence."),
        ("Dev", "Chopra", "Placement Lead", "Drive coordination and offer negotiation basics."),
    ]
    trainers = []
    for i, (first, last, title, bio) in enumerate(people):
        trainers.append({
            "_id": f"trainers:{i}",
            "location_id": f"locations:{i % len(locations)}",
            "trainer_code": f"TRN-{i + 1:03d}",
            "first_name": first,
            "middle_name": "",
            "last_name": last,
            "name": f"{first} {last}",
            "title": title,
            "bio": f"{bio} Mentors students at {BRAND}.",
            "photo_url": "",
            "email": f"mentor{i + 1}@example.com",
            "phone": "",
            "is_public": True,
            "status": "active",
            "details": {"demo": True},
        })

    catalogue = [
        ("full-stack-developer", "Full-Stack Developer", "Build web apps with React and APIs.", "4 months", 4990000),
        ("data-analytics", "Data Analytics", "SQL, dashboards, and interview cases.", "3 months", 3990000),
        ("cloud-foundations", "Cloud Foundations", "Core cloud services with hands-on labs.", "3 months", 4490000),
        ("qa-automation", "QA Automation", "Manual + starter automation for product teams.", "3 months", 3490000),
        ("career-launchpad", "Career Launchpad", "Resume, mocks, and placement readiness.", "6 weeks", 1990000),
        ("python-essentials", "Python Essentials", "Programming fundamentals for campus roles.", "8 weeks", 2490000),
        ("java-enterprise", "Java Enterprise", "Spring-style APIs and interview patterns.", "4 months", 4790000),
        ("ui-ux-studio", "UI/UX Studio", "Wireframes to high-fidelity prototypes.", "10 weeks", 2990000),
        ("devops-starter", "DevOps Starter", "Pipelines, containers, and release hygiene.", "10 weeks", 3290000),
        ("business-analytics", "Business Analytics", "Excel to insight for analyst roles.", "8 weeks", 2790000),
    ]
    courses = []
    for i, (slug, title, summary, duration, fee) in enumerate(catalogue):
        courses.append({
            "_id": f"courses:{i}",
            "location_id": f"locations:{i % len(locations)}",
            "slug": slug,
            "title": title,
            "summary": f"{summary} Offered by {BRAND}.",
            "description": (
                f"<p>{title} at {BRAND} combines mentor-led classes, weekly projects, "
                "and interview practice.</p>"
                "<h2>You will learn</h2><ul><li>Core concepts</li><li>Hands-on labs</li>"
                "<li>Portfolio pieces</li></ul>"
            ),
            "duration_label": duration,
            "fee_cents": fee,
            "currency": "INR",
            "cover_url": ["/institute-hero.jpg", "/interview-prep.jpg", "/resume-studio.jpg"][i % 3],
            "video_url": "",
            "brochure_pdf_url": "",
            "attachments": [],
            "course_code": f"CRS-{i + 1:03d}",
            "category": "Career",
            "subcategory": "",
            "course_type": "programme",
            "level": ["beginner", "intermediate", "intermediate"][i % 3],
            "visibility": "public",
            "details": {"demo": True},
            "is_published": True,
            "trainer_id": f"trainers:{i % len(trainers)}",
            "status": "published",
        })

    batches = []
    for i in range(10):
        start = now + timedelta(days=7 * i)
        batches.append({
            "_id": f"batches:{i}",
            "course_id": f"courses:{i % len(courses)}",
            "location_id": f"locations:{i % len(locations)}",
            "name": f"Batch {chr(65 + (i % 26))}-{2026}-{i + 1:02d}",
            "starts_on": start.isoformat(),
            "ends_on": (start + timedelta(days=90)).isoformat(),
            "status": ["upcoming", "ongoing", "upcoming", "completed"][i % 4],
        })

    media = []
    for i in range(10):
        media.append({
            "_id": f"media:{i}",
            "kind": "image",
            "url": ["/institute-hero.jpg", "/interview-prep.jpg", "/resume-studio.jpg"][i % 3],
            "title": f"Campus photo {i + 1}",
            "alt": f"{BRAND} campus gallery image {i + 1}",
            "sort_order": i,
            "is_public": True,
        })

    blog_posts = []
    posts = [
        ("interview-checklist", "Campus interview checklist", "Careers"),
        ("first-resume", "How to write your first tech resume", "Guides"),
        ("mock-round-tips", "What we look for in mock rounds", "Training"),
        ("placement-week", "How placement week usually runs", "Placements"),
        ("project-portfolio", "Build a portfolio companies notice", "Projects"),
        ("sql-drills", "SQL drills that show up in interviews", "Training"),
        ("offer-decisions", "How to compare two offers calmly", "Careers"),
        ("parent-briefing", "What parents should know about campus drives", "Guides"),
        ("soft-skills", "Soft skills that hiring panels notice", "Training"),
        ("alumni-paths", "Alumni paths after {brand}", "Community"),
    ]
    for i, (slug, title, category) in enumerate(posts):
        title = title.replace("{brand}", BRAND)
        blog_posts.append({
            "_id": f"blog_posts:{i}",
            "slug": slug,
            "title": title,
            "excerpt": f"Dummy article from {BRAND} to help students prepare.",
            "body_html": (
                f"<p>This is dummy content for {BRAND}. Replace it with your own guidance.</p>"
                f"<p>{title} — short tips your admissions or career desk can expand.</p>"
            ),
            "cover_url": ["/institute-hero.jpg", "/interview-prep.jpg"][i % 2],
            "author_name": f"{BRAND} Career Desk",
            "category": category,
            "status": "published",
            "seo_title": f"{title} | {BRAND}",
            "seo_description": f"Dummy post from {BRAND}.",
            "is_published": True,
            "published_at": (now - timedelta(days=i + 1)).isoformat(),
            "details": {"demo": True},
        })

    events = []
    event_defs = [
        ("open-house", "Campus open house", "orientation"),
        ("hiring-drive", "IT services hiring drive", "placement"),
        ("resume-clinic", "Resume clinic", "workshop"),
        ("hackathon", "Weekend hackathon", "competition"),
        ("alumni-ama", "Alumni mentor AMA", "community"),
        ("cloud-lab", "Cloud lab demo day", "workshop"),
        ("women-in-tech", "Women in tech meetup", "community"),
        ("parent-orientation", "Parent orientation evening", "orientation"),
        ("showcase", "Final showcase & awards", "showcase"),
        ("founder-talk", "Startup founder talk", "talk"),
    ]
    for i, (slug, title, etype) in enumerate(event_defs):
        start = now + timedelta(days=5 + i * 3, hours=16)
        events.append({
            "_id": f"events:{i}",
            "location_id": f"locations:{i % len(locations)}",
            "event_code": f"EVT-{i + 1:03d}",
            "event_type": etype,
            "category": "Campus",
            "slug": slug,
            "title": title,
            "summary": f"Join {BRAND} for {title.lower()}.",
            "body_html": (
                f"<p>{title} at {BRAND} — dummy event you can edit or delete.</p>"
                "<ul><li>Welcome</li><li>Main session</li><li>Q&amp;A</li></ul>"
            ),
            "cover_url": ["/institute-hero.jpg", "/interview-prep.jpg", "/resume-studio.jpg"][i % 3],
            "meeting_url": "",
            "venue": f"{BRAND} — {cities[i % len(cities)][0]}",
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(hours=2)).isoformat(),
            "capacity": 50 + i * 10,
            "status": "published",
            "is_published": True,
            "details": {"demo": True},
        })

    legal_pages = []
    for i, (key, title) in enumerate([
        ("privacy", "Privacy policy"),
        ("terms", "Terms of use"),
        ("refund", "Refund policy"),
    ]):
        legal_pages.append({
            "_id": f"legal_pages:{i}",
            "page_key": key,
            "title": title,
            "summary": f"Dummy {title.lower()} for {BRAND}.",
            "body_html": f"<p>Replace this dummy {title.lower()} with your legal text for {BRAND}.</p>",
            "version": "1.0",
            "effective_on": now.date().isoformat(),
            "last_reviewed_on": now.date().isoformat(),
            "legal_entity_name": BRAND,
            "jurisdiction": "India",
            "contact_email": "legal@example.com",
            "contact_phone": "",
            "seo_title": f"{title} | {BRAND}",
            "seo_description": f"Dummy {title.lower()}.",
            "details": {"demo": True},
            "is_published": True,
        })

    roles = []
    for i, (name, perms) in enumerate([
        ("Counsellor", ["students.read", "enquiries.manage"]),
        ("Trainer", ["courses.read", "batches.manage", "attendance.manage"]),
        ("Placement officer", ["placements.manage", "students.read"]),
        ("Front desk", ["enquiries.manage"]),
        ("Content editor", ["cms.manage", "blog.manage"]),
    ]):
        roles.append({
            "_id": f"roles:{i}",
            "name": name,
            "is_system": False,
            "permissions": perms,
            "status": "active",
        })

    referral_codes = []
    partners = ["EduBridge", "SkillHub", "CampusLink", "HireNow", "LearnLab",
                "NextStep", "CareerNest", "CodeCircle", "MentorMap", "FutureForge"]
    for i, partner in enumerate(partners):
        referral_codes.append({
            "_id": f"referral_codes:{i}",
            "code": f"DEMO{i + 1:02d}",
            "label": f"{partner} partner code",
            "partner_name": partner,
            "uses": i * 2,
            "is_active": i % 4 != 0,
        })

    certificate_templates = [{
        "_id": "certificate_templates:0",
        "name": f"{BRAND} Default",
        "title_line": "Certificate of Completion",
        "subtitle": "Awarded for successfully completing the programme",
        "signatory_name": "Campus Director",
        "signatory_title": BRAND,
        "body_html": "<p>This certifies that the student completed all required modules.</p>",
        "is_default": True,
        "status": "active",
    }]

    fee_plans = []
    for i in range(10):
        fee_plans.append({
            "_id": f"fee_plans:{i}",
            "course_id": f"courses:{i % len(courses)}",
            "name": f"{catalogue[i % len(catalogue)][1]} fee plan",
            "total_cents": 4990000 + i * 250000,
            "currency": "INR",
            "installment_count": 1 + (i % 4),
            "status": "active",
        })

    assessments = []
    questions = []
    titles = [
        "Foundations checkpoint", "SQL mid-term", "Frontend UI quiz", "Backend API test",
        "Aptitude sprint", "Behavioral STAR quiz", "Cloud basics exam", "QA scenario paper",
        "Capstone readiness", "Final placement mock test",
    ]
    for i, title in enumerate(titles):
        assessments.append({
            "_id": f"assessments:{i}",
            "course_id": f"courses:{i % len(courses)}",
            "batch_id": f"batches:{i % len(batches)}",
            "trainer_id": f"trainers:{i % len(trainers)}",
            "location_id": f"locations:{i % len(locations)}",
            "assessment_code": f"ASM-{2026}-{i + 1:03d}",
            "assessment_type": ["quiz", "exam", "practice"][i % 3],
            "category": ["Technical", "Aptitude", "Soft skills"][i % 3],
            "difficulty": ["easy", "medium", "hard"][i % 3],
            "title": title,
            "instructions": f"Complete {title} without external help. Timed sections. Review before submit.",
            "pass_percent": 50 + (i % 4) * 5,
            "time_limit_minutes": 30 + (i % 5) * 10,
            "max_attempts": 1 + (i % 2),
            "total_marks": 20,
            "shuffle_questions": True,
            "is_published": i % 2 == 0,
            "status": ["draft", "published", "published", "archived"][i % 4],
            "starts_at": (now - timedelta(days=1)).isoformat(),
            "ends_at": (now + timedelta(days=14 + i)).isoformat(),
            "details": {"tags": ["campus", "dummy"], "weightage": "graded"},
        })
        for qn in range(1, 5):
            questions.append({
                "_id": f"assessment_questions:{i * 4 + qn - 1}",
                "assessment_id": f"assessments:{i}",
                "title": f"Q{qn}",
                "question_type": "mcq",
                "prompt": f"Dummy question {qn} for {title}: pick the best answer.",
                "choices": [
                    {"id": "a", "text": "Option A — correct conceptual answer"},
                    {"id": "b", "text": "Option B — common distractor"},
                    {"id": "c", "text": "Option C — incomplete answer"},
                    {"id": "d", "text": "Option D — unrelated"},
                ],
                "correct_choice_ids": ["a"],
                "points": 5,
                "sort_order": qn,
                "details": {},
            })

    live_classes = []
    live_titles = [
        "Orientation & tooling setup", "Live coding clinic", "Resume bullet workshop",
        "Mock interview round 1", "System design intro", "SQL drills with mentors",
        "Portfolio demo night", "Company drive briefing", "Soft skills circle", "Capstone mid-review",
    ]
    for i, title in enumerate(live_titles):
        start = now + timedelta(days=i, hours=10)
        live_classes.append({
            "_id": f"live_classes:{i}",
            "course_id": f"courses:{i % len(courses)}",
            "batch_id": f"batches:{i % len(batches)}",
            "trainer_id": f"trainers:{i % len(trainers)}",
            "title": title,
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(hours=1, minutes=30)).isoformat(),
            "join_url": f"https://zoom.example/j/{100000 + i}",
            "status": ["scheduled", "scheduled", "completed", "cancelled"][i % 4],
            "invitee_user_ids": [],
            "agenda": (
                f"Full agenda for {title}.\n"
                "1) Warm-up (10 min)\n2) Concept walkthrough (30 min)\n"
                "3) Hands-on (35 min)\n4) Q&A (15 min)."
            ),
            "meeting_mode": ["online", "offline", "hybrid"][i % 3],
        })

    return {
        "version": SNAPSHOT_VERSION,
        "exported_at": now.isoformat(),
        "brand_tokens": [BRAND, NAME, "ABC Coaching", "ABC"],
        "settings": settings,
        "tables": {
            "locations": locations,
            "trainers": trainers,
            "courses": courses,
            "batches": batches,
            "media": media,
            "blog_posts": blog_posts,
            "legal_pages": legal_pages,
            "events": events,
            "roles": roles,
            "referral_codes": referral_codes,
            "certificate_templates": certificate_templates,
            "fee_plans": fee_plans,
            "assessments": assessments,
            "assessment_questions": questions,
            "live_classes": live_classes,
        },
    }


def main() -> None:
    path = write_snapshot_file(build())
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
