/** Copy for the public campus page. Blank fields stay blank — no sample filler. */

export type CampusHighlight = { title: string; body: string; image?: string };
export type CampusPlacement = {
  name: string;
  photo: string;
  company: string;
  location: string;
  package: string;
  designation: string;
};
export type CampusReview = { quote: string; name: string; detail: string; photo: string };
export type CampusFeature = { title: string; body: string; icon: string };
export type CampusHowStep = { title: string; body: string; icon: string; image: string };
export type CampusInterviewHighlight = { label: string; text: string };

export const FEATURE_ICON_OPTIONS = [
  { value: "filter", label: "Discovery" },
  { value: "file-text", label: "Resume" },
  { value: "bot", label: "Apply" },
  { value: "bar-chart", label: "Tracking" },
  { value: "skip", label: "Skip" },
  { value: "shield", label: "Insights" },
  { value: "sliders", label: "Controls" },
] as const;

export type CampusPageInput = {
  name: string;
  headline?: string;
  tagline?: string;
  ctaLabel?: string;
  coursesTitle?: string;
  coursesIntro?: string;
  galleryTitle?: string;
  galleryIntro?: string;
  highlightsTitle?: string;
  highlights?: CampusHighlight[];
  stepsTitle?: string;
  steps?: string[];
  advantagesTitle?: string;
  advantages?: CampusHighlight[];
  placementsTitle?: string;
  placements?: CampusPlacement[];
  reviewsTitle?: string;
  reviews?: CampusReview[];
  contactTitle?: string;
  contactNote?: string;
  copyright?: string;
  featuresTitle?: string;
  featuresEyebrow?: string;
  featuresBody?: string;
  features?: CampusFeature[];
  howTitle?: string;
  howEyebrow?: string;
  howBody?: string;
  howSteps?: CampusHowStep[];
  interviewTitle?: string;
  interviewEyebrow?: string;
  interviewBody?: string;
  interviewImage?: string;
  interviewVisualLabel?: string;
  interviewMockTitle?: string;
  interviewMockBody?: string;
  interviewMockPoints?: string[];
  interviewLiveTitle?: string;
  interviewLiveBody?: string;
  interviewLivePoints?: string[];
  interviewHighlights?: CampusInterviewHighlight[];
};

function trim(value: string | undefined): string {
  return (value || "").trim();
}

function itemFilled(row: CampusHighlight | undefined): boolean {
  return Boolean(trim(row?.title) || trim(row?.body));
}

function placementFilled(row: CampusPlacement | undefined): boolean {
  return Boolean(
    trim(row?.name)
    || trim(row?.photo)
    || trim(row?.company)
    || trim(row?.location)
    || trim(row?.package)
    || trim(row?.designation),
  );
}

function reviewFilled(row: CampusReview | undefined): boolean {
  return Boolean(trim(row?.quote) || trim(row?.name) || trim(row?.detail) || trim(row?.photo));
}

function featureFilled(row: CampusFeature | undefined): boolean {
  return Boolean(trim(row?.title) || trim(row?.body));
}

function howStepFilled(row: CampusHowStep | undefined): boolean {
  return Boolean(trim(row?.title) || trim(row?.body) || trim(row?.image));
}

function interviewHighlightFilled(row: CampusInterviewHighlight | undefined): boolean {
  return Boolean(trim(row?.label) || trim(row?.text));
}

export function normalizeInterviewPoints(raw: unknown): string[] {
  const lines = Array.isArray(raw)
    ? raw.map((item) => String(item || "").trim())
    : String(raw || "").split(/\r?\n/).map((line) => line.trim());
  const out: string[] = [];
  for (const line of lines) {
    if (!line) continue;
    out.push(line.slice(0, 160));
    if (out.length >= 8) break;
  }
  return out;
}

const FEATURE_ICON_SET = new Set(FEATURE_ICON_OPTIONS.map((o) => o.value));

function normalizeFeatureIcon(raw: unknown): string {
  const icon = String(raw || "").trim().toLowerCase();
  if (FEATURE_ICON_SET.has(icon as (typeof FEATURE_ICON_OPTIONS)[number]["value"])) return icon;
  if (icon === "search") return "filter";
  if (icon === "resume") return "file-text";
  if (icon === "apply") return "bot";
  if (icon === "chart") return "bar-chart";
  if (icon === "controls") return "sliders";
  return "bot";
}

