import { Badge } from "./ui";
import type { JobSourceApplyInstructions } from "../types";

const MODE_LABELS: Record<string, string> = {
  manual: "Manual (browser)",
  easy_apply: "Easy Apply",
  desktop: "Desktop agent",
  portal: "Employer / ATS portal",
  mail: "Email apply",
};

function modeLabel(mode: string): string {
  return MODE_LABELS[mode] || mode.replace(/_/g, " ");
}

/** Readable vertical timeline of apply instructions for agents and admins. */
export function ApplyInstructionsGuide({
  tip,
  compact = false,
}: {
  tip: JobSourceApplyInstructions;
  compact?: boolean;
}) {
  const steps = (tip.steps || []).map((s) => s.trim()).filter(Boolean);

  return (
    <div className={compact ? "space-y-4" : "space-y-5"}>
      {tip.summary?.trim() ? (
        <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Overview</p>
          <p className={`mt-1 leading-relaxed text-slate-800 ${compact ? "text-sm" : "text-[15px]"}`}>
            {tip.summary.trim()}
          </p>
        </div>
      ) : null}

      <div className="flex flex-wrap gap-2">
        <Badge tone={tip.login_required_to_search ? "amber" : "green"}>
          Search: {tip.login_required_to_search ? "login needed" : "public · no login"}
        </Badge>
        <Badge tone={tip.login_required_to_apply ? "amber" : "green"}>
          Apply: {tip.login_required_to_apply ? "candidate login (agent vault)" : "no login"}
        </Badge>
        {(tip.apply_modes || []).map((mode) => (
          <Badge key={mode} tone="slate">
            {modeLabel(mode)}
          </Badge>
        ))}
      </div>

      {steps.length ? (
        <div>
          <p className="mb-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Step-by-step guide
          </p>
          <ol className="relative m-0 list-none space-y-0 p-0">
            {steps.map((step, index) => {
              const last = index === steps.length - 1;
              return (
                <li key={`${index}-${step.slice(0, 24)}`} className="relative flex gap-3 pb-5 last:pb-0">
                  {!last ? (
                    <span
                      aria-hidden
                      className="absolute left-[15px] top-8 bottom-0 w-px bg-slate-200"
                    />
                  ) : null}
                  <span
                    className="relative z-[1] flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-600 text-xs font-semibold text-white shadow-sm"
                    aria-hidden
                  >
                    {index + 1}
                  </span>
                  <div className="min-w-0 flex-1 pt-1">
                    <p className={`leading-relaxed text-slate-800 ${compact ? "text-sm" : "text-[15px]"}`}>
                      {step}
                    </p>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      ) : (
        <p className="text-sm text-slate-500">No steps defined yet.</p>
      )}

      {tip.notes?.trim() ? (
        <div className="rounded-lg border border-amber-100 bg-amber-50/80 px-4 py-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-amber-800/80">Notes</p>
          <p className="mt-1 text-sm leading-relaxed text-amber-950/80">{tip.notes.trim()}</p>
        </div>
      ) : null}
    </div>
  );
}

/** Editable timeline of steps (one field per step). */
export function ApplyInstructionsStepEditor({
  steps,
  onChange,
}: {
  steps: string[];
  onChange: (steps: string[]) => void;
}) {
  const list = steps.length ? steps : [""];

  const update = (index: number, value: string) => {
    const next = [...list];
    next[index] = value;
    onChange(next);
  };

  const remove = (index: number) => {
    if (list.length <= 1) {
      onChange([""]);
      return;
    }
    onChange(list.filter((_, i) => i !== index));
  };

  const add = () => onChange([...list, ""]);

  return (
    <div>
      <div className="mb-2 flex items-baseline justify-between gap-2">
        <p className="text-sm font-medium text-slate-700">Step-by-step guide</p>
        <p className="text-xs text-slate-500">Ordered playbook for the Internal Agent</p>
      </div>
      <ol className="relative m-0 list-none space-y-0 p-0">
        {list.map((step, index) => {
          const last = index === list.length - 1;
          return (
            <li key={index} className="relative flex gap-3 pb-4 last:pb-0">
              {!last ? (
                <span aria-hidden className="absolute left-[15px] top-8 bottom-0 w-px bg-slate-200" />
              ) : null}
              <span
                className="relative z-[1] flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-600 text-xs font-semibold text-white"
                aria-hidden
              >
                {index + 1}
              </span>
              <div className="min-w-0 flex-1 space-y-1.5">
                <textarea
                  value={step}
                  onChange={(e) => update(index, e.target.value)}
                  rows={2}
                  placeholder={`What to do in step ${index + 1}…`}
                  className="w-full resize-y rounded-lg border border-slate-200 bg-white px-3 py-2 text-[15px] leading-relaxed text-slate-800 shadow-sm placeholder:text-slate-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
                />
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={() => remove(index)}
                    className="text-xs font-medium text-slate-500 hover:text-red-600"
                    disabled={list.length === 1 && !step.trim()}
                  >
                    Remove step
                  </button>
                </div>
              </div>
            </li>
          );
        })}
      </ol>
      <button
        type="button"
        onClick={add}
        className="mt-3 inline-flex items-center rounded-lg px-3 py-1.5 text-sm font-medium text-brand-700 hover:bg-brand-50"
      >
        + Add step
      </button>
    </div>
  );
}
