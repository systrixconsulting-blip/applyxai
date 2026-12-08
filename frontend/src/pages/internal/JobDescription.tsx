import { useState } from "react";
import { Check, Copy, ExternalLink, RefreshCw } from "lucide-react";
import { Alert, Badge, Button, Card } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import type { JobDescription } from "../../services/endpoints";

export type JdBlock =
  | { kind: "heading"; text: string }
  | { kind: "paragraph"; text: string }
  | { kind: "list"; items: string[] };

const HEADINGS = [
  "about the role", "about the job", "about the company", "about us", "about the team", "job summary", "job description",
  "role overview", "overview", "summary", "what you'll do", "what you will do", "what you'll bring", "what you will bring",
  "what we offer", "what you'll need", "who you are", "who we are looking for", "key responsibilities", "responsibilities",
  "roles and responsibilities", "role and responsibilities", "requirements", "key requirements", "qualifications",
  "required qualifications", "preferred qualifications", "required skills", "preferred skills", "skills", "key skills",
  "nice to have", "must have", "good to have", "benefits", "perks", "why join us", "why join", "how to apply",
  "your impact", "your responsibilities", "your profile",
];
const HEADING_SET = new Set(HEADINGS);
const BULLET = /^\s*(?:[•●▪◦·*–—-]|\d{1,2}[.)])\s+/;

function isKnownHeading(line: string): boolean {
  return HEADING_SET.has(line.replace(/[:：]\s*$/, "").trim().toLowerCase().replace(/[’]/g, "'"));
}

function looksLikeHeading(line: string): boolean {
  const text = line.trim();
  if (!text || BULLET.test(text)) return false;
  if (isKnownHeading(text)) return true;
  const words = text.split(/\s+/);
  if (words.length > 8 || text.length > 70) return false;
  if (/[.!?;,]$/.test(text)) return false;
  return /:$/.test(text) || (words.length <= 6 && /^[A-Z0-9]/.test(text) && words.filter((w) => /^[A-Z]/.test(w)).length >= Math.ceil(words.length / 2));
}