export function campusPageCopy(input: CampusPageInput) {
  const name = input.name.trim() || "this campus";
  const year = new Date().getFullYear();
  const advantages = (input.advantages || []).filter(itemFilled).map((item) => ({
    title: trim(item.title),
    body: trim(item.body),
    image: trim(item.image),
  }));
  const placements = (input.placements || []).filter(placementFilled).map((item) => ({
    name: trim(item.name),
    photo: trim(item.photo),
    company: trim(item.company),
    location: trim(item.location),
    package: trim(item.package),
    designation: trim(item.designation),
  }));
  const reviews = (input.reviews || []).filter(reviewFilled).map((item) => ({
    quote: trim(item.quote),
    name: trim(item.name),
    detail: trim(item.detail),
    photo: trim(item.photo),
  }));
  const features = (input.features || []).filter(featureFilled).map((item) => ({
    title: trim(item.title),
    body: trim(item.body),
    icon: normalizeFeatureIcon(item.icon),
  }));
  const howSteps = (input.howSteps || []).filter(howStepFilled).map((item) => ({
    title: trim(item.title),
    body: trim(item.body),
    icon: normalizeFeatureIcon(item.icon),
    image: trim(item.image),
  }));
  const interviewHighlights = (input.interviewHighlights || []).filter(interviewHighlightFilled).map((item) => ({
    label: trim(item.label),
    text: trim(item.text),
  }));
  const steps = (input.steps || []).map(trim).filter(Boolean);
  return {
    headline: trim(input.headline) || name,
    tagline: trim(input.tagline),
    ctaLabel: trim(input.ctaLabel) || "Sign in",
    coursesTitle: trim(input.coursesTitle) || trim(input.highlightsTitle),
    coursesIntro: trim(input.coursesIntro),
    galleryTitle: trim(input.galleryTitle),
    galleryIntro: trim(input.galleryIntro),
    highlightsTitle: trim(input.highlightsTitle),
    highlights: (input.highlights || []).filter(itemFilled).map((item) => ({
      title: trim(item.title),
      body: trim(item.body),
    })),
    advantagesTitle: trim(input.advantagesTitle),
    advantages,
    placementsTitle: trim(input.placementsTitle),
    placements,
    reviewsTitle: trim(input.reviewsTitle),
    reviews,
    stepsTitle: trim(input.stepsTitle),
    steps,
    contactTitle: trim(input.contactTitle),
    contactNote: trim(input.contactNote),
    copyright: trim(input.copyright) || `© ${year} ${name}. All rights reserved.`,
    featuresTitle: trim(input.featuresTitle),
    featuresEyebrow: trim(input.featuresEyebrow),
    featuresBody: trim(input.featuresBody),
    features,
    howTitle: trim(input.howTitle),
    howEyebrow: trim(input.howEyebrow),
    howBody: trim(input.howBody),
    howSteps,
    interviewTitle: trim(input.interviewTitle),
    interviewEyebrow: trim(input.interviewEyebrow),
    interviewBody: trim(input.interviewBody),
    interviewImage: trim(input.interviewImage),
    interviewVisualLabel: trim(input.interviewVisualLabel),
    interviewMockTitle: trim(input.interviewMockTitle),
    interviewMockBody: trim(input.interviewMockBody),
    interviewMockPoints: normalizeInterviewPoints(input.interviewMockPoints),
    interviewLiveTitle: trim(input.interviewLiveTitle),
    interviewLiveBody: trim(input.interviewLiveBody),
    interviewLivePoints: normalizeInterviewPoints(input.interviewLivePoints),
    interviewHighlights,
  };
}

