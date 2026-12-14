export type Workspace = "app" | "admin" | "institute" | "partner" | "internal_agent";

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_verified: boolean;
  is_admin: boolean;
  created_at: string;
  last_login_at: string | null;
  workspace?: Workspace;
  staff_role?: string | null;
  staff_permissions?: string[];
  institute_id?: string | null;
  partner_id?: string | null;
  institute_status?: string | null;
  partner_status?: string | null;
  totp_enabled?: boolean;
  /** True when an active campus seat supplies the plan; personal billing is locked. */
  institute_managed?: boolean;
  /** True when the candidate is on a campus roster and can use institute chat. */
  institute_chat_available?: boolean;
  away_mode?: boolean;
  away_changed_at?: string | null;
  institute_name?: string | null;
  /** Campus colour theme. Present for institute admins and students on a campus seat. */
  frontend_theme?: string | null;
  /** Optional custom brand hex. Empty/null means use the named theme palette. */
  frontend_accent?: string | null;
  /** Campus brand shown in place of ApplyXAI when white label is on. */
  white_label?: InstituteWhiteLabel | null;
  referral_code?: string | null;
  /** Campus OS SaaS tier: free | learning | growth | commerce */
  institute_tier?: string;
  institute_tier_rank?: number;
  institute_plan_code?: string;
  institute_modules?: Record<string, boolean>;
  institute_caps?: Record<string, number>;
  saas_period_end?: string | null;
  saas_cancel_at_period_end?: boolean;
  saas_pending_plan_code?: string | null;
}

/** Training-center identity shown on candidate login (campus host, remembered, or seat email). */
export interface CampusLoginBrand {
  display_name: string;
  logo_url: string;
  theme: string;
  theme_accent?: string;
  support_email?: string;
  hide_platform_name: boolean;
  institute_type?: string;
  hostname?: string;
}

export type CampusMenuTarget =
  | "home"
  | "about"
  | "courses"
  | "trainers"
  | "certifications"
  | "blog"
  | "gallery"
  | "contact"
  | "verify"
  | "features"
  | "how"
  | "interview"
  | "advantage"
  | "placements"
  | "reviews"
  | "join"
  | "custom";

export type CampusMenuChild = {
  id: string;
  label: string;
  target: CampusMenuTarget;
  href?: string;
  enabled: boolean;
};

export type CampusMenuItem =
  | {
      id: string;
      kind: "link";
      label: string;
      target: CampusMenuTarget;
      href?: string;
      enabled: boolean;
    }
  | {
      id: string;
      kind: "group";
      label: string;
      enabled: boolean;
      children: CampusMenuChild[];
    };

/** Public brochure for one campus hostname. No seats, billing, or private settings. */
export interface CampusPublic {
  name: string;
  display_name: string;
  institute_type: string;
  status: string;
  hostname: string;
  theme: string;
  /** Public home page arrangement. One of classic, split, editorial, spotlight, studio. */
  layout?: string;
  logo_url: string;
  /** Browser tab icon for this campus host. Empty means platform default. */
  favicon_url?: string;
  /** Optional custom brand hex (#rrggbb). Empty means use the named theme palette. */
  theme_accent?: string;
  /** Browser / search title. Empty means use display_name. */
  seo_title?: string;
  /** Campus-written home page content. Empty strings mean "use the default". */
  headline: string;
  tagline: string;
  banner_url: string;
  cta_label: string;
  cta_url: string;
  /** True when campus SaaS tier is Learning+ (paid). Join CTA uses /register; free uses /login. */
  premium?: boolean;
  highlights_title?: string;
  highlights?: { title: string; body: string }[];
  advantages_title?: string;
  advantages_body?: string;
  advantages?: { title: string; body: string; image?: string }[];
  placements_title?: string;
  placements_intro?: string;
  placements?: {
    name: string;
    photo: string;
    company: string;
    location: string;
    package: string;
    designation: string;
  }[];
  reviews_title?: string;
  reviews_intro?: string;
  reviews?: { quote: string; name: string; detail: string; photo: string }[];
  steps_title?: string;
  steps?: string[];
  contact_title?: string;
  contact_note?: string;
  contact_email?: string;
  contact_phone?: string;
  contact_address?: string;
  contact_hours?: string;
  contact_cta_label?: string;
  contact_map_url?: string;
  /** Active campus branches. One item when a single office; multiple when multi-branch. */
  locations?: {
    id: string;
    name: string;
    address_line: string;
    city: string;
    state: string;
    postal_code: string;
    phone: string;
    is_primary?: boolean;
  }[];
  copyright?: string;
  courses_title?: string;
  courses_intro?: string;
  gallery_title?: string;
  gallery_intro?: string;
  gallery_item_ids?: string[];
  sections_enabled?: Record<string, boolean>;
  section_layouts?: Record<string, string>;
  section_home_counts?: Record<string, number>;
  features_title?: string;
  features_eyebrow?: string;
  features_body?: string;
  features?: { title: string; body: string; icon: string }[];
  how_title?: string;
  how_eyebrow?: string;
  how_body?: string;
  how_steps?: { title: string; body: string; icon: string; image: string }[];
  interview_title?: string;
  interview_eyebrow?: string;
  interview_body?: string;
  interview_image?: string;
  interview_visual_label?: string;
  interview_mock_title?: string;
  interview_mock_body?: string;
  interview_mock_points?: string[];
  interview_live_title?: string;
  interview_live_body?: string;
  interview_live_points?: string[];
  interview_highlights?: { label: string; text: string }[];
  about_title?: string;
  about_eyebrow?: string;
  about_body?: string;
  about_mission?: string;
  about_vision?: string;
  about_image?: string;
  about_highlights_title?: string;
  about_highlights?: { title: string; body: string }[];
  about_stats?: { value: string; label: string }[];
  about_story_title?: string;
  about_story_body?: string;
  about_story_image?: string;
  about_cta_label?: string;
  about_cta_url?: string;
  about_cta_body?: string;
  topbar_enabled?: boolean;
  topbar_note?: string;
  topbar_show_phone?: boolean;
  topbar_show_email?: boolean;
  topbar_show_hours?: boolean;
  topbar_show_social?: boolean;
  /** Public profile URLs for top-bar icons (https only). */
  social_links?: {
    facebook?: string;
    instagram?: string;
    linkedin?: string;
    youtube?: string;
    x?: string;
  };
  /** Editable public header menu (links + dropdown groups). */
  menu?: CampusMenuItem[];
  support_email: string;
  phone: string;
  hide_platform_name: boolean;
  setup_pending: boolean;
  suspended: boolean;
  /** Auto white-label payload for the candidate login form on this host. */
  login_brand?: CampusLoginBrand | null;
}

export interface EducationEntry {
  school: string;
  degree: string;
  field: string;
  start_year: string;
  end_year: string;
}

export interface WorkEntry {
  title: string;
  company: string;
  location: string;
  start: string;
  end: string;
  summary: string;
}

export interface ProfileCompletion {
  percent: number;
  missing: { section: string; label: string; hint?: string; ai?: boolean }[];
  weights: Record<string, number>;
}

export interface MasterProfileSections {
  personal: Record<string, unknown>;
  professional: Record<string, unknown>;
  education_extended: Record<string, unknown>;
  employment_extended: Record<string, unknown>;
  skills: Record<string, unknown>[];
  projects: Record<string, unknown>[];
  accomplishments: Record<string, unknown>;
  career: Record<string, unknown>;
  diversity: Record<string, unknown>;
  common_answers: CommonApplicationAnswer[];
}

export interface CommonApplicationAnswer {
  id: string;
  key: string;
  question: string;
  answer: string;
  answer_type: string;
  category?: string;
  verified?: boolean;
  profile_field?: string;
  created_at?: string;
  updated_at?: string | null;
}

export interface Profile {
  email: string;
  first_name: string;
  last_name: string;
  phone: string | null;
  headline: string | null;
  summary: string | null;
  current_title: string | null;
  current_company: string | null;
  experience_years: number | null;
  skills: string[];
  preferred_roles: string[];
  preferred_locations: string[];
  preferred_resume_template: string;
  education: EducationEntry[];
  work_history: WorkEntry[];
  master?: MasterProfileSections;
  photo_url?: string | null;
  updated_at?: string | null;
  completion?: ProfileCompletion;
}

export interface ResumeTemplate {
  id: string;
  name: string;
  description: string;
  accent: string;
  body_font: string;
  heading_font: string;
  layout: string;
  layout_label: string;
}

export type ProfileInput = Omit<Profile, "email">;

export interface SearchConfig {
  keywords: string[];
  location: string;
  easy_apply_only: boolean;
  experience_level: string[];
  job_type: string[];
  on_site: string[];
  companies: string[];
  date_posted: string;
  sort_by: string;
  salary_min: number | null;
  salary_max: number | null;
  extra: Record<string, unknown>;
}

export interface SearchConfigOut extends SearchConfig {
  configured: boolean;
  updated_at: string | null;
}

export type FieldType = "text" | "textarea" | "password" | "number" | "bool" | "select" | "list";

export interface FieldMeta {
  key: string;
  label: string;
  type: FieldType;
  help: string;
  section: string;
  advanced: boolean;
  options?: string[];
}

export interface PreferenceOptions {
  search: {
    experience_level: string[];
    job_type: string[];
    on_site: string[];
    date_posted: string[];
    sort_by: string[];
    extra_fields: FieldMeta[];
  };
  application_fields: FieldMeta[];
  profile_answer_fields?: FieldMeta[];
  run_settings_fields?: FieldMeta[];
}

export type Answers = Record<string, string | number | boolean | string[]>;

export interface Resume {
  id: string;
  name: string;
  filename: string;
  file_type: "pdf" | "docx";
  file_size: number;
  is_default: boolean;
  created_at: string;
  master_skills?: string[] | null;
  subskills_by_master?: Record<string, string[]> | null;
  ai_metadata?: Record<string, unknown> | null;
}

export interface ResumeAiPreview {
  gate_passed: boolean;
  match_score: number;
  missing_keywords: string[];
  fit_score: number | null;
  validation_warnings?: string[];
  patch?: Record<string, unknown> | null;
  disclaimer?: string;
}

export type ResumeTextExtraction = "pdf_text" | "ocr" | "pdf_text+ocr" | "docx";

export interface ResumeIntake {
  source: "ai" | "heuristic";
  text_extraction: ResumeTextExtraction;
  profile: Profile;
  cover_letter: string | null;
  master_skills_count: number;
  resume_id: string;
}