/** Give flat text (no line breaks) the structure the source page had: headings and "- " bullets on their own lines. */
function restoreBreaks(text: string): string {
  const newlines = (text.match(/\n/g) ?? []).length;
  if (newlines >= Math.max(3, text.length / 500)) return text;
  let out = text.replace(/\s+[-•●▪]\s+(?=[A-Z0-9])/g, "\n- ");
  const pattern = HEADINGS.slice().sort((a, b) => b.length - a.length)
    .map((h) => h.replace(/'/g, "['’]").replace(/\s+/g, "\\s+")).join("|");
  out = out.replace(new RegExp(`(^|[.!?:)]\\s+|\\n)(${pattern})(?=\\s+[A-Z•\\-]|:|\\n)`, "gi"), (_m, lead: string, head: string) => `${lead.trimEnd()}\n\n${head}\n`);
  return out;
}

export function parseJd(raw: string): JdBlock[] {
  const lines = restoreBreaks((raw ?? "").replace(/\r\n?/g, "\n")).split("\n").map((l) => l.trim());
  const blocks: JdBlock[] = [];
  let paragraph: string[] = [];
  let list: string[] | null = null;
  const flushParagraph = () => {
    if (paragraph.length) blocks.push({ kind: "paragraph", text: paragraph.join(" ") });
    paragraph = [];
  };
  const flushList = () => {
    if (list?.length) blocks.push({ kind: "list", items: list });
    list = null;
  };
  lines.forEach((line, i) => {
    if (!line) { flushParagraph(); flushList(); return; }
    if (BULLET.test(line)) {
      flushParagraph();
      (list ??= []).push(line.replace(BULLET, "").trim());
      return;
    }
    const prevBlank = i === 0 || !lines[i - 1];
    const nextExists = i < lines.length - 1 && Boolean(lines[i + 1]);
    if (looksLikeHeading(line) && (isKnownHeading(line) || prevBlank || nextExists)) {
      flushParagraph(); flushList();
      blocks.push({ kind: "heading", text: line.replace(/[:：]\s*$/, "") });
      return;
    }
    if (list && list.length) {
      // A wrapped bullet continues the previous item.
      list[list.length - 1] += ` ${line}`;
      return;
    }
    paragraph.push(line);
  });
  flushParagraph(); flushList();
  return blocks;
}

export function JdText({ text }: { text: string }) {
  const blocks = parseJd(text);
  return (
    <article className="space-y-4 text-[0.95rem] leading-7 text-slate-700">
      {blocks.map((block, i) => {
        if (block.kind === "heading") {
          return (
            <h3 key={i} className="!mt-6 flex items-center gap-2 border-b border-slate-100 pb-1.5 text-base font-semibold text-slate-900 first:!mt-0">
              <span className="h-4 w-1 rounded-full bg-brand-600" aria-hidden /> {block.text}
            </h3>
          );
        }
        if (block.kind === "list") {
          return (
            <ul key={i} className="space-y-2">
              {block.items.map((item, j) => (
                <li key={j} className="flex gap-3">
                  <span className="mt-[0.7rem] h-1.5 w-1.5 shrink-0 rounded-full bg-brand-500" aria-hidden />
                  <span className="min-w-0">{item}</span>
                </li>
              ))}
            </ul>
          );
        }
        return <p key={i}>{block.text}</p>;
      })}
    </article>
  );
}

function sourceLabel(source: string): string {
  return source === "firecrawl" ? "web reader" : source === "link" ? "job page" : source;
}

export function JobDescriptionCard({ jd, title, loading, error, onCapture }: {
  jd: JobDescription | undefined; title: string; loading: boolean; error: string; onCapture: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const status = jd?.status ?? "";
  const text = (jd?.text ?? "").trim();
  const words = text ? text.split(/\s+/).length : 0;
  const badge = status === "captured" ? <Badge tone="green">Captured from the link</Badge>
    : status === "failed" ? <Badge tone="amber">Could not read the link</Badge>
    : text ? <Badge tone="slate">Listing snippet only</Badge> : <Badge tone="slate">Not captured yet</Badge>;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch { /* clipboard unavailable */ }
  };

  return (
    <Card
      title="Job description"
      actions={(
        <div className="flex items-center gap-2">
          {text && (
            <Button variant="secondary" onClick={() => void copy()}>
              {copied ? <Check className="h-4 w-4" aria-hidden /> : <Copy className="h-4 w-4" aria-hidden />} {copied ? "Copied" : "Copy"}
            </Button>
          )}
          <Button variant="secondary" loading={loading} disabled={!jd?.url} onClick={onCapture}>
            <RefreshCw className="h-4 w-4" aria-hidden /> {status === "captured" ? "Capture again" : "Capture from link"}
          </Button>
        </div>
      )}
    >
      <div className="space-y-5">
        {error && <Alert kind="error">{error}</Alert>}
        <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/70">
          <p className="font-medium text-slate-900">{title}</p>
          <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs text-slate-500">
            {badge}
            {jd?.source && status === "captured" && <span>via {sourceLabel(jd.source)}</span>}
            {words > 0 && <span>{words.toLocaleString()} words</span>}
            {jd?.captured_at && <span>Captured {formatDateTime(jd.captured_at)}</span>}
          </div>
          {jd?.url && (
            <a href={jd.url} target="_blank" rel="noreferrer" title={jd.url}
               className="mt-3 inline-flex max-w-full items-center gap-1.5 text-sm font-medium text-brand-700 hover:underline">
              <ExternalLink className="h-4 w-4 shrink-0" aria-hidden /> <span className="truncate">Open the original posting</span>
            </a>
          )}
        </div>
        {status === "failed" && jd?.error && <p className="text-sm text-amber-700">{jd.error}</p>}
        {text ? (
          <div className="max-h-[40rem] overflow-y-auto rounded-xl bg-white px-1 pr-3 sm:px-2"><JdText text={text} /></div>
        ) : (
          <p className="text-sm text-slate-500">
            {jd?.url ? "No description is stored. Capture it from the job link." : "This job has no link to read a description from."}
          </p>
        )}
      </div>
    </Card>
  );
}
