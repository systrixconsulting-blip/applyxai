"""Per-board signup playbooks for automated account creation."""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.app.services.job_login_service import ASSISTED_ONLY_SIGNUP, SIGNUP_URLS


@dataclass(frozen=True)
class SignupPlaybook:
    site_key: str
    signup_url: str
    assisted_only: bool = False
    # email | sms | either — preferred OTP channel after submit
    otp_channel: str = "email"
    # CSS / role hints used by the generic filler (best-effort).
    name_selectors: tuple[str, ...] = (
        'input[name*="name" i]:visible',
        'input[id*="name" i]:visible',
        'input[placeholder*="name" i]:visible',
    )
    email_selectors: tuple[str, ...] = (
        'input[type="email"]:visible',
        'input[name*="email" i]:visible',
        'input[id*="email" i]:visible',
    )
    phone_selectors: tuple[str, ...] = (
        'input[type="tel"]:visible',
        'input[name*="mobile" i]:visible',
        'input[name*="phone" i]:visible',
        'input[id*="mobile" i]:visible',
    )
    password_selectors: tuple[str, ...] = ('input[type="password"]:visible',)
    submit_labels: tuple[str, ...] = ("Register", "Sign up", "Create account", "Continue", "Submit", "Next")
    notes: str = ""
    extra: dict = field(default_factory=dict)


_DEFAULT = SignupPlaybook(site_key="", signup_url="")

PLAYBOOKS: dict[str, SignupPlaybook] = {
    "naukri": SignupPlaybook(
        site_key="naukri",
        signup_url=SIGNUP_URLS["naukri"],
        otp_channel="either",
        notes="Naukri often emails or SMS OTPs after mobile/email entry.",
    ),
    "indeed-india": SignupPlaybook(
        site_key="indeed-india",
        signup_url=SIGNUP_URLS["indeed-india"],
        otp_channel="email",
    ),
    "foundit": SignupPlaybook(
        site_key="foundit",
        signup_url=SIGNUP_URLS["foundit"],
        otp_channel="email",
    ),
    "shine": SignupPlaybook(
        site_key="shine",
        signup_url=SIGNUP_URLS["shine"],
        otp_channel="either",
    ),
    "timesjobs": SignupPlaybook(
        site_key="timesjobs",
        signup_url=SIGNUP_URLS["timesjobs"],
        otp_channel="email",
    ),
    "internshala": SignupPlaybook(
        site_key="internshala",
        signup_url=SIGNUP_URLS["internshala"],
        otp_channel="email",
    ),
    "unstop": SignupPlaybook(
        site_key="unstop",
        signup_url=SIGNUP_URLS["unstop"],
        otp_channel="email",
    ),
    "instahyre": SignupPlaybook(
        site_key="instahyre",
        signup_url=SIGNUP_URLS["instahyre"],
        otp_channel="email",
    ),
    "cutshort": SignupPlaybook(
        site_key="cutshort",
        signup_url=SIGNUP_URLS["cutshort"],
        otp_channel="email",
    ),
    "wellfound": SignupPlaybook(
        site_key="wellfound",
        signup_url=SIGNUP_URLS["wellfound"],
        otp_channel="email",
    ),
    "linkedin": SignupPlaybook(
        site_key="linkedin",
        signup_url=SIGNUP_URLS["linkedin"],
        assisted_only=False,
        otp_channel="email",
        name_selectors=(
            'input#first-name:visible',
            'input[name="firstName"]:visible',
            'input[id*="first" i]:visible',
            'input[name*="name" i]:visible',
        ),
        email_selectors=(
            'input#email-address:visible',
            'input[name="emailAddress"]:visible',
            'input[type="email"]:visible',
        ),
        password_selectors=('input#password:visible', 'input[name="password"]:visible', 'input[type="password"]:visible'),
        submit_labels=("Agree & Join", "Join now", "Continue", "Next", "Sign up"),
        notes="LinkedIn multi-step join. Captcha/OTP pauses for agent; otherwise unattended fill.",
        extra={"last_name_selectors": ('input#last-name:visible', 'input[name="lastName"]:visible')},
    ),
    "facebook-jobs": SignupPlaybook(
        site_key="facebook-jobs",
        signup_url=SIGNUP_URLS["facebook-jobs"],
        assisted_only=False,
        otp_channel="sms",
        name_selectors=(
            'input[name="firstname"]:visible',
            'input[name="firstName"]:visible',
            'input[name*="name" i]:visible',
        ),
        email_selectors=('input[name="reg_email__"]:visible', 'input[type="email"]:visible'),
        phone_selectors=('input[name="reg_email__"]:visible', 'input[type="tel"]:visible'),
        password_selectors=('input[name="reg_passwd__"]:visible', 'input[type="password"]:visible'),
        submit_labels=("Sign Up", "Create new account", "Continue", "Next"),
        notes="Facebook registration. SMS OTP / checkpoint pauses for agent when required.",
    ),
    "freshersnow": SignupPlaybook(
        site_key="freshersnow",
        signup_url=SIGNUP_URLS["freshersnow"],
        assisted_only=False,
        otp_channel="email",
        notes="Aggregator / board registration via generic form heuristics.",
    ),
    "geeksforgeeks-jobs": SignupPlaybook(
        site_key="geeksforgeeks-jobs",
        signup_url=SIGNUP_URLS["geeksforgeeks-jobs"],
        assisted_only=False,
        otp_channel="email",
    ),
    "uplers": SignupPlaybook(
        site_key="uplers",
        signup_url=SIGNUP_URLS["uplers"],
        assisted_only=False,
        otp_channel="email",
    ),
    "naukri-campus": SignupPlaybook(
        site_key="naukri-campus",
        signup_url=SIGNUP_URLS["naukri-campus"],
        assisted_only=False,
        otp_channel="either",
    ),
    "careerjet-india": SignupPlaybook(
        site_key="careerjet-india",
        signup_url=SIGNUP_URLS["careerjet-india"],
        assisted_only=False,
        otp_channel="email",
        notes="Aggregator: open signup URL and fill visible registration form.",
    ),
    "jooble-india": SignupPlaybook(
        site_key="jooble-india",
        signup_url=SIGNUP_URLS["jooble-india"],
        assisted_only=False,
        otp_channel="email",
    ),
    "jora-india": SignupPlaybook(
        site_key="jora-india",
        signup_url=SIGNUP_URLS["jora-india"],
        assisted_only=False,
        otp_channel="email",
    ),
    "talent": SignupPlaybook(
        site_key="talent",
        signup_url=SIGNUP_URLS["talent"],
        assisted_only=False,
        otp_channel="email",
    ),
}


def playbook_for(site_key: str) -> SignupPlaybook | None:
    key = (site_key or "").strip().lower()
    if key in PLAYBOOKS:
        return PLAYBOOKS[key]
    if key in SIGNUP_URLS:
        return SignupPlaybook(
            site_key=key,
            signup_url=SIGNUP_URLS[key],
            assisted_only=key in ASSISTED_ONLY_SIGNUP,
        )
    return None


def automatable_keys() -> list[str]:
    return [k for k, p in PLAYBOOKS.items() if not p.assisted_only]