export type ApplicationStatus =
  | "discovered" | "queued" | "running" | "applied" | "failed" | "skipped" | "external" | "cancelled";

export const APPLICATION_STATUSES: ApplicationStatus[] = [
  "applied", "failed", "skipped", "external", "queued", "running", "discovered", "cancelled",
];

/** Contact details the employer published on the job posting (not your personal data). */
export interface PublishedContact {
  name?: string;
  email?: string;
  phone?: string;
  role?: string;
  link?: string;
}

export interface JobSummary {
  id: string;
  platform: string;
  external_id: string;
  title: string;
  company: string;
  location: string;
  job_url: string;
  work_setting: string;
  employment_type: string;
  experience_level: string;
  salary_min: number | null;
  salary_max: number | null;
  discovered_at: string;
  published_contacts?: PublishedContact[];
}

export interface JobDetail extends JobSummary {
  description: string;
}

export interface ResumeVersion {
  id: string;
  name: string;
  filename: string;
  file_type: string;
  created_at: string;
  is_default?: boolean;
  generated_by?: string | null;
  job_title?: string | null;
  company?: string | null;
  match_score?: number | null;
  fit_score?: number | null;
}

export interface Application {
  id: string;
  status: ApplicationStatus;
  applied_at: string | null;
  failure_reason: string;
  resume_id: string | null;
  automation_job_id: string | null;
  created_at: string;
  updated_at: string;
  job: JobSummary;
  resume?: ResumeVersion | null;
  generated_resumes?: ResumeVersion[];
}

export interface ApplicationDetail extends Application {
  job: JobDetail;
}

export interface ApplicationBrief {
  id: string;
  status: ApplicationStatus;
  applied_at: string | null;
}

export interface JobWithApplication extends JobSummary {
  application: ApplicationBrief;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Usage {
  plan: string;
  plan_name: string;
  period: string;
  resets_at: string;
  applications: { used: number; limit: number; remaining: number };
  resumes: { used: number; limit: number; remaining: number; unlimited?: boolean };
  mock_interviews?: { used: number; limit: number; remaining: number; unlimited?: boolean };
  jobs_discovered: number;
  runtime_seconds: number;
  limit_reached: boolean;
}

export type RunStatus = "queued" | "running" | "paused" | "completed" | "failed" | "cancelled";

export type AutomationRunKind = "job_apply" | "linkedin_profile_sync";

export interface AutomationRun {
  id: string;
  status: RunStatus;
  control: "run" | "pause" | "stop";
  dry_run: boolean;
  run_kind?: AutomationRunKind;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  current_job: string;
  total_jobs: number;
  successful_count: number;
  failed_count: number;
  skipped_count: number;
  error_message: string;
  stop_reason: "" | "user" | "plan_limit" | "admin";
  claimed: boolean;
  sources: Array<"linkedin" | "naukri">;
  switch_after: number | null;
  active_source: "linkedin" | "naukri";
  source_submitted: number;
}

export interface AgentDevice {
  id: string;
  name: string;
  platform: string;
  agent_version: string;
  paired_at: string | null;
  last_seen_at: string | null;
  online: boolean;
}

export interface DesktopAgentInfo {
  available: boolean;
  filename: string | null;
  size_bytes: number | null;
  zip?: { filename: string; size_bytes: number } | null;
}

export type ResumeRunMode = "default" | "tailor_if_gate";

export interface ResumeTailorOverview {
  mode: ResumeRunMode;
  resume_ai_available: boolean;
  master_skills_ready: boolean;
  can_tailor: boolean;
}

export interface CareerWorkflowSummary {
  id: string;
  status: string;
  daily_cap: number;
  applied_count: number;
  paused?: boolean;
  last_error?: string;
}

export interface AutomationOverview {
  active: AutomationRun | null;
  recent: AutomationRun[];
  devices: AgentDevice[];
  agent_online: boolean;
  readiness: { ready: boolean; problems: string[] };
  usage: Usage;
  resume_tailor?: ResumeTailorOverview;
  enabled_sources?: Array<"linkedin" | "naukri">;
  server_apply?: boolean;
  career_workflow?: CareerWorkflowSummary | null;
}

export interface RunLogLine {
  seq: number;
  ts: string;
  level: "info" | "warning" | "error";
  event: string;
  message: string;
}

export interface DashboardStats {
  applications_by_status: Record<ApplicationStatus, number>;
  total_applied: number;
  applied_today: number;
  success_rate: number | null;
  daily: { date: string; applied: number; failed: number }[];
  top_companies: { company: string; applied: number }[];
  recent_applications: Application[];
  automation: { active: AutomationRun | null; last: AutomationRun | null };
  usage: Usage;
  mock_interviews?: MockInterviewDashboardStats;
}

export interface Notification {
  id: string;
  type: string;
  title: string;
  body: string;
  link: string;
  read_at: string | null;
  created_at: string;
}

export type PlanKind = "personal" | "institute";

export interface Plan {
  code: string;
  name: string;
  price_cents: number;
  currency: string;
  interval: string;
  kind?: PlanKind;
  limits: {
    applications_per_month?: number;
    mock_interviews_per_month?: number;
    resumes?: number;
    resumes_unlimited?: boolean;
    resumes_per_month?: number;
    live_interviews_per_month?: number;
    seats?: number;
    white_label?: boolean;
    white_label_setup_cents?: number;
    gst_percent?: number;
    advance_percent?: number;
    campus_saas?: boolean;
    campus_tier?: string;
    modules?: string[];
    [key: string]: unknown;
  };
}

export type SubscriptionStatus = "pending" | "trialing" | "active" | "past_due" | "cancelled" | "expired";

export interface Subscription {
  id: string;
  plan: Omit<Plan, "limits">;
  status: SubscriptionStatus;
  provider: string;
  current_period_start: string | null;
  current_period_end: string | null;
  cancel_at_period_end: boolean;
  created_at: string;
}

export interface PaymentRecord {
  id: string;
  amount_cents: number;
  currency: string;
  status: string;
  method: string;
  description: string;
  paid_at: string | null;
}

export interface BillingOverview {
  provider: string;
  checkout_available?: boolean;
  /** True when null provider + PAYMENT_DEV_INSTANT_CHECKOUT (local only). */
  dev_instant_checkout?: boolean;
  razorpay_mode?: "test" | "live" | "unknown" | null;
  checkout_live?: boolean;
  subscription: Subscription | null;
  pending: Subscription | null;
  usage: Usage;
  payments: PaymentRecord[];
  managed_by_institute?: boolean;
  institute_name?: string | null;
}

export interface CheckoutOptions {
  key: string;
  subscription_id: string;
  name: string;
  description: string;
  currency?: string;
  prefill: { email: string; name: string };
  theme?: { color: string };
  modal?: { confirm_close?: boolean; escape?: boolean };
  razorpay_mode?: "test" | "live";
  test_hint?: string;
  provider?: string;
  url?: string;
  session_id?: string;
  publishable_key?: string;
}

export interface CheckoutResult {
  subscription: Subscription;
  checkout: CheckoutOptions | null;
  replaces: Subscription | null;
}

// ------------------------------------------------------------------------------------------ admin
export interface AdminAnalytics {
  users: { total: number; active: number; verified: number; admins: number; new_7d: number; new_30d: number; active_30d: number };
  subscriptions: { by_plan: { code: string; name: string; count: number }[]; mrr_cents: Record<string, number>; past_due: number };
  revenue_30d_cents: Record<string, number>;
  applications: { this_month_by_status: Record<ApplicationStatus, number>; daily: { date: string; applied: number; failed: number }[] };
  signups_daily?: { date: string; applied: number; failed: number }[];
  revenue_daily?: { date: string; applied: number; failed: number }[];
  automation: { active_runs: number; last_24h_by_status: Record<RunStatus, number>; devices: number; devices_online: number };
  mock_interviews: {
    total_sessions: number;
    this_month: number;
    by_status: Record<MockInterviewSessionStatus, number>;
    failed_feedback_jobs_24h: number;
    average_score?: number | null;
    scored_sessions?: number;
    daily?: { date: string; applied: number; failed: number }[];
  };
  live_interviews?: {
    total_sessions: number;
    this_month: number;
    by_status: Record<string, number>;
  };
}

export interface MockInterviewPresenterSettings {
  mode: "digital_human_3d" | "static_photo" | "live_stream";
  image_url: string;
  glb_url?: string;
  live_stream_url?: string;
  supports_barge_in?: boolean;
  supports_replay?: boolean;
}

export interface AdminUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  is_verified: boolean;
  is_admin: boolean;
  created_at: string;
  last_login_at: string | null;
  plan: string;
  plan_name: string;
  applications_this_month: number;
  /** Set when the account is internal staff (internal_agent, internal_agent_lead, internal_ops). */
  staff_role?: string | null;
}

export interface AdminUserDetail {
  user: AdminUser;
  usage: Usage;
  subscription: Subscription | null;
  subscriptions: Subscription[];
  payments: PaymentRecord[];
  runs: AutomationRun[];
  devices: AgentDevice[];
  applications_by_status: Record<ApplicationStatus, number>;
  resumes: number;
  candidate?: AdminCandidate;
}

export interface AdminCandidate {
  profile: {
    phone: string;
    headline: string;
    summary: string;
    current_title: string;
    current_company: string;
    experience_years: number | null;
    skills: string[];
    preferred_roles: string[];
    preferred_locations: string[];
    education: Record<string, unknown>[];
    work_history: Record<string, unknown>[];
  };
  search: {
    keywords: string[];
    location: string;
    easy_apply_only: boolean;
    experience_level: string[];
    job_type: string[];
    on_site: string[];
    date_posted: string;
    salary_min: number | null;
    salary_max: number | null;
  } | null;
  resume_list: { id: string; name: string; file_type: string; file_size: number; is_default: boolean; tailored: boolean; created_at: string | null }[];
  stats: {
    applications_total: number;
    applied_total: number;
    success_rate: number | null;
    mock_interviews_total: number;
    mock_average_score: number | null;
    live_interviews_total: number;
    live_average_score: number | null;
  };
  applications_daily: { date: string; applied: number; failed: number }[];
  recent_applications: {
    id: string; status: ApplicationStatus; title: string; company: string; location: string; job_url: string;
    failure_reason: string; applied_at: string | null; created_at: string | null;
  }[];
  mock_interviews: {
    id: string; status: MockInterviewSessionStatus; job_title: string; company: string; interview_types: string[];
    turn_count: number; overall_score: number | null; created_at: string | null;
  }[];
  live_interviews: {
    id: string; status: string; job_title: string; company: string; token: string; token_status: string;
    overall_score: number | null; lines: number; started_at: string | null; ended_at: string | null;
  }[];
  live_tokens: { unused: number; reserved: number; used: number; paid: { currency: string; amount_cents: number }[] };
  journey?: {
    steps: { key: string; label: string; done: boolean; at: string | null; optional: boolean }[];
    stopped_at: string | null;
    stopped_label: string | null;
    stopped_step: number | null;
    completed: number;
    total: number;
    last_activity_at: string | null;
  };
}

