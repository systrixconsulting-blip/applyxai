import { useQuery } from "@tanstack/react-query";
import { site } from "../services/endpoints";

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

  if (!companies?.length) return null;

  return (
    <section className="ax-trust" aria-label={label}>
      <div className="home-wrap">
        <p className="ax-trust-label">{label}</p>
        <div className="ax-trust-track">
          <div className="ax-trust-track-inner">
            {[...companies, ...companies].map((c, i) => (
              <span key={`${c.name}-${i}`} className="ax-trust-logo" title={c.name}>
                <img
                  src={c.logo_url}
                  alt={c.name}
                  width={28}
                  height={28}
                  loading="lazy"
                  onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
                />
                <span>{c.name}</span>
              </span>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
