"""Campus public-home section keys, defaults, and layout helpers."""

from __future__ import annotations

from urllib.parse import urlparse

SITE_SECTION_KEYS = (
    "hero",
    "courses",
    "advantage",
    "placements",
    "reviews",
    "join",
    "contact",
    "footer",
    "gallery",
    "features",
    "how",
    "interview",
)

SITE_SECTION_LAYOUT_IDS = ("classic", "split", "editorial", "spotlight", "studio")

# Public header menu targets (CMS Menu settings).
SITE_MENU_TARGETS = frozenset({
    "home",
    "about",
    "courses",
    "trainers",
    "certifications",
    "blog",
    "gallery",
    "contact",
    "verify",
    "features",
    "how",
    "interview",
    "advantage",
    "placements",
    "reviews",
    "join",
    "custom",
})

SITE_MENU_KINDS = frozenset({"link", "group"})

# Public top-bar / footer profile links (https only).
SITE_SOCIAL_KEYS = ("facebook", "instagram", "linkedin", "youtube", "x")


def default_site_social_links() -> dict[str, str]:
    return {key: "" for key in SITE_SOCIAL_KEYS}


def normalize_site_social_links(raw) -> dict[str, str]:
    """Keep known networks with https profile URLs; drop empty / invalid quietly."""
    out = default_site_social_links()
    if not isinstance(raw, dict):
        return out
    for key in SITE_SOCIAL_KEYS:
        text = str(raw.get(key) or "").strip()
        if not text:
            continue
        if len(text) > 512 or any(ch.isspace() for ch in text):
            continue
        parsed = urlparse(text)
        if parsed.scheme != "https" or not parsed.netloc:
            continue
        out[key] = text
    return out


def _menu_item_id(raw, fallback: str) -> str:
    text = str(raw or "").strip()
    if text:
        return text[:40]
    return fallback[:40]


def _normalize_menu_link_fields(raw: dict, *, fallback_id: str) -> dict | None:
    label = str(raw.get("label") or "").strip()[:40]
    target = str(raw.get("target") or "custom").strip().lower()[:32]
    if target not in SITE_MENU_TARGETS:
        target = "custom"
    href = str(raw.get("href") or "").strip()[:200]
    if target == "custom" and not href and not label:
        return None
    if not label:
        label = href[:40] if href else target.replace("_", " ").title()
    return {
        "id": _menu_item_id(raw.get("id"), fallback_id),
        "label": label,
        "target": target,
        "href": href if target == "custom" else "",
        "enabled": bool(raw.get("enabled", True)),
    }


def default_site_menu() -> list[dict]:
    """Starter public navbar: Home, About, Training, Placement, Testimonials, Blog, Gallery, Contact."""
    return [
        {"id": "home", "kind": "link", "label": "Home", "target": "home", "href": "", "enabled": True},
        {"id": "about", "kind": "link", "label": "About us", "target": "about", "href": "", "enabled": True},
        {
            "id": "training",
            "kind": "group",
            "label": "Training",
            "enabled": True,
            "children": [
                {"id": "training_courses", "label": "Courses", "target": "courses", "href": "", "enabled": True},
                {"id": "training_trainers", "label": "Trainers", "target": "trainers", "href": "", "enabled": True},
                {
                    "id": "training_certifications",
                    "label": "Certifications",
                    "target": "certifications",
                    "href": "",
                    "enabled": True,
                },
            ],
        },
        {
            "id": "placement",
            "kind": "group",
            "label": "Placement",
            "enabled": True,
            "children": [
                {"id": "placement_how", "label": "How it works", "target": "how", "href": "", "enabled": True},
                {
                    "id": "placement_placements",
                    "label": "Placements",
                    "target": "placements",
                    "href": "",
                    "enabled": True,
                },
                {
                    "id": "placement_features",
                    "label": "Features",
                    "target": "features",
                    "href": "",
                    "enabled": True,
                },
                {
                    "id": "placement_interviews",
                    "label": "Interviews",
                    "target": "interview",
                    "href": "",
                    "enabled": True,
                },
                {
                    "id": "placement_advantage",
                    "label": "Advantages",
                    "target": "advantage",
                    "href": "",
                    "enabled": True,
                },
            ],
        },
        {
            "id": "testimonials",
            "kind": "link",
            "label": "Testimonials",
            "target": "reviews",
            "href": "",
            "enabled": True,
        },
        {"id": "blog", "kind": "link", "label": "Blogs", "target": "blog", "href": "", "enabled": True},
        {"id": "gallery", "kind": "link", "label": "Gallery", "target": "gallery", "href": "", "enabled": True},
        {"id": "contact", "kind": "link", "label": "Contact", "target": "contact", "href": "", "enabled": True},
    ]


