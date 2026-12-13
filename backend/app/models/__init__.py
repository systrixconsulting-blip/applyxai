"""Importing this package registers every model on `Base.metadata` (Alembic relies on it)."""

from backend.app.models.base import Base
from backend.app.models.enums import (
    OPEN_ASSIGNMENT_STATUSES, ApplicationStatus, AssignmentStatus, AutomationStatus, CommissionStatus,
    DomainChallengeStatus, DomainChallengeType, DomainEventType, DomainRoutingStatus, DomainSslStatus,
    DomainType, DomainVerificationStatus, EntitlementStatus, InstituteMemberRole, InstituteStatus,
    InterviewType, KycStatus, MockInterviewMessageRole,
    MockInterviewSessionStatus, PartnerCommissionMode, PartnerStatus, PayoutStatus, PlanKind, PriceBookStatus,
    ProductPriceStatus, ProductStatus, SeatStatus, StaffAssignmentScope, StaffAssignmentStatus, StaffMemberRole,
    StaffMemberStatus, SubscriptionStatus, TokenPurpose,
)
from backend.app.models.user import User, UserProfile
from backend.app.models.auth_token import AuthToken
from backend.app.models.preferences import ApplicationPreferences, SearchConfig
from backend.app.models.resume import Resume
from backend.app.models.job import Job
from backend.app.models.discovery import JobDiscoveryRun, JobFieldChange, JobMatch, JobSource, TelegramChannelPost
from backend.app.models.job_embedding import CandidateEmbedding, JobEmbedding
from backend.app.models.job_brief import CandidateJobDismissal, JobBrief, JobSearchRun
from backend.app.models.job_site_login import JobSiteLogin
from backend.app.models.job_site_signup import JobSiteSignupJob
from backend.app.models.job_site_profile import JobSiteProfileCompletion
from backend.app.models.candidate_pipeline import CandidateInterview, CandidateOffer
from backend.app.models.agent import AgentDevice
from backend.app.models.agent_connect import AgentConnectSession
from backend.app.models.automation import AutomationJob, AutomationLog
from backend.app.models.browser import (
    BrowserConsent, BrowserCredential, BrowserExecution, BrowserExecutionEvent, BrowserIntervention, BrowserWorker,
)
from backend.app.models.application import Application
from backend.app.models.application_preparation import (
    ApplicationPreparation, ApplicationPreparationApproval, ApplicationPreparationEvent, ApplicationPreparationVersion,
)
from backend.app.models.application_execution import (
    ApplicationDestination, ApplicationDestinationCredential, ApplicationDestinationReview,
    ApplicationExecutionAttempt, ApplicationExecutionAuthorization,
    ApplicationExecutionEvent, ApplicationExecutionEvidence, ApplicationExecutionIntervention,
    ApplicationExecutionRequest,
)
from backend.app.models.subscription import Plan, Subscription
from backend.app.models.billing import BillingEvent, Payment, TaxInvoice
from backend.app.models.usage import UsageCounter
from backend.app.models.notification import Notification
from backend.app.models.admin import AdminAction
from backend.app.models.platform_settings import PlatformSettings
from backend.app.models.partner import Partner, PartnerAttribution, PartnerCampaign, PartnerCommission, PartnerPayout
from backend.app.models.institute import (
    Institute, InstituteAssignment, InstituteInvite, InstituteMember, InstituteSeat, InstituteStudentOrder,
)
from backend.app.models.institute_contact import InstituteContactRequest
from backend.app.models.campus_os import (  # noqa: F401 — register metadata
    InstituteAssessment,
    InstituteAssessmentAttempt,
    InstituteAssessmentQuestion,
    InstituteAttendance,
    InstituteAuditEvent,
    InstituteBatch,
    InstituteBatchEnrollment,
    InstituteBlogPost,
    InstituteCertificate,
    InstituteCertificateTemplate,
    InstituteCourse,
    InstituteDocument,
    InstituteEvent,
    InstituteFeePlan,
    InstituteLegalPage,
    InstituteLiveClass,
    InstituteLocation,
    InstituteMediaAsset,
    InstituteParentLink,
    InstituteReferralCode,
    InstituteRole,
    InstituteSocialAccount,
    InstituteSocialDelivery,
    InstituteSocialPost,
    InstituteStudentFee,
    InstituteTrainer,
)
from backend.app.models.domain import (
    InstituteDomain, InstituteDomainCertificate, InstituteDomainChallenge, InstituteDomainEvent,
)
from backend.app.models.mock_interview import MockInterviewMessage, MockInterviewSession
from backend.app.models.mock_interview_feedback_job import MockInterviewFeedbackJob
from backend.app.models.live_interview import (
    LiveInterviewOrder, LiveInterviewSession, LiveInterviewToken, SupportMessage, SupportThread,
)
from backend.app.models.institute_chat import (
    InstituteOpsMessage,
    InstituteOpsThread,
    InstituteSupportMessage,
    InstituteSupportThread,
)
from backend.app.models.mobile_device import MobileDevice
from backend.app.models.outreach import (
    InstituteLead, InstituteLeadChatMessage, InstituteLeadProfile, InstituteOutreachMessage, InstituteScrapeJob,
    WhatsAppSession,
)
from backend.app.models.crm_ops import CrmEntityLink, DomainOutbox, InstituteOutreachSuppression
from backend.app.models.company_directory import CompanyDirectoryProfile, CompanyMapsScrapeJob
from backend.app.models.social_media_source import SocialMediaSource
from backend.app.models.portal import (
    AdminPlatformAccount, ApplicationEmailLog, CompanyAiReview, CompanyTrust, EmployerPortal, JobVerification, PortalAccountTask,
)
from backend.app.models.candidate_referral import CandidateReferral
from backend.app.models.monetization import (
    Entitlement,
    PlanSkuMapping,
    PriceBook,
    Product,
    ProductPrice,
    ProductVersion,
    StaffCandidateAssignment,
    StaffMember,
)
from backend.app.models.orders import FulfilmentJob, Order, OrderEvent, OrderItem
from backend.app.models.finance_ledger import FinanceLedgerEntry
from backend.app.models.connect import ConnectChannel, ConnectChannelMember, ConnectMessage
from backend.app.models.career_automation import CareerWorkflow, CareerWorkflowStep
from backend.app.models.ai_workforce import (
    AiApproval,
    AiAuditEvent,
    AiBudgetReservation,
    AiCandidateGoal,
    AiCandidateMemory,
    AiCandidateFeedback,
    AiCandidateServiceAssignment,
    AiCandidateServiceConfig,
    AiConversation,
    AiCoverLetterDocument,
    AiMessage,
    AiPortalRegistrationAttempt,
    AiProviderUsage,
    AiQualityReview,
    AiSharedExecutionLedger,
    AiTask,
    AiTaskAttempt,
    AiTaskDependency,
    AiWorker,
    AiWorkflow,
    AiWorkforceControlPlane,
    AiWorkforceSchedule,
)