export interface WithOwner {
  user_id: string;
  user_email: string;
}

export type AdminPayment = PaymentRecord & WithOwner & { provider: string; refunded_cents?: number };
export type AdminSubscription = Subscription & WithOwner;
export type AdminRun = AutomationRun & WithOwner & { device: string };

export interface AdminCompany {
  company: string;
  users: number;
  user_emails: string[];
  jobs: number;
  applied: number;
  search_filters: number;
  last_seen: string | null;
  /** The company's own website and location, from web profiling; "" when unknown. */
  website?: string;
  location?: string;
  /** Favicon / mark URL derived from the company website. */
  logo_url?: string;
  /** What the AI concluded about this employer; null until it has looked. */
  ai?: { verdict: "genuine" | "doubt" | "scam"; confidence: number; company_type: string; summary: string } | null;
  /** Admin approved this employer as a company career job source. */
  verified_source?: boolean;
  /** A co-* career JobSource exists (verified or still pending approval). */
  has_job_source?: boolean;
}

export interface AdminCompanyJob {
  id: string;
  title: string;
  location: string;
  job_url: string;
  platform?: string;
  discovered_at?: string | null;
  applied: number;
  other: number;
  users: number;
  last_seen: string | null;
}

export interface AdminCompanyContact {
  name: string;
  email: string;
  phone: string;
  role: string;
  link: string;
  jobs: { title: string; job_url: string }[];
  origin?: "posting" | "web" | "both";
  sources?: { url: string; title?: string }[];
}

export interface AdminCompanyProfiling {
  status: "idle" | "running" | "ready" | "failed";
  last_enriched_at: string | null;
  error: string;
  sources_scraped: number;
}

export interface AdminCompanyExternalJobLink {
  url: string;
  title?: string;
  source_url?: string;
  known_in_app?: boolean;
}

export interface AdminCompanySourcePage {
  url: string;
  title?: string;
}

export interface AdminCompanyApplication {
  id: string;
  status: ApplicationStatus;
  applied_at: string | null;
  updated_at: string | null;
  failure_reason: string;
  user_id: string;
  user_email: string;
  job: {
    id: string;
    title: string;
    location: string;
    job_url: string;
    platform?: string;
  };
}

export interface AdminCompanyCandidate {
  user_id: string;
  user_email: string;
  applications: number;
  applied: number;
  in_search_filter: boolean;
  last_seen: string | null;
}

export interface CompanyIntelligenceBasic {
  registered_name?: string;
  brand_name?: string;
  logo_url?: string;
  website?: string;
  description?: string;
  industry?: string;
  sub_industry?: string;
  company_type?: string;
  founded_year?: number | null;
  headquarters?: string;
  employee_count_range?: string;
  parent_company?: string;
  subsidiaries?: string[];
  operating_status?: string;
  cin_registration_number?: string;
  stock_symbol?: string;
}

export interface CompanyIntelligenceLocations {
  headquarters_address?: string;
  corporate_office?: string;
  branch_offices?: string[];
  country?: string;
  state?: string;
  city?: string;
  pin_zip?: string;
  google_maps_url?: string;
  place_id?: string;
  plus_code?: string;
  latitude?: string;
  longitude?: string;
  street_address?: string;
  phone?: string;
  opening_hours?: string;
  development_centres?: string[];
  global_delivery_centres?: string[];
  remote_working_locations?: string[];
  hiring_locations?: string[];
}

export interface CompanyIntelligenceReputation {
  google_rating?: string;
  google_review_count?: string;
  glassdoor_rating?: string;
  glassdoor_review_count?: string;
  google_price_level?: string;
  maps_scraped_at?: string;
}

export interface CompanyIntelligenceCareers {
  careers_page_url?: string;
  job_search_page_url?: string;
  current_vacancies_note?: string;
  job_categories?: string[];
  hiring_departments?: string[];
  experience_levels?: string[];
  fresher_hiring?: boolean | null;
  experienced_hiring?: boolean | null;
  internship_opportunities?: boolean | null;
  graduate_programmes?: boolean | null;
  campus_recruitment?: boolean | null;
  walk_in_interviews?: boolean | null;
  apprenticeships?: boolean | null;
  remote_jobs?: boolean | null;
  hybrid_jobs?: boolean | null;
  contract_employment?: boolean | null;
  recruitment_process?: string;
  typical_interview_rounds?: string;
  recruitment_faqs_url?: string;
  public_recruitment_contact?: string;
  employee_referral_programme?: boolean | null;
}

export interface CompanyIntelligenceAts {
  provider_name?: string;
  portal_url?: string;
  job_listing_url_pattern?: string;
  application_url_pattern?: string;
  registration_page_url?: string;
  login_page_url?: string;
  candidate_account_required?: boolean | null;
  guest_application_supported?: boolean | null;
  email_verification_required?: boolean | null;
  mobile_otp_required?: boolean | null;
  captcha_present?: boolean | null;
  mfa_requirements?: string;
  resume_upload_formats?: string[];
  cover_letter_required?: boolean | null;
  mandatory_application_fields?: string[];
  candidate_profile_requirements?: string[];
  screening_questionnaire?: boolean | null;
  application_status_tracking?: boolean | null;
  automation_permission_status?: string;
  last_portal_verification_date?: string;
}

export interface CompanyIntelligenceSocial {
  linkedin?: string;
  facebook?: string;
  twitter?: string;
  instagram?: string;
  youtube?: string;
  github?: string;
  glassdoor?: string;
}

export interface CompanyIntelligence {
  basic?: CompanyIntelligenceBasic;
  locations?: CompanyIntelligenceLocations;
  reputation?: CompanyIntelligenceReputation;
  careers?: CompanyIntelligenceCareers;
  ats?: CompanyIntelligenceAts;
  social?: CompanyIntelligenceSocial;
  collected_at?: string | null;
  coverage?: { filled: number; total: number };
}

export interface CompanyMapsScrapeJobStats {
  searched?: number;
  parsed?: number;
  created?: number;
  updated?: number;
  skipped?: number;
  enriched?: number;
  errors?: string[];
}

export interface CompanyMapsScrapeJob {
  id: string;
  industry: string;
  city: string;
  state: string;
  country: string;
  limit: number;
  attestation: boolean;
  status: string;
  stats: CompanyMapsScrapeJobStats;
  error_message: string;
  started_at: string | null;
  finished_at: string | null;
  created_at: string | null;
}

export type SocialMediaPlatform = "facebook" | "instagram" | "telegram" | "linkedin";
export type SocialMediaSourceKind = "group" | "channel" | "page";
export type SocialMediaSourceStatus = "pending" | "approved" | "rejected";

export interface SocialMediaSource {
  id: string;
  platform: SocialMediaPlatform | string;
  source_kind: SocialMediaSourceKind | string;
  name: string;
  url: string;
  status: SocialMediaSourceStatus | string;
  notes: string;
  attestation: boolean;
  rejection_reason: string;
  created_by_user_id?: string | null;
  approved_by_user_id?: string | null;
  approved_at: string | null;
  created_at: string | null;
  updated_at?: string | null;
}

export interface SocialMediaSourceCounts {
  all: number;
  pending: number;
  approved: number;
  rejected: number;
  by_platform?: Record<string, number>;
}

export interface AdminCompanyDetail {
  company: string;
  users: number;
  jobs: number;
  applied: number;
  search_filters: number;
  locations: string[];
  /** Directory profile location (may differ from posting locations). */
  location?: string;
  last_seen: string | null;
  applicant_emails?: string[];
  search_filter_emails?: string[];
  status_breakdown?: Record<string, number>;
  applications?: AdminCompanyApplication[];
  applications_total?: number;
  candidates?: AdminCompanyCandidate[];
  contact_stats?: { total: number; from_postings: number; from_web: number };
  job_list: AdminCompanyJob[];
  contacts: AdminCompanyContact[];
  profiling?: AdminCompanyProfiling;
  source_pages?: AdminCompanySourcePage[];
  external_job_links?: AdminCompanyExternalJobLink[];
  website?: string;
  industry?: string;
  about?: string;
  logo_url?: string;
  /** Structured firmographics / locations / careers / ATS from web profiling. */
  intelligence?: CompanyIntelligence | null;
  ai?: CompanyAiReview | null;
  trust?: CompanyTrust | null;
  portals?: EmployerPortal[];
  /** Linked co-* company-career job source when this employer is in Job sources. */
  job_source?: {
    key: string;
    name: string;
    enabled: boolean;
    access_method?: string;
    authorization_status?: string;
    crawl_tier?: string;
    crawl_status?: string;
    crawl_priority?: number;
    crawl_interval_hours?: number | null;
    crawl_started_at?: string | null;
    next_crawl_at?: string | null;
    last_success_at?: string | null;
    last_error?: string;
    discovered_count?: number;
    duplicate_count?: number;
    failure_count?: number;
    website_url?: string;
    career_page_url?: string;
    authorized_url?: string;
    suspension_reason?: string;
    admin_verified?: boolean;
    verified_company?: boolean;
    company_name?: string;
    apply_instructions?: JobSourceApplyInstructions;
  } | null;
}

export interface AdminApplication extends WithOwner {
  id: string;
  status: ApplicationStatus;
  applied_at: string | null;
  updated_at: string | null;
  failure_reason: string;
  job: { title: string; company: string; location: string; job_url: string };
}

export type LogLevel = "info" | "warning" | "error";

export interface AdminLogLine extends WithOwner {
  ts: string;
  level: LogLevel;
  event: string;
  message: string;
  run_id: string;
}

export interface AdminAuditEntry {
  id: string;
  created_at: string;
  admin_email: string;
  action: string;
  target: string;
  target_user_id: string | null;
  details: Record<string, unknown>;
}

export interface AdminWorkers {
  celery: { broker: "ok" | "unreachable"; workers: string[] };
  devices: (AgentDevice & WithOwner & { running: boolean })[];
}

