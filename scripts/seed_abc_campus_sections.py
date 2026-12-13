"""Seed abc-coaching public CMS sections with starter content institutes can edit later."""

from __future__ import annotations

from copy import deepcopy

from sqlalchemy import select

from backend.app.core.campus_site_sections import default_site_menu
from backend.app.core.database import SessionLocal
from backend.app.models.institute import Institute


STARTER = {
    "site_menu": default_site_menu(),
    "site_seo_title": "ABC Coaching — Placement-ready training",
    "site_headline": "Build career-ready skills with ABC Coaching",
    "site_tagline": "Practical training, interview prep, and placement support for students who want real outcomes.",
    "site_cta_label": "Sign in",
    "site_cta_url": "/login",
    "site_courses_title": "Our courses",
    "site_courses_intro": "Programmes designed for job-ready skills, projects, and placement preparation.",
    "site_gallery_title": "Campus gallery",
    "site_gallery_intro": "A look at classroom sessions, workshops, and student milestones.",
    "site_advantages_title": "Why students choose ABC Coaching",
    "site_advantages_body": "Mentors, placement drills, and portfolio projects — structured so every batch leaves interview-ready.",
    "site_advantage_1_title": "Industry mentors",
    "site_advantage_1_body": "Learn from trainers with hiring-floor experience and practical project guidance.",
    "site_advantage_2_title": "Placement focus",
    "site_advantage_2_body": "Resume reviews, mock interviews, and company-aligned practice every week.",
    "site_advantage_3_title": "Hands-on projects",
    "site_advantage_3_body": "Build portfolio work that shows recruiters what you can deliver.",
    "site_placements_title": "Recent placements",
    "site_placements_intro": "A sample of recent campus outcomes — roles, companies, locations, and packages students landed after training.",
    "site_placements": [
        {
            "name": "Asha Kulkarni",
            "photo": "/placements/candidate-1.jpg",
            "company": "TechNova Solutions",
            "location": "Bengaluru",
            "package": "6.5 LPA",
            "designation": "Frontend Engineer",
        },
        {
            "name": "Rahul Verma",
            "photo": "/placements/candidate-2.jpg",
            "company": "DataBridge Systems",
            "location": "Hyderabad",
            "package": "7.2 LPA",
            "designation": "Backend Developer",
        },
        {
            "name": "Priya Sharma",
            "photo": "/placements/candidate-3.jpg",
            "company": "CloudVista IT",
            "location": "Pune",
            "package": "6.0 LPA",
            "designation": "Data Analyst",
        },
        {
            "name": "Mohammed Irfan",
            "photo": "/placements/candidate-4.jpg",
            "company": "Nexlify Soft",
            "location": "Chennai",
            "package": "5.8 LPA",
            "designation": "QA Engineer",
        },
        {
            "name": "Ananya Reddy",
            "photo": "/placements/candidate-5.jpg",
            "company": "PixelCraft Labs",
            "location": "Bengaluru",
            "package": "6.8 LPA",
            "designation": "UI Engineer",
        },
        {
            "name": "Vikram Singh",
            "photo": "/placements/candidate-6.jpg",
            "company": "Orbit Analytics",
            "location": "Gurugram",
            "package": "7.0 LPA",
            "designation": "Business Analyst",
        },
    ],
    "site_reviews_title": "What students say",
    "site_reviews_intro": "Honest feedback from recent batches on mentoring, projects, mock interviews, and placement support.",
    "site_reviews": [
        {
            "quote": "The mock interviews and weekly placement drills made me confident before every drive.",
            "name": "Sneha Patil",
            "detail": "Full Stack · 2025 batch",
            "photo": "",
        },
        {
            "quote": "Trainers explained concepts with real project examples — not just theory slides.",
            "name": "Arjun Nair",
            "detail": "Java · 2025 batch",
            "photo": "",
        },
        {
            "quote": "I got interview shortlists within weeks of finishing the career module.",
            "name": "Meera Joshi",
            "detail": "Data Analytics · 2024 batch",
            "photo": "",
        },
        {
            "quote": "Resume clinics and company-style questions helped me clear my first onsite round.",
            "name": "Karthik Menon",
            "detail": "DevOps · 2025 batch",
            "photo": "",
        },
        {
            "quote": "Small cohorts meant I never stayed stuck — mentors answered the same day.",
            "name": "Divya Rao",
            "detail": "UI Engineering · 2024 batch",
            "photo": "",
        },
        {
            "quote": "The placement desk kept me accountable with weekly targets until I had offers.",
            "name": "Farhan Ali",
            "detail": "QA · 2025 batch",
            "photo": "",
        },
    ],
    "site_steps_title": "How to join",
    "site_step_1": "Explore courses and pick the track that matches your goal.",
    "site_step_2": "Talk to the campus team and complete registration.",
    "site_step_3": "Start classes, projects, and placement preparation.",
    "site_contact_title": "Talk to the campus team",
    "site_contact_note": "Ask about admissions, batches, fees, or placement support. We reply on working days.",
    "site_contact_email": "",
    "site_contact_phone": "8105456340",
    "site_contact_address": "ABC Coaching campus office",
    "site_contact_hours": "Mon–Sat · 10:00–18:00",
    "site_contact_cta_label": "Send a message",
    "site_contact_map_url": "",
    "site_topbar_show_social": True,
    "site_social_links": {
        "facebook": "https://www.facebook.com/",
        "instagram": "https://www.instagram.com/",
        "linkedin": "https://www.linkedin.com/",
        "youtube": "https://www.youtube.com/",
        "x": "https://x.com/",
    },
    "site_copyright": "",
    "site_features_title": "Everything you need for your next role",
    "site_features_eyebrow": "Features",
    "site_features_body": "Discovery, resume prep, guided apply practice, and tracking — built into one student workspace.",
    "site_features": [
        {"title": "AI job discovery", "body": "Find relevant openings using filters students already understand.", "icon": "filter"},
        {"title": "Resume builder", "body": "Create ATS-friendly resumes from your master profile without inventing experience.", "icon": "file-text"},
        {"title": "Guided apply", "body": "Prepare applications in one place and review before you submit.", "icon": "bot"},
        {"title": "Application tracking", "body": "Track status, responses, and next steps across your search.", "icon": "bar-chart"},
        {"title": "Smart skipping", "body": "Avoid roles and companies that do not match your preferences.", "icon": "skip"},
        {"title": "AI insights", "body": "Get match scores, keyword gaps, and practical improvement tips.", "icon": "shield"},
    ],
    "site_how_title": "How ABC Coaching works",
    "site_how_eyebrow": "Process",
    "site_how_body": "Four clear steps from enrolment to tracked applications and interview readiness.",
    "site_how_steps": [
        {"title": "Build your profile", "body": "Add details, upload a resume, and set your career preferences once.", "icon": "file-text", "image": ""},
        {"title": "Learn with projects", "body": "Follow structured modules with mentor feedback and portfolio work.", "icon": "sliders", "image": ""},
        {"title": "Prepare applications", "body": "Generate tailored resumes and practice company-style questions.", "icon": "bot", "image": ""},
        {"title": "Track progress", "body": "Monitor applications, interviews, and placement outcomes in one place.", "icon": "bar-chart", "image": ""},
    ],
    "site_interview_title": "Mock interviews & live coaching",
    "site_interview_eyebrow": "Interview Prep",
    "site_interview_body": "Practice before campus drives, then get live support when real interviews begin.",
    "site_interview_image": "/interview-prep.jpg",
    "site_interview_visual_label": "Interview workspace",
    "site_interview_mock_title": "Mock interviews",
    "site_interview_mock_body": "Role-based practice rounds with feedback and scoring so students rehearse before recruiters reply.",
    "site_interview_mock_points": [
        "Job-specific question sets for your target role",
        "Feedback on clarity, structure, and relevance",
        "Repeat rounds until delivery feels natural",
        "Track scores to see what improved",
    ],
    "site_interview_live_title": "Live interview coaching",
    "site_interview_live_body": "Real-time coaching during interviews — discreet prompts and talking points when it matters.",
    "site_interview_live_points": [
        "Live prompts without breaking conversation flow",
        "STAR-style cues for open-ended questions",
        "Talking points tied to the job and resume",
        "Follow-up notes after the session",
    ],
    "site_interview_highlights": [
        {"label": "Before", "text": "Mock rounds for the exact role"},
        {"label": "During", "text": "Live cues and structure help"},
        {"label": "After", "text": "Notes to refine the next answers"},
    ],
    "site_about_eyebrow": "About us",
    "site_about_title": "About ABC Coaching",
    "site_about_body": (
        "ABC Coaching is a placement-focused training campus built for students who want "
        "verifiable skills — not just certificates.\n\n"
        "We combine industry mentors, project studios, mock interviews, and weekly placement "
        "drills so every batch leaves with a portfolio recruiters can review and confidence "
        "they can show in campus drives."
    ),
    "site_about_image": "/institute-hero.jpg",
    "site_about_stats": [
        {"value": "12+", "label": "Years training students"},
        {"value": "500+", "label": "Campus drive placements"},
        {"value": "40+", "label": "Hiring partners engaged"},
        {"value": "10", "label": "Mentors across tracks"},
    ],
    "site_about_story_title": "Built around hiring outcomes",
    "site_about_story_body": (
        "ABC Coaching started as a small interview prep desk and grew into a full training "
        "campus covering full-stack, data, cloud, QA, and career coaching.\n\n"
        "Students learn in small cohorts, ship projects with mentor reviews, and rehearse "
        "company-style interviews before every major drive. Our faculty stays close to the "
        "hiring floor so curriculum and feedback stay practical."
    ),
    "site_about_story_image": "/interview-prep.jpg",
    "site_about_mission": (
        "Help every enrolled student become interview-ready with practical skills, portfolio "
        "projects, and confident communication — measured by shortlists and offers, not "
        "attendance alone."
    ),
    "site_about_vision": (
        "Be the most trusted campus partner for career outcomes — from first class to first "
        "offer — with transparent coaching and industry-aligned programmes."
    ),
    "site_about_highlights_title": "What sets us apart",
    "site_about_highlights": [
        {
            "title": "Industry mentors",
            "body": "Trainers with hiring-floor experience and weekly feedback loops on projects and interviews.",
        },
        {
            "title": "Placement drills",
            "body": "Mock interviews, resume clinics, and company-aligned practice before every drive season.",
        },
        {
            "title": "Portfolio projects",
            "body": "Build work that shows delivery — demos, repos, and case write-ups recruiters actually open.",
        },
        {
            "title": "Small cohorts",
            "body": "Enough attention for every student to get unstuck fast and stay accountable to milestones.",
        },
        {
            "title": "Career coaching",
            "body": "Role targeting, ATS-ready profiles, and communication practice alongside technical modules.",
        },
        {
            "title": "Transparent progress",
            "body": "Clear milestones from enrolment to interviews so students and parents can track outcomes.",
        },
    ],
    "site_about_cta_label": "Talk to admissions",
    "site_about_cta_url": "/contact",
    "site_about_cta_body": "Ready to pick a track? Our campus team can walk you through batches, fees, and placement support.",
    "site_sections_enabled": {
        "hero": True,
        "courses": True,
        "advantage": True,
        "placements": True,
        "reviews": True,
        "join": True,
        "contact": True,
        "footer": True,
        "gallery": True,
        "features": True,
        "how": True,
        "interview": True,
    },
    "site_section_home_counts": {
        "courses": 8,
        "gallery": 10,
        "advantage": 3,
        "placements": 6,
        "reviews": 6,
        "join": 3,
        "features": 6,
        "how": 4,
    },
}


def main() -> None:
    db = SessionLocal()
    try:
        row = db.scalars(select(Institute).where(Institute.name.ilike("%abc%"))).first()
        if row is None:
            raise SystemExit("abc coaching institute not found")
        current = deepcopy(dict(row.settings or {}))
        current.update(STARTER)
        row.settings = current
        db.add(row)
        db.commit()
        print(f"seeded sections for {row.name} ({row.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
