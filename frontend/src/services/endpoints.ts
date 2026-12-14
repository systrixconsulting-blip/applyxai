import type {
  AdminAnalytics, AdminApplication, AdminAuditEntry, AdminCompany, AdminCompanyDetail, AdminEmailStatus, AdminPayment, AdminPlatformSettings, EmailTemplates, GstPlatformSettings, GstPreviewTotals, TaxInvoiceRecord, TestEmailResult, AdminLogLine, AdminPlan, AdminRun, AdminSubscription, AdminUser,
  AdminInstituteDetail, AdminPartnerDetail, AdminUserDetail, AdminWorkers, AgentDevice, Application, ApplicationDetail, ApplicationStatus,
  DomainChallenge, EdgeInstallCheck, EdgeWildcardPlan, InstituteDomain, InstituteDomainCertificateIssue,
  InstituteDomainCertificateReview, InstituteDomainDnsCheck, InstituteDomainType,
  InterviewType, MockInterviewCompleteResult, MockInterviewFeedback, MockInterviewFeedbackJob, MockInterviewJob, MockInterviewPresenterSettings, MockInterviewSessionDetail, MockInterviewSessionSummary, MockInterviewTurnResult,
  CandidateDetails, Institute, InstituteAssignment, InstituteContactRequest, InstituteContactRequestSummary, InstituteDashboard, InstituteEnquiryMarket, InstituteReports, InstituteSeat, InstituteStudentDetail, Partner, PartnerCampaign, PartnerCommission,
  PartnerDashboard, PartnerPayout, SeatCounts,
  CampusLoginBrand, CampusPublic, PlatformCms, PublicSite,
  AutomationOverview, AutomationRun, BillingOverview, CheckoutResult, DashboardStats, DesktopAgentInfo, JobWithApplication, LogLevel, PaymentRecord,
  LiveInterviewSession, Notification, Page, Plan, PlanUpdate, PreferenceOptions, Profile, ProfileInput, Resume, ResumeTemplate, RunLogLine, SearchConfig,
  SupportMessage, SupportThread,
  SearchConfigOut, Subscription, SubscriptionStatus, Usage, User,
  OutreachBulkActionResult, OutreachBulkImportResult, OutreachCampaignSettings, OutreachLead, OutreachLeadChatMessage, OutreachLeadDashboardStats, OutreachProfileCompletion, OutreachScrapeJob, OutreachWhatsappChatThread, OutreachWhatsappRecentSend, OutreachWhatsappStatus,
} from "../types";
import { ApiError, buildUrl, downloadBinary, request, requestFull } from "./api";

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Firecrawl + profile completion can run several minutes per batch. */
const OUTREACH_TIMEOUT_MS = 300_000;

async function waitForMockInterviewFeedbackJob(
  jobId: string,
  sessionId: string,
): Promise<{ session: MockInterviewSessionDetail; feedback: MockInterviewFeedback }> {
  for (let attempt = 0; attempt < 90; attempt += 1) {
    const job = await request<MockInterviewFeedbackJob>(`/mock-interviews/feedback-jobs/${jobId}`);
    if (job.status === "failed") {
      throw new ApiError(
        job.error_code ?? "FEEDBACK_FAILED",
        job.error_message ?? "Report generation failed.",
        502,
      );
    }
    if (job.status === "succeeded") {
      const session = await request<MockInterviewSessionDetail>(`/mock-interviews/sessions/${sessionId}`);
      return { session, feedback: (session.feedback ?? {}) as MockInterviewFeedback };
    }
    await sleep(2000);
  }
  throw new ApiError("TIMEOUT", "Report generation is taking longer than expected. Refresh the page in a moment.", 504);
}

async function finishMockInterviewAction(
  path: string,
  sessionId: string,
  body: { presentation_frames?: string[] },
): Promise<{ session: MockInterviewSessionDetail; feedback: MockInterviewFeedback }> {
  const { status, data } = await requestFull<MockInterviewCompleteResult>(path, { method: "POST", body });
  if (status === 202 && data.job?.job_id) {
    return waitForMockInterviewFeedbackJob(data.job.job_id, sessionId);
  }
  if (data.session && data.feedback) {
    return { session: data.session, feedback: data.feedback };
  }
  if (data.session?.feedback) {
    return { session: data.session, feedback: data.session.feedback as MockInterviewFeedback };
  }
  throw new ApiError("FEEDBACK_PENDING", "Report is still processing.", 202);
}

export interface ApplicationFilters {
  status?: ApplicationStatus[];
  q?: string;
  company?: string;
  applied_from?: string;
  applied_to?: string;
  sort?: string;
  page?: number;
  page_size?: number;
}

export const auth = {
  me: () => request<{ user: User }>("/auth/me").then((d) => d.user),
  login: async (email: string, password: string) => {
    const data = await request<{ user?: User; requires_2fa?: boolean; challenge_token?: string }>(
      "/auth/login",
      { method: "POST", body: { email, password } },
    );
    if (data.requires_2fa && data.challenge_token) {
      return { kind: "2fa" as const, challengeToken: data.challenge_token };
    }
    return { kind: "session" as const, user: data.user! };
  },
  loginTwoFactor: (challengeToken: string, code: string) =>
    request<{ user: User }>("/auth/login/2fa", { method: "POST", body: { challenge_token: challengeToken, code } }).then(
      (d) => d.user,
    ),
  twoFactorSetup: () =>
    request<{ secret: string; otpauth_uri: string }>("/auth/2fa/setup", { method: "POST" }),
  twoFactorEnable: (code: string) =>
    request<{ totp_enabled: boolean }>("/auth/2fa/enable", { method: "POST", body: { code } }),
  twoFactorDisable: (password: string, code: string) =>
    request<{ totp_enabled: boolean }>("/auth/2fa/disable", { method: "POST", body: { password, code } }),
  register: (body: {
    email: string; password: string; first_name?: string; last_name?: string;
    account_type?: "candidate" | "institute"; institute_name?: string; contact_name?: string;
    phone?: string; gstin?: string; pan_number?: string; organization?: string; referral_code?: string;
    preferred_subdomain?: string; agreed?: boolean;
  }) =>
    request<{ message: string; verification_required?: boolean }>("/auth/register", { method: "POST", body }),
  logout: () => request("/auth/logout", { method: "POST" }),
  logoutAll: () => request("/auth/logout-all", { method: "POST" }),
  verifyEmail: (token: string) =>
    request<{ user: User }>("/auth/verify-email", { method: "POST", body: { token } }),
  resendVerification: (email: string) =>
    request<{ message: string }>("/auth/resend-verification", { method: "POST", body: { email } }),
  forgotPassword: (email: string) =>
    request<{ message: string }>("/auth/forgot-password", { method: "POST", body: { email } }),
  resetPassword: (token: string, new_password: string) =>
    request("/auth/reset-password", { method: "POST", body: { token, new_password } }),
};

export const profile = {
  get: () => request<Profile>("/profile"),
  update: (body: ProfileInput) => request<Profile>("/profile", { method: "PUT", body }),
  patchSection: (section: string, data: unknown) =>
    request<Profile>(`/profile/sections/${section}`, { method: "PATCH", body: { data } }),
  enhance: () =>
    request<{
      source: "ai" | "heuristic";
      steps: { id: string; ok: boolean; source?: string; detail?: string }[];
      percent: number;
      missing: { section: string; label: string; hint?: string; ai?: boolean }[];
      profile: Profile;
    }>("/profile/ai-enhance", { method: "POST", timeoutMs: 180_000 }),
  completeProfessional: () =>
    request<{
      source: "ai" | "heuristic";
      headline: string;
      summary: string;
      filled: string[];
      profile: Profile;
    }>("/profile/sections/professional/ai-complete", { method: "POST" }),
  enhanceCareer: () =>
    request<{
      source: "ai" | "heuristic";
      preferred_roles: string[];
      preferred_locations: string[];
      desired_industries: string[];
      profile: Profile;
    }>("/profile/sections/career/ai-enhance", { method: "POST" }),
  fillCommonAnswers: () =>
    request<{
      source: "ai" | "heuristic";
      filled: string[];
      skipped_verified: string[];
      profile: Profile;
    }>("/profile/sections/common_answers/ai-fill", { method: "POST" }),
  fillScreening: () =>
    request<{
      source: "ai" | "heuristic";
      filled: string[];
      answers: Record<string, unknown>;
    }>("/profile/sections/screening/ai-fill", { method: "POST" }),
  fillEmployment: () =>
    request<{
      source: "ai" | "heuristic";
      kind: "fresher" | "experienced";
      status: string;
      note: string;
      jobs: { title: string; company: string; location: string; start: string; end: string; summary: string }[];
      experience_years: number | null;
      profile: Profile;
    }>("/profile/sections/employment/ai-fill", { method: "POST" }),
  fillProjects: () =>
    request<{
      source: "ai" | "heuristic";
      kind: "academic" | "professional";
      added: string[];
      projects: { id: string; title: string; description: string; role: string; technologies: string }[];
      profile: Profile;
    }>("/profile/sections/projects/ai-fill", { method: "POST" }),
  fillSkills: () =>
    request<{
      source: "ai" | "heuristic";
      skills: string[];
      rows: { id: string; name: string; category: string; years: string; proficiency: string; description: string }[];
      profile: Profile;
    }>("/profile/sections/skills/ai-fill", { method: "POST", timeoutMs: 120_000 }),
  taxonomies: () =>
    request<{
      industries: { id: string; label: string }[];
      departments: { id: string; label: string }[];
      job_roles: { id: string; label: string }[];
      education_levels: string[];
      employment_types: string[];
      skill_categories: string[];
    }>("/profile/taxonomies"),
  uploadPhoto: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Profile>("/profile/photo", { method: "POST", form });
  },
  deletePhoto: () => request<Profile>("/profile/photo", { method: "DELETE" }),
};

export const profileLinkedIn = {
  syncPlan: () =>
    request<{
      snapshot: Record<string, unknown>;
      plan: { section: string; action: string; preview?: string; policy?: string; reason?: string }[];
      settings: Record<string, unknown>;
    }>("/profile/linkedin/sync-plan"),
  aiComplete: () =>
    request<{ headline: string; about: string; skills: string[]; experience_bullets: unknown[]; unchanged?: boolean }>(
      "/profile/linkedin/ai-complete",
      { method: "POST" },
    ),
  applyAiDraft: (draft: Record<string, unknown>) =>
    request<Profile>("/profile/linkedin/apply-ai-draft", { method: "POST", body: { draft } }),
};

export const customQuestions = {
  list: () => request<import("../types").CustomQuestionsList>("/questions"),
  syncFromProfile: () =>
    request<{
      source: "ai" | "heuristic";
      updated: string[];
      dropped_standard: string[];
      deduped_from: number;
      items: import("../types").HumanQuestion[];
      total: number;
    }>("/questions/sync-from-profile", { method: "POST", timeoutMs: 180_000 }),
  replace: (items: import("../types").HumanQuestion[]) =>
    request<import("../types").CustomQuestionsList>("/questions", { method: "PUT", body: { items } }),
  patch: (id: string, body: Partial<import("../types").HumanQuestion>) =>
    request<import("../types").HumanQuestion>(`/questions/${id}`, { method: "PATCH", body }),
  remove: (id: string) => request<{ deleted: boolean }>(`/questions/${id}`, { method: "DELETE" }),
};

export const automationSettings = {
  get: () => request<import("../types").AutomationSettingsOut>("/settings/automation"),
  patch: (changes: Record<string, unknown>) =>
    request<import("../types").AutomationSettingsOut>("/settings/automation", { method: "PATCH", body: changes }),
  reset: () => request<import("../types").AutomationSettingsOut>("/settings/automation/reset", { method: "POST" }),
};

export const preferences = {
  options: () => request<PreferenceOptions>("/preferences/options"),
  search: () => request<SearchConfigOut>("/preferences/search"),
  saveSearch: (body: SearchConfig) => request<SearchConfigOut>("/preferences/search", { method: "PUT", body }),
  application: () => request<import("../types").ApplicationPreferencesOut>("/preferences/application"),
  patchApplication: (changes: Record<string, unknown>) =>
    request<import("../types").ApplicationPreferencesOut>("/preferences/application", { method: "PATCH", body: changes }),
  resolvePending: (body: { answers: { id: string; answer: string; label?: string; question_type?: string }[] }) =>
    request<import("../types").ApplicationPreferencesOut>("/preferences/application/resolve-pending", {
      method: "POST",
      body,
    }),
  suggestPendingAi: (body: { ids?: string[] }) => {
    type Out = { suggestions: { id: string; answer: string }[]; skipped: { id: string; reason: string }[] };
    const payload = { mode: "ai_suggest" as const, ids: body.ids };
    return request<Out>("/preferences/application/resolve-pending", { method: "POST", body: payload });
  },
};

export const resumes = {
  list: () =>
    request<{
      resumes: Resume[];
      limit: number;
      created_this_month?: number;
      library_count?: number;
      built_count?: number;
    }>("/resumes"),
  templates: () => request<{ templates: ResumeTemplate[] }>("/resumes/templates"),
  upload: (file: File, name?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (name) form.append("name", name);
    return request<Resume>("/resumes", { method: "POST", form });
  },
  rename: (id: string, name: string) => request<Resume>(`/resumes/${id}`, { method: "PATCH", body: { name } }),
  makeDefault: (id: string) => request<Resume>(`/resumes/${id}/default`, { method: "POST" }),
  remove: (id: string) => request(`/resumes/${id}`, { method: "DELETE" }),
  downloadUrl: (id: string) => buildUrl(`/resumes/${id}/download`),
  analyzeMaster: (id: string) => request<Resume>(`/resumes/${id}/analyze-master`, { method: "POST" }),
  intake: (id: string, apply = true) =>
    request<import("../types").ResumeIntake>(`/resumes/${id}/intake`, { method: "POST", body: { apply } }),
  updateMasterSkills: (id: string, master_skills: string[]) =>
    request<Resume>(`/resumes/${id}/master-skills`, { method: "PATCH", body: { master_skills } }),
  aiPreview: (body: { resume_id: string; job_description: string }) =>
    request<import("../types").ResumeAiPreview>("/resumes/ai/preview", { method: "POST", body }),
  aiTailor: (body: {
    resume_id: string;
    job_description: string;
    job_id?: string;
    application_id?: string;
    template_id?: string;
  }) => request<Resume>("/resumes/ai/tailor", { method: "POST", body }),
  applyStyle: (id: string, template_id: string, application_id?: string) =>
    request<Resume>(`/resumes/${id}/apply-style`, {
      method: "POST",
      body: { template_id, application_id: application_id || undefined },
    }),
};

export const applications = {
  list: (filters: ApplicationFilters) =>
    request<Page<Application>>("/applications", { query: { ...filters } }),
  get: (id: string) => request<ApplicationDetail>(`/applications/${id}`),
  interviews: () =>
    request<{ items: import("../types").CandidateInterview[] }>("/pipeline/interviews").then((d) => d.items),
  offers: () =>
    request<{ items: import("../types").CandidateOffer[] }>("/pipeline/offers").then((d) => d.items),
  exportUrl: (filters: ApplicationFilters) => {
    const { page: _page, page_size: _size, ...rest } = filters;
    return buildUrl("/applications/export", { ...rest });
  },
};

export const mockInterviews = {
  availability: () =>
    request<{
      available: boolean;
      reason: string;
      message: string;
      voice: boolean;
      provider?: string;
      presenter?: MockInterviewPresenterSettings;
    }>("/mock-interviews/availability"),
  jobs: (scope: "applied" | "all" = "applied") =>
    request<MockInterviewJob[]>("/mock-interviews/jobs", { query: { scope } }),
  listSessions: (query: { page?: number; page_size?: number } = {}) =>
    request<Page<MockInterviewSessionSummary>>("/mock-interviews/sessions", { query }),
  createSession: (body: { application_id: string; interview_types: InterviewType[] }) =>
    request<MockInterviewSessionSummary>("/mock-interviews/sessions", { method: "POST", body }),
  getSession: (id: string) => request<MockInterviewSessionDetail>(`/mock-interviews/sessions/${id}`),
  opening: (id: string) =>
    request<{ interviewer_message: MockInterviewTurnResult["interviewer_message"]; should_end: boolean; audio_base64: string; audio_mime: string }>(
      `/mock-interviews/sessions/${id}/opening`,
      { method: "POST", query: { include_audio: false } },
    ),
  turn: (id: string, content: string, clientTurnId?: string) =>
    request<MockInterviewTurnResult>(`/mock-interviews/sessions/${id}/turns`, {
      method: "POST",
      body: { content, client_turn_id: clientTurnId },
      query: { include_audio: false },
    }),
  messageTts: (sessionId: string, messageId: string) =>
    request<{ audio_base64: string; audio_mime: string }>(
      `/mock-interviews/sessions/${sessionId}/messages/${messageId}/tts`,
      { method: "POST", body: {} },
    ),
  getFeedbackJob: (jobId: string) => request<MockInterviewFeedbackJob>(`/mock-interviews/feedback-jobs/${jobId}`),
  complete: (id: string, body: { presentation_frames?: string[] } = {}) =>
    finishMockInterviewAction(`/mock-interviews/sessions/${id}/complete`, id, body),
  regenerateFeedback: (id: string, body: { presentation_frames?: string[] } = {}) =>
    finishMockInterviewAction(`/mock-interviews/sessions/${id}/regenerate-feedback`, id, body),
  transcribe: (file: Blob, filename = "audio.webm") => {
    const form = new FormData();
    form.append("file", file, filename);
    return request<{ text: string }>("/mock-interviews/transcribe", { method: "POST", form });
  },
};

