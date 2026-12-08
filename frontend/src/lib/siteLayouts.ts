export const SITE_LAYOUTS = [
  { id: "classic", label: "Classic", detail: "Top bar, wide hero, and three program cards." },
  { id: "split", label: "Split", detail: "Colour rail on the left and the story on the right." },
  { id: "editorial", label: "Editorial", detail: "A centered reading column with divided rows." },
  { id: "spotlight", label: "Spotlight", detail: "A full-height hero with cards overlapping the fold." },
  { id: "studio", label: "Studio", detail: "Rounded tiles on the page background." },
] as const;

export type SiteLayoutId = (typeof SITE_LAYOUTS)[number]["id"];

export function siteLayout(id: string | null | undefined) {
  return SITE_LAYOUTS.find((layout) => layout.id === id) ?? SITE_LAYOUTS[0];
}
