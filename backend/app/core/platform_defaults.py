"""Default platform settings (CMS, notifications). Used by migrations and empty DB rows."""

PLATFORM_SETTINGS_KEY = "default"

DEFAULT_JOB_SOURCES: dict = {
    "linkedin": True,
    "naukri": True,
}

DEFAULT_OUTREACH: dict = {
    "whatsapp_provider": "bridge",  # bridge | cloud
}

DEFAULT_BROWSER: dict = {
    "captcha_enabled": False,
    "captcha_provider": "twocaptcha",  # twocaptcha | capsolver
}

DEFAULT_OUTREACH_CAMPAIGN: dict = {
    "keywords": ["IT training institute"],
    "cities": ["Bangalore"],
    "sources": ["google"],
    "max_results": 10,
    "rotation_index": 0,
    "public_listing_attestation": False,
    "last_outreach_send_at": None,
    "next_outreach_send_at": None,
    "send_interval_min_sec": 60,
    "send_interval_max_sec": 120,
}

DEFAULT_LIVE_INTERVIEW: dict = {
    "enabled": True,
    "display_name": "Live interview",
    "price_cents": 49900,
    "currency": "INR",
}

DEFAULT_CMS: dict = {
    "branding": {
        "app_name": "ApplyXAI",
        "contact_email": "support@applyxai.com",
        "footer_line": "",
        "social_links": {"twitter": "", "linkedin": "", "github": ""},
    },
    "banner": {"enabled": False, "message": "", "tone": "info"},
    "landing": {
        "hero_badge": "AI-Powered Career Platform",
        "hero_title": "Find Jobs, Create Applications, and Apply with AI",
        "hero_subtitle": "Discover matching roles, tailor resumes, and apply with AI from one workspace — under your control.",
        "hero_cta_primary": "Start applying free",
        "hero_cta_secondary": "See how it works",
        "hero_footnote": "You sign in locally — we never store your job-site password.",
        "features_heading": "Everything for a focused job search",
        "features": [
            {"icon": "sliders", "title": "Precise job preferences", "text": "Pick titles, locations, experience levels, job types, and work settings with the same filters LinkedIn uses."},
            {"icon": "bot", "title": "Automated Easy Apply", "text": "The automation fills in application forms with your saved answers and your chosen resume, and records every outcome."},
            {"icon": "filter", "title": "Smart skipping", "text": "Skip roles with words you don't want, companies you'd rather avoid, or jobs that won't sponsor a visa."},
            {"icon": "file-text", "title": "Resume management", "text": "Keep several resumes for different roles and choose a default for each run."},
            {"icon": "bar-chart", "title": "Application tracking", "text": "See every application, its status, and why anything failed. Export the full history to CSV whenever you like."},
            {"icon": "shield", "title": "Your data, protected", "text": "Encrypted sessions, strict per-account data isolation, and your job-site password never leaves your computer."},
        ],
        "steps_heading": "How it works",
        "steps": [
            {"title": "Create your profile", "text": "Add your details, upload a resume, and answer the common screening questions once."},
            {"title": "Set your preferences", "text": "Choose the roles, locations, and filters that fit what you're looking for."},
            {"title": "Run the automation", "text": "It searches and applies in your browser while you watch, and you can pause or stop it at any time."},
            {"title": "Track the results", "text": "Review applications, failures, and monthly usage on your dashboard."},
        ],
        "pricing_heading": "Simple, transparent pricing",
        "pricing_subtitle": "All plans include AI-assisted applying and application history.",
        "faq_heading": "Straight answers before you start",
        "faq": [
            {
                "question": "Does ApplyXAI guarantee interviews or a job?",
                "answer": (
                    "No. ApplyXAI helps you discover roles, prepare applications, and practice "
                    "interviews faster. Outcomes still depend on employers, your profile, and the "
                    "roles you choose."
                ),
            },
            {
                "question": "Where do jobs come from?",
                "answer": (
                    "Discovery pulls from 10,000+ configured sources — company career pages, job "
                    "boards, and other listings — not LinkedIn alone. You review matches in your "
                    "workspace before you invest time."
                ),
            },
            {
                "question": "Does the desktop agent log in for me?",
                "answer": (
                    "No. The agent runs in Chrome on your machine. You stay signed in to job sites "
                    "yourself. ApplyXAI never receives your passwords or OTP codes."
                ),
            },
            {
                "question": "Is live auto-submit on by default?",
                "answer": (
                    "No. Live submits stay fail-closed until destinations are enabled and approved. "
                    "You can discover roles, tailor resumes, prepare applications, and track "
                    "everything in the meantime."
                ),
            },
            {
                "question": "Will Resume Studio invent experience?",
                "answer": (
                    "No. You upload a master resume once. Optional per-job copies can rephrase and "
                    "reorder what’s already true — they don’t invent roles, skills, or achievements."
                ),
            },
            {
                "question": "What’s included in interview prep?",
                "answer": (
                    "Mock interviews with role-based questions, feedback, and scoring — plus "
                    "optional live coaching with discreet prompts and STAR-style cues during real "
                    "interviews."
                ),
            },
            {
                "question": "How does pricing work?",
                "answer": (
                    "There’s no public price list. Contact us for a candidate, institute, or partner "
                    "package. Start free to explore the workspace; paid plans are quoted after a "
                    "short conversation."
                ),
            },
            {
                "question": "Is my data private?",
                "answer": (
                    "Candidate data is isolated per account. External site credentials stay in your "
                    "browser session with the desktop agent — not in ApplyXAI’s servers."
                ),
            },
        ],
        "faq_contact_line": "Still have questions? Email us at {contact_email}.",
    },
    "seo": {
        "site_url": "https://applyxai.com",
        "default_title": "ApplyXAI — AI-Powered Career Platform",
        "title_suffix": "",
        "default_description": (
            "ApplyXAI — AI-Powered Career Platform. Discover jobs, tailor resumes, "
            "and apply with AI from one workspace."
        ),
        "default_keywords": "AI career platform, job search, AI resume, application tracking, ApplyXAI",
        "og_image_url": "https://applyxai.com/mascot.png",
        "twitter_card": "summary_large_image",
        "robots_index": True,
        "robots_disallow": ["/app/", "/admin/", "/onboarding"],
        "google_site_verification": "",
        "bing_site_verification": "",
        "pages": {
            "home": {
                "title": "",
                "description": "",
                "noindex": False,
            },
            "login": {
                "title": "Sign in",
                "description": "Sign in to your ApplyXAI account — AI-Powered Career Platform.",
                "noindex": True,
            },
            "register": {
                "title": "Create account",
                "description": "Create a free ApplyXAI account and start your AI-powered career workflow.",
                "noindex": False,
            },
            "privacy": {
                "title": "Privacy Policy",
                "description": "How ApplyXAI collects, uses, and protects your data.",
                "noindex": False,
            },
            "terms": {
                "title": "Terms of Service",
                "description": "Terms for using the ApplyXAI AI-Powered Career Platform.",
                "noindex": False,
            },
            "refund": {
                "title": "Refund Policy",
                "description": "ApplyXAI subscription refund policy.",
                "noindex": False,
            },
        },
    },
    "legal": {
        "privacy_md": """This policy explains what ApplyXAI collects, why, and the choices you have.

## What we collect

- Account details: name, email address, and a hashed password (we never store your password itself).
- Profile and preferences you enter, such as job titles, locations, and answers to screening questions.
- Resumes you upload.
- Application records created by the automation: job titles, companies, links, and outcomes.
- Billing records from our payment provider. We don't store card numbers.

## What we don't collect

We never receive your LinkedIn or other job-site passwords. The automation runs in a browser on your own computer, and you sign in there.

## How we use it

We use your data to provide the service, run your automation with your settings, show your history, process payments, and send account emails. We don't sell personal data.

## Retention and deletion

We keep your data while your account is active. You can export your applications at any time. To delete your account and data, contact us.

## Contact

Questions about privacy: contact us at the support email on our website.""",
        "terms_md": """By using ApplyXAI you agree to these terms.

## The service

ApplyXAI helps you manage and automate job applications. We don't guarantee interviews, offers, or any particular result.

## Your responsibilities

- Provide accurate information in your profile, answers, and resumes. Applications are sent in your name.
- Follow the terms of service of every job site you use with ApplyXAI. Some sites restrict automated activity, and you're responsible for how you use the automation.
- Keep your account secure and don't share it.

## Acceptable use

Don't use ApplyXAI to send spam or misleading applications, to get around security measures on other sites, or to break any law.

## Plans and limits

Each plan has monthly limits. Usage resets on the first day of each month (UTC).

## Liability

The service is provided "as is". To the extent permitted by law, we aren't liable for indirect losses or for actions taken by third-party sites.""",
        "refund_md": """You can cancel a paid plan at any time. It stays active until the end of the current billing period, and you won't be charged again.

## Changing plans

When you switch to a different paid plan, the new plan starts as soon as its payment goes through and your previous plan ends at the same moment. Unused days on the previous plan aren't refunded or carried over.

## Refunds

If you were charged by mistake, or the service didn't work for you because of a fault on our side, contact us within 7 days of the charge and we'll review a refund.

## How to ask

Email us with your account email and the payment date.""",
    },
}