export const jobs = {
  list: (query: { q?: string; work_setting?: string; page?: number; page_size?: number }) =>
    request<Page<JobWithApplication>>("/jobs", { query }),
  catalogue: (query: { q?: string; city?: string; skill?: string; page?: number; page_size?: number }) =>
    request<{ items: CatalogueJob[]; total: number }>("/jobs/catalogue", { query }),
  catalogueJob: (id: string) => request<CatalogueJob>(`/jobs/catalogue/${id}`),
  search: (query: { q?: string; location?: string; sources?: string; skill?: string; work_setting?: string; page?: number; page_size?: number }) =>
    request<{ items: (CatalogueJob & { match_score?: number | null })[]; total: number; sources: string[]; filters: Record<string, unknown> }>(
      "/jobs/search",
      { query },
    ),
  /** The jobs that fit what the signed-in candidate asked for, best match first. */
  forYou: (query: { q?: string; verdict?: string; source?: string; application?: string; min_score?: number; sort?: string; page?: number; page_size?: number }) =>
    request<import("../types").PipelineJobPage>("/jobs/for-you", { query }),
  forYouJob: (id: string) => request<import("../types").PipelineJobDetail>(`/jobs/for-you/${id}`),
  dismiss: (id: string, reason = "") =>
    request<{ id: string; removed: boolean }>(`/jobs/for-you/${id}/dismiss`, { method: "POST", body: { reason } }),
  restore: (id: string) =>
    request<{ id: string; removed: boolean }>(`/jobs/for-you/${id}/restore`, { method: "POST" }),
};

export interface CatalogueJob {
  id: string;
  title: string;
  company: string;
  city?: string;
  location?: string;
  description?: string;
  employment_type?: string;
  work_setting?: string;
  experience_min?: number | null;
  experience_max?: number | null;
  required_skills?: string[];
  preferred_skills?: string[];
  education?: string;
  verification_status?: string;
  platform?: string;
  job_url?: string;
}

export const dashboard = {
  stats: () => request<DashboardStats>("/dashboard/stats"),
  usage: () => request<Usage>("/usage"),
};

/** Job-site logins. The password is write-only: no response ever contains it. */
export const jobLogins = {
  list: () => request<{ items: import("../types").JobSiteLogin[] }>("/job-logins").then((d) => d.items),
  save: (body: { site_key: string; site_name?: string; username: string; password: string }) =>
    request<{ items: import("../types").JobSiteLogin[] }>("/job-logins", { method: "PUT", body }).then((d) => d.items),
  remove: (siteKey: string) =>
    request<{ items: import("../types").JobSiteLogin[] }>(`/job-logins/${encodeURIComponent(siteKey)}`, { method: "DELETE" }).then((d) => d.items),
  profileCompletions: () =>
    request<{
      items: Array<{
        site_key: string; status: string; percent: number;
        missing_sections: string[]; filled_sections: string[]; vaulted?: boolean; last_error?: string;
      }>;
      apply_gate_percent: number;
    }>("/job-logins/profile-completions"),
  profileFill: (siteKey: string) =>
    request<{
      site_key: string; status: string; percent: number;
      missing_sections: string[]; filled_sections: string[]; last_error?: string;
    }>(`/job-logins/${encodeURIComponent(siteKey)}/profile-fill`, { method: "POST" }),
};

export const jobBrief = {
  get: () => request<import("../types").JobJourney>("/job-brief"),
  agent: () => request<{ agents: { name: string }[]; agent_assigned: boolean }>("/job-brief/agent"),
  sources: () => request<{ items: import("../types").JobSourceChoice[] }>("/job-brief/sources").then((d) => d.items),
  confirmQuestions: (leaveUnanswered = false) =>
    request<import("../types").JobJourney>("/job-brief/questions/confirm", {
      method: "POST",
      body: { leave_unanswered: leaveUnanswered },
    }),
  save: (body: import("../types").JobBriefInput) =>
    request<import("../types").JobJourney>("/job-brief", { method: "PUT", body }),
  suggest: () =>
    request<{ suggestion: Partial<import("../types").JobBriefInput>; source: "ai" | "profile"; note: string }>(
      "/job-brief/suggest", { method: "POST" }),
  submit: () => request<import("../types").JobJourney>("/job-brief/submit", { method: "POST" }),
  setAutoApply: (body: { enabled: boolean; consent?: string; min_score?: number; daily_cap?: number }) =>
    request<import("../types").JobJourney>("/job-brief/auto-apply", { method: "PUT", body }),
};

export const support = {
  thread: () => request<{ thread: SupportThread; messages: SupportMessage[]; agents?: { name: string }[] }>("/support/thread"),
  send: (body: string, opts?: { secret?: boolean }) =>
    request<{ message: SupportMessage }>("/support/messages", {
      method: "POST",
      body: { body, secret: Boolean(opts?.secret) },
    }),
  requestLiveInterview: () => request<{ thread: SupportThread; messages: SupportMessage[] }>("/support/live-interview-request", { method: "POST" }),
  answerRequest: (messageId: string, answers: { key: string; answer: string }[]) =>
    request<{ messages: SupportMessage[] }>(`/support/answer-requests/${messageId}`, { method: "POST", body: { answers } }),
};

export const meApi = {
  availability: () => request<{ away: boolean; away_changed_at?: string | null }>("/me/availability"),
  setAvailability: (away: boolean) =>
    request<{ away: boolean; away_changed_at?: string | null }>("/me/availability", { method: "PATCH", body: { away } }),
};

export type InstituteChatInboxItem = {
  thread: SupportThread & { candidate_user_id?: string; institute_id?: string; last_message_at?: string | null };
  candidate: {
    id: string;
    email: string;
    name: string;
    assignment_id?: string | null;
    assignment_status?: string | null;
  };
  last_message: SupportMessage | null;
};

export type InstituteOpsInboxItem = {
  thread: SupportThread & { channel?: string; institute_id?: string; institute_name?: string };
  institute: { id: string; name: string; email: string };
  last_message: SupportMessage | null;
  awaiting_reply?: boolean;
};

export const instituteChat = {
  thread: () =>
    request<{
      thread: SupportThread | null;
      messages: SupportMessage[];
      institute: { id: string; name: string } | null;
    }>("/institute-chat/thread"),
  send: (body: string, opts?: { secret?: boolean }) =>
    request<{ message: SupportMessage }>("/institute-chat/messages", {
      method: "POST",
      body: { body, secret: Boolean(opts?.secret) },
    }),
  inbox: () =>
    request<{ items: InstituteChatInboxItem[] }>("/institute/chat/inbox").then((d) => d.items),
  unreadCount: () =>
    request<{ count: number }>("/institute/chat/unread-count").then((d) => Number(d.count || 0)),
  staffThread: (candidateId: string) =>
    request<{ thread: SupportThread; messages: SupportMessage[] }>(`/institute/chat/students/${candidateId}`),
  staffSend: (candidateId: string, body: string, opts?: { secret?: boolean }) =>
    request<{ message: SupportMessage }>(`/institute/chat/students/${candidateId}`, {
      method: "POST",
      body: { body, secret: Boolean(opts?.secret) },
    }),
  opsThread: (channel: "admin" | "agent") =>
    request<{ thread: SupportThread; messages: SupportMessage[] }>(`/institute/chat/ops/${channel}`),
  opsSend: (channel: "admin" | "agent", body: string) =>
    request<{ message: SupportMessage }>(`/institute/chat/ops/${channel}`, {
      method: "POST",
      body: { body },
    }),
};

export const liveInterviews = {
  list: () => request<{ sessions: LiveInterviewSession[] }>("/live-interviews").then((d) => d.sessions),
  get: (id: string) => request<LiveInterviewSession>(`/live-interviews/${id}`),
  applications: () => request<{ applications: { id: string; title: string; company: string }[] }>("/live-interviews/applications").then((d) => d.applications),
  attach: (id: string, applicationId: string) => request<LiveInterviewSession>(`/live-interviews/${id}/application`, { method: "PUT", body: { application_id: applicationId } }),
  regenerate: (id: string) => request<LiveInterviewSession>(`/live-interviews/${id}/regenerate`, { method: "POST" }),
};

export const notifications = {
  list: (query: { unread_only?: boolean; page?: number; page_size?: number } = {}) =>
    request<Page<Notification> & { unread_count: number }>("/notifications", { query }),
  read: (id: string) => request<Notification>(`/notifications/${id}/read`, { method: "POST" }),
  readAll: () => request<{ marked: number }>("/notifications/read-all", { method: "POST" }),
  preferences: () => request<import("../types").NotificationPreferences>("/notifications/preferences"),
  updatePreferences: (body: { types: Record<string, { email: boolean }> }) =>
    request<import("../types").NotificationPreferences>("/notifications/preferences", { method: "PATCH", body }),
};

export const automation = {
  overview: () => request<AutomationOverview>("/automation"),
  getRun: (id: string) => request<AutomationRun>(`/automation/${id}`),
  start: (body: {
    dry_run: boolean;
    resume_mode: import("../types").ResumeRunMode;
    sources: Array<"linkedin" | "naukri">;
    switch_after?: number;
  }) => request<AutomationRun>("/automation/start", { method: "POST", body }),
  profileSyncReadiness: () => request<{ ready: boolean; problems: string[] }>("/automation/profile-sync/readiness"),
  profileSyncStart: (body: { dry_run?: boolean; include_photo?: boolean; sections?: string[]; overwrite_sections?: string[] }) =>
    request<AutomationRun>("/automation/profile-sync/start", { method: "POST", body }),
  pause: (id: string) => request<AutomationRun>(`/automation/${id}/pause`, { method: "POST" }),
  resume: (id: string) => request<AutomationRun>(`/automation/${id}/resume`, { method: "POST" }),
  stop: (id: string) => request<AutomationRun>(`/automation/${id}/stop`, { method: "POST" }),
  logs: (id: string, after: number) =>
    request<{ items: RunLogLine[]; next_after: number }>(`/automation/${id}/logs`, { query: { after } }),
  devices: () => request<{ devices: AgentDevice[] }>("/automation/devices").then((d) => d.devices),
  desktopAgentDownloadUrl: (format: "exe" | "zip" = "exe") => {
    const direct = import.meta.env.VITE_AGENT_DOWNLOAD_URL;
    if (direct && format === "exe") return direct;
    const base = buildUrl("/automation/desktop-agent/download");
    return format === "zip" ? `${base}?format=zip` : base;
  },
  /** Session-cookie download; surfaces API errors instead of saving JSON as a file. */
  downloadDesktopAgent: (format: "exe" | "zip" = "exe") => {
    const direct = import.meta.env.VITE_AGENT_DOWNLOAD_URL;
    if (direct && format === "exe") {
      window.location.assign(direct);
      return Promise.resolve();
    }
    return downloadBinary("/automation/desktop-agent/download", {
      query: format === "zip" ? { format: "zip" } : undefined,
      fallbackFilename: format === "zip" ? "ApplyXAI-Desktop-Windows.zip" : "ApplyXAI-Desktop-Setup.exe",
      timeoutMs: 300_000,
    });
  },
  desktopAgentInfo: () => request<DesktopAgentInfo>("/automation/desktop-agent/info"),
  androidAppInfo: () =>
    request<{ available: boolean; filename: string | null; size_bytes: number | null }>("/automation/android-app/info"),
  downloadAndroidApp: () => {
    const direct = import.meta.env.VITE_ANDROID_APP_URL;
    if (direct) {
      window.location.assign(direct);
      return Promise.resolve();
    }
    return downloadBinary("/automation/android-app/download", {
      fallbackFilename: "ApplyXAI.apk",
      timeoutMs: 300_000,
    });
  },
  pairingCode: () => request<{ code: string; expires_at: string }>("/automation/devices/pairing-code", { method: "POST" }),
  approveConnect: (sessionId: string) =>
    request<{ ok: boolean; device_name?: string }>("/automation/devices/connect/approve", {
      method: "POST",
      body: { session_id: sessionId },
    }),
  removeDevice: (id: string) => request(`/automation/devices/${id}`, { method: "DELETE" }),
};

export const plans = {
  list: () => request<{ plans: Plan[] }>("/plans").then((d) => d.plans),
};

export const billing = {
  overview: () => request<BillingOverview>("/billing"),
  payments: (query: Paged & { status?: string }) => request<Page<PaymentRecord>>("/billing/payments", { query }),
  checkout: (plan: string) => request<CheckoutResult>("/billing/checkout", { method: "POST", body: { plan } }),
  confirm: (body: { payment_id: string; subscription_id: string; signature: string }) =>
    request<{ subscription: Subscription }>("/billing/confirm", { method: "POST", body }),
  cancel: () => request<{ subscription: Subscription }>("/billing/cancel", { method: "POST" }),
  invoices: (query?: Paged) => request<Page<TaxInvoiceRecord>>("/billing/invoices", { query }),
  invoicePdfUrl: (id: string) => buildUrl(`/billing/invoices/${id}/pdf`),
};

type Paged = { page?: number; page_size?: number };

export const site = {
  public: () => request<PublicSite>("/site/public"),
  topCompanies: () =>
    request<{ name: string; logo_url: string; website: string }[]>("/site/top-companies"),
  campus: () => request<CampusPublic>("/site/campus"),
  campusEnquiryMarket: (q: string) =>
    request<import("../types").InstituteEnquiryMarket>("/site/campus/enquiry-market", { query: { q } }),
  campusContact: (body: {
    name: string;
    email: string;
    phone?: string;
    subject?: string;
    message: string;
  }) =>
    request<import("../types").InstituteContactRequest>("/site/campus/contact", {
      method: "POST",
      body,
    }),
  campusLoginBrand: (email: string) =>
    request<{ brand: CampusLoginBrand | null }>("/site/campus-login-brand", {
      query: { email },
    }).then((d) => d.brand),
  edgeInfo: () =>
    request<{
      edge_ipv4: string;
      edge_ipv6: string;
      platform_zone: string;
      wildcard_edge_ready: boolean;
      cname_target: string;
    }>("/site/edge-info"),
  subdomainAvailable: (label: string) =>
    request<{ available: boolean; label: string; hostname: string; reason: string }>(
      "/site/subdomain-available",
      { query: { label } },
    ),
};

