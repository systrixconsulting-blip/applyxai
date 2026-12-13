export const SITE_LAYOUTS = [
  { id: "classic", label: "Classic", detail: "Top bar, wide hero, and three program cards." },
  { id: "split", label: "Split", detail: "Colour rail on the left and the story on the right." },
  { id: "editorial", label: "Editorial", detail: "A centered reading column with divided rows." },
  { id: "spotlight", label: "Spotlight", detail: "A full-height hero with cards overlapping the fold." },
  { id: "studio", label: "Studio", detail: "Rounded tiles on the page background." },
] as const;

export type SiteLayoutId = (typeof SITE_LAYOUTS)[number]["id"];

export type SectionLayoutOption = { id: SiteLayoutId; label: string; detail: string };

/** Whole-page chrome labels (Look / optional shell). Prefer sectionLayoutsFor() in CMS section editors. */
export function siteLayout(id: string | null | undefined) {
  return SITE_LAYOUTS.find((layout) => layout.id === id) ?? SITE_LAYOUTS[0];
}

const SECTION_LAYOUT_COPY: Record<string, Record<SiteLayoutId, { label: string; detail: string }>> = {
  hero: {
    classic: { label: "Wide banner", detail: "Full-width hero image with headline and CTA over the photo." },
    split: { label: "Side panel", detail: "Brand rail beside a tall hero panel and short lede." },
    editorial: { label: "Centered masthead", detail: "Centered headline column — reading-first, no side chrome." },
    spotlight: { label: "Tall stage", detail: "Tall hero stage with CTA; content sits just under the fold." },
    studio: { label: "Tile stage", detail: "Large rounded hero tile sharing the row with contact." },
  },
  courses: {
    classic: { label: "Course cards", detail: "Soft gradient band with a 2–3 column course card grid." },
    split: { label: "Numbered list", detail: "Ordered list with index numbers and title + summary rows." },
    editorial: { label: "Catalogue rows", detail: "Divided rows: course title left, summary on the right." },
    spotlight: { label: "Featured three", detail: "Highlights up to three elevated course cards." },
    studio: { label: "Studio tiles", detail: "Rounded elevated course tiles on the page background." },
  },
  advantage: {
    classic: { label: "Icon band", detail: "Dark photo band with icon cards for each advantage." },
    split: { label: "Dark columns", detail: "Full-bleed dark strip with numbered advantage columns." },
    editorial: { label: "Title | body", detail: "Divided rows: short title left, supporting text right." },
    spotlight: { label: "Light columns", detail: "Clean white section with numbered light columns." },
    studio: { label: "Dark tiles", detail: "Three dark rounded tiles with index labels." },
  },
  placements: {
    classic: { label: "Role cards", detail: "Placement cards with role, company, student, and year." },
    split: { label: "Full strip", detail: "Wide band listing placements in a structured grid." },
    editorial: { label: "Placement rows", detail: "Divided rows pairing role with company details." },
    spotlight: { label: "Featured cards", detail: "Elevated placement cards under a soft section header." },
    studio: { label: "Tile cards", detail: "Rounded placement tiles on the page canvas." },
  },
  reviews: {
    classic: { label: "Quote cards", detail: "Quote cards with student name and detail under each." },
    split: { label: "Quote strip", detail: "Wide review band with quotes in a clear grid." },
    editorial: { label: "Quote rows", detail: "Divided quote rows — voice first, attribution second." },
    spotlight: { label: "Featured quotes", detail: "Elevated quote cards beside a light section header." },
    studio: { label: "Quote tiles", detail: "Rounded quote tiles on the page background." },
  },
  join: {
    classic: { label: "Three steps", detail: "Simple three-step row under a short heading." },
    split: { label: "Step rail", detail: "Steps listed beside a strong section heading." },
    editorial: { label: "Step rows", detail: "Numbered step rows in a reading column." },
    spotlight: { label: "Step cards", detail: "Elevated step cards overlapping a soft header." },
    studio: { label: "Step tiles", detail: "Rounded step tiles on the page canvas." },
  },
  contact: {
    classic: { label: "Contact block", detail: "Heading, note, and campus contact lines in one block." },
    split: { label: "Split contact", detail: "Heading on one side, note and details on the other." },
    editorial: { label: "Contact column", detail: "Centered contact copy in a reading column." },
    spotlight: { label: "Contact stage", detail: "Emphasized contact panel under a soft header." },
    studio: { label: "Contact tile", detail: "Rounded contact tile matching studio home chrome." },
  },
  footer: {
    classic: { label: "Bar footer", detail: "Simple copyright bar with campus links." },
    split: { label: "Split footer", detail: "Brand on the left, links and copyright on the right." },
    editorial: { label: "Minimal footer", detail: "Quiet centered copyright line." },
    spotlight: { label: "Bold footer", detail: "Strong footer band with clear link row." },
    studio: { label: "Tile footer", detail: "Rounded footer tile with copyright and links." },
  },
  gallery: {
    classic: { label: "Photo strip", detail: "Horizontal scrolling strip of gallery images." },
    split: { label: "Split gallery", detail: "Title beside a dense image strip." },
    editorial: { label: "Gallery rows", detail: "Quiet heading with a measured image row." },
    spotlight: { label: "Featured frames", detail: "Larger featured frames in the home strip." },
    studio: { label: "Gallery tiles", detail: "Rounded image tiles matching studio chrome." },
  },
  features: {
    classic: { label: "Feature grid", detail: "Platform features in a simple multi-column grid." },
    split: { label: "Feature list", detail: "Features as a clear left-right list." },
    editorial: { label: "Feature rows", detail: "Divided feature rows for scanning." },
    spotlight: { label: "Feature cards", detail: "Elevated feature cards under a soft header." },
    studio: { label: "Feature tiles", detail: "Rounded feature tiles on the page canvas." },
  },
  how: {
    classic: { label: "How grid", detail: "How-it-works points in a simple grid." },
    split: { label: "How list", detail: "Steps listed with strong section framing." },
    editorial: { label: "How rows", detail: "Divided how-it-works rows." },
    spotlight: { label: "How cards", detail: "Elevated how-it-works cards." },
    studio: { label: "How tiles", detail: "Rounded how-it-works tiles." },
  },
  interview: {
    classic: { label: "Interview block", detail: "Interview pitch as a clear content block." },
    split: { label: "Interview split", detail: "Heading beside interview body copy." },
    editorial: { label: "Interview column", detail: "Reading-column interview copy." },
    spotlight: { label: "Interview stage", detail: "Emphasized interview panel under a soft header." },
    studio: { label: "Interview tile", detail: "Rounded interview tile on the page canvas." },
  },
};

/** Per-section arrangement options (same five ids; copy describes that section’s look). */
export function sectionLayoutsFor(sectionId: string): SectionLayoutOption[] {
  const copy = SECTION_LAYOUT_COPY[sectionId];
  return SITE_LAYOUTS.map((layout) => {
    const local = copy?.[layout.id];
    return {
      id: layout.id,
      label: local?.label ?? layout.label,
      detail: local?.detail ?? layout.detail,
    };
  });
}