export interface EmployerPortal {
  id: string;
  host: string;
  company_key: string;
  company_name: string;
  ats_type: string;
  ats_tenant: string;
  career_url: string;
  account_policy: string;
  status: string;
  permission_status: string;
  enabled: boolean;
  approved_by_user_id: string | null;
  approved_at: string | null;
  review_due_at: string | null;
  suspension_reason: string;
  needs_email_verification: boolean;
  captcha_seen: boolean;
  known_fields: string[];
  success_count: number;
  fail_count: number;
  discovered_via: string;
  first_seen_at: string | null;
  last_checked_at: string | null;
}

export interface CompanyTrust {
  id: string;
  company_key: string;
  company_name: string;
  company_domain: string;
  verdict: string;
  trust_score: number;
  red_flags: string[];
  positive_signals: string[];
  summary: string;
  checked_at: string | null;
  expires_at: string | null;
}

export interface AdminEmailStatus {
  mode: "smtp" | "console";
  host: string;
  port: number;
  security: "ssl" | "starttls";
  from: string;
  authenticated: boolean;
  require_verification: boolean;
  verification_hours: number;
  frontend_url: string;
  unverified_users: number;
}

export interface TestEmailResult {
  delivered: boolean;
  mode: "smtp" | "console";
  source?: "campus" | "platform";
  error: string;
}

export type SeoPageKey = "home" | "login" | "register" | "privacy" | "terms" | "refund";

export interface SeoPageMeta {
  title: string;
  description: string;
  noindex: boolean;
}

export interface SiteSeoSettings {
  site_url: string;
  default_title: string;
  title_suffix: string;
  default_description: string;
  default_keywords: string;
  og_image_url: string;
  twitter_card: "summary" | "summary_large_image";
  robots_index: boolean;
  robots_disallow: string[];
  google_site_verification: string;
  bing_site_verification: string;
  pages: Record<SeoPageKey, SeoPageMeta>;
}

export interface PlatformCms {
  branding: {
    app_name: string;
    contact_email: string;
    footer_line: string;
    social_links: { twitter: string; linkedin: string; github: string };
  };
  banner: { enabled: boolean; message: string; tone: "info" | "warning" | "success" };
  landing: {
    hero_badge: string;
    hero_title: string;
    hero_subtitle: string;
    hero_cta_primary: string;
    hero_cta_secondary: string;
    hero_footnote: string;
    features_heading: string;
    features: { icon: string; title: string; text: string }[];
    steps_heading: string;
    steps: { title: string; text: string }[];
    pricing_heading: string;
    pricing_subtitle: string;
    faq_heading: string;
    faq: { question: string; answer: string }[];
    faq_contact_line: string;
  };
  legal: { privacy_md: string; terms_md: string; refund_md: string };
  seo: SiteSeoSettings;
}

export interface AuthEmailTemplate {
  subject: string;
  body: string;
  html: string;
  /** Institute outreach WhatsApp copy (institute_proposal only). */
  whatsapp?: string;
}

export interface EventNotificationTemplate {
  in_app_title: string;
  in_app_body: string;
  email_subject: string;
  email_body: string;
  email_html: string;
}

export interface EmailTemplates {
  auth: Record<string, AuthEmailTemplate>;
  events: Record<string, EventNotificationTemplate>;
}

export interface NotificationPreferences {
  types: Record<string, { email: boolean; label: string; description: string }>;
}

export interface OutreachCampaignSettings {
  keywords: string[];
  cities: string[];
  sources: string[];
  max_results: number;
  rotation_index: number;
  public_listing_attestation: boolean;
  last_outreach_send_at: string | null;
  next_outreach_send_at: string | null;
  send_interval_min_sec: number;
  send_interval_max_sec: number;
}

export interface OutreachPlatformSettings {
  firecrawl_api_key_configured: boolean;
  source: "database" | "environment" | "none" | string;
  campaign?: OutreachCampaignSettings;
  automation_enabled?: boolean;
  whatsapp_provider?: "bridge" | "cloud";
  whatsapp_cloud_configured?: boolean;
}

export interface AdminPlatformSettings {
  cms: PlatformCms;
  smtp: {
    enabled: boolean;
    host: string;
    port: number;
    security: "ssl" | "starttls";
    username: string;
    from_address: string;
    password_configured: boolean;
    mode: "smtp" | "console";
    source: "database" | "environment";
  };
  auth_email: {
    require_verification: boolean;
    verification_hours: number;
    password_reset_minutes: number;
    frontend_url: string;
  };
  notifications: Record<string, { email: boolean; label: string; description: string }>;
  email_templates: EmailTemplates;
  infrastructure: {
    app_env: string;
    app_version: string;
    database: string;
    redis_url_set: boolean;
    cors_origins: string[];
    payment_provider: string;
    payment_keys_configured: boolean;
  };
  ai: {
    enabled: boolean;
    primary_provider?: "openai" | "openai_compatible" | "gemini" | string;
    failover_order?: string[];
    providers?: Record<
      string,
      {
        enabled: boolean;
        base_url: string;
        api_key_configured: boolean;
        models: { fast: string; strong: string; embedding: string };
        workforce_models?: {
          default?: string;
          planning?: string;
          conversation?: string;
          documents?: string;
          classification?: string;
          semantic_qc?: string;
        };
        ready?: boolean;
      }
    >;
    provider: string;
    base_url: string;
    api_key_configured: boolean;
    models: { fast: string; strong: string; embedding: string };
    workforce_models?: {
      default?: string;
      planning?: string;
      conversation?: string;
      documents?: string;
      classification?: string;
      semantic_qc?: string;
    };
    workforce_provider_compatible?: boolean;
    features: {
      applications: boolean;
      resume: boolean;
      mock_interview?: boolean;
      profile_sync?: boolean;
      outreach?: boolean;
    };
    ready: boolean;
    resume_ready?: boolean;
    mock_interview_ready?: boolean;
    outreach_ready?: boolean;
    openai_compatible?: boolean;
    supports_stt?: boolean;
    supports_tts?: boolean;
    supports_vision?: boolean;
    supports_embeddings?: boolean;
    supports_streaming?: boolean;
    capability_notes?: string[];
    mock_interview_presenter?: MockInterviewPresenterSettings;
    elevenlabs_api_key_configured?: boolean;
    elevenlabs_api_key_source?: "database" | "environment" | "none";
    mock_interview_voice?: {
      provider: "elevenlabs" | "openai";
      elevenlabs_agent_id: string;
      elevenlabs_model_id: string;
    };
  };
  payments: {
    provider: "null" | "razorpay" | "stripe";
    key_id: string;
    key_secret_configured: boolean;
    webhook_secret_configured: boolean;
    ready: boolean;
    source: "database" | "environment";
    razorpay_mode: "test" | "live" | "unknown";
    live_checkout: boolean;
    test_checkout: boolean;
  };
  gst: GstPlatformSettings;
  live_interview?: {
    enabled: boolean;
    display_name: string;
    price_cents: number;
    currency: string;
  };
  job_sources?: {
    linkedin: boolean;
    naukri: boolean;
  };
  outreach?: OutreachPlatformSettings;
  captcha?: {
    enabled: boolean;
    provider: "twocaptcha" | "capsolver";
    api_key_configured: boolean;
    source: "database" | "environment" | "none";
  };
  unverified_users: number;
}

export interface GstPlatformSettings {
  enabled: boolean;
  legal_name: string;
  trade_name: string;
  address_line1: string;
  address_line2: string;
  city: string;
  state: string;
  state_code: string;
  pin: string;
  country: string;
  gstin: string;
  pan: string;
  sac_code: string;
  rate_percent: number;
  pricing_tax_exclusive: boolean;
  invoice_prefix: string;
  invoice_next_number: number;
  invoice_footer_note: string;
  configured?: boolean;
}

export interface GstPreviewTotals {
  base_cents: number;
  rate_percent: number;
  supplier_state_code: string;
  buyer_state_code: string;
  taxable_cents: number;
  cgst_cents: number;
  sgst_cents: number;
  igst_cents: number;
  total_cents: number;
}

export interface TaxInvoiceRecord {
  id: string;
  payment_id: string | null;
  user_id: string;
  invoice_number: string;
  status: string;
  issued_at: string | null;
  taxable_cents: number;
  cgst_cents: number;
  sgst_cents: number;
  igst_cents: number;
  total_cents: number;
  currency: string;
  created_at: string | null;
}

export interface SupportMessage {
  id: string;
  sender: "user" | "admin" | "agent" | "system" | "institute";
  kind: "text" | "payment_link" | "token" | "attachment" | string;
  body: string;
  meta: {
    url?: string; token?: string; amount_cents?: number; token_status?: "unused" | "reserved" | "used";
    staff_user_id?: string; staff_name?: string;
    answer_request?: AnswerRequest;
    filename?: string; mime?: string; path?: string;
  };
  created_at: string | null;
}

/** A job-site login. Only whether it is added is known to staff; the password is never returned to anyone. */
/** How the Internal Agent should search and apply on a public board / career site. */
export interface JobSourceApplyInstructions {
  summary: string;
  steps: string[];
  login_required_to_search: boolean;
  login_required_to_apply: boolean;
  apply_modes: string[];
  notes: string;
  updated_at?: string | null;
  is_custom?: boolean;
  registration_required?: boolean;
  registration_category?: "required" | "not_required";
}

export type JobSiteSignupJobStatus =
  | "queued"
  | "running"
  | "waiting_email_otp"
  | "waiting_sms_otp"
  | "succeeded"
  | "needs_agent"
  | "failed";

export interface JobSiteSignupJob {
  id: string;
  site_key: string;
  site_name: string;
  status: JobSiteSignupJobStatus;
  step: string;
  error_summary: string;
  expires_at: string | null;
  updated_at: string | null;
  created_at: string | null;
}

export interface JobSiteLogin {
  site_key: string;
  site_name: string;
  custom: boolean;
  added: boolean;
  updated_at: string | null;
  /** Public listings are searched without a login, so every approved source is ready for search. */
  ready_for_search: boolean;
  /** Where an account is created. The site's home page when no sign-up page is known (signup_exact is false). */
  signup_url: string;
  signup_exact: boolean;
  added_by: "" | "candidate" | "agent" | "system";
  test_status: "" | "untested" | "connected" | "failed" | "blocked";
  test_error: string;
  tested_at: string | null;
  /** The saved login signed in successfully, so the agent can apply on this site. */
  ready_to_apply: boolean;
  /** Present for the candidate's own list only. */
  username?: string;
  /** Board apply playbook for the Internal Agent. */
  apply_instructions?: JobSourceApplyInstructions | null;
  registration_required?: boolean;
  registration_category?: "required" | "not_required";
  /** Server can attempt unattended signup (known playbook, not LinkedIn/Facebook). */
  auto_signup_supported?: boolean;
  auto_signup_assisted_only?: boolean;
  signup_job?: JobSiteSignupJob | null;
  /** Staff/agent only — omitted from candidate and institute APIs. */
  website_url?: string;
  /** Staff/agent only — dedicated careers page when known. */
  career_page_url?: string;
}