export const admin = {
  analytics: () => request<AdminAnalytics>("/admin/analytics"),
  users: (query: Paged & { q?: string; status?: string; plan?: string; kind?: "team" | "candidates" }) =>
    request<Page<AdminUser>>("/admin/users", { query }),
  createUser: (body: {
    email: string;
    password: string;
    first_name?: string;
    last_name?: string;
    is_admin?: boolean;
    is_verified?: boolean;
  }) => request<AdminUserDetail>("/admin/users", { method: "POST", body }),
  user: (id: string) => request<AdminUserDetail>(`/admin/users/${id}`),
  userLiveInterview: (id: string, sessionId: string) =>
    request<{ user: { id: string; email: string; name: string }; session: LiveInterviewSession }>(
      `/admin/users/${id}/live-interviews/${sessionId}`),
  updateUser: (id: string, body: {
    email?: string;
    first_name?: string;
    last_name?: string;
    is_active?: boolean;
    is_admin?: boolean;
    is_verified?: boolean;
  }) => request<AdminUserDetail>(`/admin/users/${id}`, { method: "PATCH", body }),
  deleteUser: (id: string) => request<{ ok: true }>(`/admin/users/${id}`, { method: "DELETE" }),
  userPassword: (id: string, password: string) =>
    request<AdminUserDetail>(`/admin/users/${id}/password`, { method: "POST", body: { password } }),
  grantPlan: (id: string, body: { plan: string; months: number; note: string }) =>
    request<AdminUserDetail>(`/admin/users/${id}/grant-plan`, { method: "POST", body }),
  revokePlan: (id: string) => request<AdminUserDetail>(`/admin/users/${id}/revoke-plan`, { method: "POST" }),
  subscriptions: (query: Paged & { status?: SubscriptionStatus | ""; plan?: string }) =>
    request<Page<AdminSubscription>>("/admin/subscriptions", { query }),
  payments: (query: Paged & { status?: string; q?: string }) =>
    request<Page<AdminPayment>>("/admin/payments", { query }),
  runs: (query: Paged & { status?: string }) => request<Page<AdminRun>>("/admin/automation-jobs", { query }),
  stopRun: (id: string) => request<AutomationRun>(`/admin/automation-jobs/${id}/stop`, { method: "POST" }),
  applications: (query: Paged & { status?: ApplicationStatus | ""; q?: string }) =>
    request<Page<AdminApplication>>("/admin/applications", { query }),
  jobs: (query: Paged & { q?: string; source?: string; verdict?: string; listing?: string; sort?: string }) =>
    request<import("../types").AdminJobPage>("/admin/jobs", { query, timeoutMs: 60_000 }),
  job: (id: string) => request<import("../types").AdminJobDetail>(`/admin/jobs/${id}`),
  removeJob: (id: string, reason = "") => request<{ id: string; listing_status: string }>(`/admin/jobs/${id}/remove`, { method: "POST", body: { reason } }),
  restoreJob: (id: string) => request<{ id: string; listing_status: string }>(`/admin/jobs/${id}/restore`, { method: "POST", body: {} }),
  exportUrl: (kind: "jobs" | "companies" | "outreach/leads" | "outreach/sends", query: Record<string, string | undefined> = {}) =>
    buildUrl(`/admin/export/${kind}`, query),
  refundPayment: (id: string, body: { amount_cents?: number; reason: string; record_only?: boolean }) =>
    request<AdminPayment>(`/admin/payments/${id}/refund`, { method: "POST", body }),
  editCompany: (name: string, body: {
    company_name?: string;
    website?: string;
    location?: string;
    industry?: string;
    about?: string;
    logo_url?: string;
    intelligence?: import("../types").CompanyIntelligence;
  }) =>
    request<{
      company: string;
      website: string;
      location: string;
      industry: string;
      about: string;
      logo_url?: string;
      intelligence?: import("../types").CompanyIntelligence;
    }>("/admin/companies/detail", { method: "PUT", query: { name }, body }),
  mergeCompanies: (body: { source: string; target: string }) =>
    request<{ company: string; jobs_moved: number; search_filters_updated: number }>("/admin/companies/merge", { method: "POST", body }),
  deleteCompany: (name: string, confirm_name: string) =>
    request<{
      company: string;
      jobs_deleted: number;
      source_deleted: boolean;
      source_key: string;
      search_filters_updated: number;
      portals_removed: number;
      profile_deleted: boolean;
    }>("/admin/companies/delete", { method: "POST", query: { name }, body: { confirm_name }, timeoutMs: 120_000 }),
  entitlements: (query: Paged & { status?: string; q?: string }) =>
    request<Page<import("../types").AdminEntitlement>>("/admin/entitlements", { query }),
  grantEntitlement: (body: { user_id: string; sku: string; ends_at?: string; note?: string }) =>
    request<import("../types").AdminEntitlement>("/admin/entitlements", { method: "POST", body }),
  revokeEntitlement: (id: string, reason = "") =>
    request<import("../types").AdminEntitlement>(`/admin/entitlements/${id}/revoke`, { method: "POST", body: { reason } }),
  verifyJob: (id: string) => request<import("../types").AdminJobDetail>(`/admin/jobs/${id}/verify`, { method: "POST" }),
  companies: (query: Paged & {
    q?: string;
    sort?: string;
    filter?: "" | "applied" | "search" | "jobs" | "ai_genuine" | "ai_doubt" | "ai_scam" | "ai_unchecked";
    status?: "pending" | "approved";
  }) =>
    request<Page<AdminCompany> & {
      counts?: { all: number; approved: number; pending: number };
    }>("/admin/companies", { query, timeoutMs: 60_000 }),
  company: (name: string) => request<AdminCompanyDetail>("/admin/companies/detail", { query: { name } }),
  addCompanyJobSource: (name: string) =>
    request<AdminCompanyDetail>("/admin/companies/job-source", { method: "POST", query: { name } }),
  importCompanies: (opts?: { signal?: AbortSignal }) =>
    request<{
      found: number;
      created: number;
      already_listed: number;
      with_website: number;
      logos_filled?: number;
      ai_queued?: number;
      enrich_queued?: number;
      message?: string;
      from_jobs?: { found: number; created: number };
      from_sources?: Record<string, number>;
    }>("/admin/companies/import", { method: "POST", timeoutMs: 300_000, signal: opts?.signal }),
  startCompanyMapsScrape: (body: {
    industry: string;
    city: string;
    country: string;
    state?: string;
    limit: 100 | 500 | 1000 | 5000;
    public_listing_attestation: boolean;
  }) =>
    request<import("../types").CompanyMapsScrapeJob>("/admin/companies/maps-scrape-jobs", {
      method: "POST",
      body,
      timeoutMs: 60_000,
    }),
  companyMapsScrapes: (query: Paged = {}) =>
    request<Page<import("../types").CompanyMapsScrapeJob>>("/admin/companies/maps-scrape-jobs", { query }),
  companyMapsScrape: (id: string) =>
    request<import("../types").CompanyMapsScrapeJob>(`/admin/companies/maps-scrape-jobs/${id}`),
  cancelCompanyMapsScrape: (id: string) =>
    request<import("../types").CompanyMapsScrapeJob>(`/admin/companies/maps-scrape-jobs/${id}/cancel`, {
      method: "POST",
    }),
  importCompanyLogos: (force = false) =>
    request<{ scanned: number; filled: number; skipped: number; missing: number; message: string }>(
      "/admin/companies/import-logos",
      { method: "POST", query: { force }, timeoutMs: 120_000 },
    ),
  runCompanyAiCheck: (query: {
    q?: string;
    filter?: "" | "applied" | "search" | "jobs" | "ai_genuine" | "ai_doubt" | "ai_scam" | "ai_unchecked";
    limit?: number;
    force?: boolean;
  } = {}) =>
    request<{ reviewed: number; jobs_updated: number; candidates: number; pending: number; queued?: number; message: string }>(
      "/admin/companies/ai-check",
      { method: "POST", query },
    ),
  runCompanyAiCheckOne: (name: string, force = false) =>
    request<{
      reviewed: number;
      jobs_updated: number;
      company: string;
      ai: import("../types").CompanyAiReview | null;
      message: string;
      detail: AdminCompanyDetail;
    }>("/admin/companies/ai-check", { method: "POST", query: { name, force } }),
  enrichCompany: (name: string, body?: { website?: string }) =>
    request<AdminCompanyDetail>("/admin/companies/enrich", { method: "POST", query: { name }, body: body || {} }),
  enrichCompaniesBulk: (query: {
    q?: string;
    filter?: "" | "applied" | "search" | "jobs" | "ai_genuine" | "ai_doubt" | "ai_scam" | "ai_unchecked";
    status?: "pending" | "approved";
    limit?: number;
    force?: boolean;
  } = {}) =>
    request<{
      queued: number;
      skipped_ready: number;
      skipped_running: number;
      skipped_no_website?: number;
      candidates: number;
      scanned: number;
      companies: string[];
      background?: boolean;
      status?: string;
      message: string;
    }>("/admin/companies/enrich-bulk", { method: "POST", query, timeoutMs: 60_000 }),
  enrichCompaniesBulkStatus: () =>
    request<{
      active: boolean;
      status: "idle" | "queuing" | "running" | "completed" | "failed";
      total: number;
      queued: number;
      running: number;
      done: number;
      failed: number;
      skipped_ready: number;
      skipped_running: number;
      skipped_no_website: number;
      message: string;
      started_at: string | null;
      finished_at: string | null;
      percent: number;
    }>("/admin/companies/enrich-bulk/status"),
  maintainPendingCompanies: (body?: {
    purge_incomplete?: boolean;
    enrich?: boolean;
    enrich_limit?: number;
    force_enrich?: boolean;
  }) =>
    request<{
      scanned: number;
      backfilled_websites: number;
      purged: number;
      purged_samples: string[];
      enrich_candidates: number;
      enrich_queued: number;
      enrich_skipped_ready: number;
      enrich_skipped_running: number;
      enrich_companies: string[];
      message: string;
    }>("/admin/companies/pending-maintain", {
      method: "POST",
      body: body || { purge_incomplete: true, enrich: true, enrich_limit: 500 },
      timeoutMs: 300_000,
    }),
  logs: (query: Paged & { level: LogLevel[]; q?: string }) => request<Page<AdminLogLine>>("/admin/logs", { query }),
  audit: (query: Paged) => request<Page<AdminAuditEntry>>("/admin/audit-log", { query }),
  workers: () => request<AdminWorkers>("/admin/workers"),
  settings: () => request<AdminPlatformSettings>("/admin/settings"),
  updateCms: (body: PlatformCms) => request<{ cms: PlatformCms }>("/admin/settings/cms", { method: "PUT", body }),
  updateSmtp: (body: {
    enabled: boolean; host: string; port: number; username: string; password: string; from_address: string;
  }) => request<{ smtp: AdminPlatformSettings["smtp"] }>("/admin/settings/smtp", { method: "PUT", body }),
  updateAuthEmail: (body: AdminPlatformSettings["auth_email"]) =>
    request<{ auth_email: AdminPlatformSettings["auth_email"] }>("/admin/settings/auth-email", { method: "PUT", body }),
  updateNotifications: (body: { types: Record<string, { email: boolean }> }) =>
    request<{ notifications: AdminPlatformSettings["notifications"] }>("/admin/settings/notifications", { method: "PUT", body }),
  updateEmailTemplates: (body: EmailTemplates) =>
    request<{ email_templates: EmailTemplates }>("/admin/settings/email-templates", { method: "PUT", body }),
  testEmailTemplate: (body: { kind: string; to?: string }) =>
    request<TestEmailResult>("/admin/email/test-template", { method: "POST", body }),
  broadcastNotifications: (body: { title: string; body: string; link?: string; user_ids: string[] }) =>
    request<{ sent: number }>("/admin/notifications/broadcast", { method: "POST", body }),
  updateAi: (body: {
    enabled: boolean;
    primary_provider?: string;
    failover_order?: string[];
    providers?: Record<
      string,
      {
        enabled: boolean;
        api_key?: string;
        base_url?: string;
        models?: { fast: string; strong: string; embedding: string };
        workforce_models?: {
          default?: string;
          planning?: string;
          conversation?: string;
          documents?: string;
          classification?: string;
          semantic_qc?: string;
        };
      }
    >;
    provider?: string;
    base_url?: string;
    api_key?: string;
    models?: { fast: string; strong: string; embedding: string };
    workforce_models?: {
      default?: string;
      planning?: string;
      conversation?: string;
      documents?: string;
      classification?: string;
      semantic_qc?: string;
    };
    features: {
      applications: boolean;
      resume: boolean;
      mock_interview?: boolean;
      profile_sync?: boolean;
      outreach?: boolean;
    };
    mock_interview_presenter?: MockInterviewPresenterSettings;
    elevenlabs_api_key?: string;
    mock_interview_voice?: {
      provider: "elevenlabs" | "openai";
      elevenlabs_agent_id: string;
      elevenlabs_model_id: string;
    };
  }) => request<{ ai: AdminPlatformSettings["ai"] }>("/admin/settings/ai", { method: "PUT", body }),
  testAi: () => request<{ ok: boolean; reply: string }>("/admin/settings/ai/test", { method: "POST" }),
  testElevenLabs: (body?: { elevenlabs_api_key?: string }) =>
    request<{ ok: boolean; message: string; tier?: string }>("/admin/settings/ai/test-elevenlabs", {
      method: "POST",
      body: body ?? {},
    }),
  updatePayments: (body: {
    provider: "null" | "razorpay" | "stripe";
    key_id: string;
    key_secret?: string;
    webhook_secret?: string;
  }) => request<{ payments: AdminPlatformSettings["payments"] }>("/admin/settings/payments", { method: "PUT", body }),
  updateGst: (body: GstPlatformSettings) =>
    request<{ gst: GstPlatformSettings }>("/admin/settings/gst", { method: "PUT", body }),
  gstPreview: (query: { base_cents: number; buyer_state_code?: string }) =>
    request<GstPreviewTotals>("/admin/settings/gst/preview", { query }),
  taxInvoices: (query: Paged) => request<Page<TaxInvoiceRecord>>("/admin/billing/tax-invoices", { query }),
  testPayments: () =>
    request<{ ok: boolean; mode: string; test_checkout_hint?: string; message?: string }>(
      "/admin/settings/payments/test",
      { method: "POST" },
    ),
  syncRazorpayPlans: () =>
    request<{ created: { code: string; provider_plan_id: string }[] }>("/admin/settings/payments/sync-plans", { method: "POST" }),
  updateJobSources: (body: { linkedin: boolean; naukri: boolean }) =>
    request<{ job_sources: NonNullable<AdminPlatformSettings["job_sources"]> }>("/admin/settings/job-sources", { method: "PUT", body }),
  portals: () => request<{ items: import("../types").EmployerPortal[] }>("/admin/portals").then((d) => d.items),
  pendingPortals: () => request<{ items: import("../types").EmployerPortal[] }>("/admin/portals/pending").then((d) => d.items),
  approvePortal: (id: string, body: { permission_basis: string; terms_reference: string; review_due_at: string; account_policy?: string }) =>
    request<import("../types").EmployerPortal>(`/admin/portals/${id}/approve`, { method: "POST", body }),
  rejectPortal: (id: string, body: { reason: string }) =>
    request<import("../types").EmployerPortal>(`/admin/portals/${id}/reject`, { method: "POST", body }),
  trustList: () => request<{ items: import("../types").CompanyTrust[] }>("/admin/portals/trust").then((d) => d.items),
  manualPortal: (id: string, body: { reason: string }) =>
    request<import("../types").EmployerPortal>(`/admin/portals/${id}/manual`, { method: "POST", body }),
  suspendPortal: (id: string, body: { reason: string }) =>
    request<import("../types").EmployerPortal>(`/admin/portals/${id}/suspend`, { method: "POST", body }),
  reviewTrust: (id: string, body: { reason: string }) =>
    request<{ id: string; verdict: string; company_key: string }>(`/admin/portals/trust/${id}/review`, { method: "POST", body }),
  breakerStatus: (host = "general") => request<{ open: boolean; host: string; [k: string]: unknown }>(`/admin/portals/breaker?host=${encodeURIComponent(host)}`),
  resetBreaker: (host: string) => request<{ host: string; reset: boolean }>("/admin/portals/breaker/reset", { method: "POST", body: { host } }),
  jobSourcesView: () => request<{ items: any[]; health: any }>("/admin/portals/job-sources/view"),
  telegramView: () =>
    request<{
      configured: boolean;
      allowlist: string[];
      token_present: boolean;
      telegram_job_discovery_enabled?: boolean;
      discovery_master_enabled?: boolean;
      sources?: Array<{
        key: string;
        name?: string;
        channel?: string;
        crawl_tier?: string;
        enabled?: boolean;
        authorization_status?: string;
      }>;
    }>("/admin/portals/telegram"),
  platformAccounts: () => request<{ items: any[] }>("/admin/portals/platform-accounts"),
  createPlatformAccount: (body: { platform: string; username: string; password?: string; notes?: string; is_active?: boolean }) =>
    request<{ id: string; platform: string; username: string; is_active: boolean; last_used_at: string | null; has_password?: boolean }>(
      "/admin/portals/platform-accounts",
      { method: "POST", body },
    ),
  updatePlatformAccount: (
    id: string,
    body: { platform?: string; username?: string; password?: string; notes?: string; is_active?: boolean },
  ) =>
    request<{ id: string; platform: string; username: string; is_active: boolean; last_used_at: string | null; has_password?: boolean }>(
      `/admin/portals/platform-accounts/${id}`,
      { method: "PATCH", body },
    ),
  deactivatePlatformAccount: (id: string) =>
    request<{ id: string; platform: string; username: string; is_active: boolean; last_used_at: string | null; has_password?: boolean }>(
      `/admin/portals/platform-accounts/${id}/deactivate`,
      { method: "POST" },
    ),
  globalTasks: () => request<{ items: any[] }>("/admin/portals/tasks/global"),
  mailLog: () => request<{ items: any[] }>("/admin/portals/mail-log"),
  destinationsView: () => request<{ items: any[] }>("/admin/portals/destinations"),
  gmailStatus: () => request<{ configured: boolean; address: string }>("/gmail"),
  storeGmail: (body: { address: string; app_password: string }) => request<{ configured: boolean; address: string }>("/gmail", { method: "POST", body }),
  updateCaptcha: (body: {
    enabled?: boolean;
    provider?: "twocaptcha" | "capsolver";
    api_key?: string;
  }) => request<{ captcha: NonNullable<AdminPlatformSettings["captcha"]> }>("/admin/settings/captcha", { method: "PUT", body }),
  updateOutreach: (body: {
    firecrawl_api_key?: string;
    campaign?: Partial<OutreachCampaignSettings>;
    whatsapp_provider?: "bridge" | "cloud";
  }) =>
    request<{ outreach: NonNullable<AdminPlatformSettings["outreach"]> }>("/admin/settings/outreach", { method: "PUT", body }),
  testOutreach: (body?: { firecrawl_api_key?: string }) =>
    request<{ ok: boolean; message: string; remaining_credits?: number; plan_credits?: number }>(
      "/admin/settings/outreach/test",
      { method: "POST", body: body ?? {} },
    ),
  updateLiveInterview: (body: { enabled: boolean; display_name: string; price_cents: number }) =>
    request<{ live_interview: NonNullable<AdminPlatformSettings["live_interview"]> }>("/admin/settings/live-interview", { method: "PUT", body }),
  liveInterviews: () => request<{ sessions: LiveInterviewSession[] }>("/admin/live-interviews").then((d) => d.sessions),
  supportThreads: () => request<{ threads: SupportThread[] }>("/admin/support/threads").then((d) => d.threads),
  supportThread: (id: string) => request<{ thread: SupportThread; messages: SupportMessage[] }>(`/admin/support/threads/${id}`),
  supportReply: (id: string, body: string) =>
    request<{ message: SupportMessage }>(`/admin/support/threads/${id}/messages`, { method: "POST", body: { body } }),
  instituteOpsInbox: () =>
    request<{ items: InstituteOpsInboxItem[] }>("/admin/institute-ops/inbox").then((d) => d.items),
  instituteOpsThread: (instituteId: string) =>
    request<{ thread: SupportThread; messages: SupportMessage[] }>(`/admin/institute-ops/${instituteId}`),
  instituteOpsReply: (instituteId: string, body: string) =>
    request<{ message: SupportMessage }>(`/admin/institute-ops/${instituteId}`, { method: "POST", body: { body } }),
  email: () => request<AdminEmailStatus>("/admin/email"),
  testEmail: (to: string) => request<TestEmailResult>("/admin/email/test", { method: "POST", body: { to: to || null } }),
  emailPreview: (body: { subject: string; body: string; html: string }) =>
    request<{ html: string; text: string }>("/admin/email/preview", { method: "POST", body }),
  verifyEmail: (id: string) => request<AdminUserDetail>(`/admin/users/${id}/verify-email`, { method: "POST" }),
  resendVerification: (id: string) =>
    request<AdminUserDetail>(`/admin/users/${id}/resend-verification`, { method: "POST" }),
  plans: () => request<{ plans: AdminPlan[] }>("/admin/plans").then((d) => d.plans),
  createPlan: (body: import("../types").PlanCreate) => request<AdminPlan>("/admin/plans", { method: "POST", body }),
  updatePlan: (code: string, body: PlanUpdate) => request<AdminPlan>(`/admin/plans/${code}`, { method: "PUT", body }),
  deletePlan: (code: string) => request<{ deleted: string }>(`/admin/plans/${code}`, { method: "DELETE" }),
  institutes: (query: Paged & { q?: string; status?: string }) => request<Page<Institute>>("/admin/institutes", { query }),
  createInstitute: (body: {
    name: string; email: string; password: string; contact_name?: string; phone?: string; approve?: boolean;
  }) => request<Institute>("/admin/institutes", { method: "POST", body }),
  institute: (id: string) => request<AdminInstituteDetail>("/admin/institutes/" + id),
  updateInstitute: (id: string, body: { name: string; contact_name?: string; phone?: string }) =>
    request<Institute>(`/admin/institutes/${id}`, { method: "PUT", body }),
  setInstituteStatus: (id: string, status: string) =>
    request<Institute>(`/admin/institutes/${id}/status`, { method: "POST", body: { status } }),
  institutePassword: (id: string, password: string) =>
    request<{ ok: true }>(`/admin/institutes/${id}/password`, { method: "POST", body: { password } }),
  instituteLoginAs: (id: string) => request<{ user: User }>(`/admin/institutes/${id}/login-as`, { method: "POST" }),
  grantInstituteSaas: (id: string, body: { plan: string; months?: number; note?: string }) =>
    request<{ subscription: Subscription | null; plan?: string }>(`/admin/institutes/${id}/grant-saas`, {
      method: "POST",
      body: { plan: body.plan, months: body.months ?? 12, note: body.note || "" },
    }),
  instituteDomains: (id: string, query: Paged = {}) =>
    request<Page<InstituteDomain>>(`/admin/institutes/${id}/domains`, { query }),
  registerInstituteDomain: (id: string, body: { hostname: string; domain_type: InstituteDomainType }) =>
    request<InstituteDomain>(`/admin/institutes/${id}/domains`, { method: "POST", body }),
  instituteDomainChallenge: (id: string, domainId: string) =>
    request<DomainChallenge>(`/admin/institutes/${id}/domains/${domainId}/challenge`, { method: "POST" }),
  verifyInstituteDomain: (id: string, domainId: string) =>
    request<InstituteDomain>(`/admin/institutes/${id}/domains/${domainId}/verify`, { method: "POST" }),
  activateInstituteDomain: (id: string, domainId: string) =>
    request<InstituteDomain>(`/admin/institutes/${id}/domains/${domainId}/activate`, { method: "POST" }),
  primaryInstituteDomain: (id: string, domainId: string) =>
    request<InstituteDomain>(`/admin/institutes/${id}/domains/${domainId}/primary`, { method: "POST" }),
  suspendInstituteDomain: (id: string, domainId: string, reason: string) =>
    request<InstituteDomain>(`/admin/institutes/${id}/domains/${domainId}/suspend`, { method: "POST", body: { reason } }),
  reinstateInstituteDomain: (id: string, domainId: string) =>
    request<InstituteDomain>(`/admin/institutes/${id}/domains/${domainId}/reinstate`, { method: "POST" }),
  removeInstituteDomain: (id: string, domainId: string, reason: string) =>
    request<InstituteDomain>(`/admin/institutes/${id}/domains/${domainId}/remove`, { method: "POST", body: { reason } }),
  releaseInstituteDomain: (id: string, domainId: string) =>
    request<InstituteDomain>(`/admin/institutes/${id}/domains/${domainId}/release`, {
      method: "POST", body: { reason: "", waive: false },
    }),
  instituteDomainDnsCheck: (id: string, domainId: string) =>
    request<InstituteDomainDnsCheck>(`/admin/institutes/${id}/domains/${domainId}/dns-check`, { method: "POST" }),
  instituteDomainCertificateIssue: (id: string, domainId: string) =>
    request<InstituteDomainCertificateIssue>(
      `/admin/institutes/${id}/domains/${domainId}/certificate-issue`,
      { method: "POST" },
    ),
  instituteDomainCertificateReview: (id: string, domainId: string) =>
    request<InstituteDomainCertificateReview>(
      `/admin/institutes/${id}/domains/${domainId}/certificate-review`,
      { method: "POST" },
    ),
  edgeWildcardPlan: () => request<EdgeWildcardPlan>("/admin/edge/wildcard-plan"),
  edgeInstallCheck: () => request<EdgeInstallCheck>("/admin/edge/install-check", { method: "POST" }),
  partners: (query: Paged & { q?: string; status?: string }) => request<Page<Partner>>("/admin/partners", { query }),
  createPartner: (body: {
    organization: string;
    email: string;
    password: string;
    contact_name?: string;
    phone?: string;
    approve?: boolean;
    commission_mode?: string;
    commission_bps?: number;
    commission_flat_cents?: number;
  }) => request<Partner>("/admin/partners", { method: "POST", body }),
  partner: (id: string) => request<AdminPartnerDetail>(`/admin/partners/${id}`),
  updatePartner: (id: string, body: {
    organization: string;
    contact_name?: string;
    phone?: string;
    commission_mode: string;
    commission_bps: number;
    commission_flat_cents: number;
    status: string;
    kyc_status: string;
    gstin?: string;
    pan_number?: string;
    payout_account?: string;
    payout_ifsc?: string;
    email?: string | null;
  }) => request<Partner>(`/admin/partners/${id}`, { method: "PUT", body }),
  setPartnerStatus: (id: string, status: string) =>
    request<Partner>(`/admin/partners/${id}/status`, { method: "POST", body: { status } }),
  setPartnerKyc: (id: string, status: string) =>
    request<Partner>(`/admin/partners/${id}/kyc`, { method: "POST", body: { status } }),
  partnerPassword: (id: string, password: string) =>
    request<{ ok: true }>(`/admin/partners/${id}/password`, { method: "POST", body: { password } }),
  partnerLoginAs: (id: string) => request<{ user: User }>(`/admin/partners/${id}/login-as`, { method: "POST" }),
  setCommissionStatus: (id: string, status: string) =>
    request<PartnerCommission>(`/admin/commissions/${id}/status`, { method: "POST", body: { status } }),
  setPayoutStatus: (id: string, status: string, note?: string) =>
    request<PartnerPayout>(`/admin/payouts/${id}/status`, { method: "POST", body: { status, note } }),
  outreachStartScrape: (body: {
    query: string;
    location?: string;
    sources: string[];
    max_results: number;
    public_listing_attestation: boolean;
  }) =>
    request<OutreachScrapeJob>("/admin/outreach/scrape-jobs", {
      method: "POST",
      body,
      timeoutMs: OUTREACH_TIMEOUT_MS,
    }),
  outreachScrapeJobs: (query: Paged) =>
    request<Page<OutreachScrapeJob>>("/admin/outreach/scrape-jobs", { query }),
  outreachScrapeJob: (id: string) => request<OutreachScrapeJob>(`/admin/outreach/scrape-jobs/${id}`),
  outreachCancelScrape: (id: string) =>
    request<OutreachScrapeJob>(`/admin/outreach/scrape-jobs/${id}/cancel`, { method: "POST" }),
  payPayoutNow: (id: string, note?: string) =>
    request<PartnerPayout>(`/admin/payouts/${id}/pay`, { method: "POST", body: { note } }),
  outreachLeadStats: () => request<OutreachLeadDashboardStats>("/admin/outreach/leads/stats"),
  outreachLeads: (
    query: Paged & {
      job_id?: string;
      status?: string;
      source?: string;
      profile_complete?: boolean;
      q?: string;
    },
  ) => request<Page<OutreachLead>>("/admin/outreach/leads", { query }),
  outreachBulkImportLeads: (body: { contacts: string; enrich?: boolean }) =>
    request<OutreachBulkImportResult>("/admin/outreach/leads/bulk-import", {
      method: "POST",
      body,
    }),
  outreachBulkLeadAction: (body: { lead_ids: string[]; action: "complete" | "enhance" }) =>
    request<OutreachBulkActionResult>("/admin/outreach/leads/bulk-action", {
      method: "POST",
      body,
      timeoutMs: OUTREACH_TIMEOUT_MS,
    }),
  outreachLead: (id: string) => request<OutreachLead>(`/admin/outreach/leads/${id}`),
  outreachUpdateLead: (id: string, body: { payload: Record<string, unknown> }) =>
    request<OutreachLead>(`/admin/outreach/leads/${id}`, { method: "PATCH", body }),
  outreachUpdateLeadSchedule: (
    id: string,
    body: { hold_until?: string | null; next_send_at?: string | null },
  ) => request<OutreachLead>(`/admin/outreach/leads/${id}/schedule`, { method: "PATCH", body }),
  outreachSuppressLead: (id: string, reason = "Admin suppression") =>
    request<OutreachLead>(`/admin/outreach/leads/${id}/suppress`, {
      method: "POST",
      query: { reason },
    }),
  outreachClearSuppression: (id: string) =>
    request<OutreachLead>(`/admin/outreach/leads/${id}/suppress`, { method: "DELETE" }),
  outreachDeleteLead: (id: string) =>
    request<{ deleted: boolean }>(`/admin/outreach/leads/${id}`, { method: "DELETE" }),
  outreachCompleteProfile: (id: string) =>
    request<{ lead: OutreachLead; completion: OutreachProfileCompletion }>(
      `/admin/outreach/leads/${id}/complete-profile`,
      { method: "POST", timeoutMs: OUTREACH_TIMEOUT_MS },
    ),
  outreachGenerateProposal: (id: string) =>
    request<OutreachLead>(`/admin/outreach/leads/${id}/generate-proposal`, { method: "POST" }),
  outreachSend: (id: string, body: { channels: string[]; approve: boolean }) =>
    request<{ sent: Record<string, string>; lead: OutreachLead }>(`/admin/outreach/leads/${id}/send`, { method: "POST", body }),
  outreachConvert: (id: string) =>
    request<{ institute_id: string; email: string }>(`/admin/outreach/leads/${id}/convert`, { method: "POST" }),
  outreachWhatsappStatus: () => request<OutreachWhatsappStatus>("/admin/outreach/whatsapp/status"),
  outreachWhatsappReset: () =>
    request<OutreachWhatsappStatus & { reset: { ok?: boolean; error?: string } }>("/admin/outreach/whatsapp/reset", {
      method: "POST",
    }),
  outreachWhatsappRecentSends: (limit = 15) =>
    request<{ items: OutreachWhatsappRecentSend[] }>("/admin/outreach/whatsapp/recent-sends", { query: { limit } }),
  outreachWhatsappSyncChats: (query?: { limit?: number }) =>
    request<{
      synced: boolean;
      chats: number;
      messages_imported: number;
      leads_touched?: number;
      bridge_total?: number;
      reason?: string;
    }>("/admin/outreach/whatsapp/sync-chats", { method: "POST", query }),
  outreachWhatsappChatThreads: (query: Paged & { q?: string }) =>
    request<Page<OutreachWhatsappChatThread>>("/admin/outreach/whatsapp/chat-threads", { query }),
  outreachProposalImageInfo: () =>
    request<{ url: string; exists: boolean; updated_at: number | null }>("/admin/outreach/proposal-image"),
  outreachProposalImageUpload: (form: FormData) =>
    request<{ url: string }>("/admin/outreach/proposal-image", { method: "POST", form }),
  outreachWhatsappTestSend: (body: { phone: string; text: string }) =>
    request<{ sent: boolean; result: Record<string, unknown> }>("/admin/outreach/whatsapp/test-send", {
      method: "POST",
      body,
    }),
  outreachLeadChat: (id: string) =>
    request<{ items: OutreachLeadChatMessage[]; whatsapp_phone: string }>(`/admin/outreach/leads/${id}/chat`),
  outreachLeadChatSync: (id: string) =>
    request<{ imported: number; items: OutreachLeadChatMessage[]; whatsapp_phone: string }>(
      `/admin/outreach/leads/${id}/chat/sync`,
      { method: "POST" },
    ),
  outreachLeadChatSend: (id: string, body: { channel: string; text: string; subject?: string }) =>
    request<{ message: OutreachLeadChatMessage }>(`/admin/outreach/leads/${id}/chat`, {
      method: "POST",
      body,
    }),
  outreachLeadChatSendAttachment: (id: string, form: FormData) =>
    request<{ message: OutreachLeadChatMessage }>(`/admin/outreach/leads/${id}/chat/attachment`, {
      method: "POST",
      form,
    }),
};

