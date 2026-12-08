"""Main website vs dedicated career page helpers."""

from backend.app.services import job_discovery


def test_looks_like_career_page():
    assert job_discovery.looks_like_career_page("https://www.example.com/careers")
    assert job_discovery.looks_like_career_page("https://careers.adobe.com/")
    assert job_discovery.looks_like_career_page("https://jobs.adp.com/")
    assert not job_discovery.looks_like_career_page("https://www.example.com/")
    assert not job_discovery.looks_like_career_page("https://www.google.com/search?q=jobs")


def test_site_origin_from_career_url():
    assert job_discovery.site_origin("https://www.8x8.com/careers") == "https://www.8x8.com"


def test_website_and_career_from_row_settings():
    class Row:
        authorized_url = "https://www.example.com/careers"
        settings = {
            "corporate_website": "https://www.example.com",
            "career_page_url": "https://www.example.com/careers",
        }
        access_method = "browser_search"
        key = "co-example"
        name = "Example careers"

    row = Row()
    assert job_discovery.website_url(row) == "https://www.example.com"
    assert job_discovery.career_page_url(row) == "https://www.example.com/careers"
    assert job_discovery.real_career_url(row) == "https://www.example.com/careers"