def _legacy_bool_menu_to_items(raw: dict) -> list[dict]:
    """Upgrade old {key: bool} visibility map into editable menu items."""
    items = default_site_menu()
    enabled_map = {str(k): bool(v) for k, v in raw.items()}

    def apply_enabled(item: dict, key: str) -> None:
        if key in enabled_map:
            item["enabled"] = enabled_map[key]

    for item in items:
        apply_enabled(item, item["id"])
        if item.get("kind") == "group":
            for child in item.get("children") or []:
                apply_enabled(child, child.get("id") or "")
            # Parent group keys from legacy map
            if item["id"] in enabled_map:
                item["enabled"] = enabled_map[item["id"]]
    return items


def normalize_site_menu(raw) -> list[dict]:
    if isinstance(raw, dict) and raw and not any(isinstance(v, (list, dict)) for v in raw.values()):
        # Legacy boolean visibility map
        if all(isinstance(v, bool) for v in raw.values()):
            return _legacy_bool_menu_to_items(raw)
    if not isinstance(raw, list) or not raw:
        return default_site_menu()

    out: list[dict] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "link").strip().lower()
        if kind not in SITE_MENU_KINDS:
            kind = "link"
        label = str(item.get("label") or "").strip()[:40]
        item_id = _menu_item_id(item.get("id"), f"item-{index + 1}")
        enabled = bool(item.get("enabled", True))

        if kind == "group":
            children_out: list[dict] = []
            children_in = item.get("children") if isinstance(item.get("children"), list) else []
            for c_index, child in enumerate(children_in):
                if not isinstance(child, dict):
                    continue
                normalized = _normalize_menu_link_fields(child, fallback_id=f"{item_id}-c{c_index + 1}")
                if normalized is None:
                    continue
                children_out.append(normalized)
                if len(children_out) >= 12:
                    break
            if not label and not children_out:
                continue
            out.append({
                "id": item_id,
                "kind": "group",
                "label": label or "Menu",
                "enabled": enabled,
                "children": children_out,
            })
        else:
            normalized = _normalize_menu_link_fields(
                {**item, "label": label or item.get("label")},
                fallback_id=item_id,
            )
            if normalized is None:
                continue
            out.append({
                "id": normalized["id"],
                "kind": "link",
                "label": normalized["label"],
                "target": normalized["target"],
                "href": normalized["href"],
                "enabled": enabled if "enabled" in item else normalized["enabled"],
            })
        if len(out) >= 24:
            break
    return out or default_site_menu()


def normalize_about_highlights(raw) -> list[dict]:
    out: list[dict] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()[:80]
        body = str(item.get("body") or "").strip()[:400]
        if not title and not body:
            continue
        out.append({"title": title, "body": body})
        if len(out) >= 8:
            break
    return out


def normalize_about_stats(raw) -> list[dict]:
    out: list[dict] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, dict):
            continue
        value = str(item.get("value") or "").strip()[:24]
        label = str(item.get("label") or "").strip()[:60]
        if not value and not label:
            continue
        out.append({"value": value, "label": label})
        if len(out) >= 4:
            break
    return out


def default_sections_enabled() -> dict[str, bool]:
    return {key: True for key in SITE_SECTION_KEYS}


def default_section_layouts() -> dict[str, str]:
    return {key: "classic" for key in SITE_SECTION_KEYS}


def normalize_sections_enabled(raw) -> dict[str, bool]:
    base = default_sections_enabled()
    if not isinstance(raw, dict):
        return base
    for key in SITE_SECTION_KEYS:
        if key in raw:
            base[key] = bool(raw[key])
    return base


def normalize_section_layouts(raw) -> dict[str, str]:
    base = default_section_layouts()
    if not isinstance(raw, dict):
        return base
    for key in SITE_SECTION_KEYS:
        if key not in raw:
            continue
        value = str(raw.get(key) or "classic").strip().lower()
        base[key] = value if value in SITE_SECTION_LAYOUT_IDS else "classic"
    return base


def normalize_gallery_item_ids(raw) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for item in raw:
        text = str(item or "").strip()
        if text and text not in out:
            out.append(text[:64])
        if len(out) >= 48:
            break
    return out