export const institute = {
  me: () => request<{ institute: Institute; role: string }>("/institute/me"),
  payments: (query: Paged = {}) => request<Page<PaymentRecord>>("/institute/payments", { query }),
  invoices: (query: Paged = {}) => request<Page<TaxInvoiceRecord>>("/institute/invoices", { query }),
  invoicePdfUrl: (id: string) => buildUrl(`/institute/invoices/${id}/pdf`),
  dashboard: () => request<InstituteDashboard>("/institute/dashboard"),
  students: (query: Paged & { status?: string; q?: string; track?: string } = {}) =>
    request<Page<InstituteAssignment>>("/institute/students", { query }),
  student: (id: string) => request<InstituteStudentDetail>(`/institute/students/${id}`),
  invite: (body: {
    name: string; phone: string; email: string; note?: string; password?: string; details?: CandidateDetails;
  }) =>
    request<{ assignment: InstituteAssignment; account_created: boolean }>("/institute/students/invite", {
      method: "POST",
      body: {
        name: body.name, phone: body.phone, email: body.email, note: body.note || "",
        ...(body.password ? { password: body.password } : {}),
        details: { ...(body.details ?? {}), enrollment_track: "training" },
      },
    }),
  studentCheckout: (body: {
    name: string; phone: string; email: string; note?: string; password?: string; details?: CandidateDetails;
  }) =>
    request<{
      order: {
        id: string;
        status: string;
        candidate_email: string;
        candidate_name: string;
        fee_rupees: number;
        gst_rupees: number;
        total_rupees: number;
        advance_cents: number;
        currency: string;
        payment_url: string | null;
        assignment_id: string | null;
        created_at: string | null;
      };
      payment_url: string | null;
      amount_cents: number;
      already_paid: boolean;
    }>("/institute/students/checkout", {
      method: "POST",
      body: {
        name: body.name, phone: body.phone, email: body.email, note: body.note || "",
        ...(body.password ? { password: body.password } : {}),
        details: { ...(body.details ?? {}), enrollment_track: "placement" },
      },
    }),
  placementCheckout: (assignmentId: string, body: { fee_category: string; note?: string }) =>
    request<{
      order: {
        id: string;
        kind?: string;
        status: string;
        candidate_email: string;
        candidate_name: string;
        fee_rupees: number;
        gst_rupees: number;
        total_rupees: number;
        advance_cents: number;
        balance_cents?: number;
        currency: string;
        payment_url: string | null;
        assignment_id: string | null;
        created_at: string | null;
      };
      payment_url: string | null;
      amount_cents: number;
      already_paid: boolean;
    }>(`/institute/students/${assignmentId}/placement-checkout`, {
      method: "POST",
      body: { fee_category: body.fee_category, note: body.note || "" },
    }),
  balanceCheckout: (assignmentId: string) =>
    request<{
      order: {
        id: string;
        kind?: string;
        status: string;
        candidate_email: string;
        candidate_name: string;
        fee_rupees: number;
        gst_rupees: number;
        total_rupees: number;
        advance_cents: number;
        balance_cents?: number;
        currency: string;
        payment_url: string | null;
        assignment_id: string | null;
        created_at: string | null;
      };
      payment_url: string | null;
      amount_cents: number;
      already_paid: boolean;
    }>(`/institute/students/${assignmentId}/balance-checkout`, { method: "POST" }),
  studentOrder: (id: string) =>
    request<{
      id: string;
      kind?: string;
      status: string;
      candidate_email: string;
      candidate_name: string;
      fee_rupees: number;
      gst_rupees: number;
      total_rupees: number;
      advance_cents: number;
      balance_cents?: number;
      currency: string;
      payment_url: string | null;
      assignment_id: string | null;
      created_at: string | null;
    }>(`/institute/students/orders/${id}`),
  bulkUpload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ created: number; skipped: number; errors: { row: number; email?: string; error: string }[] }>(
      "/institute/students/bulk",
      { method: "POST", form },
    );
  },
  release: (id: string) => request<{ assignment: InstituteAssignment }>(`/institute/students/${id}/release`, { method: "POST" }),
  suspend: (id: string) => request<{ assignment: InstituteAssignment }>(`/institute/students/${id}/suspend`, { method: "POST" }),
  bulkSuspendStudents: (ids: string[]) =>
    request<{ suspended: number }>("/institute/students/bulk-suspend", { method: "POST", body: { ids } }),
  bulkReleaseStudents: (ids: string[]) =>
    request<{ released: number }>("/institute/students/bulk-release", { method: "POST", body: { ids } }),
  applications: (query: Paged & { q?: string; status?: string } = {}) =>
    request<Page<Record<string, unknown>>>("/institute/applications", { query }),
  deleteApplication: (id: string) =>
    request<{ deleted: string }>(`/institute/applications/${id}`, { method: "DELETE" }),
  bulkDeleteApplications: (ids: string[]) =>
    request<{ deleted: number }>("/institute/applications/bulk-delete", { method: "POST", body: { ids } }),
  interviews: (query: Paged & { q?: string; status?: string } = {}) =>
    request<Page<Record<string, unknown>>>("/institute/interviews", { query }),
  deleteInterview: (id: string) =>
    request<{ deleted: string }>(`/institute/interviews/${id}`, { method: "DELETE" }),
  bulkDeleteInterviews: (ids: string[]) =>
    request<{ deleted: number }>("/institute/interviews/bulk-delete", { method: "POST", body: { ids } }),
  offers: (query: Paged & { q?: string; status?: string } = {}) =>
    request<Page<Record<string, unknown>>>("/institute/offers", { query }),
  offer: (id: string) =>
    request<Record<string, unknown>>(`/institute/offers/${id}`),
  deleteOffer: (id: string) =>
    request<{ deleted: string }>(`/institute/offers/${id}`, { method: "DELETE" }),
  bulkDeleteOffers: (ids: string[]) =>
    request<{ deleted: number }>("/institute/offers/bulk-delete", { method: "POST", body: { ids } }),
  /** @deprecated Prefer Students + Billing (per-student). Seat rows retained for bookkeeping. */
  seats: () => request<{
    items: InstituteSeat[];
    counts: SeatCounts;
    billing_model?: string;
    deprecated_ui?: boolean;
    message?: string;
  }>("/institute/seats"),
  plans: () => request<{
    plans: Plan[];
    saas_tiers?: Plan[];
    student_packages?: Plan[];
  }>("/institute/plans"),
  subscription: () => request<{
    subscription: Subscription | null;
    seats: SeatCounts;
    billing_model?: string;
    entitlements?: Record<string, unknown>;
    deprecated_ui?: boolean;
    message?: string;
  }>("/institute/subscription"),
  checkout: (plan: string) => request<CheckoutResult>("/institute/subscription/checkout", { method: "POST", body: { plan } }),
  scheduleDowngrade: (plan: string) =>
    request<{ subscription: Subscription | null }>("/institute/subscription/downgrade", { method: "POST", body: { plan } }),
  clearDowngrade: () =>
    request<{ subscription: Subscription | null }>("/institute/subscription/downgrade", { method: "DELETE" }),
  campus: {
    entitlements: () => request<Record<string, unknown>>("/institute/campus/entitlements"),
    analytics: () => request<Record<string, number>>("/institute/campus/analytics"),
    trainers: (query: Paged & { q?: string; status?: string; specialty?: string; visibility?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/trainers", { query }),
    saveTrainer: (body: Record<string, unknown>, id?: string) =>
      id
        ? request<Record<string, unknown>>(`/institute/campus/trainers/${id}`, { method: "PUT", body })
        : request<Record<string, unknown>>("/institute/campus/trainers", { method: "POST", body }),
    getTrainer: (id: string) => request<Record<string, unknown>>(`/institute/campus/trainers/${id}`),
    deleteTrainer: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/trainers/${id}`, { method: "DELETE" }),
    bulkDeleteTrainers: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/trainers/bulk-delete", { method: "POST", body: { ids } }),
    courses: (query: Paged & { q?: string; status?: string; category?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/courses", { query }),
    getCourse: (id: string) => request<Record<string, unknown>>(`/institute/campus/courses/${id}`),
    saveCourse: (body: Record<string, unknown>, id?: string) =>
      id
        ? request<Record<string, unknown>>(`/institute/campus/courses/${id}`, { method: "PUT", body })
        : request<Record<string, unknown>>("/institute/campus/courses", { method: "POST", body }),
    deleteCourse: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/courses/${id}`, { method: "DELETE" }),
    bulkDeleteCourses: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/courses/bulk-delete", { method: "POST", body: { ids } }),
    uploadCourseMedia: (file: File, kind: "image" | "video" | "pdf") => {
      const form = new FormData();
      form.append("file", file);
      return request<{ url: string; kind: string; ext: string; bytes: number }>(
        `/institute/campus/uploads?kind=${encodeURIComponent(kind)}`,
        { method: "POST", form },
      );
    },
    batches: (course_id?: string) =>
      request<{ items: Record<string, unknown>[] }>("/institute/campus/batches", { query: { course_id } }),
    createBatch: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/batches", { method: "POST", body }),
    batchEnrollments: (query: { course_id?: string; batch_id?: string } = {}) =>
      request<{ items: Record<string, unknown>[] }>("/institute/campus/batch-enrollments", { query }),
    enrollBatchStudents: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/batch-enrollments", { method: "POST", body }),
    courseStudents: (query: { course_id?: string; batch_id?: string } = {}) =>
      request<{ items: Record<string, unknown>[] }>("/institute/campus/course-students", { query }),
    attendance: (query: Paged & { q?: string; present?: string; batch_id?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/attendance", { query }),
    markAttendance: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/attendance", { method: "POST", body }),
    deleteAttendance: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/attendance/${id}`, { method: "DELETE" }),
    bulkDeleteAttendance: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/attendance/bulk-delete", { method: "POST", body: { ids } }),
    liveClasses: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/live-classes", { query }),
    getLiveClass: (id: string) => request<Record<string, unknown>>(`/institute/campus/live-classes/${id}`),
    createLiveClass: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/live-classes", { method: "POST", body }),
    saveLiveClass: (body: Record<string, unknown>, id?: string) =>
      id
        ? request<Record<string, unknown>>(`/institute/campus/live-classes/${id}`, { method: "PUT", body })
        : request<Record<string, unknown>>("/institute/campus/live-classes", { method: "POST", body }),
    deleteLiveClass: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/live-classes/${id}`, { method: "DELETE" }),
    bulkDeleteLiveClasses: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/live-classes/bulk-delete", { method: "POST", body: { ids } }),
    zoom: () => request<Record<string, unknown>>("/institute/campus/zoom"),
    saveZoom: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/zoom", { method: "PUT", body }),
    assessments: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/assessments", { query }),
    getAssessment: (id: string) => request<Record<string, unknown>>(`/institute/campus/assessments/${id}`),
    saveAssessment: (body: Record<string, unknown>, id?: string) =>
      id
        ? request<Record<string, unknown>>(`/institute/campus/assessments/${id}`, { method: "PUT", body })
        : request<Record<string, unknown>>("/institute/campus/assessments", { method: "POST", body }),
    deleteAssessment: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/assessments/${id}`, { method: "DELETE" }),
    bulkDeleteAssessments: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/assessments/bulk-delete", { method: "POST", body: { ids } }),
    addQuestion: (id: string, body: Record<string, unknown>) =>
      request<Record<string, unknown>>(`/institute/campus/assessments/${id}/questions`, { method: "POST", body }),
    certificateTemplates: () =>
      request<{ items: Record<string, unknown>[] }>("/institute/campus/certificate-templates"),
    saveCertificateTemplate: (body: Record<string, unknown>, id?: string) =>
      id
        ? request<Record<string, unknown>>(`/institute/campus/certificate-templates/${id}`, { method: "PUT", body })
        : request<Record<string, unknown>>("/institute/campus/certificate-templates", { method: "POST", body }),
    certificates: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/certificates", { query }),
    issueCertificate: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/certificates", { method: "POST", body }),
    revokeCertificate: (id: string, reason?: string) =>
      request<Record<string, unknown>>(`/institute/campus/certificates/${id}/revoke`, { method: "POST", body: { reason } }),
    bulkRevokeCertificates: (ids: string[], reason?: string) =>
      request<{ revoked: number }>("/institute/campus/certificates/bulk-revoke", { method: "POST", body: { ids, reason } }),
    blog: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/blog", { query }),
    getBlog: (id: string) => request<Record<string, unknown>>(`/institute/campus/blog/${id}`),
    saveBlog: (body: Record<string, unknown>, id?: string) =>
      id
        ? request<Record<string, unknown>>(`/institute/campus/blog/${id}`, { method: "PUT", body })
        : request<Record<string, unknown>>("/institute/campus/blog", { method: "POST", body }),
    deleteBlog: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/blog/${id}`, { method: "DELETE" }),
    bulkDeleteBlog: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/blog/bulk-delete", { method: "POST", body: { ids } }),
    legal: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/legal", { query }),
    legalPage: (pageKey: string) =>
      request<Record<string, unknown>>(`/institute/campus/legal/${encodeURIComponent(pageKey)}`),
    saveLegal: (pageKey: string, body: Record<string, unknown>) =>
      request<Record<string, unknown>>(`/institute/campus/legal/${encodeURIComponent(pageKey)}`, { method: "PUT", body }),
    aiLegalDraft: (pageKey: string, body: Record<string, unknown> = {}) =>
      request<{
        ai: boolean;
        title: string;
        summary: string;
        body_html: string;
        seo_title: string;
        seo_description: string;
        governing_law: string;
        retention_note: string;
        complaint_process: string;
      }>(`/institute/campus/legal/${encodeURIComponent(pageKey)}/ai-draft`, { method: "POST", body }),
    deleteLegal: (pageKey: string) =>
      request<{ deleted: string }>(`/institute/campus/legal/${encodeURIComponent(pageKey)}`, { method: "DELETE" }),
    bulkDeleteLegal: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/legal/bulk-delete", { method: "POST", body: { ids } }),
    socialAccounts: () => request<{ items: Record<string, unknown>[] }>("/institute/campus/social/accounts"),
    connectSocial: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/social/accounts", { method: "POST", body }),
    autoConnectSocial: (body: Record<string, unknown> = {}) =>
      request<{ created: Record<string, unknown>[]; skipped: string[]; items: Record<string, unknown>[] }>(
        "/institute/campus/social/accounts/auto-connect",
        { method: "POST", body },
      ),
    socialAiDraft: (body: Record<string, unknown>) =>
      request<{ variants: Record<string, unknown>; ai: boolean }>("/institute/campus/social/ai-draft", { method: "POST", body }),
    socialPosts: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/social/posts", { query }),
    getSocialPost: (id: string) =>
      request<Record<string, unknown>>(`/institute/campus/social/posts/${id}`),
    createSocialPost: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/social/posts", { method: "POST", body }),
    updateSocialPost: (id: string, body: Record<string, unknown>) =>
      request<Record<string, unknown>>(`/institute/campus/social/posts/${id}`, { method: "PUT", body }),
    approveSocialPost: (id: string, body: Record<string, unknown> = {}) =>
      request<Record<string, unknown>>(`/institute/campus/social/posts/${id}/approve`, { method: "POST", body }),
    publishSocialPost: (id: string, account_ids: string[]) =>
      request<Record<string, unknown>>(`/institute/campus/social/posts/${id}/publish`, { method: "POST", body: { account_ids } }),
    deleteSocialPost: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/social/posts/${id}`, { method: "DELETE" }),
    bulkDeleteSocialPosts: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/social/posts/bulk-delete", { method: "POST", body: { ids } }),
    events: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/events", { query }),
    getEvent: (id: string) => request<Record<string, unknown>>(`/institute/campus/events/${id}`),
    saveEvent: (body: Record<string, unknown>, id?: string) =>
      id
        ? request<Record<string, unknown>>(`/institute/campus/events/${id}`, { method: "PUT", body })
        : request<Record<string, unknown>>("/institute/campus/events", { method: "POST", body }),
    deleteEvent: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/events/${id}`, { method: "DELETE" }),
    bulkDeleteEvents: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/events/bulk-delete", { method: "POST", body: { ids } }),
    referrals: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/referrals", { query }),
    createReferral: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/referrals", { method: "POST", body }),
    deleteReferral: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/referrals/${id}`, { method: "DELETE" }),
    bulkDeleteReferrals: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/referrals/bulk-delete", { method: "POST", body: { ids } }),
    whatsapp: () => request<Record<string, unknown>>("/institute/campus/whatsapp"),
    saveWhatsapp: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/whatsapp", { method: "PUT", body }),
    locations: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/locations", { query }),
    getLocation: (id: string) => request<Record<string, unknown>>(`/institute/campus/locations/${id}`),
    createLocation: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/locations", { method: "POST", body }),
    saveLocation: (body: Record<string, unknown>, id?: string) =>
      id
        ? request<Record<string, unknown>>(`/institute/campus/locations/${id}`, { method: "PUT", body })
        : request<Record<string, unknown>>("/institute/campus/locations", { method: "POST", body }),
    deleteLocation: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/locations/${id}`, { method: "DELETE" }),
    bulkDeleteLocations: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/locations/bulk-delete", { method: "POST", body: { ids } }),
    paymentsByok: () => request<Record<string, unknown>>("/institute/campus/payments-byok"),
    savePaymentsByok: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/payments-byok", { method: "PUT", body }),
    feePlans: () => request<{ items: Record<string, unknown>[] }>("/institute/campus/fee-plans"),
    createFeePlan: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/fee-plans", { method: "POST", body }),
    studentFees: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/student-fees", { query }),
    createStudentFee: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/student-fees", { method: "POST", body }),
    refundFee: (id: string, body: Record<string, unknown> = {}) =>
      request<Record<string, unknown>>(`/institute/campus/student-fees/${id}/refund`, { method: "POST", body }),
    bulkCancelFees: (ids: string[]) =>
      request<{ cancelled: number; skipped: number }>("/institute/campus/student-fees/bulk-cancel", { method: "POST", body: { ids } }),
    feePayLink: (id: string) =>
      request<Record<string, unknown>>(`/institute/campus/student-fees/${id}/pay-link`, { method: "POST" }),
    documents: (query: Paged & { q?: string; status?: string; user_id?: string } | string = {}) =>
      typeof query === "string"
        ? request<{ items: Record<string, unknown>[] }>("/institute/campus/documents", { query: { user_id: query } })
        : request<Page<Record<string, unknown>>>("/institute/campus/documents", { query }),
    addDocument: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/documents", { method: "POST", body }),
    deleteDocument: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/documents/${id}`, { method: "DELETE" }),
    bulkDeleteDocuments: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/documents/bulk-delete", { method: "POST", body: { ids } }),
    parentLinks: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/parent-links", { query }),
    createParentLink: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/parent-links", { method: "POST", body }),
    deleteParentLink: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/parent-links/${id}`, { method: "DELETE" }),
    bulkDeleteParentLinks: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/parent-links/bulk-delete", { method: "POST", body: { ids } }),
    enquiries: (query: Paged & { q?: string; status?: string; board?: boolean } = {}) =>
      request<{ stages?: string[]; items: Record<string, Record<string, unknown>[]> | Record<string, unknown>[]; total?: number; page?: number; page_size?: number }>(
        "/institute/campus/enquiries",
        { query },
      ),
    setEnquiryStage: (id: string, status: string) =>
      request<Record<string, unknown>>(`/institute/campus/enquiries/${id}`, { method: "PATCH", body: { status } }),
    bulkArchiveEnquiries: (ids: string[]) =>
      request<{ archived: number }>("/institute/campus/enquiries/bulk-archive", { method: "POST", body: { ids } }),
    aiSiteStatus: () =>
      request<{
        current: { site_seo_title: string; site_headline: string; site_tagline: string; frontend_theme: string };
        history: Array<{
          id: string;
          brief: string;
          applied: Record<string, string>;
          source: string;
          created_at: string;
        }>;
      }>("/institute/campus/ai-site"),
    aiSite: (body: { brief: string; tone?: string; apply?: boolean }) =>
      request<{
        draft?: Record<string, string>;
        applied?: Record<string, string> | null;
        current?: Record<string, string>;
        history?: Array<Record<string, unknown>>;
        ai: boolean;
      }>("/institute/campus/ai-site", { method: "POST", body }),
    aiSiteApply: (body: { fields: Record<string, string>; brief?: string; source?: string }) =>
      request<{
        applied: Record<string, string>;
        current: Record<string, string>;
        history: Array<Record<string, unknown>>;
        ai: boolean;
      }>("/institute/campus/ai-site/apply", { method: "POST", body }),
    homeAiDraft: (section: string, body: { brief?: string; tone?: string } = {}) =>
      request<{ section: string; fields: Record<string, string>; ai: boolean }>(
        `/institute/campus/home/${encodeURIComponent(section)}/ai-draft`,
        { method: "POST", body },
      ),
    mediaLibrary: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/media-library", { query }),
    uploadMediaLibrary: (file: File, kind: "image" | "video" = "image") => {
      const form = new FormData();
      form.append("file", file);
      return request<Record<string, unknown>>(
        `/institute/campus/media-library?kind=${encodeURIComponent(kind)}`,
        { method: "POST", form },
      );
    },
    updateMediaLibrary: (id: string, body: Record<string, unknown>) =>
      request<Record<string, unknown>>(`/institute/campus/media-library/${id}`, { method: "PATCH", body }),
    deleteMediaLibrary: (id: string) =>
      request<{ deleted: string }>(`/institute/campus/media-library/${id}`, { method: "DELETE" }),
    bulkDeleteMediaLibrary: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/media-library/bulk-delete", { method: "POST", body: { ids } }),
    permissionsCatalog: () => request<{ items: { key: string; label: string }[] }>("/institute/campus/permissions"),
    roles: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/roles", { query }),
    saveRole: (body: Record<string, unknown>, id?: string) =>
      id
        ? request<Record<string, unknown>>(`/institute/campus/roles/${id}`, { method: "PUT", body })
        : request<Record<string, unknown>>("/institute/campus/roles", { method: "POST", body }),
    deleteRole: (id: string) => request<{ deleted: string }>(`/institute/campus/roles/${id}`, { method: "DELETE" }),
    bulkDeleteRoles: (ids: string[]) =>
      request<{ deleted: number }>("/institute/campus/roles/bulk-delete", { method: "POST", body: { ids } }),
    team: (query: Paged & { q?: string; status?: string } = {}) =>
      request<Page<Record<string, unknown>>>("/institute/campus/team", { query }),
    inviteTeam: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/team/invite", { method: "POST", body }),
    assignTeamRole: (memberId: string, custom_role_id: string | null) =>
      request<Record<string, unknown>>(`/institute/campus/team/${memberId}`, {
        method: "PATCH",
        body: { custom_role_id },
      }),
    socialOauthStart: (network: string) =>
      request<{ network: string; mode: string; authorize_url: string; state?: string; message?: string }>(
        `/institute/campus/social/oauth/${encodeURIComponent(network)}/start`,
      ),
    aiSiteRestore: (historyId: string) =>
      request<{
        applied: Record<string, string>;
        current: Record<string, string>;
        history: Array<Record<string, unknown>>;
        ai: boolean;
      }>(`/institute/campus/ai-site/restore/${encodeURIComponent(historyId)}`, { method: "POST" }),
    aiKeys: () =>
      request<{ enabled: boolean; base_url: string; model: string; api_key_configured: boolean }>("/institute/campus/ai-keys"),
    saveAiKeys: (body: Record<string, unknown>) =>
      request<{ enabled: boolean; base_url: string; model: string; api_key_configured: boolean }>("/institute/campus/ai-keys", {
        method: "PUT",
        body,
      }),
    whatsappTest: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/institute/campus/whatsapp/test", { method: "POST", body }),
    certificatePdfUrl: (id: string) => `/api/institute/campus/certificates/${id}/pdf`,
    certificateImageUrl: (id: string) => `/api/institute/campus/certificates/${id}/image`,
    downloadCertificatePdf: (id: string, filename = "certificate.pdf") =>
      downloadBinary(`/institute/campus/certificates/${id}/pdf`, { fallbackFilename: filename }),
    downloadCertificateImage: (id: string, filename = "certificate.png") =>
      downloadBinary(`/institute/campus/certificates/${id}/image`, { fallbackFilename: filename }),
  },
  meCampus: {
    certificates: () => request<{ items: Record<string, unknown>[] }>("/me/campus/certificates"),
    fees: () => request<{ items: Record<string, unknown>[] }>("/me/campus/fees"),
    feePayLink: (id: string) =>
      request<{ payment_url?: string }>("/me/campus/fees/" + id + "/pay-link", { method: "POST" }),
    liveClasses: () => request<{ items: Record<string, unknown>[] }>("/me/campus/live-classes"),
    assessments: () => request<{ items: Record<string, unknown>[] }>("/me/campus/assessments"),
    submitAttempt: (id: string, answers: Record<string, unknown>) =>
      request<Record<string, unknown>>(`/me/campus/assessments/${id}/attempts`, { method: "POST", body: { answers } }),
  },
  siteCampusOs: {
    verify: (code: string) => request<Record<string, unknown>>(`/site/campus-os/verify/${encodeURIComponent(code)}`),
    courses: () => request<{ items: Record<string, unknown>[] }>("/site/campus-os/catalogue/courses"),
    course: (slugOrId: string) =>
      request<Record<string, unknown>>(`/site/campus-os/catalogue/courses/${encodeURIComponent(slugOrId)}`),
    blog: () => request<{ items: Record<string, unknown>[] }>("/site/campus-os/catalogue/blog"),
    blogPost: (slugOrId: string) =>
      request<Record<string, unknown>>(`/site/campus-os/catalogue/blog/${encodeURIComponent(slugOrId)}`),
    trainers: () => request<{ items: Record<string, unknown>[] }>("/site/campus-os/catalogue/trainers"),
    trainer: (id: string) =>
      request<Record<string, unknown>>(`/site/campus-os/catalogue/trainers/${encodeURIComponent(id)}`),
    gallery: () => request<{ items: Record<string, unknown>[] }>("/site/campus-os/catalogue/gallery"),
    legal: (pageKey: string) => request<Record<string, unknown> | null>(`/site/campus-os/catalogue/legal/${pageKey}`),
    register: (body: Record<string, unknown>) =>
      request<Record<string, unknown>>("/site/campus-os/register", { method: "POST", body }),
    certificatePdfUrl: (code: string) => `/api/site/campus-os/certificates/${encodeURIComponent(code)}/pdf`,
    certificateImageUrl: (code: string) => `/api/site/campus-os/certificates/${encodeURIComponent(code)}/image`,
  },
  reports: () => request<InstituteReports>("/institute/reports"),
  enquiryMarket: (q: string) =>
    request<InstituteEnquiryMarket>("/institute/enquiry-market", { query: { q } }),
  contactRequests: (query: Paged & { status?: string; q?: string } = {}) =>
    request<Page<InstituteContactRequest>>("/institute/contact-requests", { query }),
  bulkArchiveContactRequests: (ids: string[]) =>
    request<{ archived: number }>("/institute/contact-requests/bulk-archive", { method: "POST", body: { ids } }),
  contactRequestSummary: () =>
    request<InstituteContactRequestSummary>("/institute/contact-requests/summary"),
  updateContactRequest: (id: string, status: "new" | "read" | "archived") =>
    request<InstituteContactRequest>(`/institute/contact-requests/${id}`, {
      method: "PATCH",
      body: { status },
    }),
  profile: () => request<Institute>("/institute/profile"),
  saveProfile: (body: Partial<Institute>) => request<Institute>("/institute/profile", { method: "PUT", body }),
  saveSettings: (body: Record<string, unknown>) => request<Institute>("/institute/settings", { method: "PUT", body }),
  loadDemoData: () => request<Institute>("/institute/demo-data", { method: "POST" }),
  domains: () =>
    request<{
      items: {
        id: string;
        hostname: string;
        domain_type: string;
        verification_status: string;
        routing_status: string;
        ssl_status: string;
        is_active: boolean;
      }[];
      edge: {
        edge_ipv4: string;
        edge_ipv6: string;
        platform_zone: string;
        wildcard_edge_ready: boolean;
        cname_target: string;
      };
    }>("/institute/domains"),
  domainChallenge: (domainId: string) =>
    request<{
      domain_id: string;
      challenge_id: string;
      record_type: string;
      host: string;
      value: string;
      expires_at: string;
    }>(`/institute/domains/${domainId}/challenge`, { method: "POST" }),
  domainGoLive: (domainId: string) =>
    request<{
      live: boolean;
      domain: Record<string, unknown>;
      steps: { step: string; ok: boolean; detail?: string; code?: string; challenge?: Record<string, string> }[];
      challenge?: { host: string; value: string; record_type: string };
      checked_at: string;
    }>(`/institute/domains/${domainId}/go-live`, { method: "POST", timeoutMs: 240_000 }),
  testEmail: (to: string) => request<TestEmailResult>("/institute/email/test", { method: "POST", body: { to: to || null } }),
  uploadLogo: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Institute>("/institute/logo", { method: "POST", form });
  },
  deleteLogo: () => request<Institute>("/institute/logo", { method: "DELETE" }),
  uploadBanner: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Institute>("/institute/banner", { method: "POST", form });
  },
  deleteBanner: () => request<Institute>("/institute/banner", { method: "DELETE" }),
  uploadFavicon: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Institute>("/institute/favicon", { method: "POST", form });
  },
  deleteFavicon: () => request<Institute>("/institute/favicon", { method: "DELETE" }),
};

