import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import type { CampusPublic } from "../../types";

function upsertMeta(attr: "name" | "property", key: string, content: string) {
  if (!content) return;
  let el = document.head.querySelector(`meta[${attr}="${key}"]`) as HTMLMetaElement | null;
  if (!el) {
    el = document.createElement("meta");
    el.setAttribute(attr, key);
    document.head.appendChild(el);
  }
  el.content = content;
}

function upsertLink(rel: string, href: string) {
  if (!href) return;
  let el = document.head.querySelector(`link[rel="${rel}"]`) as HTMLLinkElement | null;
  if (!el) {
    el = document.createElement("link");
    el.rel = rel;
    document.head.appendChild(el);
  }
  el.href = href;
}

function absoluteUrl(pathOrUrl: string, origin: string): string {
  const value = (pathOrUrl || "").trim();
  if (!value) return "";
  if (/^https?:\/\//i.test(value)) return value;
  if (value.startsWith("/")) return `${origin.replace(/\/$/, "")}${value}`;
  return value;
}

/** Campus-tenant SEO: title, description, Open Graph, canonical, optional JSON-LD. */
export function useCampusSeo({
  campus,
  title,
  description,
  image,
  type = "website",
  jsonLd,
}: {
  campus: CampusPublic;
  title: string;
  description?: string;
  image?: string;
  type?: "website" | "article";
  jsonLd?: Record<string, unknown> | null;
}) {
  const { pathname } = useLocation();
  const jsonLdSerialized = jsonLd ? JSON.stringify(jsonLd) : "";

  useEffect(() => {
    const origin = typeof window !== "undefined" ? window.location.origin : `https://${campus.hostname}`;
    const siteName = campus.display_name || campus.name || "Campus";
    const baseTitle = (campus.seo_title || "").trim() || siteName;
    const pageTitle = (title || "").trim() || baseTitle;
    const fullTitle = pageTitle.includes(siteName) ? pageTitle : `${pageTitle} · ${siteName}`;
    const desc = (description || campus.tagline || "").trim().slice(0, 160);
    const canonical = `${origin}${pathname === "/" ? "/" : pathname}`;
    const ogImage = absoluteUrl(image || campus.banner_url || campus.logo_url || "", origin);

    document.title = fullTitle;
    document.documentElement.lang = "en";

    upsertMeta("name", "description", desc);
    upsertMeta("name", "robots", "index, follow");
    upsertMeta("property", "og:type", type);
    upsertMeta("property", "og:site_name", siteName);
    upsertMeta("property", "og:title", fullTitle);
    upsertMeta("property", "og:description", desc);
    upsertMeta("property", "og:url", canonical);
    if (ogImage) upsertMeta("property", "og:image", ogImage);
    upsertMeta("name", "twitter:card", ogImage ? "summary_large_image" : "summary");
    upsertMeta("name", "twitter:title", fullTitle);
    upsertMeta("name", "twitter:description", desc);
    if (ogImage) upsertMeta("name", "twitter:image", ogImage);
    upsertLink("canonical", canonical);

    const scriptId = "campus-blog-jsonld";
    let script = document.getElementById(scriptId) as HTMLScriptElement | null;
    if (jsonLdSerialized) {
      if (!script) {
        script = document.createElement("script");
        script.id = scriptId;
        script.type = "application/ld+json";
        document.head.appendChild(script);
      }
      script.textContent = jsonLdSerialized;
    } else if (script) {
      script.remove();
    }

    return () => {
      const existing = document.getElementById(scriptId);
      if (existing) existing.remove();
    };
  }, [campus, title, description, image, type, jsonLdSerialized, pathname]);
}
