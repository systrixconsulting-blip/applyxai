import { lazy, Suspense, useEffect, type ReactNode } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useParams } from "react-router-dom";

function InstituteLegalEditRedirect() {
  const { pageKey } = useParams();
  return <Navigate to={`/institute/cms/legal/${encodeURIComponent(pageKey || "")}/edit`} replace />;
}
import { Spinner } from "./components/ui";
import {
  GuestOnly,
  RequireAdmin,
  RequireAuth,
  RequireCampusModule,
  RequireInstitute,
  RequireInternalAgent,
  RequireOnboarded,
  RequirePartner,
} from "./auth/session";
import { AppShell } from "./layouts/AppShell";
import { DesktopPublicIndex, DesktopPublicLayout } from "./layouts/DesktopPublicLayout";
import { CampusAboutPage } from "./pages/campus/CampusAbout";
import { CampusCertificationsPage } from "./pages/campus/CampusCertifications";
import { CampusContactPage } from "./pages/campus/CampusContact";
import { CampusLegalPage } from "./pages/campus/CampusLegal";
import {
  CampusAdvantagesPage,
  CampusFeaturesPage,
  CampusHowPage,
  CampusInterviewsPage,
  CampusPlacementsPage,
  CampusTestimonialsPage,
} from "./pages/campus/CampusMarketingPages";
import { CampusCourseRegisterPage } from "./pages/campus/CampusRegister";
import { PublicChrome, PublicIndex } from "./pages/campus/CampusSite";
import {
  CampusStudentCertificatesPage,
  CampusStudentCoursesPage,
  CampusStudentFeesPage,
  CampusStudentLivePage,
  CampusStudentTestsPage,
} from "./pages/app/CampusStudent";
import { CampusVerifyPage } from "./pages/campus/CampusVerify";
import {
  CampusBlogPage,
  CampusBlogPostPage,
  CampusCourseDetailPage,
  CampusCoursesPage,
  CampusGalleryPage,
  CampusTrainerDetailPage,
  CampusTrainersPage,
} from "./pages/campus/CampusPublicCatalogue";
import { isDesktopApp } from "./lib/desktop";
import { AdminCompanyPage } from "./pages/admin/Company";
import { InstituteBillingPage } from "./pages/institute/Billing";
import {
  InstituteAnalyticsPage,
  InstituteAssessmentCreatePage,
  InstituteAssessmentEditPage,
  InstituteAssessmentsPage,
  InstituteAttendancePage,
  InstituteBlogCreatePage,
  InstituteBlogEditPage,
  InstituteBlogPage,
  InstituteCertificateCreatePage,
  InstituteCertificatesPage,
  InstituteCourseCreatePage,
  InstituteCourseEditPage,
  InstituteCoursesPage,
  InstituteDocumentCreatePage,
  InstituteEnquiriesPage,
  InstituteEventCreatePage,
  InstituteEventEditPage,
  InstituteEventsPage,
  InstituteFeesPage,
  InstituteLegalCreatePage,
  InstituteLegalEditPage,
  InstituteLegalPage,
  InstituteLiveClassCreatePage,
  InstituteLiveClassEditPage,
  InstituteLiveClassesPage,
  InstituteLocationCreatePage,
  InstituteLocationEditPage,
  InstituteLocationsPage,
  InstituteParentCreatePage,
  InstituteParentsDocsPage,
  InstituteReferralsPage,
  InstituteSocialCreatePage,
  InstituteSocialEditPage,
  InstituteSocialPage,
  InstituteTrainerCreatePage,
  InstituteTrainerEditPage,
  InstituteTrainersPage,
} from "./pages/institute/CampusOs";
import { AdminEntitlementsPage } from "./pages/admin/Entitlements";
import { AdminJobsPage } from "./pages/admin/Jobs";
import { AdminApplicationsPage, AdminCompaniesPage, AdminPaymentsPage, AdminRunsPage, AdminSubscriptionsPage } from "./pages/admin/Lists";
import { AdminOverviewPage } from "./pages/admin/Overview";
import { AdminCataloguePage } from "./pages/admin/Catalogue";
import { AdminConnectPage } from "./pages/admin/Connect";
import { AdminFinancePage } from "./pages/admin/Finance";
import PortalsPage from "./pages/admin/Portals";
import { AdminJobPortalsPage } from "./pages/admin/JobPortals";
import { AdminSocialMediaSourcesPage } from "./pages/admin/SocialMediaSources";
import { AdminJobSourcesPage } from "./pages/admin/JobSources";
import { AdminJobSourcesFailedPage } from "./pages/admin/JobSourcesFailed";
import { AdminJobSourcesLivePage } from "./pages/admin/JobSourcesLive";
import { AdminStaffPage } from "./pages/admin/Staff";
import { AdminPlansPage } from "./pages/admin/Plans";
import { AdminSystemPage } from "./pages/admin/System";
import { AdminWorkforcePage } from "./pages/admin/Workforce";
import { AdminInstitutePage, AdminInstitutesPage, AdminPartnerPage, AdminPartnersPage } from "./pages/admin/Orgs";
import {
  AdminOutreachLeadDetailPage,
  AdminOutreachLeadsPage,
  AdminOutreachScrapePage,
  AdminOutreachWhatsappPage,
  AdminOutreachWhatsappChatPage,
  AdminOutreachTemplatesPage,
} from "./pages/admin/Outreach";
import { AdminCandidatesPage, AdminUserPage, AdminUsersPage } from "./pages/admin/Users";
import { AdminUserLiveInterviewPage } from "./pages/admin/UserCandidate";
import {
  InstituteCmsAiSitePage,
  InstituteCmsLayout,
  InstituteDashboardPage, InstituteHomePageEditorPage, InstitutePlacementsPage, InstituteProfilePage,
  InstituteReportsPage, InstituteSettingsPage, InstituteStudentsPage,
} from "./pages/institute/Pages";
import {
  InstituteApplicationsPage,
  InstituteInterviewsPage,
  InstituteOfferPage,
  InstituteOffersPage,
} from "./pages/institute/Pipeline";
import { InstituteContactRequestsPage } from "./pages/institute/ContactRequests";
import { InstituteMediaGalleryPage } from "./pages/institute/MediaGallery";
import { InstituteMessagesPage } from "./pages/institute/Messages";
import { InstituteStudentPage } from "./pages/institute/Student";
import { InstituteTeamRolesPage } from "./pages/institute/TeamRoles";
import {
  PartnerCampaignsPage, PartnerCommissionsPage, PartnerDashboardPage, PartnerInstitutesPage,
  PartnerKycPage, PartnerLinksPage, PartnerMarketingPage, PartnerPayoutsPage, PartnerProfilePage,
  PartnerReferralsPage, PartnerSettingsPage, PartnerTaxPage,
} from "./pages/partner/Pages";
import { InstituteRegisterPage, PartnerRegisterPage } from "./pages/RegisterWorkspaces";
import { InvitePage } from "./pages/Invite";
import { ReferralPage } from "./pages/Referral";
import { ApplicationsPage } from "./pages/app/Applications";
import { InterviewSchedulesPage, OffersPage } from "./pages/app/Pipeline";
import { AdminPreparationMonitorPage } from "./pages/app/Preparations";
import { AdminExecutionsPage } from "./pages/executions/Pages";
import { CandidateCataloguePage } from "./pages/app/Catalogue";
import { BillingPage } from "./pages/app/Billing";
import { PaymentHistoryPage } from "./pages/app/PaymentHistory";
import { LiveInterviewCoachOverlayPage } from "./pages/app/LiveInterviewCoachOverlay";
import { LiveInterviewReportPage, LiveInterviewsPage } from "./pages/app/LiveInterviews";
import { SupportPage } from "./pages/app/Support";
import { CandidateMessagesPage } from "./pages/app/Messages";
import { JobSetupPage } from "./pages/app/JobSetup";
import { VaultPage } from "./pages/app/Vault";
import { AdminSupportPage } from "./pages/admin/Support";
import { DashboardPage } from "./pages/app/Dashboard";
import { JobsPage } from "./pages/app/Jobs";
import { WorkforcePage } from "./pages/app/Workforce";
const MockInterviewSetupPage = lazy(() =>
  import("./pages/app/MockInterview").then((m) => ({ default: m.MockInterviewSetupPage })),
);
const MockInterviewLivePage = lazy(() =>
  import("./pages/app/MockInterview").then((m) => ({ default: m.MockInterviewLivePage })),
);
const MockInterviewReportPage = lazy(() =>
  import("./pages/app/MockInterview").then((m) => ({ default: m.MockInterviewReportPage })),
);