export const partner = {
  me: () => request<Partner>("/partner/me"),
  dashboard: () => request<PartnerDashboard>("/partner/dashboard"),
  institutes: () => request<{ items: Institute[] }>("/partner/institutes"),
  enroll: (body: { name: string; email: string; password: string; contact_name?: string; phone?: string }) =>
    request<Institute>("/partner/institutes", { method: "POST", body }),
  referrals: () => request<{ referral_code: string; referral_path: string; click_count: number; institutes: Institute[] }>("/partner/referrals"),
  commissions: () => request<{ items: PartnerCommission[]; wallet: Partner["wallet"] }>("/partner/commissions"),
  payouts: () => request<{ items: PartnerPayout[]; wallet: Partner["wallet"] }>("/partner/payouts"),
  requestPayout: (amount_cents?: number) =>
    request<PartnerPayout>("/partner/payouts", { method: "POST", body: { amount_cents } }),
  campaigns: () => request<{ items: PartnerCampaign[] }>("/partner/campaigns"),
  createCampaign: (name: string, note = "") =>
    request<PartnerCampaign>("/partner/campaigns", { method: "POST", body: { name, note } }),
  marketing: () => request<{ referral_path: string; assets: { title: string; text: string }[] }>("/partner/marketing"),
  links: () => request<{ referral_path: string; campaigns: PartnerCampaign[] }>("/partner/links"),
  saveProfile: (body: Partial<Partner>) => request<Partner>("/partner/profile", { method: "PUT", body }),
  addKyc: (file: File, note = "") => {
    const form = new FormData();
    form.append("file", file);
    form.append("note", note);
    return request<Partner>("/partner/kyc", { method: "POST", form });
  },
  saveTax: (body: Partial<Partner>) => request<Partner>("/partner/tax", { method: "PUT", body }),
};