export const blankSitePageFields = {
  site_highlights_title: "",
  site_highlight_1_title: "",
  site_highlight_1_body: "",
  site_highlight_2_title: "",
  site_highlight_2_body: "",
  site_highlight_3_title: "",
  site_highlight_3_body: "",
  site_advantages_title: "",
  site_advantages_body: "",
  site_advantage_1_title: "",
  site_advantage_1_body: "",
  site_advantage_1_image: "",
  site_advantage_2_title: "",
  site_advantage_2_body: "",
  site_advantage_2_image: "",
  site_advantage_3_title: "",
  site_advantage_3_body: "",
  site_advantage_3_image: "",
  site_placements_title: "",
  site_placements_intro: "",
  site_reviews_title: "",
  site_reviews_intro: "",
  site_steps_title: "",
  site_step_1: "",
  site_step_2: "",
  site_step_3: "",
  site_contact_title: "",
  site_contact_note: "",
  site_contact_email: "",
  site_contact_phone: "",
  site_contact_address: "",
  site_contact_hours: "",
  site_contact_cta_label: "",
  site_contact_map_url: "",
  site_copyright: "",
  site_courses_title: "",
  site_courses_intro: "",
  site_gallery_title: "",
  site_gallery_intro: "",
  site_features_title: "",
  site_features_eyebrow: "",
  site_features_body: "",
  site_how_title: "",
  site_how_eyebrow: "",
  site_how_body: "",
  site_interview_title: "",
  site_interview_eyebrow: "",
  site_interview_body: "",
  site_interview_image: "",
  site_interview_visual_label: "",
  site_interview_mock_title: "",
  site_interview_mock_body: "",
  site_interview_live_title: "",
  site_interview_live_body: "",
  site_about_title: "",
  site_about_eyebrow: "",
  site_about_body: "",
  site_about_mission: "",
  site_about_vision: "",
  site_about_image: "",
  site_about_highlights_title: "",
  site_about_story_title: "",
  site_about_story_body: "",
  site_about_story_image: "",
  site_about_cta_label: "",
  site_about_cta_url: "",
  site_about_cta_body: "",
  site_topbar_note: "",
};

type SitePageFields = typeof blankSitePageFields;

export function sitePageFields(source: Partial<SitePageFields> | null | undefined): SitePageFields {
  const row = source ?? {};
  const out = { ...blankSitePageFields };
  for (const key of Object.keys(blankSitePageFields) as (keyof SitePageFields)[]) {
    out[key] = String(row[key] || "");
  }
  return out;
}

export const CAMPUS_SECTION_KEYS = [
  "hero",
  "courses",
  "advantage",
  "placements",
  "reviews",
  "join",
  "contact",
  "footer",
  "gallery",
  "features",
  "how",
  "interview",
] as const;

export type CampusSectionKey = (typeof CAMPUS_SECTION_KEYS)[number];

export const CAMPUS_MENU_TARGETS = [
  "home",
  "about",
  "courses",
  "trainers",
  "certifications",
  "blog",
  "gallery",
  "contact",
  "verify",
  "features",
  "how",
  "interview",
  "advantage",
  "placements",
  "reviews",
  "join",
  "custom",
] as const;

export type CampusMenuTarget = (typeof CAMPUS_MENU_TARGETS)[number];

export const CAMPUS_MENU_TARGET_OPTIONS: { value: CampusMenuTarget; label: string }[] = [
  { value: "home", label: "Home (/)" },
  { value: "about", label: "About us (/about)" },
  { value: "courses", label: "Courses (/courses)" },
  { value: "trainers", label: "Trainers (/trainers)" },
  { value: "certifications", label: "Certifications (/certifications)" },
  { value: "blog", label: "Blog (/blog)" },
  { value: "gallery", label: "Gallery (/gallery)" },
  { value: "contact", label: "Contact (/contact)" },
  { value: "verify", label: "Verify certificate (/verify)" },
  { value: "features", label: "Features (/features)" },
  { value: "how", label: "How it works (/how)" },
  { value: "interview", label: "Interviews (/interviews)" },
  { value: "advantage", label: "Advantages (/advantages)" },
  { value: "placements", label: "Placements (/placements)" },
  { value: "reviews", label: "Testimonials (/testimonials)" },
  { value: "join", label: "Join (#join)" },
  { value: "custom", label: "Custom path / URL" },
];

export type CampusMenuChild = {
  id: string;
  label: string;
  target: CampusMenuTarget;
  href: string;
  enabled: boolean;
};

export type CampusMenuItem =
  | {
      id: string;
      kind: "link";
      label: string;
      target: CampusMenuTarget;
      href: string;
      enabled: boolean;
    }
  | {
      id: string;
      kind: "group";
      label: string;
      enabled: boolean;
      children: CampusMenuChild[];
    };

function newMenuId(prefix = "nav"): string {
  return `${prefix}-${Math.random().toString(36).slice(2, 9)}`;
}