# How many items each home section shows on the public campus home.
SECTION_HOME_COUNT_BOUNDS: dict[str, tuple[int, int, int]] = {
    # key: (default, min, max)
    "courses": (6, 1, 12),
    "gallery": (10, 2, 10),
    "advantage": (3, 1, 3),
    "placements": (6, 1, 24),
    "reviews": (6, 1, 24),
    "join": (3, 1, 3),
    "features": (6, 1, 12),
    "how": (4, 1, 8),
}

_FEATURE_ICONS = frozenset({
    "filter", "search", "file-text", "resume", "bot", "apply",
    "skip", "bar-chart", "chart", "sliders", "controls", "shield",
})
_SITE_FEATURES_MAX = 12
_SITE_HOW_STEPS_MAX = 8
_MEDIA_URL_MAX = 512


def _media_url(raw) -> str:
    text = str(raw or "").strip()
    if not text or len(text) > _MEDIA_URL_MAX or any(ch.isspace() for ch in text):
        return ""
    # https, /api media, or same-origin public asset (e.g. /placements/candidate-1.jpg)
    if text.startswith("/api/") or text.startswith("https://"):
        return text
    if text.startswith("/") and not text.startswith("//") and ".." not in text:
        return text
    return ""


def _feature_item(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()[:80]
    body = str(raw.get("body") or raw.get("text") or "").strip()[:240]
    icon = str(raw.get("icon") or "").strip().lower()[:32]
    if icon not in _FEATURE_ICONS:
        icon = "bot"
    if not any((title, body)):
        return None
    return {"title": title, "body": body, "icon": icon}


def normalize_site_features(raw, *, legacy_stored: dict | None = None) -> list[dict]:
    """Prefer ``site_features`` list; fall back to legacy site_feature_1..6 fields."""
    out: list[dict] = []
    if isinstance(raw, list):
        for item in raw:
            row = _feature_item(item)
            if row:
                out.append(row)
            if len(out) >= _SITE_FEATURES_MAX:
                return out
        if out:
            return out
    stored = legacy_stored if isinstance(legacy_stored, dict) else {}
    for n in range(1, 7):
        row = _feature_item({
            "title": stored.get(f"site_feature_{n}_title"),
            "body": stored.get(f"site_feature_{n}_body"),
            "icon": stored.get(f"site_feature_{n}_icon") or "bot",
        })
        if row:
            out.append(row)
    return out


def _how_step_item(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()[:80]
    body = str(raw.get("body") or raw.get("text") or "").strip()[:240]
    icon = str(raw.get("icon") or "").strip().lower()[:32]
    if icon not in _FEATURE_ICONS:
        icon = "bot"
    image = _media_url(raw.get("image") or raw.get("photo"))
    if not any((title, body, image)):
        return None
    return {"title": title, "body": body, "icon": icon, "image": image}


def normalize_site_how_steps(raw, *, legacy_stored: dict | None = None) -> list[dict]:
    """Prefer ``site_how_steps`` list; fall back to legacy site_how_step_1..4 fields."""
    out: list[dict] = []
    if isinstance(raw, list):
        for item in raw:
            row = _how_step_item(item)
            if row:
                out.append(row)
            if len(out) >= _SITE_HOW_STEPS_MAX:
                return out
        if out:
            return out
    stored = legacy_stored if isinstance(legacy_stored, dict) else {}
    for n in range(1, 5):
        row = _how_step_item({
            "title": stored.get(f"site_how_step_{n}_title"),
            "body": stored.get(f"site_how_step_{n}_body"),
            "icon": stored.get(f"site_how_step_{n}_icon") or "bot",
            "image": stored.get(f"site_how_step_{n}_image"),
        })
        if row:
            out.append(row)
    return out


_SITE_INTERVIEW_POINTS_MAX = 8
_SITE_INTERVIEW_HIGHLIGHTS_MAX = 6


def normalize_interview_points(raw) -> list[str]:
    out: list[str] = []
    if isinstance(raw, str):
        raw = [line.strip() for line in raw.splitlines()]
    if not isinstance(raw, list):
        return out
    for item in raw:
        text = str(item or "").strip()[:160]
        if text:
            out.append(text)
        if len(out) >= _SITE_INTERVIEW_POINTS_MAX:
            break
    return out


def _interview_highlight_item(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    label = str(raw.get("label") or raw.get("title") or "").strip()[:40]
    text = str(raw.get("text") or raw.get("body") or "").strip()[:120]
    if not any((label, text)):
        return None
    return {"label": label, "text": text}


def normalize_site_interview_highlights(raw, *, legacy_stored: dict | None = None) -> list[dict]:
    out: list[dict] = []
    if isinstance(raw, list):
        for item in raw:
            row = _interview_highlight_item(item)
            if row:
                out.append(row)
            if len(out) >= _SITE_INTERVIEW_HIGHLIGHTS_MAX:
                return out
        if out:
            return out
    stored = legacy_stored if isinstance(legacy_stored, dict) else {}
    for n in range(1, 4):
        row = _interview_highlight_item({
            "label": stored.get(f"site_interview_highlight_{n}_label"),
            "text": stored.get(f"site_interview_highlight_{n}_text"),
        })
        if row:
            out.append(row)
    return out


_SITE_PLACEMENTS_MAX = 48


def _placement_photo(raw) -> str:
    return _media_url(raw)


def _placement_item(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("name") or raw.get("student") or "").strip()[:80]
    photo = _placement_photo(raw.get("photo") or raw.get("image"))
    company = str(raw.get("company") or "").strip()[:80]
    location = str(raw.get("location") or "").strip()[:80]
    package = str(raw.get("package") or "").strip()[:40]
    designation = str(raw.get("designation") or raw.get("role") or "").strip()[:80]
    if not any((name, photo, company, location, package, designation)):
        return None
    return {
        "name": name,
        "photo": photo,
        "company": company,
        "location": location,
        "package": package,
        "designation": designation,
    }


def normalize_site_placements(raw, *, legacy_stored: dict | None = None) -> list[dict]:
    """Prefer ``site_placements`` list; fall back to legacy site_placement_1..3 fields."""
    out: list[dict] = []
    if isinstance(raw, list):
        for item in raw:
            row = _placement_item(item)
            if row:
                out.append(row)
            if len(out) >= _SITE_PLACEMENTS_MAX:
                return out
        if out:
            return out
    stored = legacy_stored if isinstance(legacy_stored, dict) else {}
    for n in (1, 2, 3):
        row = _placement_item({
            "designation": stored.get(f"site_placement_{n}_role"),
            "company": stored.get(f"site_placement_{n}_company"),
            "name": stored.get(f"site_placement_{n}_student"),
            "package": stored.get(f"site_placement_{n}_year"),
            "location": "",
            "photo": "",
        })
        if row:
            out.append(row)
    return out


_SITE_REVIEWS_MAX = 48


def _review_item(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    quote = str(raw.get("quote") or "").strip()[:400]
    name = str(raw.get("name") or "").strip()[:80]
    detail = str(raw.get("detail") or "").strip()[:120]
    photo = _placement_photo(raw.get("photo") or raw.get("image"))
    if not any((quote, name, detail, photo)):
        return None
    return {
        "quote": quote,
        "name": name,
        "detail": detail,
        "photo": photo,
    }


def normalize_site_reviews(raw, *, legacy_stored: dict | None = None) -> list[dict]:
    """Prefer ``site_reviews`` list; fall back to legacy site_review_1..3 fields."""
    out: list[dict] = []
    if isinstance(raw, list):
        for item in raw:
            row = _review_item(item)
            if row:
                out.append(row)
            if len(out) >= _SITE_REVIEWS_MAX:
                return out
        if out:
            return out
    stored = legacy_stored if isinstance(legacy_stored, dict) else {}
    for n in (1, 2, 3):
        row = _review_item({
            "quote": stored.get(f"site_review_{n}_quote"),
            "name": stored.get(f"site_review_{n}_name"),
            "detail": stored.get(f"site_review_{n}_detail"),
            "photo": "",
        })
        if row:
            out.append(row)
    return out


def default_section_home_counts() -> dict[str, int]:
    return {key: bounds[0] for key, bounds in SECTION_HOME_COUNT_BOUNDS.items()}


def normalize_section_home_counts(raw) -> dict[str, int]:
    base = default_section_home_counts()
    if not isinstance(raw, dict):
        return base
    for key, (default, lo, hi) in SECTION_HOME_COUNT_BOUNDS.items():
        if key not in raw:
            continue
        try:
            value = int(raw.get(key))
        except (TypeError, ValueError):
            value = default
        base[key] = max(lo, min(hi, value))
    return base
