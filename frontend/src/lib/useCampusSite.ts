import { useQuery } from "@tanstack/react-query";
import { ApiError } from "../services/api";
import { site } from "../services/endpoints";
import type { CampusPublic } from "../types";

// Production default matches backend PLATFORM_ZONE. Local vite sets VITE_PLATFORM_ZONE=applyxai.test.
const ZONE = (import.meta.env.VITE_PLATFORM_ZONE || "applyxai.com").toLowerCase();
/** Always treat the live marketing domain as platform, even if a local-zone build is deployed. */
const PRODUCTION_PLATFORM_HOSTS = new Set(["applyxai.com", "www.applyxai.com"]);

function hostName(hostname?: string): string {
  const raw = (hostname ?? (typeof window === "undefined" ? "" : window.location.hostname)).toLowerCase();
  return raw.replace(/\.$/, "");
}

/** ApplyXAI marketing site: apex, www, localhost, and bare IP addresses. */
export function isPlatformHost(hostname?: string): boolean {
  const host = hostName(hostname);
  if (!host || host === "localhost" || host === "127.0.0.1" || host === "::1") return true;
  if (PRODUCTION_PLATFORM_HOSTS.has(host)) return true;
  if (host === ZONE || host === `www.${ZONE}`) return true;
  if (/^\d{1,3}(\.\d{1,3}){3}$/.test(host)) return true;
  return false;
}

/** A label under the platform zone, such as abc-coaching.applyxai.test. */
export function isCampusZoneHost(hostname?: string): boolean {
  const host = hostName(hostname);
  return host.endsWith(`.${ZONE}`) && host !== ZONE && host !== `www.${ZONE}`;
}

export type CampusSiteState =
  | { status: "platform" }
  | { status: "loading" }
  | { status: "ready"; campus: CampusPublic }
  | { status: "missing" }
  | { status: "error" };

export function useCampusSite(): CampusSiteState {
  const platform = isPlatformHost();
  const query = useQuery({
    queryKey: ["site", "campus", typeof window === "undefined" ? "" : window.location.host],
    queryFn: site.campus,
    enabled: !platform,
    retry: false,
    staleTime: 60_000,
  });
  if (platform) return { status: "platform" };
  if (query.isPending) return { status: "loading" };
  if (query.data) return { status: "ready", campus: query.data };
  if (query.isError) {
    const status = query.error instanceof ApiError ? query.error.status : 0;
    if (status === 404 && isCampusZoneHost()) return { status: "missing" };
    if (status === 404) return { status: "platform" };
    return { status: "error" };
  }
  return { status: "platform" };
}