function asMenuTarget(raw: unknown): CampusMenuTarget {
  const value = String(raw || "").trim().toLowerCase();
  return (CAMPUS_MENU_TARGETS as readonly string[]).includes(value)
    ? (value as CampusMenuTarget)
    : "custom";
}

function normalizeMenuChild(raw: unknown, fallbackId: string): CampusMenuChild | null {
  if (!raw || typeof raw !== "object") return null;
  const row = raw as Record<string, unknown>;
  const label = String(row.label || "").trim().slice(0, 40);
  const target = asMenuTarget(row.target);
  const href = String(row.href || "").trim().slice(0, 200);
  if (!label && target === "custom" && !href) return null;
  return {
    id: String(row.id || fallbackId).trim().slice(0, 40) || fallbackId,
    label: label || (href ? href.slice(0, 40) : target),
    target,
    href: target === "custom" ? href : "",
    enabled: row.enabled !== false,
  };
}

export function emptyMenuLink(partial?: Partial<CampusMenuItem & CampusMenuChild>): Extract<CampusMenuItem, { kind: "link" }> {
  return {
    id: partial?.id || newMenuId("link"),
    kind: "link",
    label: String(partial?.label || "New link").slice(0, 40),
    target: asMenuTarget(partial && "target" in partial ? partial.target : "custom"),
    href: String(partial && "href" in partial ? partial.href || "" : ""),
    enabled: partial?.enabled !== false,
  };
}

export function emptyMenuGroup(label = "New group"): Extract<CampusMenuItem, { kind: "group" }> {
  return {
    id: newMenuId("group"),
    kind: "group",
    label,
    enabled: true,
    children: [
      {
        id: newMenuId("child"),
        label: "Courses",
        target: "courses",
        href: "",
        enabled: true,
      },
    ],
  };
}

export function emptyMenuChild(): CampusMenuChild {
  return {
    id: newMenuId("child"),
    label: "New item",
    target: "custom",
    href: "/",
    enabled: true,
  };
}

export function defaultSiteMenu(): CampusMenuItem[] {
  return [
    { id: "home", kind: "link", label: "Home", target: "home", href: "", enabled: true },
    { id: "about", kind: "link", label: "About us", target: "about", href: "", enabled: true },
    {
      id: "training",
      kind: "group",
      label: "Training",
      enabled: true,
      children: [
        { id: "training_courses", label: "Courses", target: "courses", href: "", enabled: true },
        { id: "training_trainers", label: "Trainers", target: "trainers", href: "", enabled: true },
        { id: "training_certifications", label: "Certifications", target: "certifications", href: "", enabled: true },
      ],
    },
    {
      id: "placement",
      kind: "group",
      label: "Placement",
      enabled: true,
      children: [
        { id: "placement_how", label: "How it works", target: "how", href: "", enabled: true },
        { id: "placement_placements", label: "Placements", target: "placements", href: "", enabled: true },
        { id: "placement_features", label: "Features", target: "features", href: "", enabled: true },
        { id: "placement_interviews", label: "Interviews", target: "interview", href: "", enabled: true },
        { id: "placement_advantage", label: "Advantages", target: "advantage", href: "", enabled: true },
      ],
    },
    { id: "testimonials", kind: "link", label: "Testimonials", target: "reviews", href: "", enabled: true },
    { id: "blog", kind: "link", label: "Blogs", target: "blog", href: "", enabled: true },
    { id: "gallery", kind: "link", label: "Gallery", target: "gallery", href: "", enabled: true },
    { id: "contact", kind: "link", label: "Contact", target: "contact", href: "", enabled: true },
  ];
}

function legacyBoolMenuToItems(raw: Record<string, unknown>): CampusMenuItem[] {
  const items = defaultSiteMenu();
  const enabledMap = Object.fromEntries(
    Object.entries(raw).map(([key, value]) => [key, Boolean(value)]),
  );
  return items.map((item) => {
    if (item.kind === "link") {
      return {
        ...item,
        enabled: item.id in enabledMap ? enabledMap[item.id] : item.enabled,
      };
    }
    return {
      ...item,
      enabled: item.id in enabledMap ? enabledMap[item.id] : item.enabled,
      children: item.children.map((child) => ({
        ...child,
        enabled: child.id in enabledMap ? enabledMap[child.id] : child.enabled,
      })),
    };
  });
}

