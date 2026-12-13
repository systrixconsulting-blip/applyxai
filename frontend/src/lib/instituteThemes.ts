import type { CSSProperties } from "react";

export const INSTITUTE_THEMES = [
  {
    id: "ocean",
    label: "Ocean",
    swatch: "#2563eb",
    vars: {
      "--color-brand-50": "#eff6ff",
      "--color-brand-100": "#dbeafe",
      "--color-brand-200": "#bfdbfe",
      "--color-brand-300": "#93c5fd",
      "--color-brand-400": "#60a5fa",
      "--color-brand-500": "#3b82f6",
      "--color-brand-600": "#2563eb",
      "--color-brand-700": "#1d4ed8",
      "--color-brand-800": "#1e40af",
      "--color-brand-900": "#1e3a8a",
      "--color-app-page": "#f4f7ff",
    },
  },
  {
    id: "forest",
    label: "Forest",
    swatch: "#059669",
    vars: {
      "--color-brand-50": "#ecfdf5",
      "--color-brand-100": "#d1fae5",
      "--color-brand-200": "#a7f3d0",
      "--color-brand-300": "#6ee7b7",
      "--color-brand-400": "#34d399",
      "--color-brand-500": "#10b981",
      "--color-brand-600": "#059669",
      "--color-brand-700": "#047857",
      "--color-brand-800": "#065f46",
      "--color-brand-900": "#064e3b",
      "--color-app-page": "#f3fbf6",
    },
  },
  {
    id: "violet",
    label: "Violet",
    swatch: "#7c3aed",
    vars: {
      "--color-brand-50": "#f5f3ff",
      "--color-brand-100": "#ede9fe",
      "--color-brand-200": "#ddd6fe",
      "--color-brand-300": "#c4b5fd",
      "--color-brand-400": "#a78bfa",
      "--color-brand-500": "#8b5cf6",
      "--color-brand-600": "#7c3aed",
      "--color-brand-700": "#6d28d9",
      "--color-brand-800": "#5b21b6",
      "--color-brand-900": "#4c1d95",
      "--color-app-page": "#f6f4ff",
    },
  },
  {
    id: "sunset",
    label: "Sunset",
    swatch: "#ea580c",
    vars: {
      "--color-brand-50": "#fff7ed",
      "--color-brand-100": "#ffedd5",
      "--color-brand-200": "#fed7aa",
      "--color-brand-300": "#fdba74",
      "--color-brand-400": "#fb923c",
      "--color-brand-500": "#f97316",
      "--color-brand-600": "#ea580c",
      "--color-brand-700": "#c2410c",
      "--color-brand-800": "#9a3412",
      "--color-brand-900": "#7c2d12",
      "--color-app-page": "#fff8f3",
    },
  },
  {
    id: "rose",
    label: "Rose",
    swatch: "#e11d48",
    vars: {
      "--color-brand-50": "#fff1f2",
      "--color-brand-100": "#ffe4e6",
      "--color-brand-200": "#fecdd3",
      "--color-brand-300": "#fda4af",
      "--color-brand-400": "#fb7185",
      "--color-brand-500": "#f43f5e",
      "--color-brand-600": "#e11d48",
      "--color-brand-700": "#be123c",
      "--color-brand-800": "#9f1239",
      "--color-brand-900": "#881337",
      "--color-app-page": "#fff5f6",
    },
  },
  {
    id: "ink",
    label: "Ink",
    swatch: "#334155",
    vars: {
      "--color-brand-50": "#f8fafc",
      "--color-brand-100": "#f1f5f9",
      "--color-brand-200": "#e2e8f0",
      "--color-brand-300": "#cbd5e1",
      "--color-brand-400": "#94a3b8",
      "--color-brand-500": "#64748b",
      "--color-brand-600": "#334155",
      "--color-brand-700": "#1e293b",
      "--color-brand-800": "#0f172a",
      "--color-brand-900": "#020617",
      "--color-app-page": "#f8fafc",
    },
  },
] as const;

export type InstituteThemeId = (typeof INSTITUTE_THEMES)[number]["id"];

const HEX_RE = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i;

export function normalizeAccentHex(raw: string | null | undefined): string {
  const text = String(raw || "").trim();
  if (!HEX_RE.test(text)) return "";
  if (text.length === 4) {
    const [, r, g, b] = text;
    return `#${r}${r}${g}${g}${b}${b}`.toLowerCase();
  }
  return text.toLowerCase();
}

/** Custom accent, or "" when empty / equal to the palette swatch (palette-only). */
export function resolveFrontendAccent(
  themeId: string | null | undefined,
  accent?: string | null,
): string {
  const custom = normalizeAccentHex(accent);
  if (!custom) return "";
  if (custom === instituteTheme(themeId).swatch) return "";
  return custom;
}

function hexToRgb(hex: string): { r: number; g: number; b: number } | null {
  const clean = normalizeAccentHex(hex);
  if (!clean) return null;
  return {
    r: parseInt(clean.slice(1, 3), 16),
    g: parseInt(clean.slice(3, 5), 16),
    b: parseInt(clean.slice(5, 7), 16),
  };
}

function rgbToHex(r: number, g: number, b: number): string {
  const c = (n: number) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, "0");
  return `#${c(r)}${c(g)}${c(b)}`;
}

/** Mix toward white (t>0) or black (t<0). t in [-1, 1]. */
function tone(hex: string, t: number): string {
  const rgb = hexToRgb(hex);
  if (!rgb) return hex;
  if (t >= 0) {
    return rgbToHex(
      rgb.r + (255 - rgb.r) * t,
      rgb.g + (255 - rgb.g) * t,
      rgb.b + (255 - rgb.b) * t,
    );
  }
  const k = 1 + t;
  return rgbToHex(rgb.r * k, rgb.g * k, rgb.b * k);
}

export function paletteFromAccent(hex: string): Record<string, string> {
  const accent = normalizeAccentHex(hex) || "#2563eb";
  return {
    "--color-brand-50": tone(accent, 0.92),
    "--color-brand-100": tone(accent, 0.84),
    "--color-brand-200": tone(accent, 0.7),
    "--color-brand-300": tone(accent, 0.45),
    "--color-brand-400": tone(accent, 0.25),
    "--color-brand-500": tone(accent, 0.12),
    "--color-brand-600": accent,
    "--color-brand-700": tone(accent, -0.18),
    "--color-brand-800": tone(accent, -0.32),
    "--color-brand-900": tone(accent, -0.48),
    "--color-app-page": tone(accent, 0.94),
  };
}

export function instituteTheme(id: string | null | undefined) {
  return INSTITUTE_THEMES.find((theme) => theme.id === id) ?? INSTITUTE_THEMES[0];
}

export function instituteThemeStyle(
  id: string | null | undefined,
  accent?: string | null,
): CSSProperties {
  const custom = resolveFrontendAccent(id, accent);
  if (custom) return paletteFromAccent(custom) as CSSProperties;
  return instituteTheme(id).vars as CSSProperties;
}

export function themeAccentOrSwatch(id: string | null | undefined, accent?: string | null): string {
  return resolveFrontendAccent(id, accent) || instituteTheme(id).swatch;
}

/** Explicit swatches for preview strips (avoids relying on Tailwind var cascade). */
export function themePreviewStops(
  id: string | null | undefined,
  accent?: string | null,
): string[] {
  const vars = instituteThemeStyle(id, accent) as Record<string, string>;
  return [
    vars["--color-brand-50"],
    vars["--color-brand-200"],
    vars["--color-brand-500"],
    vars["--color-brand-600"],
    vars["--color-brand-700"],
  ];
}
