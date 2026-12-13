import type { SiteLayoutId } from "./siteLayouts";
import type { CampusMenuChild, CampusMenuItem, CampusMenuTarget, CampusPublic } from "../types";
import { defaultSectionsEnabled, defaultSiteMenu, normalizeSiteMenu, type CampusSectionKey } from "./campusPage";

export type CampusCatalog = {
  courses: Record<string, unknown>[];
  trainers: Record<string, unknown>[];
  blog: Record<string, unknown>[];
  gallery: Record<string, unknown>[];
};

export type CampusNavLeaf =
  | { kind: "anchor"; href: string; label: string }
  | { kind: "route"; to: string; label: string };

export type CampusNavItem =
  | CampusNavLeaf
  | { kind: "group"; label: string; children: CampusNavLeaf[] };

export function isSectionEnabled(campus: CampusPublic, key: CampusSectionKey): boolean {
  const map = { ...defaultSectionsEnabled(), ...(campus.sections_enabled || {}) };
  return Boolean(map[key]);
}

export function sectionLayoutId(campus: CampusPublic, key: CampusSectionKey): SiteLayoutId {
  const raw = (campus.section_layouts?.[key] || "classic").trim().toLowerCase();
  const ids: SiteLayoutId[] = ["classic", "split", "editorial", "spotlight", "studio"];
  return (ids.includes(raw as SiteLayoutId) ? raw : "classic") as SiteLayoutId;
}

export type BlockVariant = "classic" | "page" | "editorial" | "tiles" | "light" | "band";

export function advantageBlockVariant(layout: SiteLayoutId): BlockVariant {
  switch (layout) {
    case "split":
      return "page";
    case "editorial":
      return "editorial";
    case "spotlight":
      return "light";
    case "studio":
      return "tiles";
    default:
      return "band";
  }
}

export function storyBlockVariant(layout: SiteLayoutId): "classic" | "page" | "editorial" | "tiles" {
  switch (layout) {
    case "split":
      return "page";
    case "editorial":
      return "editorial";
    case "studio":
      return "tiles";
    default:
      return "classic";
  }
}

type NavBuildOpts = {
  homeAnchors?: boolean;
  onHome?: boolean;
  copy?: {
    placements?: unknown[];
    steps?: string[];
    advantages?: unknown[];
    reviews?: unknown[];
  };
};

const ROUTE_TARGETS: Partial<Record<CampusMenuTarget, string>> = {
  home: "/",
  about: "/about",
  courses: "/courses",
  trainers: "/trainers",
  certifications: "/certifications",
  blog: "/blog",
  gallery: "/gallery",
  contact: "/contact",
  verify: "/verify",
  features: "/features",
  how: "/how",
  interview: "/interviews",
  advantage: "/advantages",
  placements: "/placements",
  reviews: "/testimonials",
};

const HASH_TARGETS: Partial<Record<CampusMenuTarget, string>> = {
  join: "#join",
};

function labeledHash(onHome: boolean, hash: string, label: string): CampusNavLeaf {
  return {
    kind: "anchor",
    href: onHome ? hash : `/${hash}`,
    label,
  };
}

function safeCustomHref(raw: string): string {
  const value = (raw || "").trim();
  if (!value) return "";
  if (value.startsWith("/") && !value.startsWith("//")) return value.slice(0, 200);
  if (value.startsWith("#") && value.length > 1) return value.slice(0, 80);
  try {
    const url = new URL(value);
    if (url.protocol === "https:" || url.protocol === "http:") return url.href.slice(0, 200);
  } catch {
    return "";
  }
  return "";
}

function targetAvailable(
  target: CampusMenuTarget,
  campus: CampusPublic,
  _catalog: CampusCatalog,
  opts: NavBuildOpts,
): boolean {
  const homeAnchors = opts.homeAnchors !== false;
  switch (target) {
    case "home":
    case "about":
    case "certifications":
    case "verify":
    case "custom":
      return true;
    case "courses":
      return isSectionEnabled(campus, "courses");
    case "trainers":
      return true;
    case "blog":
      return true;
    case "gallery":
      return isSectionEnabled(campus, "gallery");
    case "contact":
      return isSectionEnabled(campus, "contact");
    case "features":
      return isSectionEnabled(campus, "features");
    case "how":
      return isSectionEnabled(campus, "how");
    case "interview":
      return isSectionEnabled(campus, "interview");
    case "advantage":
      return isSectionEnabled(campus, "advantage");
    case "placements":
      return isSectionEnabled(campus, "placements");
    case "reviews":
      return isSectionEnabled(campus, "reviews");
    case "join":
      return homeAnchors && isSectionEnabled(campus, "join");
    default:
      return true;
  }
}

