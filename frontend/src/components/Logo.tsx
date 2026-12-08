import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

const MASCOT = "/mascot.png";

function safeLogoUrl(raw: string | undefined): string | null {
  if (!raw) return null;
  const value = raw.trim();
  // Campus uploads are served from the API as relative paths.
  if (value.startsWith("/api/institute/logo/") || value.startsWith("/api/institute/banner/")) {
    return value;
  }
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    return url.href;
  } catch {
    return null;
  }
}

export function Logo({
  to = "/",
  size = "md",
  brandName,
  logoUrl,
}: {
  to?: string;
  size?: "sm" | "md" | "lg";
  brandName?: string;
  logoUrl?: string;
}) {
  const img = size === "sm" ? "h-7 w-7" : size === "lg" ? "h-12 w-12" : "h-9 w-9";
  const text = size === "lg" ? "text-2xl" : size === "sm" ? "text-base" : "text-lg";
  const custom = brandName?.trim();
  const uploaded = safeLogoUrl(logoUrl);
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [uploaded]);
  const src = uploaded && !failed ? uploaded : MASCOT;
  return (
    <Link to={to} className="flex min-w-0 items-center gap-2.5 font-semibold text-slate-900">
      <img
        src={src}
        alt=""
        className={`${img} rounded-xl object-cover shadow-sm ring-1 ring-slate-200/80`}
        width={48}
        height={48}
        onError={() => setFailed(true)}
      />
      <span className={`${text} truncate tracking-tight`}>
        {custom ? custom : <>Apply<span className="text-brand-600">XAI</span></>}
      </span>
    </Link>
  );
}
