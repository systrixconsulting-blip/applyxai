from backend.app.models import Job
from backend.app.services import jd_capture_service as jd

LONG = "Build and run reliable services. " * 20


def test_extracts_description_from_jsonld():
    html = (
        '<html><head><script type="application/ld+json">'
        '{"@type":"JobPosting","title":"Dev","description":"<p>Own the API.</p><ul><li>Python</li><li>SQL</li></ul>'
        + LONG + '"}</script></head><body>menu</body></html>'
    )
    text = jd.extract_jd_text(html)
    assert "Own the API." in text
    assert "• Python" in text and "• SQL" in text
    assert "<" not in text


def test_extracts_description_block_and_skips_navigation():
    html = (
        "<html><body><nav>Home Jobs Login</nav>"
        f'<div class="job-description"><h2>About the role</h2><p>{LONG}</p><ul><li>FastAPI</li></ul></div>'
        "<footer>Copyright</footer></body></html>"
    )
    text = jd.extract_jd_text(html)
    assert "About the role" in text and "FastAPI" in text
    assert "Home Jobs Login" not in text and "Copyright" not in text


def test_page_without_a_description_returns_blank():
    assert jd.extract_jd_text("<html><body><p>Short</p></body></html>") == ""


def _job(db, **kw):
    job = Job(platform="board", external_id="x1", title="Dev", company="Acme", job_url="https://jobs.example.com/1",
              description="short snippet", **kw)
    db.add(job)
    db.flush()
    return job


def test_capture_stores_text_and_marks_job(db, monkeypatch):
    page = f'<html><body><div id="job-description"><p>{LONG}</p></div></body></html>'
    monkeypatch.setattr(jd, "_fetch_html", lambda url, timeout_sec=12.0: page)
    job = _job(db)
    view = jd.capture(db, job)
    assert view["status"] == "captured" and view["source"] == "link"
    assert len(job.description) > 400 and job.jd_captured_at is not None


def test_capture_falls_back_to_firecrawl_and_reports_failure(db, monkeypatch):
    monkeypatch.setattr(jd, "_fetch_html", lambda url, timeout_sec=12.0: "<html><body>tiny</body></html>")
    monkeypatch.setattr(jd, "_firecrawl_text", lambda db, url: LONG)
    job = _job(db)
    assert jd.capture(db, job)["source"] == "firecrawl"

    monkeypatch.setattr(jd, "_firecrawl_text", lambda db, url: "")
    other = Job(platform="board", external_id="x2", title="Dev2", company="Acme", job_url="https://jobs.example.com/2",
                description="snippet")
    db.add(other)
    db.flush()
    view = jd.capture(db, other)
    assert view["status"] == "failed" and other.description == "snippet"


def test_facebook_links_use_firecrawl_only(db, monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("direct fetch must not run for facebook")

    monkeypatch.setattr(jd, "_fetch_html", boom)
    monkeypatch.setattr(jd, "_firecrawl_text", lambda db, url: LONG)
    job = Job(platform="facebook-jobs", external_id="fb1", title="Dev", company="Acme",
              job_url="https://www.facebook.com/groups/1/posts/2", description="")
    db.add(job)
    db.flush()
    assert jd.capture(db, job)["source"] == "firecrawl"
