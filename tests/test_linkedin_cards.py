"""The new LinkedIn /jobs/search-results/ cards have no job-id attribute."""

from automation.linkedin_cards import (
    detail_pane_unavailable,
    job_id_from_url,
    jobs_search_url,
    parse_semantic_card_text,
)


def test_search_url_keeps_keywords_and_location():
    url = jobs_search_url(
        "Cloud & DevOps",
        "Bangalore",
        "Past week",
        easy_apply=True,
        experience_level=["Entry level"],
        job_type=["Full-time"],
        on_site=["Remote", "Hybrid"],
    )
    assert url.startswith("https://www.linkedin.com/jobs/search/?")
    assert "Cloud" in url and "Bangalore" in url
    assert "f_TPR=r604800" in url
    assert "f_AL=true" in url
    assert "f_E=2" in url
    assert "f_JT=F" in url
    assert "f_WT=2%2C3" in url or "f_WT=2,3" in url


def test_job_id_comes_from_the_search_results_query():
    url = "https://www.linkedin.com/jobs/search-results/?currentJobId=4493098976&keywords=Cloud%20"
    assert job_id_from_url(url) == "4493098976"
    assert job_id_from_url("https://www.linkedin.com/jobs/view/12345/") == "12345"
    assert job_id_from_url("https://www.linkedin.com/jobs/search-results/?keywords=Devops") == ""


def test_semantic_card_text_splits_title_company_and_workplace():
    text = "\n".join([
        "DevOps Engineer",
        "HyperVerge",
        "Bengaluru (On-site)",
        "5 hours ago",
        "Be an early applicant",
        "Easy Apply",
    ])
    parsed = parse_semantic_card_text(text)
    assert parsed["title"] == "DevOps Engineer"
    assert parsed["company"] == "HyperVerge"
    assert parsed["work_location"] == "Bengaluru"
    assert parsed["work_style"] == "On-site"
    assert parsed["applied"] is False


def test_applied_card_is_flagged_and_dismiss_label_is_ignored():
    parsed = parse_semantic_card_text("Dismiss DevOps Engineer job\nQA Engineer\nHuntingCube\nApplied")
    assert parsed["title"] == "QA Engineer"
    assert parsed["applied"] is True


def test_detail_pane_error_from_the_removed_job_screen():
    sample = "Unable to load the page\nJob id provided may not be valid or the job posting has been removed."
    assert detail_pane_unavailable(sample) is True
    assert detail_pane_unavailable("About the job\nWe are hiring a DevOps engineer.") is False
