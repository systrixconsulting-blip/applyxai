/** Copy for the public campus page. A blank setting keeps the default for that part. */

export type CampusHighlight = { title: string; body: string };
export type CampusPlacement = { role: string; company: string; student: string; year: string };
export type CampusReview = { quote: string; name: string; detail: string };

const HIGHLIGHTS: CampusHighlight[] = [
  { title: "Your seat", body: "The campus invites you and assigns a seat. You do not buy a separate plan." },
  { title: "Interview practice", body: "Prepare with mock interviews and the coaching this campus includes." },
  { title: "Applications", body: "Track the roles you prepare for from the same student workspace." },
];

const PLACEMENTS: CampusPlacement[] = [
  { role: "Software engineer", company: "Hiring partner", student: "Campus student", year: "2026" },
  { role: "Data analyst", company: "Hiring partner", student: "Campus student", year: "2026" },
  { role: "Associate consultant", company: "Hiring partner", student: "Campus student", year: "2025" },
];

const REVIEWS: CampusReview[] = [
  { quote: "The seat let me practice interviews before I applied.", name: "Campus student", detail: "Placed student" },
  { quote: "Mock interviews made the real conversation easier to handle.", name: "Campus student", detail: "Placed student" },
  { quote: "Practice and applications stayed in one workspace.", name: "Campus student", detail: "Placed student" },
];

const ADVANTAGES: CampusHighlight[] = [
  { title: "No extra subscription", body: "The campus pays for the seat. You use it until the campus releases you." },
  { title: "Practice before you apply", body: "Mock interviews are part of the seat, so you prepare before a real application." },
  { title: "The campus stays with you", body: "Invitations, limits, and support come from this campus." },
];

export type CampusPageInput = {
  name: string;
  headline?: string;
  tagline?: string;
  ctaLabel?: string;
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
};

function filled(value: string | undefined, fallback: string): string {
  const text = (value || "").trim();
  return text || fallback;
}