/** An agent's request for the candidate to confirm application answers, answered inside the chat. */
export interface AnswerRequest {
  preparation_id: string;
  job: string;
  status: "open" | "answered" | "replaced";
  questions: { key: string; question: string; answer_type: string }[];
  answers?: Record<string, string>;
}

export interface StaffChatSummary {
  candidate_id: string;
  email: string;
  name: string;
  last_message: string;
  last_sender: string;
  last_message_at: string | null;
  awaiting_reply: boolean;
}

export interface JobBrief {
  id: string;
  status: "draft" | "submitted" | "clarification" | "verified";
  version: number;
  questions_confirmed: boolean;
  role_titles: string[];
  must_have_skills: string[];
  nice_to_have_skills: string[];
  locations: string[];
  work_settings: string[];
  job_types: string[];
  experience_levels: string[];
  industries: string[];
  companies_include: string[];
  companies_exclude: string[];
  sources: string[];
  experience_min: number | null;
  experience_max: number | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string;
  notice_period_days: number | null;
  description: string;
  auto_apply_enabled: boolean;
  auto_apply_active: boolean;
  min_score: number;
  daily_cap: number;
  consented_at: string | null;
  consent_revoked_at: string | null;
  agent_paused: boolean;
  submitted_at: string | null;
  verified_at: string | null;
  verified: boolean;
  review_note: string;
  last_search_at: string | null;
  missing: string[];
  history: { at: string; event: string; by: string; note: string }[];
}

export type JobBriefInput = Pick<
  JobBrief,
  | "role_titles" | "must_have_skills" | "nice_to_have_skills" | "locations" | "work_settings" | "job_types"
  | "experience_levels" | "industries" | "companies_include" | "companies_exclude" | "sources" | "experience_min"
  | "experience_max" | "salary_min" | "salary_max" | "salary_currency" | "notice_period_days" | "description"
>;

export interface JobSearchResultItem {
  job_id: string;
  title: string;
  company: string;
  score: number;
  outcome: "matched" | "applied" | "prepared" | "needs_input" | "needs_approval" | "blocked" | "skipped" | "failed" | "already_in_progress";
  reason: string;
  preparation_id: string | null;
}

export interface JobSearchRun {
  id: string;
  created_at: string;
  status: string;
  auto_apply: boolean;
  sources: string[];
  brief_version: number;
  scanned: number;
  jobs_found?: number;
  companies_found?: number;
  source_stats?: { key: string; name: string; status: string; found: number | null; ingested: number | null; error: string | null }[];
  matched: number;
  prepared: number;
  applied: number;
  skipped: number;
  desktop_run_id: string | null;
  results: JobSearchResultItem[];
  notes: string[];
}

export interface JourneyStep {
  key: "profile" | "questions" | "brief" | "verification" | "search";
  title: string;
  done: boolean;
  locked: boolean;
}

export interface JobJourney {
  steps: JourneyStep[];
  current: JourneyStep["key"];
  profile: { percent: number; required: number; done: boolean; missing: { section: string; label: string; hint: string }[] };
  questions: {
    total: number;
    answered: number;
    unanswered: string[];
    unanswered_count: number;
    pending_count: number;
    complete: boolean;
  };
  brief: JobBrief | null;
  agents: { name: string }[];
  agent_assigned: boolean;
  consent_statement: string;
  runs: JobSearchRun[];
  /** Total job-search runs for this user (badge); `runs` may be a recent subset on some endpoints. */
  runs_total?: number;
}

export interface JobBoardSearchLink {
  key: string;
  name: string;
  query: string;
  location: string;
  url: string;
  selected: boolean;
  apply_instructions?: JobSourceApplyInstructions | null;
}

export interface StaffJobJourney extends JobJourney {
  can_review: boolean;
  can_search: boolean;
  search_links?: JobBoardSearchLink[];
}

export interface JobSourceChoice {
  key: string;
  name: string;
  kind: "catalogue" | "agent" | "feed";
  available: boolean;
  detail: string;
}

export interface SupportThread {
  id: string;
  user_id?: string;
  email?: string;
  name?: string;
  institute_id?: string;
  institute_name?: string;
  channel?: string;
  candidate_user_id?: string;
  last_message_at: string | null;
}

export interface LiveInterviewTurn {
  role: "interviewer" | "candidate" | "suggestion";
  text: string;
  at?: string;
}

export interface LiveInterviewReport {
  overall_score?: number | null;
  summary?: string;
  knowledge_summary?: string;
  rubric_version?: number;
  rubric_overall?: number;
  rubric_scores?: MockInterviewRubricScore[];
  rubric_categories?: MockInterviewRubricCategory[];
  dimensions?: { key?: string; label?: string; score?: number; notes?: string }[];
  strengths?: string[];
  suggestions?: string[];
  question_breakdown?: { question?: string; answer_quality?: string; notes?: string }[];
  sample_answers?: { question?: string; suggestion?: string }[];
}

export interface LiveInterviewSession {
  id: string;
  status: "active" | "completed";
  job_title: string;
  company: string;
  application_id: string | null;
  token?: string;
  transcript: LiveInterviewTurn[];
  feedback: LiveInterviewReport | null;
  started_at: string | null;
  ended_at: string | null;
  email?: string;
  token_status?: string;
}

export type HumanQuestionMatch = "contains" | "exact";

export interface HumanQuestion {
  id: string;
  match: HumanQuestionMatch;
  pattern: string;
  answer: string;
  field_types: string[];
  locked?: boolean;
  normalized_pattern?: string;
  input_type?: string;
  verified?: boolean;
  company?: string;
  job_title?: string;
  usage_count?: number;
  created_at?: string;
  updated_at?: string | null;
  last_used_at?: string | null;
}

export interface CustomQuestionsList {
  items: HumanQuestion[];
  total: number;
}

export interface AutomationSettingsOut {
  values: Record<string, unknown>;
  fields: FieldMeta[];
  defaults: Record<string, unknown>;
  warnings: string[];
}

export interface PendingFormQuestion {
  id: string;
  label: string;
  question_type: string;
  options: string[];
  job_id?: string;
  job_title?: string;
  company?: string;
  needs_answer: boolean;
  has_saved_rule?: boolean;
  times_seen?: number;
  first_seen_at?: string;
  last_seen_at?: string;
}

export interface ApplicationPreferencesOut {
  answers: Record<string, unknown>;
  human_questions: HumanQuestion[];
  pending_form_questions: PendingFormQuestion[];
  ai_applications_enabled: boolean;
  user_information_all: string;
  ai_policy: { deny_label_contains: string[] };
  ai_available: boolean;
}

export type PublicSite = Pick<PlatformCms, "branding" | "banner" | "landing" | "legal" | "seo">;

export interface AdminPlan extends Plan {
  is_active: boolean;
  sort_order: number;
  provider_plan_id: string;
  subscribers: number;
}

export interface PlanUpdate {
  name: string;
  price_cents: number;
  applications_per_month: number;
  mock_interviews_per_month: number;
  resumes_per_month: number;
  live_interviews_per_month?: number;
  seats?: number;
  gst_percent?: number;
  advance_percent?: number;
  is_active: boolean;
  sort_order: number;
  white_label?: boolean;
  white_label_setup_cents?: number;
  locations_max?: number;
  staff_seats_max?: number;
  courses_max?: number;
  tests_max?: number;
  certs_per_year_max?: number;
  blog_posts_max?: number;
  social_accounts_max?: number;
  ai_gens_per_month_max?: number;
  storage_mb_max?: number;
}

export interface PlanCreate extends PlanUpdate {
  code: string;
  kind: PlanKind;
}

export interface SeatCounts {
  total: number;
  available: number;
  assigned: number;
  by_status: Record<string, number>;
}

export interface InstituteWhiteLabel {
  enabled: boolean;
  brand_name: string;
  logo_url: string;
  hide_platform_name: boolean;
  support_email: string;
}

export interface InstituteLinks {
  subdomain: string | null;
  custom_subdomain: string | null;
  custom_domain: string | null;
}

/** One campus address and where it stands. A null slot is shown as "Not added". */
export interface InstituteAddress {
  hostname: string;
  url: string;
  status: "active" | "pending" | "pending_verification" | "verified" | "waiting_approval" | "suspended" | "requested" | string;
  status_label: string;
  verification_status: string | null;
  routing_status: string | null;
  ssl_status: string | null;
  is_active: boolean;
  is_primary: boolean;
}

export interface InstituteAddresses {
  subdomain: InstituteAddress | null;
  custom_subdomain: InstituteAddress | null;
  custom_domain: InstituteAddress | null;
}