export const invites = {
  preview: (token: string) => request<{ institute_name: string; email: string; status: string; expires_at: string }>(`/invites/${token}`),
  accept: (token: string) => request<{ assignment: InstituteAssignment }>(`/invites/${token}/accept`, { method: "POST" }),
};

export const adminCatalogue = {
  products: () => request<{ items: import("../types").CatalogueProduct[] }>("/admin/catalogue/products").then((d) => d.items),
  createProduct: (body: { sku: string; name: string; category?: string; segment?: string; product_type?: string; description?: string }) =>
    request<import("../types").CatalogueProduct>("/admin/catalogue/products", { method: "POST", body }),
  setProductStatus: (id: string, status: "draft" | "active" | "archived") =>
    request<import("../types").CatalogueProduct>(`/admin/catalogue/products/${id}/status`, { method: "PATCH", body: { status } }),
  priceBooks: () => request<{ items: import("../types").PriceBook[] }>("/admin/catalogue/price-books").then((d) => d.items),
  createPriceBook: (body: { code: string; name: string; currency?: string; segment?: string }) =>
    request<import("../types").PriceBook>("/admin/catalogue/price-books", { method: "POST", body }),
  setPriceBookStatus: (id: string, status: "draft" | "active" | "archived") =>
    request<import("../types").PriceBook>(`/admin/catalogue/price-books/${id}/status`, { method: "PATCH", body: { status } }),
  productPrices: (productId: string) =>
    request<{ items: import("../types").CataloguePrice[] }>(`/admin/catalogue/products/${productId}/prices`).then((d) => d.items),
  createDraftPrice: (productId: string, body: { amount_cents: number; currency?: string; price_book_id?: string }) =>
    request<import("../types").CataloguePrice>(`/admin/catalogue/products/${productId}/prices`, { method: "POST", body }),
  approvePrice: (priceId: string) => request<import("../types").CataloguePrice>(`/admin/catalogue/prices/${priceId}/approve`, { method: "POST" }),
  publishPrice: (priceId: string) => request<import("../types").CataloguePrice>(`/admin/catalogue/prices/${priceId}/publish`, { method: "POST" }),
};

export const catalogue = {
  products: () =>
    request<{
      items: import("../types").CatalogueProduct[];
      enabled?: boolean;
      reason?: string;
    }>("/catalogue/products"),
};

export type CatalogueOrder = {
  id: string;
  order_number: string;
  status: string;
  currency: string;
  subtotal_cents: number;
  tax_cents: number;
  total_cents: number;
  provider: string;
  provider_ref: string;
  paid_at: string | null;
  created_at: string | null;
  items: Array<{
    id: string;
    sku: string;
    name: string;
    quantity: number;
    unit_cents: number;
    total_cents: number;
    fulfilment_type: string;
    fulfilment_status: string;
  }>;
};

export const orders = {
  list: () => request<{ items: CatalogueOrder[] }>("/orders").then((d) => d.items),
  get: (id: string) => request<CatalogueOrder>(`/orders/${id}`),
  checkout: (body: { product_id: string; idempotency_key: string; quantity?: number }) =>
    request<{
      order: CatalogueOrder;
      checkout: { mode?: string; url?: string; id?: string; status?: string; message?: string } | null;
      replayed: boolean;
    }>("/orders/checkout", { method: "POST", body }),
};

export interface JobSourceRow {
  key: string;
  name: string;
  access_method: string;
  /** job_portal | company_career | public_feed | telegram_channel */
  source_kind?: "job_portal" | "company_career" | "public_feed" | "telegram_channel" | string;
  source_kind_label?: string;
  crawl_tier?: "hot" | "normal" | "quiet" | "paused" | string;
  next_crawl_at?: string | null;
  last_yield_score?: number;
  telegram_channel?: string;
  /** idle pipeline: disabled | paused | crawling | due | scheduled */
  crawl_status?: "disabled" | "paused" | "crawling" | "due" | "scheduled" | string;
  crawl_priority?: number;
  crawl_interval_hours?: number | null;
  crawl_started_at?: string | null;
  crawl_lease_expires_at?: string | null;
  last_fetch_at?: string | null;
  /** mnc | msme | startup (company career sites) */
  company_standard?: "mnc" | "msme" | "startup" | string;
  company_standard_label?: string;
  /** Normalized industry slug */
  industry?: string;
  industry_label?: string;
  permission_status: string;
  authorization_status: string;
  permission_basis: string;
  terms_reference: string;
  authorized_url: string;
  /** Main corporate website (homepage). */
  website_url?: string;
  /** Dedicated careers/jobs page when known. */
  career_page_url?: string;
  /** Favicon / mark derived from the website or career URL. */
  logo_url?: string;
  /** Catalogue jobs / applied applications / distinct candidates (company careers). */
  jobs_count?: number;
  applications_count?: number;
  candidates_count?: number;
  review_due_at: string | null;
  suspension_reason: string;
  robots_decision: string;
  enabled: boolean;
  capabilities: Record<string, unknown>;
  settings: Record<string, unknown>;
  apply_instructions?: import("../types").JobSourceApplyInstructions;
  registration_required?: boolean;
  registration_category?: "required" | "not_required";
  credential_configured: boolean;
  credential_username?: string;
  has_password?: boolean;
  has_secret?: boolean;
  last_success_at: string | null;
  last_failure_at: string | null;
  last_error: string;
  discovered_count: number;
  duplicate_count: number;
  failure_count: number;
  /** Admin marked this company career site verified from Companies. */
  admin_verified?: boolean;
  verified_company?: boolean;
  company_name?: string;
}

export type JobSourceListPage = {
  items: JobSourceRow[];
  total: number;
  page: number;
  page_size: number;
  counts: {
    all: number;
    /** Boards + public feeds (excludes LinkedIn/Facebook social). */
    job_portals?: number;
    job_portals_approved?: number;
    job_portals_pending?: number;
    job_portal: number;
    job_portal_boards?: number;
    job_portal_pending?: number;
    job_portal_approved?: number;
    job_portal_approved_boards?: number;
    job_portal_approved_social?: number;
    company_career: number;
    company_career_approved?: number;
    company_career_pending?: number;
    public_feed: number;
    public_feed_approved?: number;
    social_media?: number;
    social_media_approved?: number;
    social_media_pending?: number;
    telegram_channel: number;
    telegram_channel_approved?: number;
    telegram_channel_pending?: number;
    company_careers_paused?: number;
    job_portals_paused?: number;
  };
};

