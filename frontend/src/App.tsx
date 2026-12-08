import { lazy, Suspense, useEffect, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Spinner } from "./components/ui";
import { GuestOnly, RequireAdmin, RequireAuth, RequireInstitute, RequireInternalAgent, RequireOnboarded, RequirePartner } from "./auth/session";
import { AppShell } from "./layouts/AppShell";
import { DesktopPublicIndex, DesktopPublicLayout } from "./layouts/DesktopPublicLayout";
import { PublicChrome, PublicIndex } from "./pages/campus/CampusSite";
import { isDesktopApp } from "./lib/desktop";
import { AdminCompanyPage } from "./pages/admin/Company";
import { InstituteBillingPage } from "./pages/institute/Billing";
import { AdminEntitlementsPage } from "./pages/admin/Entitlements";
import { AdminJobsPage } from "./pages/admin/Jobs";
import { AdminApplicationsPage, AdminCompaniesPage, AdminPaymentsPage, AdminRunsPage, AdminSubscriptionsPage } from "./pages/admin/Lists";
import { AdminOverviewPage } from "./pages/admin/Overview";
import { AdminCataloguePage } from "./pages/admin/Catalogue";
import { AdminConnectPage } from "./pages/admin/Connect";
import { AdminFinancePage } from "./pages/admin/Finance";
import PortalsPage from "./pages/admin/Portals";
import { AdminJobSourcesPage } from "./pages/admin/JobSources";
import { AdminStaffPage } from "./pages/admin/Staff";
import { AdminPlansPage } from "./pages/admin/Plans";
import { AdminSystemPage } from "./pages/admin/System";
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
  InstituteDashboardPage, InstitutePlacementsPage, InstituteProfilePage, InstituteReportsPage,
  InstituteSettingsPage, InstituteStudentsPage,
} from "./pages/institute/Pages";
import { InstituteStudentPage } from "./pages/institute/Student";
import {
  PartnerCampaignsPage, PartnerCommissionsPage, PartnerDashboardPage, PartnerInstitutesPage,
  PartnerKycPage, PartnerLinksPage, PartnerMarketingPage, PartnerPayoutsPage, PartnerProfilePage,
  PartnerReferralsPage, PartnerSettingsPage, PartnerTaxPage,
} from "./pages/partner/Pages";
import { InstituteRegisterPage, PartnerRegisterPage } from "./pages/RegisterWorkspaces";
import { InvitePage } from "./pages/Invite";
import { ReferralPage } from "./pages/Referral";
import { ApplicationsPage } from "./pages/app/Applications";
import { AdminPreparationMonitorPage } from "./pages/app/Preparations";
import { AdminExecutionsPage } from "./pages/executions/Pages";
import { AgentConnectPage } from "./pages/app/AgentConnect";
import { AutomationPage } from "./pages/app/Automation";
import { CandidateCataloguePage } from "./pages/app/Catalogue";
import { BillingPage } from "./pages/app/Billing";
import { PaymentHistoryPage } from "./pages/app/PaymentHistory";
import { LiveInterviewCoachOverlayPage } from "./pages/app/LiveInterviewCoachOverlay";
import { LiveInterviewReportPage, LiveInterviewsPage } from "./pages/app/LiveInterviews";
import { SupportPage } from "./pages/app/Support";
import { JobSetupPage } from "./pages/app/JobSetup";
import { VaultPage } from "./pages/app/Vault";
import { AdminSupportPage } from "./pages/admin/Support";
import { DashboardPage } from "./pages/app/Dashboard";
import { JobsPage } from "./pages/app/Jobs";
const MockInterviewSetupPage = lazy(() =>
  import("./pages/app/MockInterview").then((m) => ({ default: m.MockInterviewSetupPage })),
);
const MockInterviewLivePage = lazy(() =>
  import("./pages/app/MockInterview").then((m) => ({ default: m.MockInterviewLivePage })),
);
const MockInterviewReportPage = lazy(() =>
  import("./pages/app/MockInterview").then((m) => ({ default: m.MockInterviewReportPage })),
);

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
import {
  AutomationSettingsPage,
  CustomQuestionsPage,
  JobLoginsPage,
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
import { PrivacyPage, RefundPage, TermsPage } from "./pages/Legal";
import { OnboardingPage } from "./pages/Onboarding";
import {
  InternalCandidatePage, InternalCandidatesPage, InternalDashboardPage, InternalExecutionsPage, InternalMessagesPage, InternalPreparationsPage,
} from "./pages/internal/Pages";
import { CandidateJobPage } from "./pages/internal/CandidateJobPage";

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
          <Route path="privacy" element={<PrivacyPage />} />
          <Route path="terms" element={<TermsPage />} />
          <Route path="refund-policy" element={<RefundPage />} />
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
        {/* Candidates no longer prepare or authorize applications themselves. Old bookmarks and
            notification links land on the dashboard instead of a 404. */}
        <Route path="preparations" element={<Navigate to="/app" replace />} />
        <Route path="executions" element={<Navigate to="/app" replace />} />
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
        <Route path="automation" element={<AutomationPage />} />
        <Route path="job-logins" element={<JobLoginsPage />} />
        <Route path="automation/connect" element={<AgentConnectPage />} />
        <Route path="resumes" element={<ResumesPage />} />
        <Route path="preferences" element={<Navigate to="/app/questions" replace />} />
        <Route path="job-setup" element={<JobSetupPage />} />
        <Route path="vault" element={<VaultPage />} />
        <Route path="questions" element={<CustomQuestionsPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="settings/automation" element={<AutomationSettingsPage />} />
        <Route path="automation/search" element={<JobSearchPreferencesPage />} />
        <Route path="billing" element={<BillingPage />} />
        <Route path="catalogue" element={<CandidateCataloguePage />} />
        <Route path="payment-history" element={<PaymentHistoryPage />} />
        <Route path="support" element={<SupportPage />} />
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
        <Route path="job-sources" element={<AdminJobSourcesPage />} />
        <Route path="staff" element={<AdminStaffPage />} />
        <Route path="support" element={<AdminSupportPage />} />
        <Route path="system" element={<AdminSystemPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      <Route path="institute" element={<RequireAuth><RequireInstitute><AppShell variant="institute" /></RequireInstitute></RequireAuth>}>
        <Route index element={<InstituteDashboardPage />} />
        <Route path="students" element={<InstituteStudentsPage />} />
        <Route path="students/:id" element={<InstituteStudentPage />} />
        <Route path="invitations" element={<Navigate to="/institute/students" replace />} />
        {/* No seats page and no subscription: billing is per student, on the Students page. */}
        <Route path="seats" element={<Navigate to="/institute/students" replace />} />
        <Route path="subscription" element={<Navigate to="/institute/students" replace />} />
        <Route path="placements" element={<InstitutePlacementsPage />} />
        <Route path="reports" element={<InstituteReportsPage />} />
        <Route path="profile" element={<InstituteProfilePage />} />
        <Route path="settings" element={<InstituteSettingsPage />} />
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