export interface InstituteSettings {
  timezone: string;
  notify_invites: boolean;
  notify_acceptances: boolean;
  notify_low_seats: boolean;
  low_seat_threshold: number;
  invite_expiry_days: number;
  invite_note: string;
  custom_domain: string;
  custom_subdomain: string;
  frontend_theme: string;
  frontend_accent: string;
  site_layout: string;
  white_label_enabled: boolean;
  brand_name: string;
  logo_url: string;
  favicon_url: string;
  hide_platform_name: boolean;
  support_email: string;
  site_seo_title: string;
  site_headline: string;
  site_tagline: string;
  site_banner_url: string;
  site_cta_label: string;
  site_cta_url: string;
  site_highlights_title: string;
  site_highlight_1_title: string;
  site_highlight_1_body: string;
  site_highlight_2_title: string;
  site_highlight_2_body: string;
  site_highlight_3_title: string;
  site_highlight_3_body: string;
  site_advantages_title: string;
  site_advantages_body: string;
  site_advantage_1_title: string;
  site_advantage_1_body: string;
  site_advantage_1_image: string;
  site_advantage_2_title: string;
  site_advantage_2_body: string;
  site_advantage_2_image: string;
  site_advantage_3_title: string;
  site_advantage_3_body: string;
  site_advantage_3_image: string;
  site_placements_title: string;
  site_placements_intro: string;
  site_placements: Array<{
    name: string;
    photo: string;
    company: string;
    location: string;
    package: string;
    designation: string;
  }>;
  site_reviews_title: string;
  site_reviews_intro: string;
  site_reviews: Array<{ quote: string; name: string; detail: string; photo: string }>;
  site_steps_title: string;
  site_step_1: string;
  site_step_2: string;
  site_step_3: string;
  site_contact_title: string;
  site_contact_note: string;
  site_contact_email: string;
  site_contact_phone: string;
  site_contact_address: string;
  site_contact_hours: string;
  site_contact_cta_label: string;
  site_contact_map_url: string;
  site_copyright: string;
  site_courses_title: string;
  site_courses_intro: string;
  site_gallery_title: string;
  site_gallery_intro: string;
  site_gallery_item_ids: string[];
  site_sections_enabled: Record<string, boolean>;
  site_section_layouts: Record<string, string>;
  site_section_home_counts: Record<string, number>;
  site_features_title: string;
  site_features_eyebrow: string;
  site_features_body: string;
  site_features: Array<{ title: string; body: string; icon: string }>;
  site_how_title: string;
  site_how_eyebrow: string;
  site_how_body: string;
  site_how_steps: Array<{ title: string; body: string; icon: string; image: string }>;
  site_interview_title: string;
  site_interview_eyebrow: string;
  site_interview_body: string;
  site_interview_image: string;
  site_interview_visual_label: string;
  site_interview_mock_title: string;
  site_interview_mock_body: string;
  site_interview_mock_points: string[];
  site_interview_live_title: string;
  site_interview_live_body: string;
  site_interview_live_points: string[];
  site_interview_highlights: Array<{ label: string; text: string }>;
  site_about_title: string;
  site_about_eyebrow: string;
  site_about_body: string;
  site_about_mission: string;
  site_about_vision: string;
  site_about_image: string;
  site_about_highlights_title: string;
  site_about_highlights: Array<{ title: string; body: string }>;
  site_about_stats: Array<{ value: string; label: string }>;
  site_about_story_title: string;
  site_about_story_body: string;
  site_about_story_image: string;
  site_about_cta_label: string;
  site_about_cta_url: string;
  site_about_cta_body: string;
  site_topbar_enabled: boolean;
  site_topbar_note: string;
  site_topbar_show_phone: boolean;
  site_topbar_show_email: boolean;
  site_topbar_show_hours: boolean;
  site_topbar_show_social: boolean;
  site_social_links: {
    facebook: string;
    instagram: string;
    linkedin: string;
    youtube: string;
    x: string;
  };
  site_menu: CampusMenuItem[];
  social_apps?: Record<string, { client_id?: string; redirect_uri?: string; client_secret_configured?: boolean }>;
  social_sandbox?: boolean;
  smtp_enabled: boolean;
  smtp_host: string;
  smtp_port: number;
  smtp_username: string;
  smtp_from_address: string;
  /** Write-only. The server never returns the mailbox password. */
  smtp_password: string;
  smtp_password_configured: boolean;
}

export interface Institute {
  id: string;
  name: string;
  email: string;
  contact_name: string;
  phone: string;
  institute_type: string;
  gstin: string;
  pan_number: string;
  status: string;
  partner_id: string | null;
  source: string;
  settings: InstituteSettings | Record<string, unknown>;
  links?: InstituteLinks;
  domains?: InstituteAddresses;
  seats: SeatCounts;
  created_at: string;
}

export interface InstituteSeat {
  id: string;
  subscription_id: string;
  status: string;
  created_at: string;
  assignment?: InstituteAssignment | null;
}

export interface InstituteLogin {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  is_verified: boolean;
  last_login_at: string | null;
  created_at: string | null;
}

export interface InstituteMember {
  id: string;
  user_id: string;
  email: string;
  name: string;
  role: string;
  status: string;
}

export interface InstitutePartnerBrief {
  id: string;
  organization: string;
  referral_code: string;
  status: string;
  kyc_status: string;
}

export type InstituteDomainType = "platform_subdomain" | "custom_apex" | "custom_subdomain";

export interface InstituteDomain {
  id: string;
  institute_id: string;
  hostname: string;
  domain_type: InstituteDomainType | string;
  verification_status: string;
  routing_status: string;
  ssl_status: string;
  is_primary: boolean;
  is_active: boolean;
  verified_at: string | null;
  activated_at: string | null;
  suspended_at: string | null;
  removed_at: string | null;
  reuse_after: string | null;
  released_at: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface DomainChallenge {
  domain_id: string;
  challenge_id: string;
  record_type: string;
  host: string;
  value: string;
  expires_at: string;
}

export interface InstituteDomainDnsCheck {
  domain_id: string;
  hostname: string;
  outcome: string;
  points_at_edge: boolean;
  message: string;
  routing_status: string;
  verification_status: string;
  ssl_status: string;
  is_active: boolean;
  changed: boolean;
  live_query: boolean;
}

export interface InstituteDomainCertificateIssue {
  issued: boolean;
}

export interface InstituteDomainCertificateReview {
  domain_id: string;
  hostname?: string;
  ssl_status: string;
  is_active: boolean;
  outcome: string;
  expires_at?: string;
}

export interface EdgeWildcardPlan {
  provider: string;
  publish: boolean;
  zone: string;
  change: { name: string; type: string; value: string };
  preserve: string[];
  message: string;
}

export interface EdgeInstallCheck {
  installable: boolean;
}

export interface AdminInstituteDetail {
  institute: Institute;
  dashboard: InstituteDashboard;
  login: InstituteLogin | null;
  partner: InstitutePartnerBrief | null;
  subscription: Subscription | null;
  subscriptions: Subscription[];
  payments: PaymentRecord[];
  students: InstituteAssignment[];
  invitations: InstituteAssignment[];
  seats: { counts: SeatCounts; items: InstituteSeat[] };
  reports: InstituteReports;
  members: InstituteMember[];
  commissions: PartnerCommission[];
  campus_entitlements?: {
    institute_tier?: string;
    institute_plan_code?: string;
    institute_modules?: Record<string, boolean>;
    saas_period_end?: string | null;
  };
}

/** What the institute recorded about a candidate. Every key is optional. */
export interface CandidateDetails {
  gender?: string;
  date_of_birth?: string;
  street?: string;
  city?: string;
  state?: string;
  postal_code?: string;
  course?: string;
  batch?: string;
  roll_number?: string;
  qualification?: string;
  field_of_study?: string;
  institution?: string;
  passing_year?: string;
  guardian_name?: string;
  guardian_phone?: string;
  fee_category?: string;
  /** training = campus only; placement = ApplyXAI agents after advance. */
  enrollment_track?: "training" | "placement" | string;
  placement_pushed_at?: string;
  placement_order_id?: string;
}

export interface InstituteAssignment {
  id: string;
  details?: CandidateDetails;
  candidate_email: string;
  candidate_name?: string | null;
  candidate_phone?: string | null;
  student_user_id: string | null;
  seat_id: string | null;
  status: string;
  note: string;
  enrollment_track?: "training" | "placement" | string;
  placement_pushed_at?: string | null;
  /** Placement advance paid (seat unlocked). */
  placement_advance_paid?: boolean;
  /** Final/balance placement fee paid (partner commission may accrue). */
  placement_fee_complete?: boolean;
  /** Remaining balance in paise when advance paid and fee incomplete. */
  balance_due_cents?: number;
  accepted_at: string | null;
  released_at: string | null;
  created_at: string;
  expires_at?: string | null;
  activity?: Pick<InstituteStudentActivity, "searched" | "applied" | "skipped" | "failed">;
}

export interface InstituteStudentUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  is_verified: boolean;
  last_login_at: string | null;
  created_at: string | null;
}

export interface InstituteStudentDetail {
  assignment: InstituteAssignment;
  user: InstituteStudentUser | null;
  activity: {
    searched: number;
    applied: number;
    skipped: number;
    failed: number;
    success_rate: number | null;
  };
  applications_by_status: Record<string, number>;
  /** Applied and failed counts per day for the last 30 days. Counts only, never job details. */
  applications_daily?: { date: string; applied: number; failed: number }[];
  candidate: AdminCandidate | null;
}

export interface Partner {
  id: string;
  user_id: string;
  organization: string;
  contact_name: string;
  phone: string;
  referral_code: string;
  status: string;
  kyc_status: string;
  commission_mode: string;
  commission_bps: number;
  commission_flat_cents: number;
  gstin: string;
  pan_number: string;
  payout_account: string;
  payout_ifsc: string;
  kyc_documents: { id?: string; filename: string; note: string; uploaded_at: string }[];
  click_count: number;
  wallet: { accrued_cents: number; approved_cents: number; available_cents: number };
  created_at: string;
}

export interface PartnerCommission {
  id: string;
  institute_id: string | null;
  institute_name?: string | null;
  amount_cents: number;
  currency: string;
  commission_mode?: string;
  rate_bps: number;
  rate_flat_cents?: number;
  status: string;
  note: string;
  created_at: string;
}

export interface PartnerPayout {
  id: string;
  amount_cents: number;
  currency: string;
  status: string;
  note: string;
  processed_at: string | null;
  created_at: string;
}

export interface PartnerCampaign {
  id: string;
  name: string;
  code: string;
  click_count: number;
  note: string;
  path: string;
  created_at: string;
}

export interface InstituteStudentActivity {
  searched: number;
  applied: number;
  skipped: number;
  failed: number;
  success_rate: number | null;
  daily: { date: string; applied: number; failed: number }[];
}

/** Per-student billing: the institute pays per active student. No subscription. */
export interface InstitutePerStudentBilling {
  model: string;
  plan_code: string | null;
  plan_name: string;
  per_student_cents: number;
  currency: string;
  interval: string;
  active_students: number;
  monthly_total_cents: number;
  new_student_charge_cents: number;
  payer: string;
}

export interface InstitutePlacementStats {
  companies: number;
  jobs: number;
  /** Configured job sources feeding the catalogue (all platforms). */
  job_sources?: number;
  candidates: number;
  applications: number;
  interviews: number;
  job_offers: number;
}

export interface InstitutePackageUsage {
  key: string;
  label: string;
  used: number;
  max: number;
  pct: number;
}

export interface InstitutePackagePulse {
  tier: string;
  tier_rank: number;
  plan_code: string;
  modules: Record<string, boolean>;
  caps: Record<string, number>;
  stats: Record<string, number>;
  usage: InstitutePackageUsage[];
  unlocked_count: number;
  period_end?: string | null;
  premium: boolean;
}

