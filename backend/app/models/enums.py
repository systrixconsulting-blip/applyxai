"""Status vocabularies shared by models, schemas, and services."""

import enum


class ApplicationStatus(str, enum.Enum):
    DISCOVERED = "discovered"
    QUEUED = "queued"
    RUNNING = "running"
    APPLIED = "applied"
    FAILED = "failed"
    SKIPPED = "skipped"
    EXTERNAL = "external"
    CANCELLED = "cancelled"


class AutomationStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


ACTIVE_AUTOMATION_STATUSES = (AutomationStatus.QUEUED, AutomationStatus.RUNNING, AutomationStatus.PAUSED)


class TokenPurpose(str, enum.Enum):
    VERIFY_EMAIL = "verify_email"
    RESET_PASSWORD = "reset_password"
    REFRESH = "refresh"
    TWO_FACTOR = "two_factor"


class SubscriptionStatus(str, enum.Enum):
    PENDING = "pending"
    TRIALING = "trialing"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class PlanKind(str, enum.Enum):
    PERSONAL = "personal"
    INSTITUTE = "institute"


class InstituteStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class InstituteMemberRole(str, enum.Enum):
    ADMIN = "admin"
    STAFF = "staff"
    TRAINER = "trainer"
    COUNSELOR = "counselor"
    EDITOR = "editor"
    ACCOUNTANT = "accountant"


class SeatStatus(str, enum.Enum):
    PURCHASED = "purchased"
    ASSIGNED = "assigned"
    SUSPENDED = "suspended"
    RELEASED = "released"
    EXPIRED = "expired"


class AssignmentStatus(str, enum.Enum):
    INVITED = "invited"
    PENDING_CANDIDATE_ACCEPTANCE = "pending_candidate_acceptance"
    ACTIVE = "active"
    REJECTED = "rejected"
    SUSPENDED = "suspended"
    RELEASED = "released"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


OPEN_ASSIGNMENT_STATUSES = (
    AssignmentStatus.INVITED,
    AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE,
    AssignmentStatus.ACTIVE,
)


class PartnerStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class KycStatus(str, enum.Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    NOT_REQUIRED = "not_required"


class PartnerCommissionMode(str, enum.Enum):
    PERCENT_PAYMENT = "percent_payment"
    FLAT_PAYMENT = "flat_payment"
    FLAT_SEAT = "flat_seat"
    FLAT_CANDIDATE = "flat_candidate"


class CommissionStatus(str, enum.Enum):
    ACCRUED = "accrued"
    APPROVED = "approved"
    VOID = "void"


class PayoutStatus(str, enum.Enum):
    REQUESTED = "requested"
    APPROVED = "approved"
    PAID = "paid"
    REJECTED = "rejected"


class MockInterviewSessionStatus(str, enum.Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class MockInterviewMessageRole(str, enum.Enum):
    INTERVIEWER = "interviewer"
    CANDIDATE = "candidate"


class InterviewType(str, enum.Enum):
    BEHAVIORAL = "behavioral"
    TECHNICAL = "technical"
    HR = "hr"
    MIXED = "mixed"


class ProductStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class ProductPriceStatus(str, enum.Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    PUBLISHED = "published"


class PriceBookStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class EntitlementStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"


class StaffMemberRole(str, enum.Enum):
    INTERNAL_AGENT = "internal_agent"
    INTERNAL_AGENT_LEAD = "internal_agent_lead"
    INTERNAL_OPS = "internal_ops"


class StaffMemberStatus(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class StaffAssignmentStatus(str, enum.Enum):
    ACTIVE = "active"
    REVOKED = "revoked"


class StaffAssignmentScope(str, enum.Enum):
    SUPPORT = "support"
    PLACEMENT = "placement"
    BILLING_INQUIRY = "billing_inquiry"


class DomainType(str, enum.Enum):
    """Accepted architecture: custom apex and custom subdomain stay distinct."""

    PLATFORM_SUBDOMAIN = "platform_subdomain"
    CUSTOM_APEX = "custom_apex"
    CUSTOM_SUBDOMAIN = "custom_subdomain"


class DomainVerificationStatus(str, enum.Enum):
    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    VERIFICATION_PENDING = "verification_pending"
    VERIFIED = "verified"
    EXPIRED = "expired"
    FAILED = "failed"
    REVOKED = "revoked"


class DomainRoutingStatus(str, enum.Enum):
    NOT_CONFIGURED = "not_configured"
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
    SUSPENDED = "suspended"


class DomainSslStatus(str, enum.Enum):
    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    PROVISIONING = "provisioning"
    ACTIVE = "active"
    RENEWAL_PENDING = "renewal_pending"
    FAILED = "failed"
    EXPIRED = "expired"
    REVOKED = "revoked"


class DomainChallengeType(str, enum.Enum):
    DNS_TXT = "dns_txt"


class DomainChallengeStatus(str, enum.Enum):
    PENDING = "pending"
    CONSUMED = "consumed"
    EXPIRED = "expired"
    REVOKED = "revoked"


class DomainEventType(str, enum.Enum):
    CREATED = "created"
    VERIFICATION_REQUESTED = "verification_requested"
    VERIFICATION_SUCCEEDED = "verification_succeeded"
    VERIFICATION_FAILED = "verification_failed"
    ACTIVATED = "activated"
    PRIMARY_SET = "primary_set"
    PRIMARY_CLEARED = "primary_cleared"
    SUSPENDED = "suspended"
    REINSTATED = "reinstated"
    REMOVED = "removed"
    COOLDOWN_STARTED = "cooldown_started"
    COOLDOWN_RELEASED = "cooldown_released"
    WAIVER = "waiver"