import {
  CustomQuestionsPage,
  JobSearchPreferencesPage,
  NotFoundPage,
  NotificationsPage,
  ProfilePage,
  ResumesPage,
  SettingsPage,
} from "./pages/app/Pages";
import {
  CheckEmailPage, ForgotPasswordPage, LoginPage, RegisterPage, ResetPasswordPage, VerifyEmailPage,
} from "./pages/auth";
import { OnboardingPage } from "./pages/Onboarding";
import {
  InternalCandidatePage, InternalCandidatesPage, InternalDashboardPage, InternalExecutionsPage, InternalMessagesPage, InternalPreparationsPage,
} from "./pages/internal/Pages";
import { CandidateJobPage } from "./pages/internal/CandidateJobPage";

function MockInterviewRoute({ children }: { children: ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="flex justify-center py-16">
          <Spinner />
        </div>
      }
    >
      {children}
    </Suspense>
  );
}

/** Soft redirect for retired routes — keeps bookmarks working with a brief notice + CTA. */
function MovedRoute({
  to,
  title,
  description,
  delayMs = 1600,
}: {
  to: string;
  title: string;
  description?: string;
  delayMs?: number;
}) {
  const navigate = useNavigate();
  useEffect(() => {
    const timer = window.setTimeout(() => navigate(to, { replace: true }), delayMs);
    return () => window.clearTimeout(timer);
  }, [delayMs, navigate, to]);
  return (
    <div className="mx-auto max-w-lg px-4 py-16 text-center">
      <h1 className="text-lg font-semibold text-slate-900">{title}</h1>
      {description ? <p className="mt-2 text-sm text-slate-600">{description}</p> : null}
      <p className="mt-3 text-xs text-slate-500">Redirecting automatically…</p>
      <Link to={to} replace className="mt-4 inline-block text-sm font-medium text-brand-700 hover:underline">
        Continue now
      </Link>
    </div>
  );
}

