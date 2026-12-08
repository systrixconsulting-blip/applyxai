/** Decorative career hero art for the login left panel (CSS/SVG stand-in for the mockup illustration). */
export function CareerLoginArt() {
  return (
    <div className="ax-career-art" aria-hidden="true">
      <div className="ax-career-art__horizon" />
      <div className="ax-career-art__glow" />

      <div className="ax-career-art__item ax-career-art__briefcase">
        <svg viewBox="0 0 64 64" fill="none">
          <rect x="8" y="20" width="48" height="34" rx="8" fill="#3b82f6" />
          <rect x="8" y="20" width="48" height="12" rx="6" fill="#60a5fa" />
          <path d="M24 20v-4a8 8 0 0 1 16 0v4" stroke="#93c5fd" strokeWidth="3" strokeLinecap="round" />
          <rect x="28" y="34" width="8" height="6" rx="2" fill="#dbeafe" />
        </svg>
      </div>

      <div className="ax-career-art__item ax-career-art__resume">
        <svg viewBox="0 0 72 88" fill="none">
          <rect x="4" y="4" width="64" height="80" rx="10" fill="#fff" />
          <circle cx="24" cy="28" r="10" fill="#bfdbfe" />
          <rect x="40" y="20" width="20" height="4" rx="2" fill="#93c5fd" />
          <rect x="40" y="28" width="16" height="4" rx="2" fill="#dbeafe" />
          <rect x="14" y="48" width="44" height="4" rx="2" fill="#e2e8f0" />
          <rect x="14" y="56" width="36" height="4" rx="2" fill="#e2e8f0" />
          <rect x="14" y="64" width="28" height="4" rx="2" fill="#e2e8f0" />
          <circle cx="54" cy="64" r="10" fill="#22c55e" />
          <path d="M49 64l3 3 7-7" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>

      <div className="ax-career-art__item ax-career-art__chart">
        <svg viewBox="0 0 64 64" fill="none">
          <rect x="6" y="10" width="52" height="44" rx="10" fill="#fff" fillOpacity="0.95" />
          <rect x="16" y="36" width="8" height="10" rx="2" fill="#93c5fd" />
          <rect x="28" y="28" width="8" height="18" rx="2" fill="#60a5fa" />
          <rect x="40" y="20" width="8" height="26" rx="2" fill="#2563eb" />
        </svg>
      </div>

      <div className="ax-career-art__item ax-career-art__rocket">
        <svg viewBox="0 0 120 140" fill="none">
          <ellipse cx="60" cy="118" rx="34" ry="10" fill="#1e3a8a" fillOpacity="0.35" />
          <path d="M60 12c18 18 26 42 26 62 0 22-10 40-26 52-16-12-26-30-26-52 0-20 8-44 26-62Z" fill="url(#axRocketBody)" />
          <circle cx="60" cy="58" r="14" fill="#eff6ff" stroke="#93c5fd" strokeWidth="3" />
          <path d="M48 78 L36 108 L52 96 Z" fill="#38bdf8" />
          <path d="M72 78 L84 108 L68 96 Z" fill="#38bdf8" />
          <path d="M54 104 L60 128 L66 104" fill="#f97316" />
          <path d="M56 104 L60 118 L64 104" fill="#fbbf24" />
          <text x="60" y="64" textAnchor="middle" fill="#1d4ed8" fontSize="16" fontWeight="800" fontFamily="Segoe UI, sans-serif">X</text>
          <circle cx="60" cy="58" r="42" stroke="#7dd3fc" strokeOpacity="0.35" strokeWidth="2" strokeDasharray="4 8" />
          <circle cx="60" cy="58" r="54" stroke="#a5b4fc" strokeOpacity="0.25" strokeWidth="1.5" strokeDasharray="2 10" />
          <defs>
            <linearGradient id="axRocketBody" x1="34" y1="12" x2="86" y2="126" gradientUnits="userSpaceOnUse">
              <stop stopColor="#e0f2fe" />
              <stop offset="0.45" stopColor="#38bdf8" />
              <stop offset="1" stopColor="#2563eb" />
            </linearGradient>
          </defs>
        </svg>
      </div>
    </div>
  );
}