export function campusPageCopy(input: CampusPageInput) {
  const name = input.name.trim() || "this campus";
  const year = new Date().getFullYear();
  return {
    headline: filled(input.headline, name),
    tagline: filled(
      input.tagline,
      `The student site for ${name}. Sign in to practice interviews, prepare applications, and use the seat this campus gives you.`,
    ),
    ctaLabel: filled(input.ctaLabel, "Sign in"),
    highlightsTitle: filled(input.highlightsTitle, "What students do here"),
    highlights: HIGHLIGHTS.map((item, index) => ({
      title: filled(input.highlights?.[index]?.title, item.title),
      body: filled(input.highlights?.[index]?.body, item.body),
    })),
    advantagesTitle: filled(input.advantagesTitle, "Student advantage"),
    advantages: ADVANTAGES.map((item, index) => ({
      title: filled(input.advantages?.[index]?.title, item.title),
      body: filled(input.advantages?.[index]?.body, item.body),
    })),
    placementsTitle: filled(input.placementsTitle, "Placement history"),
    placements: PLACEMENTS.map((item, index) => ({
      role: filled(input.placements?.[index]?.role, item.role),
      company: filled(input.placements?.[index]?.company, item.company),
      student: filled(input.placements?.[index]?.student, item.student),
      year: filled(input.placements?.[index]?.year, item.year),
    })),
    reviewsTitle: filled(input.reviewsTitle, "Student reviews"),
    reviews: REVIEWS.map((item, index) => ({
      quote: filled(input.reviews?.[index]?.quote, item.quote),
      name: filled(input.reviews?.[index]?.name, item.name),
      detail: filled(input.reviews?.[index]?.detail, item.detail),
    })),
    stepsTitle: filled(input.stepsTitle, "How students join"),
    steps: [
      filled(input.steps?.[0], `${name} sends you a seat.`),
      filled(input.steps?.[1], "Sign in, or create a student account with the invited email."),
      filled(input.steps?.[2], "Practice and applications open under this campus."),
    ],
    contactTitle: filled(input.contactTitle, `Contact ${name}`),
    contactNote: filled(input.contactNote, "Ask the campus office for your invitation if you do not have one yet."),
    copyright: filled(input.copyright, `© ${year} ${name}. All rights reserved.`),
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
  site_advantage_1_title: "",
  site_advantage_1_body: "",
  site_advantage_2_title: "",
  site_advantage_2_body: "",
  site_advantage_3_title: "",
  site_advantage_3_body: "",
  site_placements_title: "",
  site_placement_1_role: "",
  site_placement_1_company: "",
  site_placement_1_student: "",
  site_placement_1_year: "",
  site_placement_2_role: "",
  site_placement_2_company: "",
  site_placement_2_student: "",
  site_placement_2_year: "",
  site_placement_3_role: "",
  site_placement_3_company: "",
  site_placement_3_student: "",
  site_placement_3_year: "",
  site_reviews_title: "",
  site_review_1_quote: "",
  site_review_1_name: "",
  site_review_1_detail: "",
  site_review_2_quote: "",
  site_review_2_name: "",
  site_review_2_detail: "",
  site_review_3_quote: "",
  site_review_3_name: "",
  site_review_3_detail: "",
  site_steps_title: "",
  site_step_1: "",
  site_step_2: "",
  site_step_3: "",
  site_contact_title: "",
  site_contact_note: "",
  site_copyright: "",
};

type SitePageFields = typeof blankSitePageFields;

export function sitePageFields(source: Partial<SitePageFields> | null | undefined): SitePageFields {
  const row = source ?? {};
  return {
    site_highlights_title: String(row.site_highlights_title || ""),
    site_highlight_1_title: String(row.site_highlight_1_title || ""),
    site_highlight_1_body: String(row.site_highlight_1_body || ""),
    site_highlight_2_title: String(row.site_highlight_2_title || ""),
    site_highlight_2_body: String(row.site_highlight_2_body || ""),
    site_highlight_3_title: String(row.site_highlight_3_title || ""),
    site_highlight_3_body: String(row.site_highlight_3_body || ""),
    site_advantages_title: String(row.site_advantages_title || ""),
    site_advantage_1_title: String(row.site_advantage_1_title || ""),
    site_advantage_1_body: String(row.site_advantage_1_body || ""),
    site_advantage_2_title: String(row.site_advantage_2_title || ""),
    site_advantage_2_body: String(row.site_advantage_2_body || ""),
    site_advantage_3_title: String(row.site_advantage_3_title || ""),
    site_advantage_3_body: String(row.site_advantage_3_body || ""),
    site_placements_title: String(row.site_placements_title || ""),
    site_placement_1_role: String(row.site_placement_1_role || ""),
    site_placement_1_company: String(row.site_placement_1_company || ""),
    site_placement_1_student: String(row.site_placement_1_student || ""),
    site_placement_1_year: String(row.site_placement_1_year || ""),
    site_placement_2_role: String(row.site_placement_2_role || ""),
    site_placement_2_company: String(row.site_placement_2_company || ""),
    site_placement_2_student: String(row.site_placement_2_student || ""),
    site_placement_2_year: String(row.site_placement_2_year || ""),
    site_placement_3_role: String(row.site_placement_3_role || ""),
    site_placement_3_company: String(row.site_placement_3_company || ""),
    site_placement_3_student: String(row.site_placement_3_student || ""),
    site_placement_3_year: String(row.site_placement_3_year || ""),
    site_reviews_title: String(row.site_reviews_title || ""),
    site_review_1_quote: String(row.site_review_1_quote || ""),
    site_review_1_name: String(row.site_review_1_name || ""),
    site_review_1_detail: String(row.site_review_1_detail || ""),
    site_review_2_quote: String(row.site_review_2_quote || ""),
    site_review_2_name: String(row.site_review_2_name || ""),
    site_review_2_detail: String(row.site_review_2_detail || ""),
    site_review_3_quote: String(row.site_review_3_quote || ""),
    site_review_3_name: String(row.site_review_3_name || ""),
    site_review_3_detail: String(row.site_review_3_detail || ""),
    site_steps_title: String(row.site_steps_title || ""),
    site_step_1: String(row.site_step_1 || ""),
    site_step_2: String(row.site_step_2 || ""),
    site_step_3: String(row.site_step_3 || ""),
    site_contact_title: String(row.site_contact_title || ""),
    site_contact_note: String(row.site_contact_note || ""),
    site_copyright: String(row.site_copyright || ""),
  };
}