function ScrollToTop() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (!hash) {
      window.scrollTo(0, 0);
      return;
    }
    const frame = requestAnimationFrame(() => document.getElementById(hash.slice(1))?.scrollIntoView());
    return () => cancelAnimationFrame(frame);
  }, [pathname, hash]);
  return null;
}

export function App() {
  return (
    <>
    <ScrollToTop />
    <Routes>
      {isDesktopApp ? (
        <Route element={<DesktopPublicLayout />}>
          <Route index element={<DesktopPublicIndex />} />
          <Route path="login" element={<GuestOnly><LoginPage /></GuestOnly>} />
          <Route path="register" element={<GuestOnly><RegisterPage /></GuestOnly>} />
          <Route path="invite/:token" element={<InvitePage />} />
          <Route path="check-email" element={<CheckEmailPage />} />
          <Route path="verify-email" element={<VerifyEmailPage />} />
          <Route path="forgot-password" element={<ForgotPasswordPage />} />
          <Route path="reset-password" element={<ResetPasswordPage />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Route>
      ) : (
        <Route element={<PublicChrome />}>
          <Route index element={<PublicIndex />} />
          <Route path="login" element={<GuestOnly><LoginPage /></GuestOnly>} />
          <Route path="register" element={<GuestOnly><RegisterPage /></GuestOnly>} />
          <Route path="register/institute" element={<GuestOnly><InstituteRegisterPage /></GuestOnly>} />
          <Route path="register/partner" element={<GuestOnly><PartnerRegisterPage /></GuestOnly>} />
          <Route path="r/:code" element={<ReferralPage />} />
          <Route path="invite/:token" element={<InvitePage />} />
          <Route path="check-email" element={<CheckEmailPage />} />
          <Route path="verify-email" element={<VerifyEmailPage />} />
          <Route path="forgot-password" element={<ForgotPasswordPage />} />
          <Route path="reset-password" element={<ResetPasswordPage />} />
          <Route path="about" element={<CampusAboutPage />} />
          <Route path="contact" element={<CampusContactPage />} />
          <Route path="features" element={<CampusFeaturesPage />} />
          <Route path="how" element={<CampusHowPage />} />
          <Route path="advantages" element={<CampusAdvantagesPage />} />
          <Route path="interviews" element={<CampusInterviewsPage />} />
          <Route path="placements" element={<CampusPlacementsPage />} />
          <Route path="testimonials" element={<CampusTestimonialsPage />} />
          <Route path="courses" element={<CampusCoursesPage />} />
          <Route path="courses/register" element={<CampusCourseRegisterPage />} />
          <Route path="courses/:slugOrId" element={<CampusCourseDetailPage />} />
          <Route path="trainers" element={<CampusTrainersPage />} />
          <Route path="trainers/:id" element={<CampusTrainerDetailPage />} />
          <Route path="certifications" element={<CampusCertificationsPage />} />
          <Route path="blog" element={<CampusBlogPage />} />
          <Route path="blog/:slugOrId" element={<CampusBlogPostPage />} />
          <Route path="gallery" element={<CampusGalleryPage />} />
          <Route path="verify" element={<CampusVerifyPage />} />
          <Route path="verify/:code" element={<CampusVerifyPage />} />
          <Route path="legal/:pageKey" element={<CampusLegalPage />} />
          <Route path="privacy" element={<CampusLegalPage />} />
          <Route path="terms" element={<CampusLegalPage />} />
          <Route path="refund-policy" element={<CampusLegalPage />} />
          <Route path="pricing" element={<Navigate to="/#pricing" replace />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      )}

      <Route path="onboarding" element={<RequireAuth><OnboardingPage /></RequireAuth>} />

      <Route
        path="app/live-interview-coach"
        element={
          <RequireAuth>
            <RequireOnboarded>
              <LiveInterviewCoachOverlayPage />
            </RequireOnboarded>
          </RequireAuth>
        }
      />

      <Route path="app" element={<RequireAuth><RequireOnboarded><AppShell /></RequireOnboarded></RequireAuth>}>
        <Route index element={<DashboardPage />} />
        <Route path="jobs" element={<JobsPage />} />
        <Route path="applications" element={<ApplicationsPage />} />
        <Route path="interview-schedules" element={<InterviewSchedulesPage />} />
        <Route path="offers" element={<OffersPage />} />
        {/* Candidates no longer prepare or authorize applications themselves. Old bookmarks and
            notification links land on the dashboard instead of a 404. */}
        <Route
          path="preparations"
          element={
            <MovedRoute
              to="/app"
              title="Preparations moved"
              description="Candidates no longer manage preparations here. Opening your dashboard."
            />
          }
        />
        <Route
          path="executions"
          element={
            <MovedRoute
              to="/app"
              title="Executions moved"
              description="Application execution is handled by agents. Opening your dashboard."
            />
          }
        />
        <Route
          path="mock-interview"
          element={
            <MockInterviewRoute>
              <MockInterviewSetupPage />
            </MockInterviewRoute>
          }
        />
        <Route
          path="mock-interview/:sessionId"
          element={
            <MockInterviewRoute>
              <MockInterviewLivePage />
            </MockInterviewRoute>
          }
        />
        <Route
          path="mock-interview/:sessionId/report"
          element={
            <MockInterviewRoute>
              <MockInterviewReportPage />
            </MockInterviewRoute>
          }
        />
        <Route
          path="automation"
          element={
            <MovedRoute
              to="/app/applications"
              title="Auto Apply moved"
              description="Applications are handled by your career team. Track outcomes under My Applications."
            />
          }
        />
        <Route
          path="job-logins"
          element={
            <MovedRoute
              to="/app/vault"
              title="Job logins moved"
              description="Job site logins now live under Vault with your other credentials."
            />
          }
        />
        <Route
          path="automation/connect"
          element={
            <MovedRoute
              to="/app/applications"
              title="Desktop agent not required"
              description="Automation runs with the internal agent. Track outcomes under My Applications."
            />
          }
        />
        <Route path="resumes" element={<ResumesPage />} />
        <Route path="workforce" element={<WorkforcePage />} />
        <Route
          path="preferences"
          element={
            <MovedRoute
              to="/app/questions"
              title="Preferences moved"
              description="Job and screening preferences now live under Custom questions."
            />
          }
        />
        <Route path="job-setup" element={<JobSetupPage />} />
        <Route path="vault" element={<VaultPage />} />
        <Route path="questions" element={<CustomQuestionsPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route
          path="settings/automation"
          element={
            <MovedRoute
              to="/app/settings"
              title="Automation settings moved"
              description="Auto Apply is managed by your career team."
            />
          }
        />
        <Route path="automation/search" element={<JobSearchPreferencesPage />} />
        <Route path="billing" element={<BillingPage />} />
        <Route path="catalogue" element={<CandidateCataloguePage />} />
        <Route path="payment-history" element={<PaymentHistoryPage />} />
        <Route path="support" element={<SupportPage />} />
        <Route path="messages" element={<CandidateMessagesPage />} />
        <Route path="campus-courses" element={<CampusStudentCoursesPage />} />
        <Route path="campus-certificates" element={<CampusStudentCertificatesPage />} />
        <Route path="campus-fees" element={<CampusStudentFeesPage />} />
        <Route path="campus-live" element={<CampusStudentLivePage />} />
        <Route path="campus-tests" element={<CampusStudentTestsPage />} />
        <Route path="live-interviews" element={<LiveInterviewsPage />} />
        <Route path="live-interviews/:id/report" element={<LiveInterviewReportPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      <Route path="admin" element={<RequireAuth><RequireAdmin><AppShell variant="admin" /></RequireAdmin></RequireAuth>}>
        <Route index element={<AdminOverviewPage />} />
        <Route path="users" element={<AdminUsersPage />} />
        <Route path="candidates" element={<AdminCandidatesPage />} />
        <Route path="users/:id" element={<AdminUserPage />} />
        <Route path="users/:id/live-interviews/:sessionId" element={<AdminUserLiveInterviewPage />} />
        <Route path="institutes" element={<AdminInstitutesPage />} />
        <Route path="institutes/:id" element={<AdminInstitutePage />} />
        <Route path="outreach/scrape" element={<AdminOutreachScrapePage />} />
        <Route path="outreach/leads" element={<AdminOutreachLeadsPage />} />
        <Route path="outreach/leads/:id" element={<AdminOutreachLeadDetailPage />} />
        <Route path="outreach/whatsapp" element={<AdminOutreachWhatsappPage />} />
        <Route path="outreach/chat" element={<AdminOutreachWhatsappChatPage />} />
        <Route path="outreach/chat/:leadId" element={<AdminOutreachWhatsappChatPage />} />
        <Route path="outreach/templates" element={<AdminOutreachTemplatesPage />} />
        <Route path="partners" element={<AdminPartnersPage />} />
        <Route path="partners/:id" element={<AdminPartnerPage />} />
        <Route path="subscriptions" element={<AdminSubscriptionsPage />} />
        <Route path="payments" element={<AdminPaymentsPage />} />
        <Route path="entitlements" element={<AdminEntitlementsPage />} />
        <Route path="runs" element={<AdminRunsPage />} />
        <Route path="applications" element={<AdminApplicationsPage />} />
        <Route path="preparations" element={<AdminPreparationMonitorPage />} />
        <Route path="executions" element={<AdminExecutionsPage />} />
        <Route path="jobs" element={<AdminJobsPage />} />
        <Route path="companies" element={<AdminCompaniesPage />} />
        <Route path="companies/:company" element={<AdminCompanyPage />} />
        <Route path="plans" element={<AdminPlansPage />} />
        <Route path="catalogue" element={<AdminCataloguePage />} />
        <Route path="finance" element={<AdminFinancePage />} />
        <Route path="connect" element={<AdminConnectPage />} />
        <Route path="portals" element={<PortalsPage />} />
        <Route path="job-portals" element={<AdminJobPortalsPage />} />
        <Route path="social-media-sources" element={<AdminSocialMediaSourcesPage />} />
        <Route path="job-sources/live" element={<AdminJobSourcesLivePage />} />
        <Route path="job-sources/failed" element={<AdminJobSourcesFailedPage />} />
        <Route path="job-sources" element={<AdminJobSourcesPage />} />
        <Route path="staff" element={<AdminStaffPage />} />
        <Route path="support" element={<AdminSupportPage />} />
        <Route path="system" element={<AdminSystemPage />} />
        <Route path="workforce" element={<AdminWorkforcePage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      <Route path="institute" element={<RequireAuth><RequireInstitute><AppShell variant="institute" /></RequireInstitute></RequireAuth>}>
        <Route index element={<InstituteDashboardPage />} />
        <Route path="students" element={<InstituteStudentsPage />} />
        <Route path="students/:id" element={<InstituteStudentPage />} />
        <Route path="messages" element={<InstituteMessagesPage />} />
        <Route path="contact-requests" element={<InstituteContactRequestsPage />} />
        <Route
          path="invitations"
          element={
            <MovedRoute
              to="/institute/students"
              title="Invitations moved"
              description="Invites are managed from the Students roster."
            />
          }
        />
        {/* No seats page and no subscription: billing is per student, on the Students page. */}
        <Route
          path="seats"
          element={
            <MovedRoute
              to="/institute/students"
              title="Seats retired"
              description="Institute billing is per student on the Students page."
            />
          }
        />
        <Route
          path="subscription"
          element={
            <MovedRoute
              to="/institute/billing"
              title="Campus plans moved"
              description="Upgrade Learning, Growth, or Commerce under Billing."
            />
          }
        />
        <Route path="placements" element={<InstitutePlacementsPage />} />
        <Route path="reports" element={<InstituteReportsPage />} />
        <Route path="applications" element={<InstituteApplicationsPage />} />
        <Route path="interviews" element={<InstituteInterviewsPage />} />
        <Route path="offers" element={<InstituteOffersPage />} />
        <Route path="offers/:id" element={<InstituteOfferPage />} />
        <Route path="courses" element={<RequireCampusModule module="courses"><InstituteCoursesPage /></RequireCampusModule>} />
        <Route path="courses/new" element={<RequireCampusModule module="courses"><InstituteCourseCreatePage /></RequireCampusModule>} />
        <Route path="courses/:id/edit" element={<RequireCampusModule module="courses"><InstituteCourseEditPage /></RequireCampusModule>} />
        <Route path="trainers" element={<RequireCampusModule module="trainers"><InstituteTrainersPage /></RequireCampusModule>} />
        <Route path="trainers/new" element={<RequireCampusModule module="trainers"><InstituteTrainerCreatePage /></RequireCampusModule>} />
        <Route path="trainers/:id/edit" element={<RequireCampusModule module="trainers"><InstituteTrainerEditPage /></RequireCampusModule>} />
        <Route path="live-classes" element={<RequireCampusModule module="live_classes"><InstituteLiveClassesPage /></RequireCampusModule>} />
        <Route path="live-classes/new" element={<RequireCampusModule module="live_classes"><InstituteLiveClassCreatePage /></RequireCampusModule>} />
        <Route path="live-classes/:id/edit" element={<RequireCampusModule module="live_classes"><InstituteLiveClassEditPage /></RequireCampusModule>} />
        <Route path="assessments" element={<RequireCampusModule module="assessments"><InstituteAssessmentsPage /></RequireCampusModule>} />
        <Route path="assessments/new" element={<RequireCampusModule module="assessments"><InstituteAssessmentCreatePage /></RequireCampusModule>} />
        <Route path="assessments/:id/edit" element={<RequireCampusModule module="assessments"><InstituteAssessmentEditPage /></RequireCampusModule>} />
        <Route path="attendance" element={<RequireCampusModule module="attendance"><InstituteAttendancePage /></RequireCampusModule>} />
        <Route path="certificates" element={<RequireCampusModule module="certificates"><InstituteCertificatesPage /></RequireCampusModule>} />
        <Route path="certificates/new" element={<RequireCampusModule module="certificates"><InstituteCertificateCreatePage /></RequireCampusModule>} />
        <Route path="blog" element={<Navigate to="/institute/cms/blog" replace />} />
        <Route path="blog/new" element={<Navigate to="/institute/cms/blog/new" replace />} />
        <Route path="legal" element={<Navigate to="/institute/cms/legal" replace />} />
        <Route path="legal/new" element={<Navigate to="/institute/cms/legal/new" replace />} />
        <Route path="legal/:pageKey/edit" element={<InstituteLegalEditRedirect />} />
        <Route path="social" element={<RequireCampusModule module="social"><InstituteSocialPage /></RequireCampusModule>} />
        <Route path="social/new" element={<RequireCampusModule module="social"><InstituteSocialCreatePage /></RequireCampusModule>} />
        <Route path="social/:id/edit" element={<RequireCampusModule module="social"><InstituteSocialEditPage /></RequireCampusModule>} />
        <Route path="whatsapp" element={<Navigate to="/institute/settings?section=whatsapp" replace />} />
        <Route path="enquiries" element={<RequireCampusModule module="enquiry_crm"><InstituteEnquiriesPage /></RequireCampusModule>} />
        <Route path="analytics" element={<RequireCampusModule module="analytics"><InstituteAnalyticsPage /></RequireCampusModule>} />
        <Route path="referrals" element={<RequireCampusModule module="referrals"><InstituteReferralsPage /></RequireCampusModule>} />
        <Route path="ai-site" element={<Navigate to="/institute/cms/ai-site" replace />} />
        <Route path="events" element={<RequireCampusModule module="events"><InstituteEventsPage /></RequireCampusModule>} />
        <Route path="events/new" element={<RequireCampusModule module="events"><InstituteEventCreatePage /></RequireCampusModule>} />
        <Route path="events/:id/edit" element={<RequireCampusModule module="events"><InstituteEventEditPage /></RequireCampusModule>} />
        <Route path="locations" element={<RequireCampusModule module="locations"><InstituteLocationsPage /></RequireCampusModule>} />
        <Route path="locations/new" element={<RequireCampusModule module="locations"><InstituteLocationCreatePage /></RequireCampusModule>} />
        <Route path="locations/:id/edit" element={<RequireCampusModule module="locations"><InstituteLocationEditPage /></RequireCampusModule>} />
        <Route path="fees" element={<RequireCampusModule module="fee_plans"><InstituteFeesPage /></RequireCampusModule>} />
        <Route path="fees/new" element={<Navigate to="/institute/courses/new" replace />} />
        <Route path="parents-docs" element={<RequireCampusModule module="parent_portal"><InstituteParentsDocsPage /></RequireCampusModule>} />
        <Route path="parents-docs/new-document" element={<RequireCampusModule module="document_vault"><InstituteDocumentCreatePage /></RequireCampusModule>} />
        <Route path="parents-docs/new-parent" element={<RequireCampusModule module="parent_portal"><InstituteParentCreatePage /></RequireCampusModule>} />
        <Route path="profile" element={<InstituteProfilePage />} />
        <Route path="media" element={<RequireCampusModule module="white_label_site"><InstituteMediaGalleryPage /></RequireCampusModule>} />
        <Route path="team" element={<RequireCampusModule module="rbac"><InstituteTeamRolesPage /></RequireCampusModule>} />
        <Route path="settings" element={<InstituteSettingsPage />} />
        <Route path="cms" element={<RequireCampusModule module="white_label_site"><InstituteCmsLayout /></RequireCampusModule>}>
          <Route index element={<Navigate to="home" replace />} />
          <Route path="home" element={<InstituteHomePageEditorPage />} />
          <Route path="blog" element={<RequireCampusModule module="blog"><InstituteBlogPage /></RequireCampusModule>} />
          <Route path="blog/new" element={<RequireCampusModule module="blog"><InstituteBlogCreatePage /></RequireCampusModule>} />
          <Route path="blog/:id/edit" element={<RequireCampusModule module="blog"><InstituteBlogEditPage /></RequireCampusModule>} />
          <Route path="legal" element={<RequireCampusModule module="legal_pages"><InstituteLegalPage /></RequireCampusModule>} />
          <Route path="legal/new" element={<RequireCampusModule module="legal_pages"><InstituteLegalCreatePage /></RequireCampusModule>} />
          <Route path="legal/:pageKey/edit" element={<RequireCampusModule module="legal_pages"><InstituteLegalEditPage /></RequireCampusModule>} />
          <Route path="ai-site" element={<RequireCampusModule module="ai_site"><InstituteCmsAiSitePage /></RequireCampusModule>} />
        </Route>
        <Route path="home-page" element={<Navigate to="/institute/cms/home" replace />} />
        <Route path="billing" element={<InstituteBillingPage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      <Route path="internal" element={<RequireAuth><RequireInternalAgent><AppShell variant="internal" /></RequireInternalAgent></RequireAuth>}>
        <Route index element={<InternalDashboardPage />} />
        <Route path="candidates" element={<InternalCandidatesPage />} />
        <Route path="candidates/:id" element={<InternalCandidatePage />} />
        <Route path="candidates/:id/jobs/:jobId" element={<CandidateJobPage />} />
        <Route path="messages" element={<InternalMessagesPage />} />
        <Route path="preparations" element={<InternalPreparationsPage />} />
        <Route path="executions" element={<InternalExecutionsPage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      <Route path="partner" element={<RequireAuth><RequirePartner><AppShell variant="partner" /></RequirePartner></RequireAuth>}>
        <Route index element={<PartnerDashboardPage />} />
        <Route path="institutes" element={<PartnerInstitutesPage />} />
        <Route path="referrals" element={<PartnerReferralsPage />} />
        <Route path="campaigns" element={<PartnerCampaignsPage />} />
        <Route path="commissions" element={<PartnerCommissionsPage />} />
        <Route path="payouts" element={<PartnerPayoutsPage />} />
        <Route path="marketing" element={<PartnerMarketingPage />} />
        <Route path="links" element={<PartnerLinksPage />} />
        <Route path="profile" element={<PartnerProfilePage />} />
        <Route path="kyc" element={<PartnerKycPage />} />
        <Route path="tax" element={<PartnerTaxPage />} />
        <Route path="settings" element={<PartnerSettingsPage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
    </>
  );
}
