import { useEffect, type ReactNode } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { ButtonLink, Spinner } from "../../components/ui";
import { instituteThemeStyle } from "../../lib/instituteThemes";
// theme + optional custom accent drive CSS variables for the whole campus shell
import { useCampusSite } from "../../lib/useCampusSite";
import { PublicLayout } from "../../layouts/PublicLayout";
import { LandingPage } from "../Landing";
import { CampusBar, CampusHomeLayout } from "./campusLayouts";
import type { CampusPublic } from "../../types";

const BARE_EXACT = new Set([
  "/login",
  "/register",
  "/register/institute",
  "/register/partner",
  "/check-email",
  "/verify-email",
  "/forgot-password",
  "/reset-password",
]);

/** Full-bleed auth screens that bring their own chrome (career login). */
const NO_CAMPUS_BAR = new Set(["/login"]);

function CampusFrame({ campus, children }: { campus: CampusPublic; children: ReactNode }) {
  const { pathname } = useLocation();
  const bare = BARE_EXACT.has(pathname) || pathname.startsWith("/invite/") || pathname.startsWith("/r/");
  const showBar = bare && !NO_CAMPUS_BAR.has(pathname);
  useEffect(() => {
    const title = (campus.seo_title || "").trim() || campus.display_name;
    document.title = title;
  }, [campus.seo_title, campus.display_name]);
  useEffect(() => {
    const href = (campus.favicon_url || "").trim();
    if (!href) return;
    const platform = Array.from(document.head.querySelectorAll<HTMLLinkElement>('link[rel="icon"]'));
    platform.forEach((el) => {
      el.setAttribute("data-rel", el.rel);
      el.removeAttribute("rel");
    });
    const link = document.createElement("link");
    link.rel = "icon";
    link.setAttribute("data-campus-favicon", "1");
    const lower = href.toLowerCase();
    link.type = lower.includes(".ico") || lower.includes("image/x-icon")
      ? "image/x-icon"
      : "image/png";
    link.href = href;
    document.head.appendChild(link);
    return () => {
      link.remove();
      platform.forEach((el) => {
        const prev = el.getAttribute("data-rel");
        if (prev) el.rel = prev;
        el.removeAttribute("data-rel");
      });
    };
  }, [campus.favicon_url]);
  return (
    <div
      style={instituteThemeStyle(campus.theme, campus.theme_accent)}
      className="campus-themed min-h-screen bg-app-page text-slate-900"
      data-campus-theme={campus.theme || "ocean"}
    >
      {showBar ? <CampusBar campus={campus} /> : null}
      {children}
    </div>
  );
}

export function CampusHome({ campus }: { campus: CampusPublic }) {
  return <CampusHomeLayout campus={campus} />;
}

function CampusMissing() {
  const host = typeof window === "undefined" ? "" : window.location.hostname;
  return (
    <main className="mx-auto flex min-h-[70vh] max-w-lg flex-col justify-center px-4 py-16">
      <p className="text-sm font-medium text-slate-500">Campus site</p>
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900">This address is not an active campus</h1>
      <p className="mt-3 text-sm leading-6 text-slate-600">
        {host || "This host"} is not linked to a campus that can be shown. Check the address, or sign in if you already have an account.
      </p>
      <div className="mt-6">
        <ButtonLink to="/login" variant="secondary">Sign in</ButtonLink>
      </div>
    </main>
  );
}

function FullScreenStatus({ label }: { label: string }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50">
      <Spinner label={label} />
    </div>
  );
}

export function PublicChrome() {
  const campus = useCampusSite();
  const { pathname } = useLocation();
  if (campus.status === "loading") return <FullScreenStatus label="Loading campus" />;
  if (campus.status === "error") {
    return (
      <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center px-4">
        <h1 className="text-2xl font-semibold text-slate-900">This campus site could not be loaded</h1>
        <p className="mt-3 text-sm text-slate-600">Refresh the page in a moment.</p>
      </main>
    );
  }
  if (campus.status === "missing") {
    if (pathname !== "/") {
      return (
        <div className="min-h-screen bg-slate-50">
          <Outlet />
        </div>
      );
    }
    return (
      <div className="min-h-screen bg-slate-50">
        <CampusMissing />
      </div>
    );
  }
  if (campus.status === "ready") {
    return (
      <CampusFrame campus={campus.campus}>
        <Outlet />
      </CampusFrame>
    );
  }
  // Full-bleed career login without marketing chrome.
  if (pathname === "/login") {
    return (
      <div className="min-h-screen bg-white">
        <Outlet />
      </div>
    );
  }
  return <PublicLayout />;
}

export function PublicIndex() {
  const campus = useCampusSite();
  if (campus.status === "ready") return <CampusHome campus={campus.campus} />;
  if (campus.status === "loading" || campus.status === "missing" || campus.status === "error") return null;
  return <LandingPage />;
}
