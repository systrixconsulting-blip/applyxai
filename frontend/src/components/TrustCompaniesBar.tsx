import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { site } from "../services/endpoints";

function monogram(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  const letters = (parts[0]?.[0] ?? "C") + (parts[1]?.[0] ?? "");
  return letters.toUpperCase();
}

function TrustLogo({ name, logoUrl }: { name: string; logoUrl: string }) {
  const [failed, setFailed] = useState(false);
  const showImg = Boolean(logoUrl.trim()) && !failed;
  return (
    <span className="ax-trust-logo" title={name}>
      {showImg ? (
        <img
          className="ax-trust-logo-img"
          src={logoUrl}
          alt={name}
          width={40}
          height={40}
          loading="lazy"
          onError={() => setFailed(true)}
        />
      ) : (
        <span className="ax-trust-logo-fallback" aria-hidden>
          {monogram(name)}
        </span>
      )}
    </span>
  );
}

export function TrustCompaniesBar({
  label = "Companies in our job directory",
}: {
  label?: string;
}) {
  const { data: companies } = useQuery({
    queryKey: ["top-companies"],
    queryFn: site.topCompanies,
    staleTime: 10 * 60 * 1000,
    retry: 1,
  });

  const items = (companies || []).filter((c) => Boolean(c.name?.trim()));
  if (!items.length) return null;

  return (
    <section className="ax-trust" aria-label={label}>
      <div className="home-wrap">
        <p className="ax-trust-label">{label}</p>
        <div className="ax-trust-track">
          <div className="ax-trust-track-inner">
            {[...items, ...items].map((c, i) => (
              <TrustLogo key={`${c.name}-${i}`} name={c.name} logoUrl={c.logo_url || ""} />
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
