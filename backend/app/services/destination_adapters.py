"""Provider adapters return evidence. They do not change execution status."""

from __future__ import annotations

from backend.app.core.errors import AppError
from backend.app.models.application_execution import ApplicationDestination

MOCK_HOST = "mock.applyxai.test"
# Full unattended path: LinkedIn/Naukri are no longer hard-blocked (captcha/OTP still pause).
BLOCKED_HOSTS: set[str] = set()
# Hosts that can be approved for Playwright apply when DESTINATION_INTEGRATIONS_ENABLED is on.
GREENHOUSE_HOSTS = frozenset({"boards.greenhouse.io", "www.boards.greenhouse.io"})
LEVER_HOSTS = frozenset({"jobs.lever.co", "www.jobs.lever.co"})
ASHBY_HOSTS = frozenset({"jobs.ashbyhq.com", "www.jobs.ashbyhq.com", "ashbyhq.com", "www.ashbyhq.com"})
LINKEDIN_HOSTS = frozenset({"linkedin.com", "www.linkedin.com"})
NAUKRI_HOSTS = frozenset({"naukri.com", "www.naukri.com"})
FACEBOOK_HOSTS = frozenset({"facebook.com", "www.facebook.com", "m.facebook.com"})
# Guest / public apply ATS hosts + board Easy Apply hosts (still require an approved destination row + flag).
LIVE_APPLY_HOSTS = GREENHOUSE_HOSTS | LEVER_HOSTS | ASHBY_HOSTS | LINKEDIN_HOSTS | NAUKRI_HOSTS | FACEBOOK_HOSTS
MOCK_OPERATIONS = frozenset({
    "validate_destination",
    "validate_authorization",
    "discover_capabilities",
    "get_required_fields",
    "validate_candidate_data",
    "prepare_application",
})
BROWSER_OPERATIONS = MOCK_OPERATIONS | frozenset({"submit_application"})
REAL_METHODS = frozenset({"official_api", "employer_api", "authorized_portal", "oauth", "authorized_browser"})


def host_allowed_for_live_apply(host: str) -> bool:
    """True when host is a known guest ATS / board apply host (or matches destination allow semantics)."""
    h = (host or "").lower().strip(".")
    if not h or h in BLOCKED_HOSTS:
        return False
    if h in LIVE_APPLY_HOSTS:
        return True
    return any(h == allowed or h.endswith("." + allowed) for allowed in LIVE_APPLY_HOSTS)


def operation_set(destination: ApplicationDestination) -> set[str]:
    return {item.strip() for item in (destination.operations or "").split(",") if item.strip()}


class DestinationAdapter:
    method = ""
    operations = frozenset()

    def run(self, operation: str, destination: ApplicationDestination) -> dict:
        if operation not in self.operations or operation not in operation_set(destination):
            raise AppError("DESTINATION_BLOCKED", "This destination is not approved for that operation.", 409)
        return {"operation": operation, "status_changed": False, "external_contact": False}


class LocalMockAdapter(DestinationAdapter):
    method = "local_mock"
    operations = MOCK_OPERATIONS

    def run(self, operation: str, destination: ApplicationDestination) -> dict:
        if destination.host != MOCK_HOST or not destination.mock_only:
            raise AppError("DESTINATION_BLOCKED", "The local mock adapter only opens the mock destination.", 409)
        result = super().run(operation, destination)
        result["fields"] = ["notice_period", "work_authorization", "availability"] if operation == "get_required_fields" else []
        return result


class AuthorizedBrowserAdapter(DestinationAdapter):
    """Permission check only. The Playwright worker performs the real page submit."""

    method = "authorized_browser"
    operations = BROWSER_OPERATIONS

    def run(self, operation: str, destination: ApplicationDestination) -> dict:
        if destination.mock_only or destination.capability != "authorized_browser":
            raise AppError("DESTINATION_BLOCKED", "This destination is not an authorized browser path.", 409)
        if destination.host in BLOCKED_HOSTS:
            raise AppError("DESTINATION_BLOCKED", "This destination host is blocked.", 409)
        result = super().run(operation, destination)
        if operation == "submit_application":
            result["external_contact"] = True
        if operation == "get_required_fields":
            result["fields"] = ["full_name", "email", "phone", "resume", "notice_period", "work_authorization", "availability"]
        return result


class BlockedRealAdapter(DestinationAdapter):
    def run(self, operation: str, destination: ApplicationDestination) -> dict:
        del operation, destination
        raise AppError("DESTINATION_BLOCKED", "Real destination submission is disabled.", 409)


def adapter_for(destination: ApplicationDestination) -> DestinationAdapter:
    if destination.host in BLOCKED_HOSTS or destination.capability == "blocked":
        return BlockedRealAdapter()
    if destination.integration_method == "local_mock":
        return LocalMockAdapter()
    if destination.integration_method == "authorized_browser":
        return AuthorizedBrowserAdapter()
    if destination.integration_method in REAL_METHODS:
        return BlockedRealAdapter()
    return BlockedRealAdapter()