export const adminSocialMediaSources = {
  list: (query: {
    q?: string;
    platform?: string;
    status?: "pending" | "approved" | "rejected";
    page?: number;
    page_size?: number;
  } = {}) =>
    request<
      Page<import("../types").SocialMediaSource> & {
        counts?: import("../types").SocialMediaSourceCounts;
      }
    >("/admin/social-media-sources", { query }),
  get: (id: string) =>
    request<import("../types").SocialMediaSource>(`/admin/social-media-sources/${encodeURIComponent(id)}`),
  syncFromJobSources: () =>
    request<{
      created: number;
      updated: number;
      skipped: number;
      counts?: import("../types").SocialMediaSourceCounts;
    }>("/admin/social-media-sources/sync-from-job-sources", { method: "POST", timeoutMs: 120_000 }),
  create: (body: {
    url: string;
    name?: string;
    platform?: string;
    source_kind?: string;
    notes?: string;
    public_listing_attestation: boolean;
  }) =>
    request<import("../types").SocialMediaSource>("/admin/social-media-sources", { method: "POST", body }),
  update: (id: string, body: { name?: string; notes?: string; source_kind?: string }) =>
    request<import("../types").SocialMediaSource>(`/admin/social-media-sources/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body,
    }),
  approve: (id: string) =>
    request<import("../types").SocialMediaSource>(`/admin/social-media-sources/${encodeURIComponent(id)}/approve`, {
      method: "POST",
    }),
  reject: (id: string, body: { reason?: string } = {}) =>
    request<import("../types").SocialMediaSource>(`/admin/social-media-sources/${encodeURIComponent(id)}/reject`, {
      method: "POST",
      body,
    }),
  remove: (id: string) =>
    request<{ deleted: boolean; id: string }>(`/admin/social-media-sources/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
};

export const adminJobSources = {
  // Server-paginated — the full catalogue is thousands of rows / multi-MB.
  list: async (query?: {
    q?: string;
    kind?: string;
    listing?: "catalog" | "portals";
    status?: "pending" | "approved";
    monitor?: "active" | "failed";
    page?: number;
    page_size?: number;
  }) => {
    const data = await request<Partial<JobSourceListPage> & { items?: JobSourceRow[] }>(
      "/admin/job-sources",
      { query, timeoutMs: 60_000 },
    );
    const items = data.items ?? [];
    const counts: Partial<JobSourceListPage["counts"]> = data.counts ?? {};
    return {
      items,
      total: data.total ?? items.length,
      page: data.page ?? query?.page ?? 1,
      page_size: data.page_size ?? query?.page_size ?? 25,
      counts: {
        // Prefer server counts; only fall back to page total for `all` when omitted.
        all: counts.all ?? data.total ?? items.length,
        job_portals: counts.job_portals,
        job_portals_approved: counts.job_portals_approved,
        job_portals_pending: counts.job_portals_pending,
        job_portal: counts.job_portal ?? 0,
        job_portal_boards: counts.job_portal_boards,
        job_portal_pending: counts.job_portal_pending ?? 0,
        job_portal_approved: counts.job_portal_approved ?? 0,
        job_portal_approved_boards: counts.job_portal_approved_boards,
        job_portal_approved_social: counts.job_portal_approved_social,
        company_career: counts.company_career ?? 0,
        company_career_approved: counts.company_career_approved,
        company_career_pending: counts.company_career_pending,
        public_feed: counts.public_feed ?? 0,
        public_feed_approved: counts.public_feed_approved,
        social_media: counts.social_media,
        social_media_approved: counts.social_media_approved,
        social_media_pending: counts.social_media_pending,
        telegram_channel: counts.telegram_channel ?? 0,
        telegram_channel_approved: counts.telegram_channel_approved,
        telegram_channel_pending: counts.telegram_channel_pending,
        company_careers_paused: counts.company_careers_paused,
        job_portals_paused: counts.job_portals_paused,
      },
    } satisfies JobSourceListPage;
  },
  approvePortal: (key: string) =>
    request<JobSourceRow>(`/admin/job-sources/${encodeURIComponent(key)}/approve-portal`, { method: "POST" }),
  register: (body: { key: string; name?: string; feed_url: string; access_method?: "browser_search" | "public_feed" }) =>
    request<JobSourceRow>("/admin/job-sources", { method: "POST", body }),
  registerTelegram: (body: { channel?: string; chat_id?: string; name?: string; crawl_tier?: string }) =>
    request<JobSourceRow>("/admin/job-sources/telegram", { method: "POST", body }),
  telegramAccount: () =>
    request<{
      api_configured: boolean;
      status: string;
      qr_data_url?: string;
      qr_url?: string;
      error?: string;
      user?: { id: number; username: string; first_name: string; phone: string } | null;
      connected_at?: string | null;
      last_sync_at?: string | null;
      last_sync?: { dialogs?: number; created?: number; updated?: number } | null;
      auto_enable_synced?: boolean;
    }>("/admin/job-sources/telegram/account"),
  telegramCredentials: (body: { api_id: number; api_hash: string }) =>
    request<{
      api_configured: boolean;
      status: string;
      qr_data_url?: string;
      qr_url?: string;
      error?: string;
      user?: { id: number; username: string; first_name: string; phone: string } | null;
    }>("/admin/job-sources/telegram/account/credentials", { method: "PUT", body }),
  telegramQrStart: () =>
    request<{
      api_configured: boolean;
      status: string;
      qr_data_url?: string;
      qr_url?: string;
      error?: string;
      user?: { id: number; username: string; first_name: string; phone: string } | null;
    }>("/admin/job-sources/telegram/account/qr", { method: "POST" }),
  telegramDisconnect: () =>
    request<{ status: string }>("/admin/job-sources/telegram/account/disconnect", { method: "POST" }),
  telegramSyncDialogs: () =>
    request<{
      dialogs: number;
      created: number;
      updated: number;
      unchanged: number;
      enabled?: number;
      synced_at: string;
    }>("/admin/job-sources/telegram/account/sync", { method: "POST" }),
  approve: (key: string, body: { permission_basis: string; terms_reference: string; review_due_at: string }) =>
    request<JobSourceRow>(`/admin/job-sources/${key}/approve`, { method: "POST", body }),
  suspend: (key: string, body: { reason: string }) =>
    request<JobSourceRow>(`/admin/job-sources/${key}/suspend`, { method: "POST", body }),
  enable: (key: string) => request<JobSourceRow>(`/admin/job-sources/${key}/enable`, { method: "POST" }),
  disable: (key: string) => request<JobSourceRow>(`/admin/job-sources/${key}/disable`, { method: "POST" }),
  setCrawlTier: (key: string, crawl_tier: string) =>
    request<JobSourceRow>(`/admin/job-sources/${key}/crawl-tier`, { method: "PUT", body: { crawl_tier } }),
  telegramSync: (key: string) =>
    request<{ drain: unknown; run: { status?: string; jobs_discovered?: number; companies_created?: number } }>(
      `/admin/job-sources/${key}/telegram-sync`,
      {
        method: "POST",
        body: { idempotency_key: `tg-sync-${key}-${Date.now()}`.slice(0, 80), force: true },
        timeoutMs: 180_000,
      },
    ),
  telegramPosts: (key: string) =>
    request<{ items: Array<{ id: string; telegram_message_id: number; text: string; ingest_status: string }> }>(
      `/admin/job-sources/${key}/telegram-posts`,
    ),
  saveInstructions: (
    key: string,
    body: {
      summary: string;
      steps: string[];
      login_required_to_search?: boolean;
      login_required_to_apply?: boolean;
      apply_modes?: string[];
      notes?: string;
    },
  ) => request<JobSourceRow>(`/admin/job-sources/${key}/instructions`, { method: "PUT", body }),
  saveSiteUrls: (key: string, body: { website_url?: string; career_page_url?: string }) =>
    request<JobSourceRow>(`/admin/job-sources/${key}/site-urls`, { method: "PUT", body }),
  discover: (key: string) =>
    request<{
      status?: string;
      discovered_count?: number;
      jobs_discovered?: number;
      jobs_updated?: number;
      duplicates?: number;
      companies_created?: number;
      failure_category?: string;
      error_message?: string;
    }>(`/admin/job-sources/${key}/discover`, {
      method: "POST",
      body: { idempotency_key: `manual-${key}-${Date.now()}`.slice(0, 80), force: true },
      timeoutMs: 180_000,
    }),
  health: () =>
    request<{
      discovery_enabled: boolean; sources_total: number; sources_enabled: number; sources_approved: number;
      telegram_sources?: number;
      telegram_sources_approved?: number;
      telegram_sources_pending?: number;
      job_portals?: number;
      job_portals_approved?: number;
      job_portals_pending?: number;
      companies?: number;
      companies_approved?: number;
      companies_pending?: number;
      company_careers?: number;
      social_media?: number;
      social_media_approved?: number;
      social_media_pending?: number;
      jobs_discovered?: number;
      sources_crawling?: number;
      sources_failed?: number;
      last_success_at: string | null; failure_count: number; rate_limit_count: number; running: number;
    }>("/admin/job-sources/health"),
  setCredential: (key: string, body: { username?: string; password?: string; secret?: string }) =>
    request<{
      key: string;
      credential_configured: boolean;
      credential_username?: string;
      has_password?: boolean;
      has_secret?: boolean;
    }>(`/admin/job-sources/${key}/credential`, {
      method: "POST",
      body,
    }),
  revokeCredential: (key: string) =>
    request<{
      key: string;
      credential_configured: boolean;
      credential_username?: string;
      has_password?: boolean;
      has_secret?: boolean;
    }>(`/admin/job-sources/${key}/credential/revoke`, {
      method: "POST",
    }),
  runs: (key: string) =>
    request<{ items: Array<{
      id: string; status: string; jobs_discovered: number; jobs_updated: number; jobs_rejected: number;
      duplicates: number; expired: number; companies_created?: number; failure_category: string;
      error_message?: string; started_at: string | null; finished_at: string | null;
    }> }>(`/admin/job-sources/${key}/runs`).then((d) => d.items),
  candidates: (key: string) =>
    request<{
      source_key: string;
      source_name: string;
      jobs_count: number;
      applications_count: number;
      candidates_count: number;
      items: Array<{
        user_id: string;
        user_email: string;
        applications: number;
        applied: number;
        last_seen: string | null;
      }>;
    }>(`/admin/job-sources/${encodeURIComponent(key)}/candidates`),
};

export const adminStaff = {
  createMembership: (body: { user_id: string; role: string; department?: string }) =>
    request<{ id: string; user_id: string; role: string }>("/admin/staff/memberships", { method: "POST", body }),
  createAssignment: (body: { staff_user_id: string; candidate_user_id: string; scope: string }) =>
    request<{ id: string }>("/admin/staff/assignments", { method: "POST", body }),
  memberships: () => request<{ items: any[] }>("/admin/staff/memberships").then((d) => d.items),
  assignments: () => request<{ items: any[] }>("/admin/staff/assignments").then((d) => d.items),
  revokeMembership: (id: string) => request<{ id: string; status: string }>(`/admin/staff/memberships/${id}`, { method: "DELETE" }),
  revokeAssignment: (id: string) => request<{ id: string; status: string }>(`/admin/staff/assignments/${id}`, { method: "DELETE" }),
};

export const gmail = {
  status: () => request<{ configured: boolean; address: string; status?: string }>("/gmail"),
  store: (body: { address: string; app_password: string }) =>
    request<{ configured: boolean; address: string }>("/gmail", { method: "POST", body }),
  handoverComplete: () => request<{ handed_over: boolean; [k: string]: unknown }>("/gmail/handover-complete", { method: "POST" }),
  portalTasks: () => request<{ items: any[] }>("/gmail/portal-tasks").then((d) => d.items),
  mailLog: () => request<{ items: any[] }>("/gmail/mail-log").then((d) => d.items),
  skipReasons: () => request<{ items: any[] }>("/gmail/skip-reasons").then((d) => d.items),
};

export const staffPortals = {
  paste: (body: { url: string; company_name?: string }) =>
    request<{ portal: import("../types").EmployerPortal | null; message?: string }>("/internal/portals/paste", { method: "POST", body }),
  catalog: () => request<{ items: import("../types").EmployerPortal[] }>("/internal/portals/catalog").then((d) => d.items),
  trust: () => request<{ items: import("../types").CompanyTrust[] }>("/internal/portals/trust").then((d) => d.items),
  breaker: () => request<any>("/internal/portals/breaker"),
  telegram: () => request<any>("/internal/portals/telegram"),
  revealApprovals: () => request<{ items: any[] }>("/internal/portals/reveal-approvals").then((d) => d.items),
  mailHistory: (candidateId: string) =>
    request<{ items: import("../types").SentMail[] }>("/internal/portals/mail-history", { query: { candidate_id: candidateId } }).then((d) => d.items),
  mailbox: (candidateId: string, params: { folder: string; q?: string; page?: number }) =>
    request<import("../types").MailboxPage>(`/internal/portals/mailbox/${candidateId}/messages`, { query: params }),
  mailMessage: (candidateId: string, uid: string, folder: string) =>
    request<import("../types").MailMessage>(`/internal/portals/mailbox/${candidateId}/messages/${uid}`, { query: { folder } }),
  tasks: (candidateId: string) =>
    request<{ items: any[] }>("/internal/portals/tasks", { query: { candidate_id: candidateId } }).then((d) => d.items),
  completeTask: (taskId: string, body: { username: string; password: string }) =>
    request<{ id: string; status: string; username: string; resumed?: { job_id: string; outcome: string; message: string }[] }>(`/internal/portals/tasks/${taskId}/complete`, { method: "POST", body }),
  gmailStatus: (candidateId: string) => request<any>(`/internal/portals/gmail/${candidateId}`),
  gmailStore: (candidateId: string, body: { address: string; app_password: string }) =>
    request<any>(`/internal/portals/gmail/${candidateId}`, { method: "POST", body }),
  gmailHandover: (candidateId: string) => request<any>(`/internal/portals/gmail/${candidateId}/handover`, { method: "POST" }),
  mailApplyOptions: (candidateId: string) =>
    request<{
      resumes: { id: string; name: string; filename: string; is_default: boolean }[];
      jobs: { id: string; title: string; company: string; score: number }[];
      gmail: { configured: boolean; address: string };
    }>("/internal/portals/mail-apply/options", { query: { candidate_id: candidateId } }),
  mailApply: (body: {
    candidate_id: string; to_email: string; subject: string; body: string; job_id?: string; resume_id?: string;
  }) =>
    request<{ id: string; status: string; to_email: string; message_id?: string; error_message?: string }>(
      "/internal/portals/mail-apply",
      { method: "POST", body },
    ),
};

export const staff = {
  me: () => request<import("../types").StaffMe>("/staff/me"),
  candidates: () => request<{ items: import("../types").StaffCandidateRow[] }>("/staff/candidates").then((d) => d.items),
  candidate: (id: string) => request<import("../types").StaffCandidateRow>(`/staff/candidates/${id}`),
  refreshMatches: (id: string) =>
    request<{ refreshed: number; items: import("../types").StaffJobMatch[] }>(`/staff/candidates/${id}/matches/refresh`, { method: "POST" }),
  brief: (id: string) => request<import("../types").StaffJobJourney>(`/staff/candidates/${id}/brief`),
  logins: (id: string) =>
    request<{ items: import("../types").JobSiteLogin[] }>(`/staff/candidates/${id}/logins`).then((d) => d.items),
  saveLogin: (id: string, body: { site_key: string; username: string; password: string }) =>
    request<{ items: import("../types").JobSiteLogin[] }>(`/staff/candidates/${id}/logins`, { method: "PUT", body }).then((d) => d.items),
  testLogin: (id: string, siteKey: string) =>
    request<{ items: import("../types").JobSiteLogin[] }>(
      `/staff/candidates/${id}/logins/${encodeURIComponent(siteKey)}/test`, { method: "POST" },
    ).then((d) => d.items),
  confirmLogin: (id: string, siteKey: string, connected: boolean) =>
    request<{ items: import("../types").JobSiteLogin[] }>(
      `/staff/candidates/${id}/logins/${encodeURIComponent(siteKey)}/connected`, { method: "POST", body: { connected } },
    ).then((d) => d.items),
  autoSignup: (id: string, siteKey: string) =>
    request<{ job: import("../types").JobSiteSignupJob; items: import("../types").JobSiteLogin[] }>(
      `/staff/candidates/${id}/logins/${encodeURIComponent(siteKey)}/auto-signup`, { method: "POST" },
    ),
  retryAutoSignup: (id: string, siteKey: string) =>
    request<{ job: import("../types").JobSiteSignupJob; items: import("../types").JobSiteLogin[] }>(
      `/staff/candidates/${id}/logins/${encodeURIComponent(siteKey)}/auto-signup/retry`, { method: "POST" },
    ),
  profileFill: (id: string, siteKey: string) =>
    request<{
      id?: string; site_key: string; status: string; percent: number;
      missing_sections: string[]; filled_sections: string[]; last_error?: string;
    }>(`/staff/candidates/${id}/logins/${encodeURIComponent(siteKey)}/profile-fill`, { method: "POST" }),
  profileCompletions: (id: string) =>
    request<{
      items: Array<{
        site_key: string; status: string; percent: number;
        missing_sections: string[]; filled_sections: string[]; vaulted?: boolean;
      }>;
      apply_gate_percent: number;
    }>(`/staff/candidates/${id}/profile-completions`),
  startProfileSync: (id: string, body?: Record<string, unknown>) =>
    request<import("../types").AutomationRun>(`/staff/candidates/${id}/profile-sync/start`, { method: "POST", body: body || {} }),
  signupJobs: (id: string) =>
    request<{ items: import("../types").JobSiteSignupJob[] }>(`/staff/candidates/${id}/signup-jobs`).then((d) => d.items),
  reviewBrief: (
    id: string,
    body: { decision: "verify" | "clarify" | "pause" | "resume"; note?: string; expected_version?: number },
  ) => request<import("../types").StaffJobJourney>(`/staff/candidates/${id}/brief/review`, { method: "POST", body }),
  runSearch: (id: string) =>
    request<import("../types").JobSearchRun>(`/staff/candidates/${id}/brief/search`, { method: "POST" }),
  approveAndRun: (id: string) =>
    request<import("../types").JobSearchRun>(`/staff/candidates/${id}/brief/approve-and-run`, { method: "POST" }),
  jobs: (id: string, params: {
    q?: string; verdict?: string; scope?: string; source?: string; application?: string; min_score?: number; sort?: string;
    page?: number; page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.verdict) qs.set("verdict", params.verdict);
    if (params.scope) qs.set("scope", params.scope);
    if (params.source) qs.set("source", params.source);
    if (params.application) qs.set("application", params.application);
    if (params.min_score != null) qs.set("min_score", String(params.min_score));
    if (params.sort) qs.set("sort", params.sort);
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.page_size ?? 25));
    return request<import("../types").PipelineJobPage>(`/staff/candidates/${id}/jobs?${qs}`);
  },
  removeJob: (id: string, jobId: string, reason = "") =>
    request<{ id: string; removed: boolean }>(`/staff/candidates/${id}/jobs/${jobId}/remove`, { method: "POST", body: { reason } }),
  restoreJob: (id: string, jobId: string) =>
    request<{ id: string; removed: boolean }>(`/staff/candidates/${id}/jobs/${jobId}/restore`, { method: "POST" }),
  removeUnrelatedJobs: (id: string) =>
    request<{ removed: number }>(`/staff/candidates/${id}/jobs/remove-unrelated`, { method: "POST" }),
  runJobs: (id: string, runId: string, params: { q?: string; matched?: boolean; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.matched) qs.set("matched", "true");
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.page_size ?? 25));
    return request<import("../types").RunJobsPage>(`/staff/candidates/${id}/search-runs/${runId}/jobs?${qs}`);
  },
  jobDetail: (id: string, jobId: string) =>
    request<import("../types").PipelineJobDetail>(`/staff/candidates/${id}/jobs/${jobId}`),
  verifyJob: (id: string, jobId: string) =>
    request<import("../types").PipelineJobDetail>(`/staff/candidates/${id}/jobs/${jobId}/verify`, { method: "POST" }),
  approveJob: (id: string, jobId: string, note = "") =>
    request<{ result: import("../types").JobApplyResult; job: import("../types").PipelineJobDetail }>(
      `/staff/candidates/${id}/jobs/${jobId}/approve`, { method: "POST", body: { note } },
    ),
  rejectJob: (id: string, jobId: string, note = "") =>
    request<{ job: import("../types").PipelineJobDetail }>(
      `/staff/candidates/${id}/jobs/${jobId}/reject`, { method: "POST", body: { note } },
    ),
  applyJob: (id: string, jobId: string) =>
    request<{ result: import("../types").JobApplyResult; job: import("../types").PipelineJobDetail }>(
      `/staff/candidates/${id}/jobs/${jobId}/apply`, { method: "POST" },
    ),
  applications: (id: string) =>
    request<{ items: import("../types").PipelineApplication[] }>(`/staff/candidates/${id}/applications`).then((d) => d.items),
  interviews: (id: string) =>
    request<{ items: import("../types").CandidateInterview[] }>(`/staff/candidates/${id}/interviews`).then((d) => d.items),
  saveInterview: (id: string, body: import("../types").CandidateInterviewInput, interviewId?: string) =>
    request<import("../types").CandidateInterview>(
      `/staff/candidates/${id}/interviews${interviewId ? `/${interviewId}` : ""}`,
      { method: interviewId ? "PATCH" : "POST", body },
    ),
  deleteInterview: (id: string, interviewId: string) =>
    request<{ deleted: boolean }>(`/staff/candidates/${id}/interviews/${interviewId}`, { method: "DELETE" }),
  offers: (id: string) =>
    request<{ items: import("../types").CandidateOffer[] }>(`/staff/candidates/${id}/offers`).then((d) => d.items),
  saveOffer: (id: string, body: import("../types").CandidateOfferInput, offerId?: string) =>
    request<import("../types").CandidateOffer>(
      `/staff/candidates/${id}/offers${offerId ? `/${offerId}` : ""}`,
      { method: offerId ? "PATCH" : "POST", body },
    ),
  deleteOffer: (id: string, offerId: string) =>
    request<{ deleted: boolean }>(`/staff/candidates/${id}/offers/${offerId}`, { method: "DELETE" }),
  chats: () => request<{ items: import("../types").StaffChatSummary[] }>("/staff/chats").then((d) => d.items),
  chat: (id: string) => request<{ thread: SupportThread; messages: SupportMessage[]; me: string }>(`/staff/candidates/${id}/chat`),
  sendChat: (id: string, body: string) =>
    request<{ message: SupportMessage }>(`/staff/candidates/${id}/chat`, { method: "POST", body: { body } }),
  instituteOpsInbox: () =>
    request<{ items: InstituteOpsInboxItem[] }>("/staff/institute-ops/inbox").then((d) => d.items),
  instituteOpsThread: (instituteId: string) =>
    request<{ thread: SupportThread; messages: SupportMessage[] }>(`/staff/institute-ops/${instituteId}`),
  instituteOpsReply: (instituteId: string, body: string) =>
    request<{ message: SupportMessage }>(`/staff/institute-ops/${instituteId}`, { method: "POST", body: { body } }),
  preparations: (query: { candidate_id?: string } = {}) =>
    request<{ items: PreparationDetail[] }>("/staff/application-preparations", { query }).then((d) => d.items),
  preparation: (id: string) => request<PreparationDetail>(`/staff/application-preparations/${id}`),
  preparationEvents: (id: string) => request<{ items: PreparationEvent[] }>(`/staff/application-preparations/${id}/events`).then((d) => d.items),
  decide: (id: string, body: { decision: "approve" | "changes" | "hold" | "reject"; note: string; internal_note: string; expected_version: number }) =>
    request<PreparationDetail>(`/staff/application-preparations/${id}/decision`, { method: "POST", body }),
  askCandidate: (id: string) => request<{ message: SupportMessage }>(`/staff/application-preparations/${id}/ask-candidate`, { method: "POST" }),
  useBrief: (id: string) => request<PreparationDetail>(`/staff/application-preparations/${id}/use-brief`, { method: "POST" }),
  captureJd: (id: string) => request<PreparationDetail>(`/staff/application-preparations/${id}/capture-jd`, { method: "POST" }),
  serviceMode: (id: string) => request<{
    config: {
      operating_mode: string;
      enabled_workers: string[];
      consent_state: string;
      execution_paused: boolean;
      config_revision: number;
      candidate_budget_usd_monthly: number;
      assignment_reason: string;
    };
    history: { id: string; previous_mode: string; new_mode: string; reason: string; config_revision: number; created_at: string | null }[];
    pending_approvals: { id: string; action_type: string; status: string }[];
    quality_findings: { id: string; decision: string; stage: string; warnings: string[] }[];
    portal_readiness: { id: string; portal_key: string; account_state: string; mock: boolean }[];
    worker_activity: { id: string; task_type: string; status: string; workflow_id: string }[];
  }>(`/staff/candidates/${id}/service-mode`),
  assignServiceMode: (id: string, body: {
    operating_mode: "STANDARD" | "HYBRID" | "WORKFORCE";
    reason: string;
    enabled_workers?: string[];
    candidate_budget_usd_monthly?: number;
  }) => request<Record<string, unknown>>(`/staff/candidates/${id}/service-mode`, { method: "POST", body }),
  pauseServiceMode: (id: string, paused: boolean) =>
    request<Record<string, unknown>>(`/staff/candidates/${id}/service-mode/pause`, { method: "POST", body: { paused } }),
};

