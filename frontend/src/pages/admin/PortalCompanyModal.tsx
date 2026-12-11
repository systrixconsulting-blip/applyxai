import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Globe, Pencil, RefreshCw } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, ButtonLink, Spinner, cx } from "../../components/ui";
import { formatDateTime, safeExternalUrl } from "../../lib/format";
import { ApiError, errorMessage } from "../../services/api";
import { admin } from "../../services/endpoints";
import type { AdminCompanyDetail, EmployerPortal } from "../../types";
import { CompanyEditModal } from "./CompanyModals";

const PROFILING_BADGE: Record<string, { label: string; tone: "slate" | "blue" | "green" | "red" }> = {
  idle: { label: "Not profiled", tone: "slate" },
  running: { label: "Profiling…", tone: "blue" },
  ready: { label: "Web profile ready", tone: "green" },
  failed: { label: "Profiling failed", tone: "red" },
};

function companyNameFromPortal(portal: EmployerPortal): string {
  return (portal.company_name || portal.company_key || portal.host || "").trim();
}

function seedWebsiteFromPortal(portal: EmployerPortal): string {
  const career = (portal.career_url || "").trim();
  if (/^https?:\/\//i.test(career)) {
    try {
      return new URL(career).origin;
    } catch {
      return career;
    }
  }
  const host = (portal.host || "").trim().replace(/^https?:\/\//i, "").replace(/\/.*$/, "");
  if (host && host.includes(".")) return `https://${host}`;
  return "";
}

function missingProfileFields(detail: AdminCompanyDetail | undefined): string[] {
  if (!detail) return ["website", "location", "industry", "about", "contacts"];
  const missing: string[] = [];
  if (!(detail.website || "").trim()) missing.push("website");
  if (!(detail.location || detail.locations?.[0] || "").toString().trim()) missing.push("location");
  if (!(detail.industry || "").trim()) missing.push("industry");
  if (!(detail.about || "").trim()) missing.push("about");
  if (!(detail.contacts?.length)) missing.push("contacts");
  return missing;
}

async function loadCompanyForPortal(portal: EmployerPortal): Promise<AdminCompanyDetail> {
  const name = companyNameFromPortal(portal);
  if (!name) throw new ApiError("VALIDATION_ERROR", "This portal has no company name.", 422);
  try {
    return await admin.company(name);
  } catch (err) {
    if (!(err instanceof ApiError) || err.status !== 404) throw err;
    const website = seedWebsiteFromPortal(portal);
    await admin.editCompany(name, {
      company_name: name,
      ...(website ? { website } : {}),
    });
    return await admin.company(name);
  }
}

function Fact({ label, value, missing }: { label: string; value?: string | null; missing?: boolean }) {
  const blank = !(value || "").trim();
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className={cx("mt-1 text-sm break-words", blank || missing ? "text-amber-700" : "font-medium text-slate-900")}>
        {blank ? "Missing — scrape or add manually" : value}
      </dd>
    </div>
  );
}