export function normalizeSiteMenu(raw: unknown): CampusMenuItem[] {
  if (raw && typeof raw === "object" && !Array.isArray(raw)) {
    const values = Object.values(raw as Record<string, unknown>);
    if (values.length && values.every((value) => typeof value === "boolean")) {
      return legacyBoolMenuToItems(raw as Record<string, unknown>);
    }
  }
  if (!Array.isArray(raw) || raw.length === 0) return defaultSiteMenu();

  const out: CampusMenuItem[] = [];
  raw.forEach((item, index) => {
    if (!item || typeof item !== "object") return;
    const row = item as Record<string, unknown>;
    const kind = String(row.kind || "link").toLowerCase() === "group" ? "group" : "link";
    const id = String(row.id || `item-${index + 1}`).trim().slice(0, 40) || `item-${index + 1}`;
    const label = String(row.label || "").trim().slice(0, 40);
    const enabled = row.enabled !== false;

    if (kind === "group") {
      const children: CampusMenuChild[] = [];
      const list = Array.isArray(row.children) ? row.children : [];
      list.forEach((child, cIndex) => {
        const normalized = normalizeMenuChild(child, `${id}-c${cIndex + 1}`);
        if (normalized) children.push(normalized);
      });
      if (!label && children.length === 0) return;
      out.push({
        id,
        kind: "group",
        label: label || "Menu",
        enabled,
        children: children.slice(0, 12),
      });
      return;
    }

    const link = normalizeMenuChild({ ...row, label }, id);
    if (!link) return;
    out.push({
      id: link.id,
      kind: "link",
      label: link.label,
      target: link.target,
      href: link.href,
      enabled,
    });
  });

  return out.length ? out.slice(0, 24) : defaultSiteMenu();
}

export const SITE_SOCIAL_KEYS = ["facebook", "instagram", "linkedin", "youtube", "x"] as const;
export type SiteSocialKey = (typeof SITE_SOCIAL_KEYS)[number];
export type CampusSocialLinks = Record<SiteSocialKey, string>;

export const SITE_SOCIAL_LABELS: Record<SiteSocialKey, string> = {
  facebook: "Facebook",
  instagram: "Instagram",
  linkedin: "LinkedIn",
  youtube: "YouTube",
  x: "X (Twitter)",
};

export function emptySiteSocialLinks(): CampusSocialLinks {
  return { facebook: "", instagram: "", linkedin: "", youtube: "", x: "" };
}

export function normalizeSiteSocialLinks(raw: unknown): CampusSocialLinks {
  const out = emptySiteSocialLinks();
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return out;
  const row = raw as Record<string, unknown>;
  for (const key of SITE_SOCIAL_KEYS) {
    const text = String(row[key] || "").trim();
    if (!text || text.length > 512 || /\s/.test(text)) continue;
    try {
      const parsed = new URL(text);
      if (parsed.protocol !== "https:") continue;
      out[key] = text;
    } catch {
      /* keep empty */
    }
  }
  return out;
}

export function campusSocialLinksList(links: unknown): { key: SiteSocialKey; href: string; label: string }[] {
  const normalized = normalizeSiteSocialLinks(links);
  return SITE_SOCIAL_KEYS
    .filter((key) => Boolean(normalized[key]))
    .map((key) => ({ key, href: normalized[key], label: SITE_SOCIAL_LABELS[key] }));
}

export type CampusAboutHighlight = { title: string; body: string };
export type CampusAboutStat = { value: string; label: string };

export function emptyAboutHighlight(): CampusAboutHighlight {
  return { title: "", body: "" };
}

export function emptyAboutStat(): CampusAboutStat {
  return { value: "", label: "" };
}

export function normalizeAboutHighlights(raw: unknown): CampusAboutHighlight[] {
  if (!Array.isArray(raw)) return [];
  const out: CampusAboutHighlight[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const row = item as Record<string, unknown>;
    const next = {
      title: String(row.title || "").trim(),
      body: String(row.body || "").trim(),
    };
    if (!next.title && !next.body) continue;
    out.push(next);
    if (out.length >= 8) break;
  }
  return out;
}

