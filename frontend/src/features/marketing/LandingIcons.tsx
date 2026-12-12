import type { ReactNode } from "react";

type IconProps = { className?: string; title?: string };

function Svg({ children, className, title }: IconProps & { children: ReactNode }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden={title ? undefined : true}
      role={title ? "img" : undefined}
    >
      {title ? <title>{title}</title> : null}
      {children}
    </svg>
  );
}

export function IconSearch(props: IconProps) {
  return (
    <Svg {...props}>
      <circle cx="11" cy="11" r="6.5" />
      <path d="M16.2 16.2 21 21" />
    </Svg>
  );
}

export function IconResume(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M7 3h7l5 5v13H7z" />
      <path d="M14 3v5h5M9 13h6M9 17h4" />
    </Svg>
  );
}

export function IconApply(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M4 12 20 4l-6.5 16-2.2-6.3z" />
    </Svg>
  );
}

export function IconSkip(props: IconProps) {
  return (
    <Svg {...props}>
      <circle cx="12" cy="12" r="8" />
      <path d="M8 12h8M15 9l3 3-3 3" />
    </Svg>
  );
}

export function IconChart(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M4 19V9M10 19V5M16 19v-7M22 19H2" />
    </Svg>
  );
}

export function IconControls(props: IconProps) {
  return (
    <Svg {...props}>
      <circle cx="12" cy="12" r="3" />
      <path d="M12 4v2M12 18v2M4 12h2M18 12h2M6.3 6.3l1.4 1.4M16.3 16.3l1.4 1.4M6.3 17.7l1.4-1.4M16.3 7.7l1.4-1.4" />
    </Svg>
  );
}

export function IconShield(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M12 3 5 6v5c0 4.5 3 7.8 7 9 4-1.2 7-4.5 7-9V6z" />
      <path d="m9.5 12 1.8 1.8L15 10" />
    </Svg>
  );
}

export function IconDesktop(props: IconProps) {
  return (
    <Svg {...props}>
      <rect x="3" y="4" width="18" height="12" rx="1.5" />
      <path d="M8 20h8M12 16v4" />
    </Svg>
  );
}

export function IconSpark(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18" />
      <circle cx="12" cy="12" r="2.5" />
    </Svg>
  );
}

export function IconChat(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M4 8a8 8 0 0 1 16 0v3a3 3 0 0 1-3 3h-1v4l-4-4H8a4 4 0 0 1-4-4z" />
    </Svg>
  );
}

export function IconFaq(props: IconProps) {
  return (
    <Svg {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M9.5 9.2a2.6 2.6 0 0 1 5 1.1c0 1.7-2.5 2.1-2.5 3.7M12 17.2h.01" />
    </Svg>
  );
}

export function IconPrice(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M12 3v18M8 8.5c1-.9 2.1-1.3 4-1.3 2.4 0 4 1.1 4 2.8S14.4 13 12 13s-4 1.1-4 2.8 1.6 2.8 4 2.8c1.9 0 3-.4 4-1.3" />
    </Svg>
  );
}

export function IconPath(props: IconProps) {
  return (
    <Svg {...props}>
      <circle cx="6" cy="7" r="2.2" />
      <circle cx="18" cy="17" r="2.2" />
      <path d="M8 8.5 16 15.5" />
    </Svg>
  );
}

const FEATURE_ICON: Record<string, (p: IconProps) => ReactNode> = {
  filter: IconSearch,
  search: IconSearch,
  "file-text": IconResume,
  resume: IconResume,
  bot: IconApply,
  apply: IconApply,
  skip: IconSkip,
  "bar-chart": IconChart,
  chart: IconChart,
  sliders: IconControls,
  controls: IconControls,
  shield: IconShield,
};

export function FeatureGlyph({ kind, className = "ax-icon" }: { kind: string; className?: string }) {
  const Comp = FEATURE_ICON[kind] ?? IconApply;
  return (
    <span className={className}>
      <Comp />
    </span>
  );
}