DEFAULT_NOTIFICATIONS: dict = {
    "run_finished": {
        "email": False,
        "label": "Automation run finished",
        "description": "When a job search run completes (success, failure, or stop).",
    },
    "limit_reached": {
        "email": False,
        "label": "Monthly application limit",
        "description": "When a run stops because the plan's monthly application limit was reached.",
    },
    "plan_active": {
        "email": False,
        "label": "Plan activated",
        "description": "When a paid subscription becomes active.",
    },
    "payment_failed": {
        "email": False,
        "label": "Payment failed",
        "description": "When a subscription renewal payment fails.",
    },
    "plan_ended": {
        "email": False,
        "label": "Plan ended",
        "description": "When a subscription expires or is cancelled at period end.",
    },
    "plan_cancelled": {
        "email": False,
        "label": "Plan cancellation scheduled",
        "description": "When the user cancels renewal at period end.",
    },
    "plan_granted": {
        "email": False,
        "label": "Complimentary plan granted",
        "description": "When an admin grants a complimentary plan.",
    },
    "admin_broadcast": {
        "email": False,
        "label": "Admin announcement",
        "description": "One-off messages sent from the admin console.",
    },
    "institute_invite": {
        "email": False,
        "label": "Institute invitation",
        "description": "When a training institute invites you to join with a reserved seat.",
    },
    "institute_invite_accepted": {
        "email": False,
        "label": "Invite accepted",
        "description": "When a candidate accepts an institute invitation (institute admins).",
    },
    "partner_commission": {
        "email": False,
        "label": "Partner commission",
        "description": "When commission is accrued on your partner account.",
    },
    "form_question": {
        "email": False,
        "label": "LinkedIn question needs an answer",
        "description": "When automation hits a form question you have not saved an answer for yet.",
    },
    "job_applied": {
        "email": False,
        "label": "Job application submitted",
        "description": "When ApplyXAI successfully submits an Easy Apply application for you.",
    },
    "daily_report": {
        "email": False,
        "label": "Daily application summary",
        "description": "A once-per-day email with how many jobs you applied to and other outcomes.",
    },
}

