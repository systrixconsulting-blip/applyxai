/** Human-readable Campus OS SaaS package contents (stacked tiers). */

export const CAMPUS_SAAS_CODES = ["campus_free", "campus_learning", "campus_growth", "campus_commerce"] as const;

export type CampusSaasCode = (typeof CAMPUS_SAAS_CODES)[number];

export const MODULE_LABELS: Record<string, string> = {
  core: "Campus core (students, messages, dashboard)",
  placement: "Placement pipeline (applications, interviews, offers, reports)",
  white_label_site: "White-label site (brand, custom domain / subdomain)",
  courses: "Courses catalogue",
  trainers: "Trainers roster",
  live_classes: "Live classes",
  zoom: "Zoom BYOK meetings",
  registration: "Course registration",
  batches: "Batches",
  attendance: "Attendance",
  assessments: "Assessments / tests",
  certificates: "Certificates + public verify",
  blog: "Blog CMS",
  legal_pages: "Legal pages",
  social: "Social Studio",
  enquiry_crm: "Enquiry CRM / Kanban",
  whatsapp: "WhatsApp integration",
  referrals: "Referral codes",
  events: "Events / job drives",
  analytics: "Campus analytics",
  ai_site: "AI site builder",
  payments_byok: "Own payment gateway (BYOK)",
  fee_plans: "Student fees & pay links",
  fee_reminders: "Fee reminders",
  locations: "Multi-branch locations",
  rbac: "Staff roles / RBAC",
  document_vault: "Document vault",
  parent_portal: "Parent portal",
  audit_export: "Audit / export",
};

/** Features added at each tier (not repeating lower-tier bullets). */
export const TIER_NEW_FEATURES: Record<string, string[]> = {
  free: [
    "Students, messages, contact requests",
    "Placement pipeline",
    "White-label brochure site + brand + campus SMTP",
    "Platform billing for student advances",
    "1 location",
  ],
  learning: [
    "Everything in Free",
    "Courses, trainers, live classes, Zoom",
    "Registration, batches, attendance",
    "Assessments & certificates",
    "Blog + legal pages",
  ],
  growth: [
    "Everything in Learning",
    "Social Studio + AI drafts",
    "Enquiry CRM, WhatsApp, referrals",
    "Events / job drives",
    "Analytics + AI site UI",
  ],
  commerce: [
    "Everything in Growth",
    "Own payment gateway + fee plans / reminders",
    "Multi-branch locations",
    "Staff RBAC, document vault, parent portal",
    "Audit / export",
  ],
};

export const TIER_FROM_CODE: Record<string, string> = {
  campus_free: "free",
  campus_learning: "learning",
  campus_growth: "growth",
  campus_commerce: "commerce",
};

export function isCampusSaasCode(code: string) {
  return CAMPUS_SAAS_CODES.includes(code as CampusSaasCode);
}

export function includesForPlan(plan: {
  code: string;
  limits?: { campus_tier?: string; modules?: string[]; campus_saas?: boolean; [k: string]: unknown };
}): string[] {
  const tier = String(plan.limits?.campus_tier || TIER_FROM_CODE[plan.code] || "");
  if (tier && TIER_NEW_FEATURES[tier]) return TIER_NEW_FEATURES[tier];
  const modules = plan.limits?.modules;
  if (Array.isArray(modules) && modules.length) {
    return modules.map((m) => MODULE_LABELS[m] || m);
  }
  return ["See plan details"];
}

export function capsSummary(limits?: Record<string, unknown> | null): string[] {
  if (!limits) return [];
  const lines: string[] = [];
  const map: [string, string][] = [
    ["locations_max", "Locations"],
    ["staff_seats_max", "Staff seats"],
    ["courses_max", "Courses"],
    ["tests_max", "Assessments"],
    ["certs_per_year_max", "Certificates / year"],
    ["blog_posts_max", "Blog posts"],
    ["social_accounts_max", "Social accounts"],
    ["ai_gens_per_month_max", "AI generations / month"],
    ["storage_mb_max", "Storage (MB)"],
  ];
  for (const [key, label] of map) {
    const v = limits[key];
    if (v == null || v === "") continue;
    lines.push(`${label}: ${Number(v).toLocaleString()}`);
  }
  return lines;
}

export const TIER_LABEL: Record<string, string> = {
  free: "Free",
  learning: "Learning",
  growth: "Growth",
  commerce: "Commerce",
};

/** Dashboard module cards keyed by entitlement module (shown only when unlocked). */
export type CampusDashCard = {
  module: string;
  tier: "learning" | "growth" | "commerce";
  title: string;
  to: string;
  statKeys: string[];
  empty: string;
};

export const CAMPUS_DASH_CARDS: CampusDashCard[] = [
  { module: "courses", tier: "learning", title: "Courses", to: "/institute/courses", statKeys: ["courses", "courses_published"], empty: "Add your first course" },
  { module: "trainers", tier: "learning", title: "Trainers", to: "/institute/trainers", statKeys: ["trainers"], empty: "Add trainers" },
  { module: "live_classes", tier: "learning", title: "Live classes", to: "/institute/live-classes", statKeys: ["live_classes"], empty: "Schedule a class" },
  { module: "assessments", tier: "learning", title: "Tests", to: "/institute/assessments", statKeys: ["assessments"], empty: "Create an assessment" },
  { module: "certificates", tier: "learning", title: "Certificates", to: "/institute/certificates", statKeys: ["certificates"], empty: "Issue certificates" },
  { module: "blog", tier: "learning", title: "Blog", to: "/institute/cms/blog", statKeys: ["blog_posts"], empty: "Publish a post" },
  { module: "social", tier: "growth", title: "Social Studio", to: "/institute/social", statKeys: ["social_posts", "social_drafts", "social_accounts"], empty: "Draft a campaign" },
  { module: "enquiry_crm", tier: "growth", title: "Enquiry CRM", to: "/institute/enquiries", statKeys: ["enquiries", "contact_new"], empty: "No enquiries yet" },
  { module: "events", tier: "growth", title: "Events", to: "/institute/events", statKeys: ["events"], empty: "Plan a drive" },
  { module: "fee_plans", tier: "commerce", title: "Payments", to: "/institute/fees", statKeys: ["fees_due", "fees_paid"], empty: "No fee charges yet" },
  { module: "locations", tier: "commerce", title: "Locations", to: "/institute/locations", statKeys: ["locations"], empty: "Add a branch" },
  { module: "parent_portal", tier: "commerce", title: "Parents & docs", to: "/institute/parents-docs", statKeys: ["parent_links", "documents"], empty: "Link guardians or upload docs" },
];

export function formatPackageStat(key: string, value: number): string {
  const labels: Record<string, string> = {
    courses: "courses",
    courses_published: "published",
    trainers: "trainers",
    live_classes: "classes",
    assessments: "tests",
    certificates: "issued",
    blog_posts: "posts",
    social_posts: "posts",
    social_drafts: "drafts",
    social_accounts: "accounts",
    enquiries: "enquiries",
    contact_new: "new",
    events: "events",
    fees_due: "due",
    fees_paid: "paid",
    locations: "branches",
    parent_links: "links",
    documents: "files",
  };
  return `${value.toLocaleString()} ${labels[key] || key}`;
}
