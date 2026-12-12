import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { site } from "../services/endpoints";

function TrustLogo({ name, logoUrl }: { name: string; logoUrl: string }) {
  const [failed, setFailed] = useState(false);
  if (!logoUrl.trim() || failed) return null;
  return (
    <span className="ax-trust-logo" title={name}>
      <img
        className="ax-trust-logo-img"
        src={logoUrl}
        alt={name}
        width={36}
        height={36}
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
      />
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

  const withLogos = (companies || []).filter((c) => Boolean(c.logo_url?.trim() && c.name?.trim()));
  if (!withLogos.length) return null;

  return (
    <section className="ax-trust" aria-label={label}>
      <div className="home-wrap">
        <p className="ax-trust-label">{label}</p>
        <div className="ax-trust-track">
          <div className="ax-trust-track-inner">
            {[...withLogos, ...withLogos].map((c, i) => (
              <TrustLogo key={`${c.name}-${i}`} name={c.name} logoUrl={c.logo_url} />
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