# Editable copy for auth emails and notification events (merged with DB overrides).
DEFAULT_EMAIL_TEMPLATES: dict = {
    "auth": {
        "verify_email": {
            "subject": "Verify your {app_name} email",
            "body": (
                "Welcome to {app_name}!\n\nConfirm your email address:\n{link}\n\n"
                "This link expires in {verification_hours} hours. "
                "If you didn't create an account, ignore this email."
            ),
            "html": "",
        },
        "password_reset": {
            "subject": "Reset your {app_name} password",
            "body": (
                "Someone asked to reset the password for this {app_name} account.\n\n"
                "Choose a new password:\n{link}\n\n"
                "This link expires in {password_reset_minutes} minutes. "
                "If it wasn't you, ignore this email; your password is unchanged."
            ),
            "html": "",
        },
        "account_exists": {
            "subject": "Your {app_name} account",
            "body": (
                "Someone tried to register a new {app_name} account with this email, "
                "but you already have one.\n\nForgot your password? Reset it here:\n{link}\n\n"
                "If this wasn't you, you can ignore this email."
            ),
            "html": "",
        },
        "institute_invite": {
            "subject": "{institute_name} invited you to {app_name}",
            "body": (
                "{institute_name} reserved a seat for you on {app_name}.\n\n"
                "Accept the invitation:\n{link}\n\n"
                "Create an account with this email if you don't have one yet, then open the link."
            ),
            "html": "",
        },
        "institute_student_credentials": {
            "subject": "{institute_name} added you to {app_name}",
            "body": (
                "{institute_name} enrolled you on {app_name} with a campus seat.\n\n"
                "Sign in with these credentials:\n"
                "Username (email): {email}\n"
                "Password: {password}\n\n"
                "Log in here:\n{link}\n\n"
                "Your subscription and billing are managed by {institute_name}. "
                "Change your password after you sign in (Settings or Forgot password)."
            ),
            "html": "",
        },
        "institute_student_enrolled": {
            "subject": "{institute_name} enrolled you on {app_name}",
            "body": (
                "{institute_name} enrolled you on {app_name} with a campus seat.\n\n"
                "Sign in with your existing {app_name} password:\n{link}\n\n"
                "While you are on this campus seat, your plan and billing are managed by "
                "{institute_name}. If they release you, campus billing ends and you will need a personal plan to apply."
            ),
            "html": "",
        },
        "institute_student_released": {
            "subject": "Your {app_name} campus package ended",
            "body": (
                "{institute_name} released you from their campus on {app_name}. "
                "You are no longer bound to that institute, and the campus package assigned to you is cancelled.\n\n"
                "Personal billing is now open. Buy a candidate plan to keep applying:\n{link}\n\n"
                "Until you subscribe, you stay on the Free plan."
            ),
            "html": "",
        },
        "institute_proposal": {
            "subject": "ApplyXAI Campus partnership for {institute_name}",
            "body": (
                "Hi {contact_name},\n\n"
                "I'm reaching out from ApplyXAI.\n\n"
                "We partner with institutes like {institute_name} to help students become more job-ready through "
                "AI-powered job applications, interview preparation, and career support.\n\n"
                "With ApplyXAI, your students can get support with:\n"
                "• AI-assisted job applications\n"
                "• Resume and profile optimization\n"
                "• Interview preparation and coaching\n"
                "• Application and career progress tracking\n\n"
                "We would love to explore a Campus Partnership with {institute_name} and show you how ApplyXAI can "
                "support your students' placement journey.\n\n"
                "Create your institute account (takes a few minutes):\n{link}\n\n"
                "Reply to this email if you would like a short demo.\n\n"
                "If you prefer not to hear from us, reply with \"unsubscribe\".\n\n"
                "— Team ApplyXAI"
            ),
            "html": (
                '<p style="margin-top:24px"><img src="{proposal_image_url}" alt="ApplyXAI Campus Partnership" '
                'style="max-width:100%;height:auto;border-radius:12px" /></p>'
            ),
            "whatsapp": (
                "Hi {contact_name} 👋\n\n"
                "I'm reaching out from ApplyXAI.\n\n"
                "We partner with institutes like {institute_name} to help students become more job-ready through "
                "AI-powered job applications, interview preparation, and career support.\n\n"
                "With ApplyXAI, your students can get support with:\n"
                "• AI-assisted job applications\n"
                "• Resume and profile optimization\n"
                "• Interview preparation & coaching\n"
                "• Application and career progress tracking\n\n"
                "We'd love to explore a Campus Partnership with {institute_name} and show you how ApplyXAI can "
                "support your students' placement journey.\n\n"
                "Interested in learning more?\n\n"
                "👉 Create your Institute Account: {link}\n\n"
                "It only takes a few minutes to get started.\n\n"
                "— Team ApplyXAI"
            ),
        },
    },
    "events": {
        "run_finished": {
            "in_app_title": "{title}",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: {title}",
            "email_body": "{title}\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "limit_reached": {
            "in_app_title": "Monthly application limit reached",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Monthly application limit reached",
            "email_body": "Monthly application limit reached\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "plan_active": {
            "in_app_title": "Your {plan_name} plan is active",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Your {plan_name} plan is active",
            "email_body": "Your {plan_name} plan is active\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "payment_failed": {
            "in_app_title": "Your payment didn't go through",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Payment failed",
            "email_body": "Your payment didn't go through\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "plan_ended": {
            "in_app_title": "Your {plan_name} plan has ended",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Your {plan_name} plan has ended",
            "email_body": "Your {plan_name} plan has ended\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "plan_cancelled": {
            "in_app_title": "Your {plan_name} plan is cancelled",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Plan cancellation scheduled",
            "email_body": "Your {plan_name} plan is cancelled\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "plan_granted": {
            "in_app_title": "You've been given the {plan_name} plan",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Complimentary {plan_name} plan",
            "email_body": "You've been given the {plan_name} plan\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "admin_broadcast": {
            "in_app_title": "{title}",
            "in_app_body": "{body}",
            "email_subject": "{app_name}: {title}",
            "email_body": "{title}\n\n{body}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "institute_invite": {
            "in_app_title": "{institute_name} invited you",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: {institute_name} invitation",
            "email_body": "{institute_name} invited you\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "institute_invite_accepted": {
            "in_app_title": "{candidate_email} accepted your invitation",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Invitation accepted",
            "email_body": "{candidate_email} accepted your invitation\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "partner_commission": {
            "in_app_title": "Commission earned",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Commission earned",
            "email_body": "Commission earned\n\n{message}\n\nOpen in {app_name}:\n{link_url}",
            "email_html": "",
        },
        "form_question": {
            "in_app_title": "Answer needed: {question_label}",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: LinkedIn question needs your answer",
            "email_body": (
                "Automation needs an answer for a LinkedIn form question.\n\n"
                "{message}\n\n"
                "Open Automation to answer:\n{link_url}"
            ),
            "email_html": "",
        },
        "job_applied": {
            "in_app_title": "Applied to {job_title}",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Applied to {job_title} at {company}",
            "email_body": (
                "Application submitted\n\n"
                "{message}\n\n"
                "Role: {job_title}\n"
                "Company: {company}\n"
                "Location: {location}\n\n"
                "View your applications:\n{link_url}"
            ),
            "email_html": "",
        },
        "daily_report": {
            "in_app_title": "Daily summary for {report_date}",
            "in_app_body": "{message}",
            "email_subject": "{app_name}: Daily summary for {report_date}",
            "email_body": (
                "Your application activity for {report_date}\n\n"
                "{message}\n\n"
                "{summary}\n\n"
                "Open your dashboard:\n{link_url}"
            ),
            "email_html": "",
        },
    },
}

