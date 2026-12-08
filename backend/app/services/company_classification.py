"""Classify company career sources by size standard (MNC / MSME / Startup) and industry."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from backend.app.services.job_discovery import company_key, website_url, career_page_url

# --- Size standard (user-facing) -------------------------------------------------
COMPANY_STANDARDS = ("mnc", "msme", "startup")
COMPANY_STANDARD_LABELS = {
    "mnc": "MNC",
    "msme": "MSME",
    "startup": "Startup",
}

# --- Industry taxonomy -----------------------------------------------------------
INDUSTRIES = (
    "information_technology",
    "it_services_consulting",
    "software_products",
    "banking_financial_services",
    "healthcare_pharma",
    "manufacturing_industrial",
    "engineering_construction",
    "automotive",
    "telecom",
    "ecommerce_retail",
    "media_entertainment",
    "education_edtech",
    "staffing_hr",
    "energy_utilities",
    "travel_hospitality",
    "logistics_supply_chain",
    "government_public",
    "professional_services",
    "other",
)
INDUSTRY_LABELS = {
    "information_technology": "Information Technology",
    "it_services_consulting": "IT Services & Consulting",
    "software_products": "Software Products",
    "banking_financial_services": "Banking & Financial Services",
    "healthcare_pharma": "Healthcare & Pharma",
    "manufacturing_industrial": "Manufacturing & Industrial",
    "engineering_construction": "Engineering & Construction",
    "automotive": "Automotive",
    "telecom": "Telecom",
    "ecommerce_retail": "E-commerce & Retail",
    "media_entertainment": "Media & Entertainment",
    "education_edtech": "Education & EdTech",
    "staffing_hr": "Staffing & HR",
    "energy_utilities": "Energy & Utilities",
    "travel_hospitality": "Travel & Hospitality",
    "logistics_supply_chain": "Logistics & Supply Chain",
    "government_public": "Government & Public Sector",
    "professional_services": "Professional Services",
    "other": "Other",
}

# Map messy Google Maps / free-text industry labels → taxonomy slug.
_INDUSTRY_ALIASES: list[tuple[str, str]] = [
    ("it services / consulting", "it_services_consulting"),
    ("it services", "it_services_consulting"),
    ("technology / business services", "information_technology"),
    ("software product", "software_products"),
    ("saas", "software_products"),
    ("product company", "software_products"),
    ("software company", "information_technology"),
    ("information technology", "information_technology"),
    ("technology", "information_technology"),
    ("business services", "professional_services"),
    ("consulting", "it_services_consulting"),
    ("computer support", "information_technology"),
    ("computer service", "information_technology"),
    ("computer security", "information_technology"),
    ("computer store", "information_technology"),
    ("computer repair", "information_technology"),
    ("automation", "information_technology"),
    ("electronics", "manufacturing_industrial"),
    ("internet marketing", "professional_services"),
    ("marketing agency", "professional_services"),
    ("website designer", "information_technology"),
    ("information services", "information_technology"),
    ("financial", "banking_financial_services"),
    ("bank", "banking_financial_services"),
    ("insurance", "banking_financial_services"),
    ("fintech", "banking_financial_services"),
    ("healthcare", "healthcare_pharma"),
    ("pharma", "healthcare_pharma"),
    ("biotech", "healthcare_pharma"),
    ("hospital", "healthcare_pharma"),
    ("engineering / industrial", "engineering_construction"),
    ("engineering consultant", "engineering_construction"),
    ("engineering", "engineering_construction"),
    ("construction", "engineering_construction"),
    ("industrial", "manufacturing_industrial"),
    ("manufacturer", "manufacturing_industrial"),
    ("automotive", "automotive"),
    ("telecom", "telecom"),
    ("communication", "telecom"),
    ("e-commerce", "ecommerce_retail"),
    ("ecommerce", "ecommerce_retail"),
    ("retail", "ecommerce_retail"),
    ("media", "media_entertainment"),
    ("entertainment", "media_entertainment"),
    ("video production", "media_entertainment"),
    ("education", "education_edtech"),
    ("edtech", "education_edtech"),
    ("training", "education_edtech"),
    ("staffing", "staffing_hr"),
    ("human resource", "staffing_hr"),
    ("recruit", "staffing_hr"),
    ("energy", "energy_utilities"),
    ("utilities", "energy_utilities"),
    ("oil", "energy_utilities"),
    ("travel", "travel_hospitality"),
    ("hospitality", "travel_hospitality"),
    ("hotel", "travel_hospitality"),
    ("airline", "travel_hospitality"),
    ("logistics", "logistics_supply_chain"),
    ("supply chain", "logistics_supply_chain"),
    ("shipping", "logistics_supply_chain"),
    ("government", "government_public"),
    ("public sector", "government_public"),
    ("corporate office", "professional_services"),
    ("business management", "professional_services"),
    ("management consultant", "professional_services"),
    ("legal", "professional_services"),
    ("accounting", "professional_services"),
]

# Well-known MNCs (name fragments / domains). Keep lowercase.
_MNC_NAME_FRAGMENTS = frozenset(
    {
        "accenture", "adobe", "amazon", "apple", "google", "microsoft", "meta", "facebook",
        "ibm", "oracle", "sap", "salesforce", "cisco", "dell", "hp", "hewlett", "intel",
        "nvidia", "amd", "qualcomm", "samsung", "sony", "lg electronics", "panasonic",
        "siemens", "abb", "schneider", "bosch", "philips", "ge ", "general electric",
        "honeywell", "3m", "caterpillar", "john deere", "boeing", "airbus", "lockheed",
        "raytheon", "northrop", "jpmorgan", "jp morgan", "goldman sachs", "morgan stanley",
        "citibank", "citi ", "bank of america", "hsbc", "barclays", "deutsche bank",
        "ubs", "credit suisse", "american express", "mastercard", "visa", "paypal",
        "walmart", "target", "costco", "nike", "adidas", "puma", "unilever", "procter",
        "p&g", "nestle", "pepsico", "coca cola", "coca-cola", "ab inbev", "anheuser",
        "toyota", "honda", "ford", "general motors", "volkswagen", "bmw", "mercedes",
        "daimler", "stellantis", "tesla", "hyundai", "kia", "nissan", "renault",
        "tata consultancy", "tcs", "infosys", "wipro", "hcl tech", "hcltechnologies",
        "tech mahindra", "cognizant", "capgemini", "dxc", "atos", "cgi ", "ntt data",
        "fujitsu", "hitachi", "nec corporation", "softbank", "rakuten", "alibaba",
        "tencent", "baidu", "bytedance", "samsung sds", "lg cns", "deloitte", "pwc",
        "pricewaterhouse", "ey ", "ernst young", "kpmg", "mckinsey", "bain", "bcg",
        "boston consulting", "accenture", "thoughtworks", "epam", "globant", "endava",
        "larsen toubro", "l&t", "reliance", "adani", "mahindra", "bajaj", "hero moto",
        "maruti", "ashok leyland", "bharat petroleum", "indian oil", "ongc", "ntpc",
        "airtel", "vodafone", "jio", "bsnl", "idea cellular", "flipkart", "myntra",
        "swiggy", "zomato", "paytm", "phonepe", "razorpay", "policybazaar",
        "hdfc", "icici", "axis bank", "sbi", "kotak", "yes bank", "indusind",
        "blackrock", "vanguard", "fidelity", "state street", "charles schwab",
        "johnson johnson", "pfizer", "novartis", "roche", "sanofi", "astrazeneca",
        "glaxo", "gsk", "merck", "abbvie", "amgen", "biogen", "moderna",
        "netflix", "disney", "warner", "comcast", "spotify", "uber", "lyft", "airbnb",
        "booking.com", "expedia", "marriott", "hilton", "hyatt", "ihg",
        "fedex", "ups", "dhl", "maersk", "shell", "bp", "exxon", "chevron", "totalenergies",
        "asml", "applied materials", "lam research", "tokyo electron", "kla ",
        "broadcom", "marvell", "micron", "sk hynix", "taiwan semiconductor", "tsmc",
        "arm holdings", "arm ", "ansys", "autodesk", "dassault", "siemens digital",
        "ptc", "bentley systems", "hexagon", "aveva", "rockwell", "emerson",
        "schneider electric", "danaher", "thermo fisher", "agilent", "illumina",
        "servicenow", "workday", "intuit", "adp", "paychex", "automatic data",
        "atlassian", "shopify", "twilio", "snowflake", "databricks", "palantir",
        "crowdstrike", "okta", "cloudflare", "akamai", "fastly", "vercel",
        "red hat", "vmware", "citrix", "splunk", "elastic", "mongodb", "datadog",
        "new relic", "pagerduty", "gitlab", "github", "jetbrains", "unity", "epic games",
        "electronic arts", "activision", "blizzard", "nintendo", "sega",
        "unilever", "colgate", "loreal", "estee lauder", "hermes", "lvmh", "kering",
        "allianz", "axa", "zurich insurance", "metlife", "prudential", "aig",
        "manpower", "randstad", "adecco", "robert half", "kelly services",
        "aecom", "jacobs", "fluor", "bechtel", "worcester", "atkinsrealis", "arup",
        "arcadis", "stantec", "wsp", "wood plc", "technip",
        "amadeus", "sabre", "travelport", "expedia group",
        "linkedin", "twitter", "x corp", "snap", "pinterest", "reddit", "discord",
        "zoom", "cisco webex", "webex", "box ", "dropbox", "docuSign", "docusign",
        "slack", "notion", "asana", "monday.com", "figma", "canva", "miro",
        "stripe", "square", "block inc", "klarna", "affirm", "afterpay",
        "booking holdings", "tripadvisor", "makemytrip", "cleartrip", "ixigo",
        "oyo", "treebo", "easemytrip", "goibibo", "redbus",
        "byju", "unacademy", "vedantu", "upgrad", "simplilearn",
        "freshworks", "zoho", "chargebee", "postman", "browserstack", "lenskart",
        "nykaa", "meesho", "sharechat", "dream11", "mpl", "games24x7",
        "ola", "rapido", "dunzo", "blinkit", "bigbasket", "grofers", "urban company",
        "policy bazaar", "groww", "zerodha", "upstox", "angel one", "5paisa",
        "persistent systems", "ltimindtree", "mindtree", "mphasis", "hexaware",
        "cyient", "ltim", "birlasoft", "sonata software", "zensar", "niit",
        "tata motors", "tata steel", "tata power", "tata chemicals", "titan company",
        "jsw", "vedanta", "hindalco", "ultratech", "ambuja", "acc cement",
        "asian paints", "berger paints", "pidilite", "godrej", "havells", "crompton",
        "voltas", "blue star", "whirlpool", "ifb", "symphony",
    }
)

_MNC_DOMAINS = frozenset(
    {
        "accenture.com", "adobe.com", "amazon.com", "apple.com", "google.com", "microsoft.com",
        "meta.com", "facebook.com", "ibm.com", "oracle.com", "sap.com", "salesforce.com",
        "cisco.com", "dell.com", "hp.com", "intel.com", "nvidia.com", "amd.com", "qualcomm.com",
        "samsung.com", "sony.com", "siemens.com", "abb.com", "bosch.com", "philips.com",
        "ge.com", "honeywell.com", "boeing.com", "airbus.com", "jpmorgan.com", "jpmorganchase.com",
        "goldmansachs.com", "morganstanley.com", "citi.com", "citibank.com", "hsbc.com",
        "americanexpress.com", "aexp.com", "mastercard.com", "visa.com", "paypal.com",
        "walmart.com", "nike.com", "adidas.com", "unilever.com", "pg.com", "nestle.com",
        "pepsico.com", "coca-cola.com", "ab-inbev.com", "toyota.com", "honda.com", "ford.com",
        "gm.com", "vw.com", "bmw.com", "mercedes-benz.com", "tesla.com", "hyundai.com",
        "tcs.com", "infosys.com", "wipro.com", "hcltech.com", "techmahindra.com", "cognizant.com",
        "capgemini.com", "dxc.com", "atos.net", "nttdata.com", "deloitte.com", "pwc.com",
        "ey.com", "kpmg.com", "mckinsey.com", "bain.com", "bcg.com", "thoughtworks.com",
        "epam.com", "larsentoubro.com", "reliance.com", "ril.com", "adani.com", "mahindra.com",
        "airtel.in", "airtel.com", "vodafone.com", "jio.com", "flipkart.com", "swiggy.com",
        "zomato.com", "paytm.com", "phonepe.com", "razorpay.com", "hdfcbank.com", "icicibank.com",
        "axisbank.com", "onlinesbi.sbi", "sbi.co.in", "kotak.com", "pfizer.com", "novartis.com",
        "roche.com", "sanofi.com", "astrazeneca.com", "gsk.com", "merck.com", "amgen.com",
        "netflix.com", "disney.com", "spotify.com", "uber.com", "airbnb.com", "booking.com",
        "marriott.com", "hilton.com", "fedex.com", "ups.com", "dhl.com", "maersk.com",
        "shell.com", "bp.com", "exxonmobil.com", "chevron.com", "asml.com", "appliedmaterials.com",
        "broadcom.com", "micron.com", "arm.com", "ansys.com", "autodesk.com", "3ds.com",
        "servicenow.com", "workday.com", "intuit.com", "adp.com", "atlassian.com", "shopify.com",
        "snowflake.com", "databricks.com", "palantir.com", "crowdstrike.com", "cloudflare.com",
        "akamai.com", "redhat.com", "vmware.com", "splunk.com", "mongodb.com", "datadog.com",
        "gitlab.com", "github.com", "stripe.com", "linkedin.com", "zoom.us", "slack.com",
        "freshworks.com", "zoho.com", "postman.com", "browserstack.com", "nykaa.com",
        "meesho.com", "ola.com", "urbancompany.com", "groww.in", "zerodha.com",
        "ltimindtree.com", "mphasis.com", "hexaware.com", "cyient.com", "zensar.com",
        "tatamotors.com", "tatasteel.com", "jsw.in", "asianpaints.com", "godrej.com",
        "allianz.com", "axa.com", "randstad.com", "adecco.com", "aecom.com", "jacobs.com",
        "amadeus.com", "sabre.com",
    }
)

_STARTUP_NAME_HINTS = (
    "labs", " lab", "ai ", " ai", "techie", "ventures", "startup", "innovations",
    "digital solutions", "softtech", "infotech solutions", "cloudtech",
)
_STARTUP_DOMAINS = frozenset(
    {
        "wellfound.com", "angel.co", "ycombinator.com",
    }
)

# Local/small-business Google Maps style categories → MSME
_MSME_INDUSTRY_HINTS = (
    "computer store", "computer repair", "website designer", "software training",
    "training center", "training institute", "marketing agency", "internet marketing",
    "human resource consulting", "corporate office", "computer service",
    "electronics company", "automation company", "manufacturer",
)

_AI_TYPE_TO_STANDARD = {
    "mnc": "mnc",
    "large_enterprise": "mnc",
    "bank_finance": "mnc",
    "government": "mnc",
    "startup": "startup",
    "small_business": "msme",
    "staffing_agency": "msme",
    # Ambiguous — resolved with name/domain heuristics below.
    "it_services": "",
    "product_company": "",
    "unknown": "",
    "suspicious": "msme",
}


def _norm_name(name: str) -> str:
    text = re.sub(r"\s+careers?\s*$", "", (name or "").strip(), flags=re.IGNORECASE)
    text = re.sub(r"[^a-z0-9&+.\s-]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def _host(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower().removeprefix("www.")
        return host
    except Exception:
        return ""


def employer_display_name(source_name: str) -> str:
    return re.sub(r"\s+careers?\s*$", "", (source_name or "").strip(), flags=re.IGNORECASE).strip()


def normalize_industry(raw: str) -> str:
    text = (raw or "").strip().lower()
    if not text:
        return "other"
    # Exact slug already?
    if text in INDUSTRIES:
        return text
    # Label match
    for slug, label in INDUSTRY_LABELS.items():
        if text == label.lower():
            return slug
    for needle, slug in _INDUSTRY_ALIASES:
        if needle in text:
            return slug
    return "other"


def industry_label(slug: str) -> str:
    return INDUSTRY_LABELS.get(slug, INDUSTRY_LABELS["other"])


def company_standard_label(slug: str) -> str:
    return COMPANY_STANDARD_LABELS.get(slug, slug.upper() if slug else "Unknown")


def _looks_mnc(name_norm: str, host: str) -> bool:
    if host:
        if host in _MNC_DOMAINS:
            return True
        # subdomain of known MNC
        if any(host == d or host.endswith("." + d) for d in _MNC_DOMAINS):
            return True
    if not name_norm:
        return False
    for frag in _MNC_NAME_FRAGMENTS:
        frag = frag.strip()
        if len(frag) < 3:
            continue
        if frag in name_norm or name_norm.startswith(frag.rstrip()) or name_norm.endswith(frag.lstrip()):
            return True
    return False


def _looks_startup(name_norm: str, host: str, industry_raw: str) -> bool:
    if host in _STARTUP_DOMAINS:
        return True
    blob = f"{name_norm} {industry_raw.lower()}"
    if any(h in blob for h in _STARTUP_NAME_HINTS):
        # Avoid tagging giant "AI" brands already caught as MNC.
        if _looks_mnc(name_norm, host):
            return False
        return True
    return False


def _looks_msme(name_norm: str, industry_raw: str) -> bool:
    ind = industry_raw.lower()
    if any(h in ind for h in _MSME_INDUSTRY_HINTS):
        return True
    # Indian private limited / LLP naming often MSME when not a known brand.
    if re.search(r"\b(pvt|private limited|llp|opc)\b", name_norm):
        return True
    return False


def classify_company_standard(
    *,
    name: str,
    website: str = "",
    career: str = "",
    industry_raw: str = "",
    ai_company_type: str = "",
) -> str:
    """Return mnc | msme | startup."""
    name_norm = _norm_name(name)
    host = _host(website) or _host(career)
    ai = (ai_company_type or "").strip().lower()

    if _looks_mnc(name_norm, host):
        return "mnc"

    mapped = _AI_TYPE_TO_STANDARD.get(ai, "")
    if mapped:
        return mapped

    if ai in {"product_company", "it_services"}:
        # Known brand already handled; remaining product/IT firms → startup if hints else MSME.
        if _looks_startup(name_norm, host, industry_raw):
            return "startup"
        # Recognized AI product/IT without MNC list match — treat mid-size product as startup-leaning
        # only when name is short/techy; else MSME.
        if ai == "product_company" and len(name_norm.split()) <= 3 and not _looks_msme(name_norm, industry_raw):
            return "startup"
        return "msme"

    if _looks_startup(name_norm, host, industry_raw):
        return "startup"
    if _looks_msme(name_norm, industry_raw):
        return "msme"

    # Default for unclassified local/import companies: MSME (India-heavy corpus).
    return "msme"


def classify_source(
    *,
    name: str,
    website: str = "",
    career: str = "",
    industry_raw: str = "",
    ai_company_type: str = "",
) -> dict[str, str]:
    industry = normalize_industry(industry_raw)
    standard = classify_company_standard(
        name=name,
        website=website,
        career=career,
        industry_raw=industry_raw,
        ai_company_type=ai_company_type,
    )
    return {
        "company_standard": standard,
        "company_standard_label": company_standard_label(standard),
        "industry": industry,
        "industry_label": industry_label(industry),
        "employer_name": employer_display_name(name),
        "company_key": company_key(employer_display_name(name)),
    }


def classify_job_source_row(row, *, ai_company_type: str = "", directory_industry: str = "") -> dict[str, str]:
    settings = row.settings or {}
    industry_raw = (
        str(directory_industry or "").strip()
        or str(settings.get("industry") or "").strip()
        or str(settings.get("main_category") or "").strip()
    )
    return classify_source(
        name=row.name or "",
        website=website_url(row),
        career=career_page_url(row),
        industry_raw=industry_raw,
        ai_company_type=ai_company_type or str(settings.get("company_type") or ""),
    )


def apply_classification(row, result: dict[str, str]) -> None:
    """Write classification into JobSource.settings (mutates row)."""
    settings = dict(row.settings or {})
    settings["company_standard"] = result["company_standard"]
    settings["company_standard_label"] = result["company_standard_label"]
    settings["industry"] = result["industry_label"]  # human label for directory compatibility
    settings["industry_slug"] = result["industry"]
    settings["industry_label"] = result["industry_label"]
    settings["employer_name"] = result["employer_name"]
    row.settings = settings
