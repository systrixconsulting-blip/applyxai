/** Backend links are in-app paths; candidate UI lives under /app. */
const LEGACY_APP_PATHS = [
  "/automation",
  "/billing",
  "/applications",
  "/jobs",
  "/preferences",
  "/settings",
  "/resumes",
  "/profile",
  "/dashboard",
] as const;

/** Early campus chat notifies used /institute/students/{userId}; messages use the user id as `student`. */
const LEGACY_SUPPORT_STUDENT = /^\/institute\/students\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\/?$/i;

function isLegacyAppPath(link: string): boolean {
  const path = link.split("?")[0];
  return LEGACY_APP_PATHS.some((p) => path === p || path.startsWith(`${p}/`));
}

/**
 * Resolve a notification `link` from the API to a client route.
 * Pass `type` so legacy support_message student-profile links open Messages instead.
 */
export function notificationLink(link: string, opts?: { type?: string }): string {
  if (!link || !link.startsWith("/") || link.startsWith("//")) {
    return "/app/notifications";
  }
  if (opts?.type === "support_message") {
    const legacy = link.split("?")[0].match(LEGACY_SUPPORT_STUDENT);
    if (legacy) {
      return `/institute/messages?channel=students&student=${legacy[1]}`;
    }
  }
  if (link.startsWith("/app")) {
    return link;
  }
  if (link.startsWith("/invite/") || link === "/onboarding") {
    return link;
  }
  if (link.startsWith("/internal/") || link.startsWith("/admin/") || link.startsWith("/institute/") || link.startsWith("/partner/")) {
    return link;
  }
  if (link.split("?")[0] === "/preferences") {
    return "/app/questions";
  }
  if (isLegacyAppPath(link)) {
    return `/app${link}`;
  }
  return `/app${link}`;
}