DEFAULT_PAYMENTS: dict = {
    "provider": "null",
    "key_id": "",
}

DEFAULT_GST: dict = {
    "enabled": False,
    "legal_name": "",
    "trade_name": "",
    "address_line1": "",
    "address_line2": "",
    "city": "",
    "state": "",
    "state_code": "",
    "pin": "",
    "country": "India",
    "gstin": "",
    "pan": "",
    "sac_code": "998313",
    "rate_percent": 18.0,
    "pricing_tax_exclusive": True,
    "invoice_prefix": "AXAI",
    "invoice_next_number": 1,
    "invoice_footer_note": "",
}

_DEFAULT_OPENAI_MODELS = {
    "fast": "gpt-4o-mini",
    "strong": "gpt-4o",
    "embedding": "text-embedding-3-small",
}
_DEFAULT_GEMINI_MODELS = {
    "fast": "gemini-2.0-flash",
    "strong": "gemini-1.5-pro",
    "embedding": "text-embedding-004",
}
_DEFAULT_WORKFORCE_MODELS = {
    "default": "",
    "planning": "",
    "conversation": "",
    "documents": "",
    "classification": "",
    "semantic_qc": "",
}
_DEFAULT_AI_PROVIDER_ORDER = ["openai", "openai_compatible", "gemini"]