/** Decorative product illustration used beside section copy. */
export function IllustWorkspace() {
  return (
    <svg className="ax-illust" viewBox="0 0 360 240" fill="none" aria-hidden>
      <rect x="16" y="28" width="250" height="168" rx="4" fill="#0b1c2c" />
      <rect x="28" y="42" width="226" height="18" rx="2" fill="#1a3348" />
      <rect x="28" y="72" width="140" height="10" rx="2" fill="#14b8a6" opacity="0.85" />
      <rect x="28" y="92" width="200" height="8" rx="2" fill="#334e68" />
      <rect x="28" y="108" width="176" height="8" rx="2" fill="#334e68" />
      <rect x="28" y="132" width="96" height="40" rx="3" fill="#123040" stroke="#14b8a6" strokeOpacity="0.45" />
      <rect x="136" y="132" width="96" height="40" rx="3" fill="#123040" />
      <rect x="200" y="64" width="118" height="148" rx="4" fill="#fff" stroke="#d9e2ec" />
      <circle cx="230" cy="98" r="18" fill="#e6fffa" stroke="#0f766e" />
      <path d="M223 98h14M230 91v14" stroke="#0f766e" strokeWidth="2" />
      <rect x="214" y="130" width="90" height="8" rx="2" fill="#d9e2ec" />
      <rect x="214" y="146" width="72" height="8" rx="2" fill="#e6fffa" />
      <rect x="214" y="162" width="84" height="8" rx="2" fill="#d9e2ec" />
    </svg>
  );
}

export function IllustResume() {
  return (
    <svg className="ax-illust" viewBox="0 0 360 240" fill="none" aria-hidden>
      <rect x="48" y="24" width="150" height="192" rx="4" fill="#fff" stroke="#d9e2ec" />
      <rect x="66" y="44" width="72" height="10" rx="2" fill="#0b1c2c" />
      <rect x="66" y="64" width="110" height="6" rx="2" fill="#bcccdc" />
      <rect x="66" y="78" width="96" height="6" rx="2" fill="#bcccdc" />
      <rect x="66" y="106" width="48" height="6" rx="2" fill="#0f766e" />
      <rect x="66" y="122" width="110" height="6" rx="2" fill="#d9e2ec" />
      <rect x="66" y="136" width="100" height="6" rx="2" fill="#d9e2ec" />
      <rect x="66" y="150" width="88" height="6" rx="2" fill="#d9e2ec" />
      <rect x="172" y="48" width="140" height="160" rx="4" fill="#0b1c2c" />
      <rect x="190" y="70" width="70" height="8" rx="2" fill="#14b8a6" />
      <rect x="190" y="92" width="104" height="6" rx="2" fill="#334e68" />
      <rect x="190" y="108" width="92" height="6" rx="2" fill="#334e68" />
      <rect x="190" y="136" width="64" height="28" rx="3" fill="#123040" stroke="#14b8a6" strokeOpacity="0.5" />
      <path d="M198 70h0" />
      <path d="M140 120h48" stroke="#14b8a6" strokeWidth="2" strokeDasharray="4 4" />
    </svg>
  );
}

export function IllustAgent() {
  return (
    <svg className="ax-illust" viewBox="0 0 360 240" fill="none" aria-hidden>
      <rect x="28" y="28" width="304" height="184" rx="14" fill="#0b1c2c" />
      <rect x="42" y="44" width="276" height="152" rx="8" fill="#102a3c" />
      <rect x="56" y="58" width="120" height="10" rx="3" fill="#14b8a6" />
      <rect x="56" y="78" width="88" height="8" rx="2" fill="#334e68" />
      <rect x="56" y="96" width="248" height="28" rx="6" fill="#163247" />
      <rect x="66" y="104" width="90" height="12" rx="2" fill="#9fb3c8" />
      <rect x="170" y="104" width="54" height="12" rx="2" fill="#5eead4" />
      <rect x="56" y="134" width="248" height="28" rx="6" fill="#163247" />
      <rect x="66" y="142" width="110" height="12" rx="2" fill="#9fb3c8" />
      <rect x="190" y="142" width="48" height="12" rx="2" fill="#5eead4" />
      <rect x="56" y="172" width="160" height="10" rx="2" fill="#334e68" />
      <circle cx="292" cy="72" r="28" fill="#e6fffa" stroke="#0f766e" strokeWidth="2" />
      <path d="M282 72h20M292 62v20" stroke="#0f766e" strokeWidth="2.2" />
    </svg>
  );
}
