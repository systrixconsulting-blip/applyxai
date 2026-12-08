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
      "--color-brand-500": "#3b82f6",
      "--color-brand-600": "#2563eb",
      "--color-brand-700": "#1d4ed8",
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
      "--color-brand-500": "#10b981",
      "--color-brand-600": "#059669",
      "--color-brand-700": "#047857",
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
      "--color-brand-500": "#8b5cf6",
      "--color-brand-600": "#7c3aed",
      "--color-brand-700": "#6d28d9",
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
      "--color-brand-500": "#f97316",
      "--color-brand-600": "#ea580c",
      "--color-brand-700": "#c2410c",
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
      "--color-brand-500": "#f43f5e",
      "--color-brand-600": "#e11d48",
      "--color-brand-700": "#be123c",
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
      "--color-brand-500": "#64748b",
      "--color-brand-600": "#334155",
      "--color-brand-700": "#1e293b",
      "--color-app-page": "#f8fafc",
    },
  },
] as const;

export type InstituteThemeId = (typeof INSTITUTE_THEMES)[number]["id"];

export function instituteTheme(id: string | null | undefined) {
  return INSTITUTE_THEMES.find((theme) => theme.id === id) ?? INSTITUTE_THEMES[0];
}

export function instituteThemeStyle(id: string | null | undefined): CSSProperties {
  return instituteTheme(id).vars as CSSProperties;
}
