"""Provider adapters return evidence. They do not change execution status."""

from __future__ import annotations

from backend.app.core.errors import AppError
from backend.app.models.application_execution import ApplicationDestination

MOCK_HOST = "mock.applyxai.test"
BLOCKED_HOSTS = {"linkedin.com", "www.linkedin.com", "naukri.com", "www.naukri.com"}
MOCK_OPERATIONS = frozenset({
    "validate_destination",
    "validate_authorization",
    "discover_capabilities",
    "get_required_fields",
    "validate_candidate_data",
    "prepare_application",
})
REAL_METHODS = frozenset({"official_api", "employer_api", "authorized_portal", "oauth", "authorized_browser"})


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


class BlockedRealAdapter(DestinationAdapter):
    def run(self, operation: str, destination: ApplicationDestination) -> dict:
        del operation, destination
        raise AppError("DESTINATION_BLOCKED", "Real destination submission is disabled.", 409)


def adapter_for(destination: ApplicationDestination) -> DestinationAdapter:
    if destination.host in BLOCKED_HOSTS or destination.capability == "blocked":
        return BlockedRealAdapter()
    if destination.integration_method == "local_mock":
        return LocalMockAdapter()
    if destination.integration_method in REAL_METHODS:
        return BlockedRealAdapter()
    return BlockedRealAdapter()
