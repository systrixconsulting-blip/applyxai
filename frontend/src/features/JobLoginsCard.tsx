import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Check, KeyRound, Sparkles, Trash2, X } from "lucide-react";
import { TextInput } from "../components/form";
import { Alert, Badge, Button, Card, Spinner } from "../components/ui";
import { formatDate } from "../lib/format";
import { ApplyChip } from "./LoginStatus";
import { errorMessage } from "../services/api";
import { jobLogins } from "../services/endpoints";
import type { JobSiteLogin } from "../types";

const KEY = ["job-logins"] as const;
const OTHER = "custom";

function Row({
  site, completion, onEdit, onRemove, onFill, removing, filling,
}: {
  site: JobSiteLogin;
  completion?: { percent: number; status: string; missing_sections: string[] };
  onEdit: () => void;
  onRemove: () => void;
  onFill: () => void;
  removing: boolean;
  filling: boolean;
}) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
      <div className="min-w-0">
        <p className="text-sm font-medium text-slate-900">{site.site_name}</p>
        <p className="truncate text-xs text-slate-500">
          {site.added ? `${site.username} · password saved${site.updated_at ? ` on ${formatDate(site.updated_at)}` : ""}` : "No login saved"}
        </p>
        {site.added && (site.test_status === "connected" || site.test_status === "failed" || site.test_status === "blocked") && (
          <div className="mt-1.5"><ApplyChip site={site} /></div>
        )}
        {site.added && completion ? (
          <p className="mt-1 text-xs text-slate-500">
            Profile fill: {completion.percent}% ({completion.status})
            {completion.missing_sections?.length
              ? ` · missing ${completion.missing_sections.slice(0, 3).join(", ")}`
              : ""}
          </p>
        ) : null}
      </div>
      <div className="flex items-center gap-2">
        {!site.added && site.signup_url && (
          <a href={site.signup_url} target="_blank" rel="noreferrer" aria-label={`Open ${site.site_name} sign-up`}
             className="text-xs font-medium text-brand-700 hover:underline">
            Sign-up page
          </a>
        )}
        {site.added ? (
          <Badge tone="green"><Check className="mr-1 h-3 w-3" aria-hidden />Added</Badge>
        ) : (
          <Badge tone="red"><X className="mr-1 h-3 w-3" aria-hidden />Not added</Badge>
        )}
        {site.added && (
          <Button variant="secondary" loading={filling} onClick={onFill} aria-label={`Fill ${site.site_name} profile`}>
            <Sparkles className="h-4 w-4" aria-hidden /> Fill profile
          </Button>
        )}
        <Button variant="secondary" onClick={onEdit} aria-label={`${site.added ? "Change" : "Add"} ${site.site_name} login`}>
          {site.added ? "Change" : "Add"}
        </Button>
        {site.added && (
          <Button variant="ghost" loading={removing} onClick={onRemove} aria-label={`Remove ${site.site_name} login`}>
            <Trash2 className="h-4 w-4" aria-hidden />
          </Button>
        )}
      </div>
    </li>
  );
}

/** Candidate vault: LinkedIn, Naukri and other job sites. Passwords are stored encrypted and never shown again. */
export function JobLoginsCard() {
  const client = useQueryClient();
  const list = useQuery({ queryKey: KEY, queryFn: jobLogins.list });
  const completions = useQuery({
    queryKey: ["job-logins", "completions"],
    queryFn: jobLogins.profileCompletions,
    refetchInterval: 20000,
  });
  const [editing, setEditing] = useState<string | null>(null);
  const [siteName, setSiteName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const close = () => {
    setEditing(null);
    setSiteName("");
    setUsername("");
    setPassword("");
  };
  const done = (items: JobSiteLogin[]) => client.setQueryData(KEY, items);
  const save = useMutation({
    mutationFn: () => jobLogins.save({ site_key: editing ?? "", site_name: siteName, username, password }),
    onSuccess: (items) => {
      done(items);
      close();
    },
  });
  const remove = useMutation({ mutationFn: (key: string) => jobLogins.remove(key), onSuccess: done });
  const fill = useMutation({
    mutationFn: (siteKey: string) => jobLogins.profileFill(siteKey),
    onSuccess: () => client.invalidateQueries({ queryKey: ["job-logins", "completions"] }),
  });

  const completionBySite = useMemo(() => {
    const map = new Map<string, { percent: number; status: string; missing_sections: string[] }>();
    for (const row of completions.data?.items ?? []) map.set(row.site_key, row);
    return map;
  }, [completions.data]);

  const sites = list.data ?? [];
  const current = sites.find((s) => s.site_key === editing);
  const open = (site: JobSiteLogin) => {
    setEditing(site.site_key);
    setUsername(site.username ?? "");
    setPassword("");
  };
  const added = sites.filter((s) => s.added).length;

  return (
    <Card
      title="Job site logins"
      actions={<Badge tone={added > 0 ? "green" : "red"}>{added > 0 ? `${added} added` : "None added"}</Badge>}
    >
      <p className="mb-4 text-sm text-slate-600">
        Job searching never needs a login — your agent searches public listings without signing in. Save the logins for every admin-approved job source only so your agent can apply on sites that need sign-in. Passwords are
        stored encrypted. After a login is saved, use Fill profile to push your Master Profile onto that board account.
      </p>
      {list.isPending ? <Spinner /> : list.error ? <Alert kind="error">{errorMessage(list.error)}</Alert> : (
        <ul className="max-h-[520px] divide-y divide-slate-100 overflow-y-auto pr-1">
          {sites.map((site) => (
            <Row
              key={site.site_key}
              site={site}
              completion={completionBySite.get(site.site_key)}
              onEdit={() => open(site)}
              onRemove={() => remove.mutate(site.site_key)}
              onFill={() => fill.mutate(site.site_key)}
              removing={remove.isPending && remove.variables === site.site_key}
              filling={fill.isPending && fill.variables === site.site_key}
            />
          ))}
        </ul>
      )}
      {remove.error && <div className="mt-3"><Alert kind="error">{errorMessage(remove.error)}</Alert></div>}
      {fill.error && <div className="mt-3"><Alert kind="error">{errorMessage(fill.error)}</Alert></div>}
      {editing === null && !list.isPending && (
        <div className="mt-4">
          <Button variant="secondary" onClick={() => setEditing(OTHER)}>
            <KeyRound className="h-4 w-4" aria-hidden /> Add another site
          </Button>
        </div>
      )}
      {editing !== null && (
        <form
          className="mt-4 space-y-3 rounded-lg bg-slate-50 p-4 ring-1 ring-inset ring-slate-200"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <p className="text-sm font-medium text-slate-900">
            {editing === OTHER ? "Add another site" : `${current?.added ? "Change" : "Add"} ${current?.site_name} login`}
          </p>
          {save.error && <Alert kind="error">{errorMessage(save.error)}</Alert>}
          {editing === OTHER && (
            <TextInput label="Site name" value={siteName} maxLength={80} placeholder="Company careers site"
                       onChange={setSiteName} />
          )}
          <TextInput label="User name or email" value={username} maxLength={255} autoComplete="off" onChange={setUsername} />
          <TextInput
            label="Password"
            type="password"
            value={password}
            maxLength={256}
            autoComplete="new-password"
            configured={Boolean(current?.added)}
            configuredMessage="Saved. Leave blank to keep it."
            onChange={setPassword}
          />
          <div className="flex gap-2">
            <Button type="submit" loading={save.isPending}>Save login</Button>
            <Button type="button" variant="ghost" onClick={close}>Cancel</Button>
          </div>
        </form>
      )}
    </Card>
  );
}