export interface InstituteDashboard {
  institute: Institute;
  subscription: Subscription | null;
  billing?: InstitutePerStudentBilling;
  students: number;
  pending_invites: number;
  seats: SeatCounts;
  activity: InstituteStudentActivity;
  placement_stats?: InstitutePlacementStats;
  recent_assignments: InstituteAssignment[];
  package?: InstitutePackagePulse;
}

export interface InstitutePlacementStudent {
  assignment_id: string;
  student_user_id: string;
  name: string;
  email: string;
  searched: number;
  applied: number;
  failed: number;
  skipped: number;
  external: number;
  success_rate: number | null;
}

export interface InstitutePlacementCompany {
  company: string;
  applied: number;
  students: number;
}

export interface InstitutePlacementApplication {
  id: string;
  student_name: string;
  student_email: string;
  job_title: string;
  company: string;
  status: string;
  applied_at: string | null;
  updated_at: string | null;
}

/** Placement pipeline for campus students. ApplyXAI records applications
 * submitted, not employer offers or hires. */
export interface InstitutePlacementReport {
  students: number;
  students_with_applications: number;
  students_applied: number;
  applications_by_status: Record<string, number>;
  searched: number;
  applied: number;
  failed: number;
  skipped: number;
  success_rate: number | null;
  average_applications_per_student: number;
  daily: { date: string; applied: number; failed: number }[];
  top_companies: InstitutePlacementCompany[];
  per_student: InstitutePlacementStudent[];
  recent_applications: InstitutePlacementApplication[];
}

export interface InstituteReports {
  seats: SeatCounts;
  assignments_by_status: Record<string, number>;
  placement: InstitutePlacementReport;
}