DEFAULT_AI: dict = {
    "enabled": False,
    # Legacy single-provider mirrors (kept in sync with primary for older readers).
    "provider": "openai",
    "base_url": "https://api.openai.com/v1",
    "models": dict(_DEFAULT_OPENAI_MODELS),
    "workforce_models": dict(_DEFAULT_WORKFORCE_MODELS),
    # Multi-provider (primary + busy failover).
    "primary_provider": "openai",
    "failover_order": list(_DEFAULT_AI_PROVIDER_ORDER),
    "providers": {
        "openai": {
            "enabled": True,
            "base_url": "https://api.openai.com/v1",
            "models": dict(_DEFAULT_OPENAI_MODELS),
            "workforce_models": dict(_DEFAULT_WORKFORCE_MODELS),
        },
        "openai_compatible": {
            "enabled": False,
            "base_url": "https://api.openai.com/v1",
            "models": dict(_DEFAULT_OPENAI_MODELS),
            "workforce_models": dict(_DEFAULT_WORKFORCE_MODELS),
        },
        "gemini": {
            "enabled": False,
            "base_url": "",
            "models": dict(_DEFAULT_GEMINI_MODELS),
            "workforce_models": dict(_DEFAULT_WORKFORCE_MODELS),
        },
    },
    "features": {
        "applications": True,
        "resume": True,
        "mock_interview": True,
        "profile_sync": True,
        "outreach": True,
    },
    "mock_interview_presenter": {
        "mode": "digital_human_3d",
        "image_url": "/interviewer-portrait.png",
        "glb_url": "/portrait",
        "live_stream_url": "",
        "supports_barge_in": True,
        "supports_replay": True,
    },
    # Admin/CLI: accounts with unlimited mock interviews (plan mock cap ignored).
    "mock_interviews_unlimited_emails": [],
    "mock_interview_voice": {
        "provider": "elevenlabs",
        "elevenlabs_agent_id": "fA4eSDsx5xNZ1RV7zEu5",
        "elevenlabs_model_id": "eleven_multilingual_v2",
        "model": "gpt-4o-mini-tts",
        "fallback_model": "tts-1-hd",
        "last_resort_model": "tts-1",
        "voice": "shimmer",
        "speed": 0.92,
        "instructions": (
            "You are an adult Indian woman conducting a professional job interview. "
            "Use natural Indian English as spoken in Indian tech and business settings (clear, neutral metro accent—not exaggerated). "
            "Sound warm, confident, and respectful. Speak at a measured pace with brief pauses at commas and before the main question. "
            "Pronounce names, company names, and technical terms carefully."
        ),
    },
}


def merge_mock_interview_presenter(raw: dict | None) -> dict:
    """Fill missing presenter keys for legacy platform AI JSON."""
    defaults = dict(DEFAULT_AI.get("mock_interview_presenter") or {})
    if not isinstance(raw, dict):
        return defaults
    merged = {**defaults, **raw}
    for key in ("image_url", "glb_url", "live_stream_url"):
        if not str(merged.get(key) or "").strip():
            merged[key] = defaults.get(key, "")
    if not merged.get("mode"):
        merged["mode"] = defaults.get("mode", "digital_human_3d")
    return merged