export function normalizeAboutStats(raw: unknown): CampusAboutStat[] {
  if (!Array.isArray(raw)) return [];
  const out: CampusAboutStat[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const row = item as Record<string, unknown>;
    const next = {
      value: String(row.value || "").trim(),
      label: String(row.label || "").trim(),
    };
    if (!next.value && !next.label) continue;
    out.push(next);
    if (out.length >= 4) break;
  }
  return out;
}

export function defaultSectionsEnabled(): Record<CampusSectionKey, boolean> {
  return Object.fromEntries(CAMPUS_SECTION_KEYS.map((k) => [k, true])) as Record<CampusSectionKey, boolean>;
}

export function defaultSectionLayouts(): Record<CampusSectionKey, string> {
  return Object.fromEntries(CAMPUS_SECTION_KEYS.map((k) => [k, "classic"])) as Record<CampusSectionKey, string>;
}

/** Defaults for how many items each home section shows publicly. */
export const SECTION_HOME_COUNT_DEFAULTS: Record<string, { default: number; min: number; max: number; label: string }> = {
  courses: { default: 6, min: 1, max: 12, label: "Courses on home" },
  gallery: { default: 10, min: 2, max: 10, label: "Photos on home (2×5 max)" },
  advantage: { default: 3, min: 1, max: 3, label: "Advantage points on home" },
  placements: { default: 6, min: 1, max: 24, label: "Placements on home" },
  reviews: { default: 6, min: 1, max: 24, label: "Reviews on home" },
  join: { default: 3, min: 1, max: 3, label: "Steps on home" },
  features: { default: 6, min: 1, max: 12, label: "Features on home" },
  how: { default: 4, min: 1, max: 8, label: "How steps on home" },
};

export function defaultSectionHomeCounts(): Record<string, number> {
  return Object.fromEntries(
    Object.entries(SECTION_HOME_COUNT_DEFAULTS).map(([k, v]) => [k, v.default]),
  );
}

export function sectionHomeCount(counts: Record<string, number> | undefined, key: string): number {
  const meta = SECTION_HOME_COUNT_DEFAULTS[key];
  if (!meta) return 3;
  const raw = Number(counts?.[key]);
  if (!Number.isFinite(raw)) return meta.default;
  return Math.max(meta.min, Math.min(meta.max, Math.round(raw)));
}

export function emptyPlacement(): CampusPlacement {
  return { name: "", photo: "", company: "", location: "", package: "", designation: "" };
}

export function emptyReview(): CampusReview {
  return { quote: "", name: "", detail: "", photo: "" };
}

export function emptyFeature(): CampusFeature {
  return { title: "", body: "", icon: "bot" };
}

export function emptyHowStep(): CampusHowStep {
  return { title: "", body: "", icon: "bot", image: "" };
}

export function emptyInterviewHighlight(): CampusInterviewHighlight {
  return { label: "", text: "" };
}

export function normalizeInterviewHighlightsList(
  raw: unknown,
  legacy?: Partial<Record<string, string>> | null,
): CampusInterviewHighlight[] {
  const out: CampusInterviewHighlight[] = [];
  if (Array.isArray(raw)) {
    for (const item of raw) {
      if (!item || typeof item !== "object") continue;
      const row = item as Record<string, unknown>;
      const next: CampusInterviewHighlight = {
        label: String(row.label || row.title || "").trim(),
        text: String(row.text || row.body || "").trim(),
      };
      if (interviewHighlightFilled(next)) out.push(next);
      if (out.length >= 6) return out;
    }
    if (out.length) return out;
  }
  const src = legacy || {};
  for (let n = 1; n <= 3; n += 1) {
    const next: CampusInterviewHighlight = {
      label: String(src[`site_interview_highlight_${n}_label`] || "").trim(),
      text: String(src[`site_interview_highlight_${n}_text`] || "").trim(),
    };
    if (interviewHighlightFilled(next)) out.push(next);
  }
  return out;
}