__all__ = [
    "Base",
    "OPEN_ASSIGNMENT_STATUSES",
    "ApplicationStatus", "AssignmentStatus", "AutomationStatus", "CommissionStatus", "InstituteMemberRole",
    "DomainChallengeStatus", "DomainChallengeType", "DomainEventType", "DomainRoutingStatus", "DomainSslStatus",
    "DomainType", "DomainVerificationStatus",
    "InstituteStatus", "KycStatus", "PartnerCommissionMode", "PartnerStatus", "PayoutStatus", "PlanKind", "SeatStatus",
    "SubscriptionStatus", "TokenPurpose", "InterviewType", "MockInterviewMessageRole", "MockInterviewSessionStatus",
    "User", "UserProfile", "AuthToken", "SearchConfig", "ApplicationPreferences", "Resume", "Job",
    "JobSource", "JobDiscoveryRun", "JobMatch", "JobFieldChange", "TelegramChannelPost", "JobEmbedding", "CandidateEmbedding",
    "JobBrief", "JobSearchRun", "CandidateJobDismissal", "JobSiteLogin", "JobSiteSignupJob", "JobSiteProfileCompletion",
    "CandidateInterview", "CandidateOffer", "AgentDevice",
    "AgentConnectSession",
    "AutomationJob",
    "AutomationLog",
    "BrowserConsent", "BrowserCredential", "BrowserExecution", "BrowserExecutionEvent", "BrowserIntervention", "BrowserWorker",
    "Application", "ApplicationPreparation", "ApplicationPreparationEvent", "ApplicationPreparationVersion",
    "ApplicationPreparationApproval", "ApplicationDestination", "ApplicationDestinationReview",
    "ApplicationDestinationCredential", "ApplicationExecutionAuthorization",
    "ApplicationExecutionRequest", "ApplicationExecutionAttempt", "ApplicationExecutionEvent",
    "ApplicationExecutionEvidence", "ApplicationExecutionIntervention",
    "Plan", "Subscription", "Payment", "BillingEvent", "TaxInvoice", "UsageCounter",
    "Notification", "AdminAction", "PlatformSettings",
    "Partner", "PartnerAttribution", "PartnerCampaign", "PartnerCommission", "PartnerPayout",
    "Institute", "InstituteAssignment", "InstituteInvite", "InstituteMember", "InstituteSeat", "InstituteStudentOrder",
    "InstituteContactRequest",
    "InstituteDomain", "InstituteDomainCertificate", "InstituteDomainChallenge", "InstituteDomainEvent",
    "MockInterviewSession", "MockInterviewMessage", "MockInterviewFeedbackJob",
    "InstituteScrapeJob", "InstituteLead", "InstituteLeadProfile", "InstituteOutreachMessage",
    "InstituteLeadChatMessage", "WhatsAppSession", "InstituteOutreachSuppression",
    "CrmEntityLink", "DomainOutbox", "CompanyDirectoryProfile", "CompanyMapsScrapeJob", "SocialMediaSource", "CandidateReferral",
    "EmployerPortal", "CompanyTrust", "CompanyAiReview", "JobVerification", "PortalAccountTask", "ApplicationEmailLog", "AdminPlatformAccount",
    "ProductStatus", "ProductPriceStatus", "PriceBookStatus", "EntitlementStatus",
    "StaffMemberRole", "StaffMemberStatus", "StaffAssignmentScope", "StaffAssignmentStatus",
    "Product", "ProductVersion", "PriceBook", "ProductPrice", "PlanSkuMapping", "Entitlement",
    "StaffMember", "StaffCandidateAssignment",
    "Order", "OrderItem", "OrderEvent", "FulfilmentJob",
    "FinanceLedgerEntry",
    "ConnectChannel", "ConnectChannelMember", "ConnectMessage",
    "AiWorker", "AiWorkflow", "AiTask", "AiTaskDependency", "AiTaskAttempt", "AiAuditEvent",
    "AiQualityReview", "AiApproval", "AiCandidateGoal", "AiCandidateMemory",
    "AiConversation", "AiMessage", "AiProviderUsage", "AiBudgetReservation",
    "AiPortalRegistrationAttempt",
    "AiCandidateServiceConfig", "AiCandidateServiceAssignment", "AiCandidateFeedback",
    "AiSharedExecutionLedger",
    "AiWorkforceSchedule", "AiWorkforceControlPlane",
    "AiCoverLetterDocument",
    "CareerWorkflow", "CareerWorkflowStep",
    "SupportMessage", "SupportThread", "LiveInterviewOrder", "LiveInterviewSession", "LiveInterviewToken",
    "InstituteSupportThread", "InstituteSupportMessage",
    "InstituteOpsThread", "InstituteOpsMessage", "MobileDevice",
]
