import { Check, CircleAlert, Clock, Search, X } from "lucide-react";
import { Badge } from "../components/ui";
import type { JobSiteLogin } from "../types";

/** Searching reads public listings, so every approved source is ready to search without a login. */
export function SearchChip({ site }: { site: JobSiteLogin }) {
  if (!site.ready_for_search) return null;
  return <Badge tone="slate"><Search className="mr-1 h-3 w-3" aria-hidden />Ready for search</Badge>;
}

/** Where the login stands for applying: not added, added but untested, connected, or a failed or blocked test. */
export function ApplyChip({ site }: { site: JobSiteLogin }) {
  const registrationRequired =
    typeof site.registration_required === "boolean"
      ? site.registration_required
      : Boolean(site.apply_instructions?.login_required_to_search || site.apply_instructions?.login_required_to_apply);
  // No board account needed: apply opens the job link, builds resume, answers questions, and submits.
  if (!registrationRequired) {
    return <Badge tone="green"><Check className="mr-1 h-3 w-3" aria-hidden />No account · Ready to apply</Badge>;
  }
  if (!site.added) return <Badge tone="red"><X className="mr-1 h-3 w-3" aria-hidden />Not added</Badge>;
  switch (site.test_status) {
    case "connected":
      return <Badge tone="green"><Check className="mr-1 h-3 w-3" aria-hidden />Connected · Ready to apply</Badge>;
    case "failed":
      return <Badge tone="red"><X className="mr-1 h-3 w-3" aria-hidden />Login failed</Badge>;
    case "blocked":
      return <Badge tone="amber"><CircleAlert className="mr-1 h-3 w-3" aria-hidden />Needs a manual check</Badge>;
    default:
      return <Badge tone="amber"><Clock className="mr-1 h-3 w-3" aria-hidden />Added · not tested</Badge>;
  }
}
