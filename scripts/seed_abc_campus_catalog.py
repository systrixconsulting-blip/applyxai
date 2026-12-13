"""Seed abc-coaching with 10 courses, 10 trainers, 10 blogs, and gallery images."""

from __future__ import annotations

import uuid
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.campus_os import (
    InstituteBlogPost,
    InstituteCourse,
    InstituteMediaAsset,
    InstituteTrainer,
)
from backend.app.models.institute import Institute


INSTITUTE_ID = uuid.UUID("fbd5a6a5-04dd-44d3-b102-542e341da1c6")

COVERS = [
    "/institute-hero.jpg",
    "/interview-prep.jpg",
    "/resume-studio.jpg",
    "/desktop-agent-discovery.jpg",
    "/mock-interviewer-host.jpg",
    "/interviewer-portrait.png",
    "/outreach/campus-partnership-proposal.jpg",
    "/mascot.png",
]

GALLERY = [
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

TRAINERS = [
    (
        "Ananya", "Rao", "Lead Full Stack Mentor", "ananya.rao@abccoaching.test",
        "Guides React and Node projects with hiring-floor feedback.",
        "/trainers/trainer-ananya-rao.jpg",
        ["React", "Node.js", "JavaScript"],
        "Full Stack",
        6,
    ),
    (
        "Vikram", "Singh", "Java & Spring Mentor", "vikram.singh@abccoaching.test",
        "Builds backend foundations with real service design drills.",
        "/trainers/trainer-vikram-singh.jpg",
        ["Java", "Spring Boot", "SQL"],
        "Java",
        9,
    ),
    (
        "Neha", "Kapoor", "Data Analytics Coach", "neha.kapoor@abccoaching.test",
        "Turns SQL and dashboards into portfolio-ready case studies.",
        "/trainers/trainer-neha-kapoor.jpg",
        ["SQL", "Python", "Power BI"],
        "Data Analytics",
        7,
    ),
    (
        "Arjun", "Mehta", "DevOps Mentor", "arjun.mehta@abccoaching.test",
        "Covers CI/CD, containers, and cloud basics for campus batches.",
        "/trainers/trainer-arjun-mehta.jpg",
        ["AWS", "Docker", "CI/CD"],
        "DevOps",
        9,
    ),
    (
        "Sana", "Qureshi", "QA & Automation Lead", "sana.qureshi@abccoaching.test",
        "Teaches test design, Selenium, and quality culture.",
        "/trainers/trainer-sana-qureshi.jpg",
        ["Selenium", "API testing", "Java"],
        "QA",
        8,
    ),
    (
        "Rohan", "Iyer", "Python Mentor", "rohan.iyer@abccoaching.test",
        "Focuses on clean Python, APIs, and interview problem patterns.",
        "/trainers/trainer-rohan-iyer.jpg",
        ["Python", "Django", "APIs"],
        "Python",
        7,
    ),
    (
        "Meera", "Nair", "UI/UX Coach", "meera.nair@abccoaching.test",
        "Helps students ship usable interfaces and case presentations.",
        "/trainers/trainer-meera-nair.jpg",
        ["Figma", "UX research", "Prototyping"],
        "UI/UX",
        6,
    ),
    (
        "Kabir", "Das", "Placement Coach", "kabir.das@abccoaching.test",
        "Runs resume clinics and company-style mock interviews.",
        "/trainers/trainer-kabir-das.jpg",
        ["Resume", "Mocks", "Aptitude"],
        "Placement",
        10,
    ),
    (
        "Priya", "Shah", "Cloud & AWS Mentor", "priya.shah@abccoaching.test",
        "Maps cloud fundamentals to entry-level engineer roles.",
        "/trainers/trainer-priya-shah.jpg",
        ["AWS", "Cloud", "Linux"],
        "Cloud",
        8,
    ),
    (
        "Imran", "Ali", "Mobile Development Mentor", "imran.ali@abccoaching.test",
        "Coaches Flutter and Android portfolio apps.",
        "/trainers/trainer-imran-ali.jpg",
        ["Flutter", "Android", "Dart"],
        "Mobile",
        10,
    ),
]

COURSES = [
    ("Full Stack Web Development", "full-stack-web", "Build production-ready MERN apps with projects and reviews.", "6 months", 8990000, "Software", "Beginner", "/courses/course-full-stack-web-poster.jpg"),
    ("Java Backend Professional", "java-backend", "Spring Boot, REST APIs, and interview-ready backend projects.", "5 months", 7990000, "Software", "Intermediate", "/courses/course-java-backend-poster.jpg"),
    ("Data Analytics Career Track", "data-analytics", "SQL, Excel, Python, and dashboard storytelling for analyst roles.", "4 months", 6990000, "Data", "Beginner", "/courses/course-data-analytics-poster.jpg"),
    ("DevOps Foundations", "devops-foundations", "Linux, Docker, CI/CD, and cloud basics for campus placements.", "3 months", 6490000, "Cloud", "Intermediate", "/courses/course-devops-foundations-poster.jpg"),
    ("QA Automation Program", "qa-automation", "Manual testing plus Selenium automation for product teams.", "4 months", 5990000, "QA", "Beginner", "/courses/course-qa-automation-poster.jpg"),
    ("Python for Developers", "python-developers", "Python, OOP, APIs, and coding interview practice.", "4 months", 6490000, "Software", "Beginner", "/courses/course-python-developers-poster.jpg"),
    ("UI/UX Design Studio", "ui-ux-design", "Research, wireframes, Figma systems, and portfolio critiques.", "3 months", 5490000, "Design", "Beginner", "/courses/course-ui-ux-design-poster.jpg"),
    ("Placement Prep Intensive", "placement-prep", "Resume, aptitude, mocks, and company drive readiness.", "2 months", 3990000, "Career", "All levels", "/courses/course-placement-prep-poster.jpg"),
    ("AWS Cloud Practitioner Path", "aws-cloud", "Core AWS services with labs aligned to junior cloud roles.", "3 months", 6990000, "Cloud", "Intermediate", "/courses/course-aws-cloud-poster.jpg"),
    ("Flutter App Development", "flutter-apps", "Ship cross-platform apps with clean UI and API integration.", "4 months", 7490000, "Mobile", "Beginner", "/courses/course-flutter-apps-poster.jpg"),
]

BLOGS = [
    (
        "How to prepare for your first campus drive",
        "campus-drive-prep",
        "Career",
        "A practical checklist for resumes, mocks, and company research.",
        "/blog/blog-campus-drive-prep.jpg",
        ["career", "campus", "interview"],
    ),
    (
        "5 portfolio projects recruiters actually open",
        "portfolio-projects",
        "Projects",
        "Project ideas that show delivery, not just tutorials.",
        "/blog/blog-portfolio-projects.jpg",
        ["projects", "portfolio", "hiring"],
    ),
    (
        "SQL interview patterns for analyst roles",
        "sql-interview-patterns",
        "Data",
        "Common query patterns and how to explain your approach.",
        "/blog/blog-sql-interview-patterns.jpg",
        ["data", "sql", "interview"],
    ),
    (
        "Building a MERN project that survives code review",
        "mern-code-review",
        "Software",
        "Structure, naming, and demo tips for full-stack submissions.",
        "/blog/blog-mern-code-review.jpg",
        ["software", "mern", "review"],
    ),
    (
        "What mock interviews should feel like",
        "mock-interview-feel",
        "Interviews",
        "How to run feedback-rich mocks without burning out.",
        "/blog/blog-mock-interview-feel.jpg",
        ["interviews", "mocks", "feedback"],
    ),
    (
        "From student resume to ATS-ready profile",
        "ats-ready-resume",
        "Career",
        "Fix formatting, keywords, and proof points before apply season.",
        "/blog/blog-ats-ready-resume.jpg",
        ["career", "resume", "ats"],
    ),
    (
        "Docker basics every fresher should know",
        "docker-basics",
        "DevOps",
        "Containers explained with the minimum you need for interviews.",
        "/blog/blog-docker-basics.jpg",
        ["devops", "docker", "fresher"],
    ),
    (
        "Designing a case study for UI/UX portfolios",
        "ux-case-study",
        "Design",
        "Frame problem, process, and outcome so recruiters can scan fast.",
        "/blog/blog-ux-case-study.jpg",
        ["design", "ux", "portfolio"],
    ),
    (
        "Cloud roles for campus graduates",
        "cloud-roles-campus",
        "Cloud",
        "Which entry roles exist and skills that transfer from coursework.",
        "/blog/blog-cloud-roles-campus.jpg",
        ["cloud", "careers", "campus"],
    ),
    (
        "Weekly habits that improve placement odds",
        "weekly-placement-habits",
        "Career",
        "A simple rhythm for learning, applying, and interviewing.",
        "/blog/blog-weekly-placement-habits.jpg",
        ["career", "habits", "placement"],
    ),
]


def _blog_body_html(title: str, excerpt: str, category: str) -> str:
    return (
        f"<p>{excerpt}</p>"
        f"<p>At ABC Coaching, mentors use this guide with weekly practice so students move from theory "
        f"to interview-ready answers. Use the sections below as a reusable checklist before your next drive.</p>"
        f"<h2>Why this matters</h2>"
        f"<p>{title} is one of the most common questions students ask in {category.lower()} prep. "
        f"Recruiters look for evidence, clarity, and consistency — not perfect jargon.</p>"
        f"<h2>Step-by-step plan</h2>"
        f"<ol>"
        f"<li><strong>Define the goal for this week.</strong> Pick one role family and one company type.</li>"
        f"<li><strong>Build proof.</strong> Update one project, one resume bullet, and one mock answer.</li>"
        f"<li><strong>Get feedback.</strong> Review with a mentor or peer and rewrite weak spots.</li>"
        f"<li><strong>Rehearse under time.</strong> Practice aloud for 20–30 minutes, then note gaps.</li>"
        f"<li><strong>Ship and track.</strong> Apply, follow up, and log what worked for the next round.</li>"
        f"</ol>"
        f"<h2>Practical checklist</h2>"
        f"<ul>"
        f"<li>One-page ATS-friendly resume with measurable bullets</li>"
        f"<li>Portfolio link or GitHub with a clear README / case study</li>"
        f"<li>Two STAR stories for teamwork and problem solving</li>"
        f"<li>Company research notes: product, role, and recent news</li>"
        f"<li>Questions to ask the interviewer at the end</li>"
        f"</ul>"
        f"<h2>Common mistakes to avoid</h2>"
        f"<ul>"
        f"<li>Listing tools without showing what you built</li>"
        f"<li>Memorising answers instead of explaining your thinking</li>"
        f"<li>Skipping mocks until the week of the drive</li>"
        f"<li>Sending the same resume to every role without keywords</li>"
        f"</ul>"
        f"<h2>What good looks like</h2>"
        f"<p>A strong candidate can explain the problem they solved, the steps they took, the result, "
        f"and what they would improve next. Keep artifacts recruiter-friendly: short demos, clean folders, "
        f"and screenshots where needed.</p>"
        f"<h2>Mentor tip from ABC Coaching</h2>"
        f"<p>Treat preparation like a weekly sprint. Small, reviewed improvements beat last-minute cramming. "
        f"Bring your draft to placement drills, capture feedback, and iterate before the next company visit.</p>"
        f"<h2>Next action</h2>"
        f"<p>Pick one item from the checklist today, finish it in under two hours, and schedule a mock "
        f"or mentor review this week. Consistency compounds into shortlists.</p>"
    )


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _slug(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch == "-" else "-" for ch in value.lower()).strip("-")


COURSE_SKILLS = {
    "Software": {
        "technical_skills": ["Web development", "APIs", "Databases", "Git"],
        "tools": ["VS Code", "Postman", "GitHub"],
        "programming_languages": ["JavaScript", "Python", "Java"],
        "frameworks": ["React", "Node.js", "Spring Boot"],
        "roles": ["Software Engineer", "Full Stack Developer", "Backend Developer"],
        "industries": ["IT Services", "Product", "Startups"],
    },
    "Data": {
        "technical_skills": ["SQL", "Data cleaning", "Visualization", "Statistics basics"],
        "tools": ["Excel", "Power BI", "Python notebooks"],
        "programming_languages": ["Python", "SQL"],
        "frameworks": ["Pandas"],
        "roles": ["Data Analyst", "Business Analyst", "Reporting Analyst"],
        "industries": ["Analytics", "BFSI", "E-commerce"],
    },
    "Cloud": {
        "technical_skills": ["Linux", "Containers", "CI/CD", "Cloud fundamentals"],
        "tools": ["Docker", "AWS Console", "GitHub Actions"],
        "programming_languages": ["Bash", "Python"],
        "frameworks": [],
        "roles": ["Cloud Support Associate", "DevOps Intern", "Junior SRE"],
        "industries": ["Cloud", "IT Services", "SaaS"],
    },
    "QA": {
        "technical_skills": ["Test design", "Bug reporting", "Automation basics"],
        "tools": ["Selenium", "Jira", "Postman"],
        "programming_languages": ["Java", "JavaScript"],
        "frameworks": ["TestNG"],
        "roles": ["QA Engineer", "Automation Tester", "SDET Associate"],
        "industries": ["Product", "IT Services"],
    },
    "Design": {
        "technical_skills": ["User research", "Wireframing", "UI systems", "Prototyping"],
        "tools": ["Figma", "FigJam", "Notion"],
        "programming_languages": [],
        "frameworks": [],
        "roles": ["UI Designer", "UX Designer", "Product Designer Associate"],
        "industries": ["Product", "Agency", "Startups"],
    },
    "Career": {
        "technical_skills": ["Resume writing", "Aptitude", "Interview communication"],
        "tools": ["LinkedIn", "ATS checkers"],
        "programming_languages": [],
        "frameworks": [],
        "roles": ["Campus Hire", "Graduate Trainee"],
        "industries": ["IT Services", "Product", "Consulting"],
    },
    "Mobile": {
        "technical_skills": ["Mobile UI", "API integration", "App architecture"],
        "tools": ["Flutter", "Android Studio", "Firebase"],
        "programming_languages": ["Dart"],
        "frameworks": ["Flutter"],
        "roles": ["Flutter Developer", "Mobile App Developer"],
        "industries": ["Product", "Startups", "IT Services"],
    },
}


def _course_modules(title: str, category: str) -> list[dict]:
    base = [
        {
            "id": "m1",
            "name": "Foundations",
            "description": f"Core concepts and setup for {title}.",
            "duration": "2 weeks",
            "topics": ["Orientation & goals", "Tooling setup", "Core concepts", "Practice drills"],
        },
        {
            "id": "m2",
            "name": "Applied skills",
            "description": "Hands-on labs and mentor-reviewed exercises.",
            "duration": "4 weeks",
            "topics": ["Guided labs", "Weekly assignments", "Code / design reviews", "Peer feedback"],
        },
        {
            "id": "m3",
            "name": "Portfolio project",
            "description": "Ship a recruiter-ready project with documentation.",
            "duration": "3 weeks",
            "topics": ["Project brief", "Build & iterate", "Demo prep", "Portfolio write-up"],
        },
        {
            "id": "m4",
            "name": "Placement readiness",
            "description": f"Interview and role prep for {category.lower()} openings.",
            "duration": "2 weeks",
            "topics": ["Resume clinic", "Mock interviews", "Company research", "Offer readiness"],
        },
    ]
    return base


def _rich_course_details(title: str, summary: str, duration: str, category: str, level: str) -> dict:
    skills = COURSE_SKILLS.get(category, COURSE_SKILLS["Software"])
    return {
        "delivery": {
            "mode": "hybrid",
            "duration_value": duration.split()[0] if duration else "12",
            "duration_unit": "months" if "month" in duration.lower() else "weeks",
            "total_hours": "120",
            "theory_hours": "40",
            "practical_hours": "80",
            "training_mode": "Hybrid",
            "schedule_type": "Weekday",
            "languages": ["English", "Hindi"],
            "recorded_sessions": True,
            "study_materials": True,
        },
        "eligibility": {
            "min_qualification": ["Graduate", "Final year"],
            "streams": ["Any stream", "Engineering", "BCA / MCA"],
            "target_audience": ["Freshers", "Career switchers"],
            "prerequisite_skills": ["Basic computer literacy", "Willingness to practice weekly"],
            "admission_requirements": "Complete interest form and counselling call with the campus team.",
        },
        "curriculum": {
            "technical_skills": skills["technical_skills"],
            "soft_skills": ["Communication", "Problem solving", "Time management"],
            "tools": skills["tools"],
            "programming_languages": skills["programming_languages"],
            "frameworks": skills["frameworks"],
            "practical_assignments": True,
            "live_projects": True,
            "capstone_project": True,
            "assessment_methods": ["Assignments", "Project review", "Mock interview"],
            "learning_outcomes": [
                f"Explain the core concepts used in {title}.",
                "Complete guided labs and weekly mentor feedback cycles.",
                "Ship a portfolio project with a clear demo story.",
                "Prepare for interviews with role-aligned practice.",
            ],
            "modules": _course_modules(title, category),
        },
        "certification": {
            "certificate_provided": True,
            "certificate_name": f"{title} Certificate",
            "certification_type": "Course completion",
            "issuing_authority": "ABC Coaching",
            "industry_recognized": "Campus verified",
            "min_attendance_percent": "75",
            "min_passing_score": "50",
        },
        "career": {
            "placement_assistance": True,
            "roles": skills["roles"],
            "target_job_roles": skills["roles"],
            "target_industries": skills["industries"],
            "employment_types": ["Full-time", "Internship"],
            "target_experience_level": "Fresher" if level.lower().startswith("begin") else "Junior",
            "resume_preparation": True,
            "interview_preparation": True,
            "mock_interviews": True,
            "career_counselling": True,
            "placement_eligibility": "Complete modules, project demo, and attendance requirements.",
        },
        "highlights": [
            "Mentor-led weekly reviews",
            "Portfolio project with critique",
            "Mock interviews before drives",
            "Placement support desk access",
        ],
        "includes": [
            "Live mentor sessions",
            "Recorded class access",
            "Assignments and feedback",
            "Capstone / portfolio project",
            "Resume and interview prep",
            "Course completion certificate",
        ],
        "overview": summary,
    }


def _course_description_html(title: str, summary: str, category: str) -> str:
    return (
        f"<p>{summary}</p>"
        f"<p>{title} at ABC Coaching combines mentor-led classes, practical labs, and placement drills "
        f"so students leave with work they can show and answers they can defend.</p>"
        f"<h3>Who this programme is for</h3>"
        f"<p>Students and freshers targeting {category.lower()} roles who want structured practice, "
        f"portfolio evidence, and interview readiness — not just theory slides.</p>"
        f"<h3>How learning works</h3>"
        f"<ul>"
        f"<li>Weekly mentor sessions with actionable feedback</li>"
        f"<li>Guided labs and assignments with deadlines</li>"
        f"<li>A portfolio project you can demo to recruiters</li>"
        f"<li>Resume clinics and mock interviews before campus drives</li>"
        f"</ul>"
        f"<h3>Outcomes</h3>"
        f"<p>By the end of the programme you should be able to explain your process, show a finished project, "
        f"and handle role-aligned interview questions with clearer structure.</p>"
    )


def _rich_trainer_details(
    *,
    first: str,
    last: str,
    title: str,
    bio: str,
    specialty: str,
    years: int,
    skill_tags: list[str] | None = None,
) -> dict:
    teaching = max(2, years - 3)
    tags = [str(x).strip() for x in (skill_tags or []) if str(x).strip()][:6]
    primary = tags[:3] or [specialty.split()[0] if specialty else "Mentoring", "Mentoring", "Interview prep"]
    return {
        "experience_years": years,
        "skills": {
            "primary": primary,
            "secondary": ["Career coaching", "Project reviews"],
            "programming": tags,
            "frameworks": tags[1:3],
            "tools": ["Git", "Figma", "Jira"],
            "soft": ["Communication", "Feedback", "Facilitation"],
            "proficiency": "Advanced",
            "experience_note": f"{years}+ years industry and campus mentoring experience.",
        },
        "professional": {
            "designation": title,
            "trainer_type": "Full-time Trainer",
            "summary": (
                f"{first} {last} is a {title.lower()} at ABC Coaching. {bio} "
                f"Sessions combine live demos, weekly feedback, and placement-aligned drills."
            ),
            "current_company": "ABC Coaching",
            "current_role": title,
            "industry_years": str(years),
            "industry_months": "0",
            "teaching_years": str(teaching),
            "teaching_months": "0",
            "primary_specialization": specialty,
            "secondary_specializations": ["Interview prep", "Portfolio reviews"],
            "industry_expertise": [specialty, "Campus hiring", "Mentoring"],
            "previous_companies": [
                {"name": "Industry product team", "role": "Senior engineer / coach", "years": str(max(2, years - 2))},
            ],
            "previous_institutes": [
                {"name": "Campus training desk", "role": "Guest mentor", "years": "2"},
            ],
            "linkedin": "",
            "portfolio": "",
        },
        "education": [
            {
                "degree": "B.Tech / B.E.",
                "field": specialty,
                "institute": "University programme",
                "year": str(2010 + (years % 8)),
            },
            {
                "degree": "Professional certifications",
                "field": f"{specialty} mentoring",
                "institute": "Industry programmes",
                "year": str(2016 + (years % 5)),
            },
        ],
        "certifications": [
            {
                "name": f"{specialty} Practitioner",
                "issuer": "Industry body",
                "year": str(2018 + (years % 4)),
            },
            {
                "name": "Mentor facilitation",
                "issuer": "ABC Coaching faculty desk",
                "year": str(2020 + (years % 3)),
            },
        ],
        "capabilities": {
            "training_categories": [specialty, "Interview prep"],
            "training_mode": "Hybrid",
            "teaching_languages": ["English", "Hindi"],
            "preferred_level": "Beginner to Intermediate",
            "target_audience": ["Students", "Freshers", "Career switchers"],
            "max_batch_size": "40",
            "practical": True,
            "live_projects": True,
            "interview_prep": True,
            "resume_guidance": True,
            "mentoring": True,
            "methodology": (
                "Live demos, weekly project reviews, and mock interview loops tied to the role students are targeting."
            ),
        },
        "availability": {
            "days": ["Mon", "Wed", "Fri"],
            "from_time": "10:00",
            "to_time": "18:00",
            "timezone": "Asia/Kolkata",
            "weekday": True,
            "weekend": False,
            "current": "Available",
            "preferred_class_duration": "90",
        },
    }


def main() -> None:
    db = SessionLocal()
    try:
        institute = db.get(Institute, INSTITUTE_ID) or db.scalars(
            select(Institute).where(Institute.name.ilike("%abc%"))
        ).first()
        if institute is None:
            raise SystemExit("abc coaching institute not found")

        existing_trainers = list(db.scalars(
            select(InstituteTrainer).where(InstituteTrainer.institute_id == institute.id)
        ).all())
        by_email = {(t.email or "").lower(): t for t in existing_trainers}
        trainer_rows: list[InstituteTrainer] = []
        for idx, (first, last, title, email, bio, photo, skill_tags, specialty, years) in enumerate(TRAINERS):
            row = by_email.get(email.lower())
            if row is None:
                row = InstituteTrainer(institute_id=institute.id)
                db.add(row)
            row.first_name = first
            row.last_name = last
            row.name = f"{first} {last}"
            row.title = title
            row.bio = bio
            row.email = email
            row.phone = f"98{(idx + 10):08d}"
            row.photo_url = photo
            row.trainer_code = f"TRN-{idx + 1:03d}"
            row.is_public = True
            row.status = "active"
            row.details = _rich_trainer_details(
                first=first,
                last=last,
                title=title,
                bio=bio,
                specialty=specialty,
                years=years,
                skill_tags=list(skill_tags),
            )
            trainer_rows.append(row)
        db.flush()

        existing_courses = {
            (c.slug or "").lower(): c
            for c in db.scalars(select(InstituteCourse).where(InstituteCourse.institute_id == institute.id)).all()
        }
        for idx, (title, slug, summary, duration, fee, category, level, cover) in enumerate(COURSES):
            row = existing_courses.get(slug)
            if row is None:
                row = InstituteCourse(institute_id=institute.id)
                db.add(row)
            row.title = title
            row.slug = slug
            row.summary = summary
            row.description = _course_description_html(title, summary, category)
            row.duration_label = duration
            row.fee_cents = fee
            row.currency = "INR"
            row.cover_url = cover
            row.attachments = [{"id": "cover", "kind": "image", "url": cover, "name": "Cover"}]
            row.course_code = f"CRS-{idx + 1:03d}"
            row.category = category
            row.level = level
            row.course_type = "classroom"
            row.visibility = "public"
            row.is_published = True
            row.status = "active"
            row.trainer_id = trainer_rows[idx % len(trainer_rows)].id
            row.details = _rich_course_details(title, summary, duration, category, level)
        db.flush()

        existing_blogs = {
            (b.slug or "").lower(): b
            for b in db.scalars(select(InstituteBlogPost).where(InstituteBlogPost.institute_id == institute.id)).all()
        }
        for idx, (title, slug, category, excerpt, cover, tags) in enumerate(BLOGS):
            row = existing_blogs.get(slug)
            if row is None:
                row = InstituteBlogPost(institute_id=institute.id)
                db.add(row)
            row.title = title
            row.slug = slug or _slug(title)
            row.excerpt = excerpt
            row.body_html = _blog_body_html(title, excerpt, category)
            row.cover_url = cover
            row.author_name = trainer_rows[idx % len(trainer_rows)].name
            row.category = category
            row.status = "published"
            row.is_published = True
            row.published_at = _now() - timedelta(days=idx * 3)
            row.seo_title = title
            row.seo_description = excerpt[:320]
            row.details = {
                "featured": idx < 3,
                "tags": list(tags),
                "gallery": [{"url": cover, "alt": title}],
            }
        db.flush()

        existing_media = {
            ((m.title or "").strip().lower(), m.url): m
            for m in db.scalars(
                select(InstituteMediaAsset).where(InstituteMediaAsset.institute_id == institute.id)
            ).all()
        }
        gallery_ids: list[str] = []
        for idx, (title, url) in enumerate(GALLERY):
            key = (title.lower(), url)
            row = existing_media.get(key)
            if row is None:
                row = InstituteMediaAsset(institute_id=institute.id)
                db.add(row)
            row.kind = "image"
            row.url = url
            row.title = title
            row.alt = title
            row.sort_order = idx
            row.is_public = True
            db.flush()
            gallery_ids.append(str(row.id))

        settings = deepcopy(dict(institute.settings or {}))
        settings["site_gallery_item_ids"] = gallery_ids
        settings["site_gallery_title"] = settings.get("site_gallery_title") or "Campus gallery"
        settings["site_gallery_intro"] = (
            settings.get("site_gallery_intro")
            or "Classroom sessions, workshops, and student milestones."
        )
        settings["site_courses_title"] = settings.get("site_courses_title") or "Our courses"
        settings["site_courses_intro"] = (
            settings.get("site_courses_intro")
            or "Programmes designed for job-ready skills, projects, and placement preparation."
        )
        sections = dict(settings.get("site_sections_enabled") or {})
        for key in ("courses", "gallery", "hero", "advantage", "placements", "reviews", "join", "contact", "footer", "features", "how", "interview"):
            sections[key] = True
        settings["site_sections_enabled"] = sections
        institute.settings = settings
        db.add(institute)
        db.commit()

        print(
            f"seeded catalog for {institute.name}: "
            f"{len(TRAINERS)} trainers, {len(COURSES)} courses, {len(BLOGS)} blogs, {len(GALLERY)} gallery"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