export function normalizeHowStepsList(
  raw: unknown,
  legacy?: Partial<Record<string, string>> | null,
): CampusHowStep[] {
  const out: CampusHowStep[] = [];
  if (Array.isArray(raw)) {
    for (const item of raw) {
      if (!item || typeof item !== "object") continue;
      const row = item as Record<string, unknown>;
      const next: CampusHowStep = {
        title: String(row.title || "").trim(),
        body: String(row.body || row.text || "").trim(),
        icon: normalizeFeatureIcon(row.icon),
        image: String(row.image || row.photo || "").trim(),
      };
      if (howStepFilled(next)) out.push(next);
      if (out.length >= 8) return out;
    }
    if (out.length) return out;
  }
  const src = legacy || {};
  for (let n = 1; n <= 4; n += 1) {
    const next: CampusHowStep = {
      title: String(src[`site_how_step_${n}_title`] || "").trim(),
      body: String(src[`site_how_step_${n}_body`] || "").trim(),
      icon: normalizeFeatureIcon(src[`site_how_step_${n}_icon`]),
      image: String(src[`site_how_step_${n}_image`] || "").trim(),
    };
    if (howStepFilled(next)) out.push(next);
  }
  return out;
}

export function normalizeFeaturesList(
  raw: unknown,
  legacy?: Partial<Record<string, string>> | null,
): CampusFeature[] {
  const out: CampusFeature[] = [];
  if (Array.isArray(raw)) {
    for (const item of raw) {
      if (!item || typeof item !== "object") continue;
      const row = item as Record<string, unknown>;
      const next: CampusFeature = {
        title: String(row.title || "").trim(),
        body: String(row.body || row.text || "").trim(),
        icon: normalizeFeatureIcon(row.icon),
      };
      if (featureFilled(next)) out.push(next);
      if (out.length >= 12) return out;
    }
    if (out.length) return out;
  }
  const src = legacy || {};
  for (let n = 1; n <= 6; n += 1) {
    const next: CampusFeature = {
      title: String(src[`site_feature_${n}_title`] || "").trim(),
      body: String(src[`site_feature_${n}_body`] || "").trim(),
      icon: normalizeFeatureIcon(src[`site_feature_${n}_icon`]),
    };
    if (featureFilled(next)) out.push(next);
  }
  return out;
}

export function normalizeReviewsList(
  raw: unknown,
  legacy?: Partial<Record<string, string>> | null,
): CampusReview[] {
  const out: CampusReview[] = [];
  if (Array.isArray(raw)) {
    for (const item of raw) {
      if (!item || typeof item !== "object") continue;
      const row = item as Record<string, unknown>;
      const next: CampusReview = {
        quote: String(row.quote || "").trim(),
        name: String(row.name || "").trim(),
        detail: String(row.detail || "").trim(),
        photo: String(row.photo || row.image || "").trim(),
      };
      if (reviewFilled(next)) out.push(next);
      if (out.length >= 48) return out;
    }
    if (out.length) return out;
  }
  const src = legacy || {};
  for (const n of [1, 2, 3] as const) {
    const next: CampusReview = {
      quote: String(src[`site_review_${n}_quote`] || "").trim(),
      name: String(src[`site_review_${n}_name`] || "").trim(),
      detail: String(src[`site_review_${n}_detail`] || "").trim(),
      photo: "",
    };
    if (reviewFilled(next)) out.push(next);
  }
  return out;
}

/** Normalize CMS/API placement rows; migrate legacy role/student/year slots. */
export function normalizePlacementsList(
  raw: unknown,
  legacy?: Partial<Record<string, string>> | null,
): CampusPlacement[] {
  const out: CampusPlacement[] = [];
  if (Array.isArray(raw)) {
    for (const item of raw) {
      if (!item || typeof item !== "object") continue;
      const row = item as Record<string, unknown>;
      const next: CampusPlacement = {
        name: String(row.name || row.student || "").trim(),
        photo: String(row.photo || row.image || "").trim(),
        company: String(row.company || "").trim(),
        location: String(row.location || "").trim(),
        package: String(row.package || "").trim(),
        designation: String(row.designation || row.role || "").trim(),
      };
      if (placementFilled(next)) out.push(next);
      if (out.length >= 48) return out;
    }
    if (out.length) return out;
  }
  const src = legacy || {};
  for (const n of [1, 2, 3] as const) {
    const next: CampusPlacement = {
      name: String(src[`site_placement_${n}_student`] || "").trim(),
      photo: "",
      company: String(src[`site_placement_${n}_company`] || "").trim(),
      location: "",
      package: String(src[`site_placement_${n}_year`] || "").trim(),
      designation: String(src[`site_placement_${n}_role`] || "").trim(),
    };
    if (placementFilled(next)) out.push(next);
  }
  return out;
}