export function PortalCompanyModal({
  portal,
  onClose,
}: {
  portal: EmployerPortal | null;
  onClose: () => void;
}) {
  const client = useQueryClient();
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const companyName = portal ? companyNameFromPortal(portal) : "";

  const detail = useQuery({
    queryKey: ["admin", "portal-company", portal?.id, companyName],
    queryFn: () => loadCompanyForPortal(portal!),
    enabled: portal !== null && Boolean(companyName),
    refetchInterval: (q) => (q.state.data?.profiling?.status === "running" ? 4000 : false),
  });

  const missing = useMemo(() => missingProfileFields(detail.data), [detail.data]);
  const profiling = detail.data?.profiling;
  const profilingBadge = PROFILING_BADGE[profiling?.status ?? "idle"] ?? PROFILING_BADGE.idle;
  const profilingRunning = profiling?.status === "running";

  const scrape = useMutation({
    mutationFn: async () => {
      const name = companyNameFromPortal(portal!);
      const current = detail.data;
      const website = (current?.website || "").trim() || seedWebsiteFromPortal(portal!);
      if (website && !(current?.website || "").trim()) {
        await admin.editCompany(name, { company_name: name, website });
      }
      return admin.enrichCompany(name);
    },
    onSuccess: (updated) => {
      client.setQueryData(["admin", "portal-company", portal?.id, companyName], updated);
      void client.invalidateQueries({ queryKey: ["admin", "company", companyName] });
      toast.success("Scrape started — missing fields fill in as the crawl finishes.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const websiteHref = safeExternalUrl(
    detail.data?.website || portal?.career_url || (portal ? seedWebsiteFromPortal(portal) : ""),
  );
  const companyPath = companyName ? `/admin/companies/${encodeURIComponent(companyName)}` : "";

  return (
    <>
      <Modal
        open={portal !== null}
        onClose={onClose}
        title={portal ? `${companyName || portal.host} · company profile` : "Company profile"}
        size="xl"
        footer={
          <>
            <Button variant="secondary" onClick={onClose}>
              Close
            </Button>
            {companyPath ? (
              <ButtonLink to={companyPath} variant="secondary">
                Open full page
              </ButtonLink>
            ) : null}
            <Button
              variant="secondary"
              onClick={() => setEditing(true)}
              disabled={!companyName || detail.isLoading}
            >
              <Pencil className="h-4 w-4" aria-hidden /> Add / edit manually
            </Button>
            <Button
              loading={scrape.isPending || profilingRunning}
              disabled={!companyName || scrape.isPending || profilingRunning}
              onClick={() => scrape.mutate()}
            >
              <Globe className="h-4 w-4" aria-hidden />
              {profilingRunning || scrape.isPending ? "Scraping…" : missing.length ? "Run scrape (fill missing)" : "Re-run scrape"}
            </Button>
          </>
        }
      >
        {!portal ? null : detail.isLoading ? (
          <Spinner />
        ) : detail.error ? (
          <Alert kind="error">{errorMessage(detail.error)}</Alert>
        ) : (
          <div className="space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-base font-semibold text-slate-900">{detail.data?.company || companyName}</p>
                  <Badge tone={profilingBadge.tone}>{profilingBadge.label}</Badge>
                  {detail.data?.trust ? (
                    <Badge tone={detail.data.trust.verdict === "verified" ? "green" : detail.data.trust.verdict === "rejected" ? "red" : "amber"}>
                      Trust: {detail.data.trust.verdict}
                    </Badge>
                  ) : null}
                </div>
                <p className="text-sm text-slate-600">
                  Portal <span className="font-medium text-slate-800">{portal.host}</span>
                  {" · "}
                  {portal.ats_type}
                  {" · "}
                  via {portal.discovered_via || "—"}
                  {" · "}
                  <Badge tone="slate">{portal.status}</Badge>
                </p>
              </div>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => void detail.refetch()}
                disabled={detail.isFetching}
              >
                <RefreshCw className={cx("h-4 w-4", detail.isFetching && "animate-spin")} aria-hidden /> Refresh
              </Button>
            </div>

            {missing.length > 0 ? (
              <Alert kind="warning">
                Missing: {missing.join(", ")}. Run scrape to fetch from the web, or add them manually.
              </Alert>
            ) : (
              <Alert kind="success">Core company fields are filled. Re-run scrape anytime to refresh contacts and links.</Alert>
            )}

            {profiling?.status === "failed" && profiling.error ? (
              <Alert kind="error">{profiling.error}</Alert>
            ) : null}

            <dl className="grid gap-4 sm:grid-cols-2">
              <Fact label="Website" value={detail.data?.website} missing={!(detail.data?.website || "").trim()} />
              <Fact
                label="Location"
                value={detail.data?.location || detail.data?.locations?.join(" · ") || ""}
                missing={!(detail.data?.location || detail.data?.locations?.[0])}
              />
              <Fact label="Industry" value={detail.data?.industry} missing={!(detail.data?.industry || "").trim()} />
              <Fact
                label="Last enriched"
                value={profiling?.last_enriched_at ? formatDateTime(profiling.last_enriched_at) : ""}
              />
              <div className="sm:col-span-2">
                <Fact label="About" value={detail.data?.about} missing={!(detail.data?.about || "").trim()} />
              </div>
            </dl>

            <div className="grid gap-3 sm:grid-cols-3 text-sm">
              <div className="rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200/80">
                <p className="text-xs uppercase tracking-wide text-slate-500">Jobs in catalogue</p>
                <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">{detail.data?.jobs ?? 0}</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200/80">
                <p className="text-xs uppercase tracking-wide text-slate-500">Applications</p>
                <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">{detail.data?.applied ?? 0}</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200/80">
                <p className="text-xs uppercase tracking-wide text-slate-500">HR contacts</p>
                <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">{detail.data?.contacts?.length ?? 0}</p>
              </div>
            </div>

            {(detail.data?.contacts?.length ?? 0) > 0 ? (
              <div>
                <h3 className="mb-2 text-sm font-semibold text-slate-900">Contacts</h3>
                <ul className="max-h-40 space-y-2 overflow-y-auto">
                  {detail.data!.contacts.slice(0, 12).map((c, i) => (
                    <li key={`${c.email}-${c.phone}-${i}`} className="rounded-lg bg-white p-3 text-sm ring-1 ring-slate-200/80">
                      <p className="font-medium text-slate-900">{c.name || "Unnamed"}{c.role ? ` · ${c.role}` : ""}</p>
                      <p className="text-slate-600">{[c.email, c.phone].filter(Boolean).join(" · ") || "No email/phone"}</p>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div className="flex flex-wrap gap-3 text-sm">
              {websiteHref ? (
                <a href={websiteHref} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline">
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden /> Open website
                </a>
              ) : null}
              {portal.career_url && safeExternalUrl(portal.career_url) ? (
                <a href={safeExternalUrl(portal.career_url)!} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline">
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden /> Career page
                </a>
              ) : null}
              {companyPath ? (
                <Link to={companyPath} className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline">
                  Full company dashboard
                </Link>
              ) : null}
            </div>
          </div>
        )}
      </Modal>

      <CompanyEditModal
        company={editing ? companyName : null}
        onClose={() => setEditing(false)}
        onSaved={() => {
          void client.invalidateQueries({ queryKey: ["admin", "portal-company", portal?.id, companyName] });
          void detail.refetch();
        }}
      />
    </>
  );
}