function resolveMenuLink(
  item: Pick<CampusMenuChild, "label" | "target" | "href" | "enabled">,
  campus: CampusPublic,
  catalog: CampusCatalog,
  opts: NavBuildOpts,
): CampusNavLeaf | null {
  if (item.enabled === false) return null;
  const label = (item.label || "").trim();
  if (!label) return null;
  if (!targetAvailable(item.target, campus, catalog, opts)) return null;

  const onHome = opts.onHome === true;
  const route = ROUTE_TARGETS[item.target];
  if (route) return { kind: "route", to: route, label };

  const hash = HASH_TARGETS[item.target];
  if (hash) return labeledHash(onHome, hash, label);

  if (item.target === "custom") {
    const href = safeCustomHref(item.href || "");
    if (!href) return null;
    if (href.startsWith("#")) return labeledHash(onHome, href, label);
    if (href.startsWith("/")) return { kind: "route", to: href, label };
    return { kind: "anchor", href, label };
  }
  return null;
}

function menuItemsOf(campus: CampusPublic): CampusMenuItem[] {
  if (Array.isArray(campus.menu) && campus.menu.length) {
    return normalizeSiteMenu(campus.menu);
  }
  return defaultSiteMenu();
}

export function buildCampusNav(
  campus: CampusPublic,
  catalog: CampusCatalog,
  opts?: NavBuildOpts,
): CampusNavItem[] {
  const options = opts || {};
  const items: CampusNavItem[] = [];

  for (const item of menuItemsOf(campus)) {
    if (item.enabled === false) continue;

    if (item.kind === "group") {
      const children: CampusNavLeaf[] = [];
      for (const child of item.children || []) {
        const leaf = resolveMenuLink(child, campus, catalog, options);
        if (leaf) children.push(leaf);
      }
      if (!children.length) continue;
      const label = (item.label || "").trim() || "Menu";
      items.push({ kind: "group", label, children });
      continue;
    }

    const leaf = resolveMenuLink(item, campus, catalog, options);
    if (leaf) items.push(leaf);
  }

  return items;
}

/** Flatten groups for footers / side rails that expect leaf links only. */
export function flattenCampusNav(items: CampusNavItem[]): CampusNavLeaf[] {
  const out: CampusNavLeaf[] = [];
  for (const item of items) {
    if (item.kind === "group") out.push(...item.children);
    else out.push(item);
  }
  return out;
}

export function courseTitle(course: Record<string, unknown>): string {
  return String(course.title || course.name || "Course").trim();
}

export function courseSummary(course: Record<string, unknown>): string {
  return String(course.summary || course.short_description || course.description || "").trim();
}

export function coursePath(course: Record<string, unknown>): string {
  const slug = String(course.slug || "").trim();
  const id = String(course.id || "").trim();
  return `/courses/${encodeURIComponent(slug || id)}`;
}

export function blogPath(post: Record<string, unknown>): string {
  const slug = String(post.slug || "").trim();
  const id = String(post.id || "").trim();
  return `/blog/${encodeURIComponent(slug || id)}`;
}

export function blogTitle(post: Record<string, unknown>): string {
  return String(post.title || "Post").trim();
}

export function blogExcerpt(post: Record<string, unknown>): string {
  const excerpt = String(post.excerpt || post.summary || post.seo_description || "").trim();
  if (excerpt) return excerpt;
  const html = String(post.body_html || "").trim();
  if (!html) return "";
  return html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim().slice(0, 180);
}

export function formatBlogDate(value: unknown): string {
  const raw = String(value || "").trim();
  if (!raw) return "";
  const d = new Date(raw);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleDateString("en-IN", { year: "numeric", month: "short", day: "numeric" });
}