export const aiWorkforce = {
  serviceMode: () => request<{
    config: {
      operating_mode: string;
      consent_state: string;
      enabled_workers: string[];
      config_revision: number;
      candidate_budget_usd_monthly?: number;
      execution_paused?: boolean;
    };
    flags: Record<string, unknown>;
    ai_execution?: {
      execution_mode?: string;
      distinguisher?: string;
      platform_provider?: string;
      platform_model?: string;
      live_flag?: boolean;
      workforce_compatible?: boolean;
    };
  }>("/ai/service-mode"),
  consent: (granted: boolean) => request<Record<string, unknown>>("/ai/service-mode/consent", { method: "POST", body: { granted } }),
  overview: () => request<{
    operating_mode: string;
    workers: { worker_key: string; display_name: string; implementation_status?: string }[];
    workflows: { id: string; status: string; goal_summary: string; template_key: string }[];
    tasks: { id: string; workflow_id: string; task_type: string; status: string }[];
    message?: string;
  }>("/ai/workforce"),
  createGoal: (text: string) => request<{ workflow_id?: string; goal_id?: string }>("/ai/goals", { method: "POST", body: { text } }),
  approveTask: (taskId: string, approve = true) =>
    request<Record<string, unknown>>(`/ai/tasks/${taskId}/approve`, { method: "POST", body: { approve } }),
  approvals: () => request<{ items: { id: string; action_type: string; status: string; artifact_hash: string }[] }>("/ai/approvals"),
  quality: () => request<{ items: { id: string; decision: string; stage: string; warnings: string[]; blocking: boolean }[] }>("/ai/quality"),
  feedback: () => request<{ items: { id: string; feedback_kind: string; rating: number; comment: string }[] }>("/ai/feedback"),
  postFeedback: (body: { feedback_kind: string; rating?: number; comment?: string; target_ref?: string }) =>
    request<Record<string, unknown>>("/ai/feedback", { method: "POST", body }),
  portalsMatrix: () => request<{
    items?: {
      host?: string;
      portal_key?: string;
      capability?: string;
      status?: string;
      implementation_status?: string;
      notes?: string;
    }[];
    mock_portals?: Array<string | { host?: string; portal_key?: string; status?: string; capability?: string }>;
    mock_hosts?: string[];
    external_destinations?: Array<string | { host?: string; portal_key?: string }>;
    deferred_external?: string[];
    live_certification?: string;
    message?: string;
  }>("/ai/portals/matrix"),
  workers: () => request<{
    items: {
      worker_key: string;
      display_name: string;
      implementation_status?: string;
      role_summary?: string;
    }[];
  }>("/ai/workers"),
};

export const adminWorkforce = {
  control: () => request<{
    emergency_suspended: boolean;
    suspend_reason: string;
    flags: Record<string, unknown>;
    provider?: Record<string, unknown>;
    usage?: {
      month_spend_usd: number;
      open_reservations_usd: number;
      global_budget_usd_monthly: number;
      remaining_budget_usd: number;
      recent: { id: string; mode: string; provider: string; model: string; cost_usd: number; billable: boolean }[];
    };
  }>("/admin/workforce/control"),
  suspend: (suspended: boolean, reason: string) =>
    request<Record<string, unknown>>("/admin/workforce/emergency-suspend", { method: "POST", body: { suspended, reason } }),
  registry: () => request<{ items: { worker_key: string; display_name: string; implementation_status?: string }[]; count: number }>("/admin/workforce/registry"),
  monitor: () => request<{
    mode_distribution: Record<string, number>;
    task_statuses: Record<string, number>;
    workflow_count: number;
    open_ledger_claims: number;
    emergency_suspended: boolean;
    flags?: Record<string, unknown>;
    provider?: Record<string, unknown>;
    usage?: Record<string, unknown>;
    failed_tasks: { id: string; task_type: string; error_code: string }[];
  }>("/admin/workforce/monitor"),
  usage: () => request<{
    provider: Record<string, unknown>;
    usage: {
      month_spend_usd: number;
      open_reservations_usd: number;
      global_budget_usd_monthly: number;
      remaining_budget_usd: number;
      recent: { id: string; mode: string; provider: string; model: string; cost_usd: number; billable: boolean }[];
    };
  }>("/admin/workforce/usage"),
  providerTest: (authorizeBillable = false) =>
    request<{ billable: boolean; mode: string; provider?: string; model?: string; cost_usd?: number; message?: string }>(
      "/admin/workforce/provider-test",
      { method: "POST", body: { authorize_billable: authorizeBillable } },
    ),
};

export interface PreparationRow {
  id: string;
  status: string;
  version: number;
  job_id: string;
  validation_status: string;
  candidate_approval_status: string;
  agent_approval_status: string;
  submitted: boolean;
}

export const preparations = {
  list: () => request<{ items: PreparationDetail[]; consent: string }>("/application-preparations"),
  get: (id: string) => request<PreparationDetail>(`/application-preparations/${id}`),
  events: (id: string) => request<{ items: PreparationEvent[] }>(`/application-preparations/${id}/events`).then((d) => d.items),
  create: (jobId: string) => request<PreparationDetail>("/application-preparations", { method: "POST", body: { job_id: jobId, idempotency_key: `select-${jobId}`.slice(0, 80) } }),
  prepare: (id: string) => request<PreparationDetail>(`/application-preparations/${id}/prepare`, { method: "POST" }),
  answers: (id: string, answers: { key: string; answer: string }[]) =>
    request<PreparationDetail>(`/application-preparations/${id}/answers`, { method: "POST", body: { answers } }),
  changes: (id: string, note: string) => request<PreparationDetail>(`/application-preparations/${id}/changes`, { method: "POST", body: { note } }),
  approve: (id: string, consent: string, expectedVersion: number) =>
    request<PreparationDetail>(`/application-preparations/${id}/approve`, { method: "POST", body: { consent, expected_version: expectedVersion } }),
  withdraw: (id: string) => request<PreparationDetail>(`/application-preparations/${id}/withdraw`, { method: "POST" }),
  send: (id: string) => request<PreparationDetail>(`/application-preparations/${id}/agent-review`, { method: "POST" }),
  adminOverview: () => request<PreparationMonitor>("/admin/application-preparations"),
  adminRecent: (query?: Paged) => request<Page<PreparationMonitorRow>>("/admin/application-preparations/recent", { query }),
};

export const AUTHORIZATION_STATEMENT = "I authorize submission of this application for this job only. I can revoke it before it is consumed.";

export interface ExecutionAuthorization {
  id: string;
  preparation_id: string;
  version: number;
  status: string;
  employer_name: string;
  job_title: string;
  job_location: string;
  destination_url: string;
  resume_name: string;
  answers: { question?: string; answer?: string; key?: string }[];
  shared: string[];
  mode: string;
  human_assistance: boolean;
  expires_at: string | null;
  statement_required: string;
  integration_method?: string;
  permission_status?: string;
  data_categories?: string[];
  applies_to_this_application_only: boolean;
}

export interface ExecutionRequest {
  id: string;
  status: string;
  mode: string;
  employer_name: string;
  job_title: string;
  submitted: boolean;
  outcome_uncertain: boolean;
  confirmation_ref: string;
  simulated_confirmation?: boolean;
  version: number;
  preparation_id?: string;
  candidate_user_id?: string;
  candidate_email?: string;
  candidate_name?: string;
  cancel_requested?: boolean;
  created_at?: string;
  updated_at?: string;
  events: { from_status: string; to_status: string; reason: string; actor_type?: string }[];
}

export interface ExecutionMonitor {
  total: number;
  queued: number;
  running: number;
  human_interventions: number;
  confirmed_submissions: number;
  simulated_confirmations?: number;
  failed: number;
  uncertain: number;
  cancelled: number;
  duplicates_prevented: number;
  average_duration_seconds: number;
}

export const executions = {
  list: () => request<{ items: ExecutionRequest[] }>("/application-executions"),
  begin: (preparationId: string, resumeId: string) =>
    request<ExecutionAuthorization>("/application-executions/authorizations", { method: "POST", body: { preparation_id: preparationId, resume_id: resumeId } }),
  grant: (id: string, statement: string) =>
    request<ExecutionAuthorization>(`/application-executions/authorizations/${id}/grant`, { method: "POST", body: { statement } }),
  revoke: (id: string) => request<ExecutionAuthorization>(`/application-executions/authorizations/${id}/revoke`, { method: "POST" }),
  requestExecution: (authorizationId: string) =>
    request<ExecutionRequest>("/application-executions/requests", { method: "POST", body: { authorization_id: authorizationId, idempotency_key: `exec-${authorizationId}`.slice(0, 80) } }),
  mockRun: (id: string, scenario = "success") =>
    request<ExecutionRequest>(`/application-executions/${id}/mock-run`, { method: "POST", body: { scenario } }),
  cancel: (id: string) => request<ExecutionRequest>(`/application-executions/${id}/cancel`, { method: "POST" }),
  staffCancel: (id: string) => request<ExecutionRequest>(`/staff/application-executions/${id}/cancel`, { method: "POST" }),
  staffRun: (preparationId: string) =>
    request<ExecutionRequest>("/staff/application-executions/run", { method: "POST", body: { preparation_id: preparationId } }),
  staffManualApplied: (preparationId: string) =>
    request<{ application_id: string; status: string }>("/staff/application-executions/manual-applied", { method: "POST", body: { preparation_id: preparationId } }),
  adminCancel: (id: string) => request<ExecutionRequest>(`/admin/application-executions/${id}/cancel`, { method: "POST" }),
  staffList: () => request<{ items: ExecutionRequest[] }>("/staff/application-executions"),
  staffResolve: (id: string) =>
    request<ExecutionRequest>(`/staff/application-executions/${id}/interventions`, { method: "POST", body: { resolution: "human_confirmed" } }),
  monitoring: () => request<ExecutionMonitor>("/admin/application-executions/monitoring"),
  adminRequests: (query?: Paged) => request<Page<ExecutionMonitorRow>>("/admin/application-executions/requests", { query }),
  workers: () => request<{
    runtime_enabled: boolean;
    browser_workers_enabled: boolean;
    healthy_workers: number;
    unhealthy_workers: number;
    active_contexts: number;
    simulated_confirmations: number;
    submitted: number;
    workers: { name: string; state: string; browser_version: string; failure_count: number }[];
  }>("/admin/application-executions/workers"),
  destinations: () => request<{ items: {
    id: string; host: string; capability: string; mock_only: boolean; integration_method?: string;
    permission_status?: string; provider_permission_verified?: boolean; operator_recorded?: boolean;
    enabled?: boolean; credential_configured?: boolean;
  }[] }>("/admin/application-executions/destinations"),
  destinationRegister: (body: { host: string; display_name?: string; method?: string; provider_name?: string; terms_reference?: string }) =>
    request<any>("/admin/application-executions/destinations/register", { method: "POST", body }),
  destinationEvidence: (id: string, body: { terms_reference?: string; note?: string }) =>
    request<any>(`/admin/application-executions/destinations/${id}/evidence`, { method: "POST", body }),
  destinationApprove: (id: string) =>
    request<any>(`/admin/application-executions/destinations/${id}/approve`, { method: "POST" }),
  destinationReject: (id: string, body: { note?: string }) =>
    request<any>(`/admin/application-executions/destinations/${id}/reject`, { method: "POST", body }),
  destinationSuspend: (id: string, body: { note?: string }) =>
    request<any>(`/admin/application-executions/destinations/${id}/suspend`, { method: "POST", body }),
  destinationReinstate: (id: string) =>
    request<any>(`/admin/application-executions/destinations/${id}/reinstate`, { method: "POST" }),
  destinationExpire: (id: string) =>
    request<any>(`/admin/application-executions/destinations/${id}/expire`, { method: "POST" }),
};

export interface PreparationEvent {
  id: string;
  action: string;
  from_status: string;
  to_status: string;
  detail: { correction?: string; version?: number };
  created_at: string;
}

export interface PreparationMonitor {
  counts: Record<string, number>;
  total: number;
  submitted: number;
  failures: number;
  validation_required: number;
  candidate_review_pending: number;
  agent_review_pending: number;
  manual_preparations: number;
  invalidated_approvals: number;
  ai_live_results: number;
  recent_events: PreparationEvent[];
}

export interface PreparationMonitorRow {
  id: string;
  candidate_user_id: string;
  candidate_email: string;
  candidate_name: string;
  job_id: string;
  job_title: string;
  job_company: string;
  status: string;
  updated_at: string;
}

export interface ExecutionMonitorRow {
  id: string;
  status: string;
  destination: string;
  candidate_user_id: string;
  candidate_email: string;
  candidate_name: string;
  simulated_confirmation: boolean;
  cancel_requested?: boolean;
  updated_at: string;
}

export interface JobDescription {
  text: string;
  url: string;
  status: "" | "listing" | "captured" | "failed";
  source: string;
  captured_at: string | null;
  error: string;
}

export interface PipelineStage {
  key: "searched" | "verified" | "matched" | "resume" | "applied";
  label: string;
  number: number;
  state: "done" | "current" | "attention" | "blocked" | "pending";
  detail: string;
}

export interface ApplicationPipeline {
  stages: PipelineStage[];
  apply_url: string;
  /** Where the agent creates the candidate's account: the site's sign-up page, else its home, else the job link. */
  register_url: string;
  credentials: { kind: "portal_task" | "site_login"; site: string; site_key?: string; task_id: string | null; blocking: boolean } | null;
  /** True when this destination must be applied by hand (not yet submitted). */
  manual_only?: boolean;
  /** True only after a real employer submission / mark-applied. */
  submitted?: boolean;
}

export type PreparationStage = "review" | "ready" | "applying" | "with_candidate" | "applied" | "simulated" | "blocked" | "closed";

export interface PreparationDetail extends PreparationRow {
  job_description?: JobDescription;
  brief_can_approve?: boolean;
  run_readiness?: {
    ready: boolean;
    reason: string;
    run_id: string | null;
    manual_only?: boolean;
    job_url?: string;
    /** Playwright will open the employer apply page (not the local mock). */
    live?: boolean;
  };
  job_title?: string;
  job_company?: string;
  candidate_email?: string;
  candidate_name?: string;
  candidate_user_id?: string;
  updated_at?: string;
  created_at?: string;
  job_url?: string;
  job_source?: string;
  /** The strict genuine / doubt / scam check on the job behind this package. */
  verification?: import("../types").JobVerification | null;
  match_score?: number | null;
  application_status?: string | null;
  run_status?: string | null;
  /** Decided on the server: review | ready | applying | with_candidate | applied | blocked | closed. */
  stage?: PreparationStage;
  /** The five steps (searched, verified, matched, resume build, applied) and what the agent still has to add. */
  pipeline?: ApplicationPipeline;
  assessment?: {
    items?: { dimension: string; requirement: string; candidate_information: string; result: string; missing_information: string; explanation: string; manual_verification: boolean }[];
    missing?: string[];
    decision_support?: string;
  };
  package?: { provider?: string; ai_live?: boolean; missing?: string[]; grounding?: string; not_submitted?: boolean };
  answers?: { key: string; question: string; answer: string; required: boolean; answer_type: string; verification_status: string }[];
  customized_resume?: { source_resume_id?: string; customized_resume_id?: string; customized_text?: string; comparison?: string; original_preserved?: boolean; provider?: string; ai_live?: boolean };
  original_resume?: { id: string; name: string; filename: string; preview: string; master?: boolean; fallback?: boolean } | null;
  candidate_resumes?: { id: string; name: string; filename: string; is_default: boolean; generated: boolean; created_at: string; download_path: string }[];
  original_document?: { id: string; name?: string; filename: string; sha256: string; text: string; download_path: string } | null;
  customized_document?: { id: string; name?: string; filename: string; sha256: string; text: string; download_path: string } | null;
  approvals?: { id: string; version: number; role: string; created_at: string; withdrawn_at?: string | null; current: boolean; invalidated: boolean }[];
  versions?: { version: number; provider: string; ai_live: boolean; resume_text: string; current: boolean }[];
  missing_information?: string[];
  manual_verification?: string[];
  unsupported?: { key: string; question: string }[];
  submission_authorized?: boolean;
}

export const referrals = {
  capture: (code: string, campaign?: string) =>
    request<{ referral_code: string; organization: string; redirect: string; kind?: string }>(`/r/${code}`, { query: { c: campaign } }),
  me: () =>
    request<{ referral_code: string; referral_path: string; attributed: number; converted: number }>("/referrals/me"),
};
