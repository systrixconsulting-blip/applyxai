import type { CampusLoginBrand, CampusPublic, User } from "../types";

const STORAGE_KEY = "ax.campusLoginBrand";

export function campusFromPublic(campus: CampusPublic): CampusLoginBrand {
  if (campus.login_brand?.display_name) return campus.login_brand;
  return {
    display_name: campus.display_name || campus.name,
    logo_url: campus.logo_url || "",
    theme: campus.theme || "ocean",
    support_email: campus.support_email || "",
    hide_platform_name: true,
    institute_type: campus.institute_type,
    hostname: campus.hostname,
  };
}

export function campusFromUser(user: User): CampusLoginBrand | null {
  if (!user.institute_managed) return null;
  const wl = user.white_label;
  const name = (wl?.enabled && wl.brand_name?.trim()) || user.institute_name?.trim() || "";
  if (!name && !user.frontend_theme) return null;
  return {
    display_name: name || "Campus",
    logo_url: wl?.logo_url || "",
    theme: user.frontend_theme || "ocean",
    support_email: wl?.support_email || "",
    hide_platform_name: true,
  };
}

export function readRememberedCampusBrand(): CampusLoginBrand | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as CampusLoginBrand;
    if (!parsed?.display_name || !parsed?.theme) return null;
    return {
      display_name: String(parsed.display_name),
      logo_url: String(parsed.logo_url || ""),
      theme: String(parsed.theme || "ocean"),
      support_email: String(parsed.support_email || ""),
      hide_platform_name: true,
      institute_type: parsed.institute_type ? String(parsed.institute_type) : undefined,
      hostname: parsed.hostname ? String(parsed.hostname) : undefined,
    };
  } catch {
    return null;
  }
}

export function rememberCampusBrand(brand: CampusLoginBrand | null | undefined): void {
  try {
    if (!brand?.display_name) {
      localStorage.removeItem(STORAGE_KEY);
      return;
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      display_name: brand.display_name,
      logo_url: brand.logo_url || "",
      theme: brand.theme || "ocean",
      support_email: brand.support_email || "",
      hide_platform_name: true,
      institute_type: brand.institute_type || "",
      hostname: brand.hostname || "",
    }));
  } catch {
    /* ignore quota / private mode */
  }
}

export function rememberCampusBrandFromUser(user: User): void {
  rememberCampusBrand(campusFromUser(user));
}