/** Message submitted on a campus public contact page. */
export interface InstituteContactRequest {
  id: string;
  institute_id: string;
  name: string;
  email: string;
  phone: string;
  subject: string;
  message: string;
  status: "new" | "read" | "archived" | string;
  hostname: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface InstituteContactRequestSummary {
  new: number;
  read: number;
  archived: number;
  total: number;
}

/** Enquiry market view built from past campus student job searches/applications. */
export interface InstituteEnquiryMarket {
  query: string;
  tokens: string[];
  students_searched: number;
  jobs_available: number;
  applications_submitted: number;
  students_applied: number;
  max_package: { amount: number; currency: string; label: string } | null;
  salary_samples: number;
  top_companies: { company: string; jobs: number; applied: number }[];
  top_titles: { title: string; jobs: number }[];
  sample_jobs: {
    id: string;
    title: string;
    company: string;
    platform: string;
    location: string;
    package: { amount: number; currency: string; label: string } | null;
    students_touched: number;
    applications_submitted: number;
  }[];
  recorded_placements: { role: string; company: string; student: string; year: string }[];
  note: string;
}

export interface PartnerDashboard {
  partner: Partner;
  institutes: number;
  recent_institutes: Institute[];
  recent_commissions: PartnerCommission[];
  referral_path: string;
}

export interface AdminPartnerDetail extends PartnerDashboard {
  login: InstituteLogin | null;
  institute_list: Institute[];
  commissions: PartnerCommission[];
  payouts: PartnerPayout[];
  campaigns: PartnerCampaign[];
  reports: {
    institutes_by_status: Record<string, number>;
    commissions_by_status: Record<string, number>;
    payouts_by_status: Record<string, number>;
  };
}

export type InterviewType = "behavioral" | "technical" | "hr" | "mixed";
export type MockInterviewSessionStatus = "active" | "completed" | "abandoned";
export type MockInterviewMessageRole = "interviewer" | "candidate";

export interface MockInterviewDashboardStats {
  total: number;
  by_status: Record<MockInterviewSessionStatus, number>;
  average_score: number | null;
  best_score: number | null;
  completed_with_score: number;
  recent: {
    id: string;
    status: MockInterviewSessionStatus;
    turn_count: number;
    overall_score: number | null;
    job_title: string;
    company: string;
    created_at: string;
  }[];
}

export interface MockInterviewMessage {
  id: string;
  role: MockInterviewMessageRole;
  content: string;
  meta?: Record<string, unknown> | null;
  created_at: string;
}

/** An application with its per-job mock interview allowance (limit/remaining are null when unlimited). */
export interface MockInterviewJob {
  application_id: string;
  job_title: string;
  company: string;
  location: string;
  status: ApplicationStatus;
  applied_at: string | null;
  used: number;
  limit: number | null;
  remaining: number | null;
  active_session_id: string | null;
}

export interface MockInterviewSessionSummary {
  id: string;
  application_id: string;
  interview_types: InterviewType[];
  status: MockInterviewSessionStatus;
  turn_count: number;
  context_snapshot: Record<string, string>;
  feedback?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
  overall_score?: number | null;
  max_duration_seconds: number;
  max_questions?: number;
  ends_at: string;
  seconds_remaining?: number | null;
}

export interface MockInterviewSessionDetail extends MockInterviewSessionSummary {
  messages: MockInterviewMessage[];
}

export interface MockInterviewTurnResult {
  candidate_message: MockInterviewMessage;
  interviewer_message: MockInterviewMessage;
  should_end: boolean;
  turn_count: number;
  audio_base64: string;
  audio_mime: string;
}

export interface MockInterviewFeedbackJob {
  job_id: string;
  session_id: string;
  operation: string;
  status: "queued" | "running" | "succeeded" | "failed";
  attempt_count: number;
  error_code?: string | null;
  error_message?: string | null;
  presentation_frame_count: number;
  created_at?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
}

export interface MockInterviewCompleteResult {
  session?: MockInterviewSessionDetail;
  feedback?: MockInterviewFeedback;
  job?: MockInterviewFeedbackJob;
}

export interface MockInterviewRubricScore {
  id: number;
  key: string;
  label: string;
  category_id: string;
  category_label: string;
  score: number | null;
  notes?: string | null;
}

export interface MockInterviewRubricCategory {
  category_id: string;
  category_label: string;
  average_score: number | null;
  parameters_scored: number;
  parameters_total: number;
}

export type MockInterviewBehaviorStatus = "ok" | "concern" | "not_observable" | "na" | string;

export interface MockInterviewBehaviorParameter {
  id: number;
  category_id: string;
  category_label: string;
  key: string;
  label: string;
  score?: number | null;
  status?: MockInterviewBehaviorStatus;
  detected?: boolean;
  notes?: string;
}

export interface MockInterviewBehaviorCategory {
  category_id: string;
  category_label: string;
  average_score?: number | null;
  parameters_scored?: number;
  parameters_total?: number;
  concerns_detected?: number;
}

export interface MockInterviewAnalysisMeta {
  generated_at?: string;
  message_count?: number;
  candidate_turns?: number;
  presentation_frames_analyzed?: number;
  behavior_parameters_total?: number;
  behavior_concerns?: number;
  rubric_version?: number;
  behavior_analysis_version?: number;
  includes?: string[];
}

export interface MockInterviewFeedback {
  overall_score?: number;
  analysis_meta?: MockInterviewAnalysisMeta;
  rubric_version?: number;
  rubric_overall?: number;
  rubric_scores?: MockInterviewRubricScore[];
  rubric_categories?: MockInterviewRubricCategory[];
  knowledge_summary?: string;
  dimensions?: { key: string; label: string; score: number; notes: string }[];
  question_breakdown?: {
    question: string;
    answer_quality: "strong" | "adequate" | "weak" | "missing" | string;
    notes: string;
  }[];
  presentation?: {
    available?: boolean;
    reason?: string;
    overall_score?: number;
    facial_expression?: { score: number; notes: string };
    eye_contact?: { score: number; notes: string };
    grooming?: { score: number; notes: string };
    professional_conduct?: {
      score?: number | null;
      issues?: string[];
      notes?: string;
    };
    behavior_analysis_version?: number;
    behavior_overall?: number | null;
    behavioral_parameters?: MockInterviewBehaviorParameter[];
    behavior_categories?: MockInterviewBehaviorCategory[];
    presentability_summary?: string;
  };
  answer_authenticity?: {
    overall: "human" | "mixed" | "bookish" | "ai_like" | "missing" | "unknown" | string;
    confidence?: number;
    signals?: string[];
    notes?: string;
  };
  strengths?: string[];
  improvements?: string[];
  sample_answers?: { question: string; suggestion: string }[];
  error?: string;
}

export interface OutreachScrapeJobStats {
  search_queries_run?: number;
  search_results?: number;
  unique_candidate_urls?: number;
  pages_attempted?: number;
  pages_scraped?: number;
  pages_failed?: number;
  candidates_seen?: number;
  leads_created?: number;
  leads_updated?: number;
  duplicates_skipped?: number;
  contacts_extracted?: number;
  contacts_syntax_valid?: number;
  profiles_enriched?: number;
  profiles_needs_review?: number;
  firecrawl_errors?: string[];
  partial?: boolean;
}

export interface OutreachScrapeJob {
  id: string;
  query: string;
  location: string;
  sources: string[];
  max_results: number;
  status: string;
  leads_found: number;
  leads_updated?: number;
  leads_enriched: number;
  stats?: OutreachScrapeJobStats;
  error_message: string;
  started_at: string | null;
  finished_at: string | null;
  created_at: string | null;
}

export interface OutreachLeadMessage {
  id: string;
  channel: string;
  subject: string;
  body: string;
  status: string;
  sent_at: string | null;
}

export interface OutreachWhatsappStatus {
  status: string;
  qr?: string | null;
  error?: string;
  ready?: boolean;
  session_id?: string;
  connected_at?: string | null;
  bridge_url?: string;
  inbound_enabled?: boolean;
  api_inbound_configured?: boolean;
  bridge_inbound_configured?: boolean;
}

export interface OutreachWhatsappRecentSend {
  lead_id: string;
  name: string;
  sent_at: string | null;
  preview: string;
}

export interface OutreachWhatsappChatThread {
  lead_id: string;
  display_name: string;
  status: string;
  whatsapp_phone: string;
  message_count: number;
  last_message: OutreachLeadChatMessage;
}

export interface OutreachProfileCompletion {
  score_before: number;
  score_after: number;
  searches_run: number;
  search_hits: number;
  urls_scraped: number;
  urls_skipped: number;
  snippets_used: number;
  hints: string[];
}

export interface OutreachBulkImportRow {
  line: string;
  status: "created" | "existing" | "invalid";
  lead_id?: string;
  display_name?: string;
  completeness_score?: number;
  enrich_queued?: boolean;
  enriched?: boolean;
  enrich_error?: string;
  completion?: OutreachProfileCompletion;
  error?: string;
}

export interface OutreachLeadDashboardStats {
  total: number;
  profile_completing: number;
  profile_completion_pending: number;
  completeness_full: number;
  enriched: number;
  discovered: number;
  sent: number;
  skipped_incomplete: number;
  by_status: Record<string, number>;
}

export interface OutreachBulkImportResult {
  created: number;
  existing: number;
  invalid: number;
  enrich_queued: number;
  items: OutreachBulkImportRow[];
}

export interface OutreachBulkActionRow {
  lead_id: string;
  ok: boolean;
  display_name?: string;
  completeness_score?: number;
  error?: string;
  score_before?: number;
  score_after?: number;
  completion?: OutreachProfileCompletion;
}

export interface OutreachBulkActionResult {
  action: "complete" | "enhance";
  succeeded: number;
  failed: number;
  items: OutreachBulkActionRow[];
}

export interface OutreachLeadChatMessage {
  id: string;
  channel: string;
  direction: "inbound" | "outbound" | string;
  body: string;
  created_at: string | null;
}

export interface OutreachLead {
  profile_completing?: boolean;
  id: string;
  job_id: string | null;
  source_platform: string;
  source_url: string;
  display_name: string;
  status: string;
  completeness_score: number;
  institute_id: string | null;
  profile: Record<string, unknown>;
  confidence: number;
  messages: OutreachLeadMessage[];
  whatsapp_phone?: string;
  hold_until?: string | null;
  next_send_at?: string | null;
  suppressed?: boolean;
  suppression?: {
    id: string;
    channels: string;
    reason: string;
    source: string;
    active: boolean;
    created_at?: string | null;
  } | null;
  created_at: string | null;
}

export interface CatalogueProduct {
  id: string;
  sku: string;
  name: string;
  category: string;
  segment: string;
  product_type: string;
  status: string;
  description: string;
  created_at: string;
  price_cents?: number;
  currency?: string;
}

export interface CataloguePrice {
  id: string;
  product_id: string;
  price_book_id: string;
  amount_cents: number;
  currency: string;
  status: string;
  published_at: string | null;
  created_at: string;
}

export interface PriceBook {
  id: string;
  code: string;
  name: string;
  currency: string;
  segment: string;
  status: string;
  created_at: string;
}

export interface StaffMe {
  workspace: string;
  role: string;
  permissions: string[];
}

export interface StaffCandidateRow {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  assignment_scope: string;
  is_active?: boolean;
  last_login_at?: string | null;
  joined_at?: string | null;
  assigned_at?: string | null;
  assignment_ends_at?: string | null;
  headline?: string;
  current_title?: string;
  current_company?: string;
  experience_years?: number | null;
  skills?: string[];
  preferred_roles?: string[];
  preferred_locations?: string[];
}

export interface StaffJobMatch {
  id: string;
  candidate_id: string;
  job_id: string;
  job_title: string;
  job_company: string;
  job_location: string;
  job_url: string;
  /** Job board or feed the listing came from. */
  job_source?: string;
  /** When the listing was found. */
  searched_at?: string | null;
  /** Null for a job the candidate applied to, skipped, or failed on that the match engine did not score. */
  score: number | null;
  confidence: string;
  comparable_count: number;
  dimensions_evaluated: number;
  matched_skills: string[];
  missing_skills: string[];
  positive_matches: string[];
  mismatches: string[];
  missing_information: string[];
  explanation: string;
  matched_at: string | null;
  /** What happened when this candidate applied to the job. Null when they have not. */
  application_status?: ApplicationStatus | null;
}

/** How the agent can apply: email the hiring contact, open a web apply link, or both. */
export type JobApplyVia = "mail" | "link" | "both" | "none";

export interface PipelineJob {
  id: string;
  title: string;
  company: string;
  location: string;
  source: string;
  job_url: string;
  discovered_at: string | null;
  score: number | null;
  application_status: string | null;
  /** Mail apply (hiring email), link apply (web URL), both, or none. */
  apply_via?: JobApplyVia;
  verification?: JobVerification | null;
  /** An agent took this job off the candidate's list. */
  removed?: boolean;
  removed_reason?: string;
}

export type JobScope = "relevant" | "all" | "removed";

export type PipelineJobPage = Page<PipelineJob> & {
  counts?: { genuine: number; doubt: number; blocked: number };
  scope?: JobScope;
  scope_counts?: Record<JobScope, number>;
  sources?: { key: string; count: number }[];
  /** The match score a job needs to count as relevant to what the candidate asked for. */
  relevant_min_score?: number;
  /** Listed jobs scored below the relevant line that `remove-unrelated` would take off the list. */
  unrelated?: number;
  /** Companies on this page the AI has not reviewed yet; the list refreshes until this is 0. */
  ai_pending?: number;
};

/** One job a search run looked at, with what the run did with it. */
export type RunJob = PipelineJob & { matched: boolean; outcome: string; reason: string; preparation_id: string | null };
export type RunJobsPage = Page<RunJob> & {
  counts: { all: number; matched: number };
  run: { id: string; scanned: number; jobs_found: number; min_score: number; created_at: string };
};

export interface JobVerification {
  verdict: "genuine" | "doubt" | "scam" | "unchecked";
  status: "genuine" | "doubt" | "approved" | "rejected" | "scam" | "unchecked";
  label: string;
  tone: "green" | "amber" | "red" | "slate";
  score: number | null;
  flags: { code: string; label: string }[];
  signals: { code: string; label: string }[];
  summary: string;
  decision: "" | "approved" | "rejected";
  decision_note: string;
  decided_at: string | null;
  checked_at: string | null;
  can_apply: boolean;
  needs_approval: boolean;
  blocked: boolean;
  ai?: { checked: boolean; summary: string; confidence: number | null; company_type: string };
}

/** What the AI concluded about one employer (reused for every job it posts). */
export interface CompanyAiReview {
  verdict: "genuine" | "doubt" | "scam";
  confidence: number;
  legitimacy: number;
  recognised: boolean;
  company_type: string;
  official_domains: string[];
  reasons: string[];
  red_flags: string[];
  summary: string;
  model: string;
  checked_at: string;
}

export interface PipelineJobDetail {
  id: string;
  title: string;
  company: string;
  location: string;
  source: string;
  job_url: string;
  application_url: string;
  employer_website: string;
  discovered_at: string | null;
  posted_at: string | null;
  expires_at: string | null;
  employment_type: string;
  work_setting: string;
  experience_level: string;
  experience_min: number | null;
  experience_max: number | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string;
  salary_period: string;
  education: string;
  industry: string;
  description: string;
  responsibilities: string;
  required_skills: string[];
  preferred_skills: string[];
  contacts: { name: string; email: string; phone: string; value: string }[];
  apply_via?: JobApplyVia;
  jd_status: string;
  verification: JobVerification;
  company_review: CompanyAiReview | null;
  match: null | {
    score: number; matched_skills: string[]; missing_skills: string[];
    experience: string; location: string; education: string; explanation: string;
  };
  auto_apply_min_score: number;
  application_status: string | null;
  removed?: boolean;
  preparation: null | { id: string; status: string };
  /** Five-step application progress for this candidate + job. */
  pipeline?: import("./services/endpoints").ApplicationPipeline;
  /** Full application package when one exists for this job. */
  package?: import("./services/endpoints").PreparationDetail | null;
}

/** One row of the admin job catalogue (every job any search found). */
export interface AdminJob {
  id: string;
  title: string;
  company: string;
  location: string;
  source: string;
  job_url: string;
  discovered_at: string | null;
  listing_status: string;
  candidates_matched: number;
  applied: number;
  verification?: JobVerification | null;
}

export interface AdminEntitlement {
  id: string; user_id: string; user_email: string; sku: string; status: "pending" | "active" | "expired" | "revoked";
  source_type: string; source_id: string; starts_at: string | null; ends_at: string | null; limits: Record<string, unknown>;
}

export type AdminJobPage = Page<AdminJob> & {
  counts: { genuine: number; doubt: number; blocked: number };
  sources: { key: string; count: number }[];
  ai_pending: number;
};

export type AdminJobDetail = Omit<PipelineJobDetail, "match" | "auto_apply_min_score" | "application_status" | "preparation" | "removed"> & {
  listing_status: string;
  candidates_matched: number;
  applied: number;
};

export interface JobApplyResult {
  outcome: string;
  message: string;
  preparation_id: string | null;
}

export interface PipelineApplication {
  id: string;
  job_id: string;
  job_title: string;
  company: string;
  location: string;
  source: string;
  job_url: string;
  status: string;
  applied_at: string | null;
  updated_at: string | null;
  interviews: number;
  offers: number;
}

export type InterviewStatus = "scheduled" | "completed" | "cancelled" | "no_show";
export type InterviewMode = "phone" | "video" | "onsite" | "assessment";
export type OfferStatus = "offered" | "negotiating" | "accepted" | "declined" | "withdrawn";

export interface CandidateInterviewInput {
  application_id: string | null;
  job_title: string;
  company: string;
  round_name: string;
  mode: InterviewMode;
  status: InterviewStatus;
  scheduled_at: string | null;
  interviewer: string;
  location_or_link: string;
  notes: string;
}

export interface CandidateInterview extends CandidateInterviewInput {
  id: string;
  created_at: string;
  updated_at: string;
}

export interface CandidateOfferInput {
  application_id: string | null;
  job_title: string;
  company: string;
  status: OfferStatus;
  compensation: string;
  offered_on: string | null;
  joining_on: string | null;
  notes: string;
}

export interface CandidateOffer extends CandidateOfferInput {
  id: string;
  created_at: string;
  updated_at: string;
}

/** Mail the agent sent for a candidate through "Mail apply". */
export interface SentMail {
  id: string; to_email: string; subject: string; status: string; error_message: string;
  body: string; attachment_name: string; created_at: string | null;
}

export type MailFolder = "inbox" | "sent" | "spam";

export interface MailSummary {
  uid: string; unread: boolean; subject: string; to: string; date: string | null;
  from: { name: string; email: string };
}

export interface MailboxPage {
  account: string; folder: MailFolder; q: string; page: number; page_size: number;
  total: number; folder_total: number; items: MailSummary[];
}

export interface MailMessage {
  uid: string; account: string; folder: MailFolder; unread: boolean; subject: string;
  from: { name: string; email: string }; to: string; cc: string; date: string | null;
  body: string; truncated: boolean; attachments: { name: string; type: string; size: number }[];
}
