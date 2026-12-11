"""One-shot: refresh platform CMS branding on the server."""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
env: dict[str, str] = {}
for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    key, value = line.split("=", 1)
    env[key.strip()] = value.strip().strip('"').strip("'")

url = env.get("DATABASE_URL") or env.get("SQLALCHEMY_DATABASE_URI")
if not url:
    raise SystemExit("No DATABASE_URL in .env")

NEW_TITLE = "ApplyXAI — AI-Powered Career Platform"
NEW_DESC = (
    "ApplyXAI — AI-Powered Career Platform. Discover jobs, tailor resumes, "
    "and apply with AI from one workspace."
)
NEW_KEYWORDS = "AI career platform, job search, AI resume, application tracking, ApplyXAI"

engine = create_engine(url)
with engine.begin() as conn:
    row = conn.execute(text("SELECT key, cms FROM platform_settings ORDER BY key LIMIT 1")).mappings().first()
    if not row:
        raise SystemExit("No platform_settings row")
    cms = row["cms"] if isinstance(row["cms"], dict) else json.loads(row["cms"])
    seo = cms.setdefault("seo", {})
    landing = cms.setdefault("landing", {})
    seo["default_title"] = NEW_TITLE
    seo["default_description"] = NEW_DESC
    seo["default_keywords"] = NEW_KEYWORDS
    pages = seo.setdefault("pages", {})
    for key, desc in {
        "login": "Sign in to your ApplyXAI account — AI-Powered Career Platform.",
        "register": "Create a free ApplyXAI account and start your AI-powered career workflow.",
        "terms": "Terms for using the ApplyXAI AI-Powered Career Platform.",
    }.items():
        page = pages.setdefault(key, {})
        if "LinkedIn" in str(page.get("description", "")) or not page.get("description"):
            page["description"] = desc
    landing["hero_badge"] = "AI-Powered Career Platform"
    if "LinkedIn" in str(landing.get("hero_title", "")) or not landing.get("hero_title"):
        landing["hero_title"] = "Find Jobs, Create Applications, and Apply with AI"
    subtitle = str(landing.get("hero_subtitle", ""))
    if "LinkedIn" in subtitle or "Set preferences once" in subtitle:
        landing["hero_subtitle"] = (
            "Discover matching roles, tailor resumes, and apply with AI from one workspace — under your control."
        )
    if "LinkedIn" in str(landing.get("pricing_subtitle", "")):
        landing["pricing_subtitle"] = "All plans include AI-assisted applying and application history."
    if "LinkedIn" in str(landing.get("features_heading", "")):
        landing["features_heading"] = "Everything for a focused job search"
    conn.execute(
        text("UPDATE platform_settings SET cms = CAST(:cms AS jsonb) WHERE key = :key"),
        {"cms": json.dumps(cms), "key": row["key"]},
    )
    print("Updated platform_settings cms branding")
    print("title=", seo.get("default_title"))
