import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Package, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { TextInput, Toggle } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import {
  capsSummary,
  includesForPlan,
  isCampusSaasCode,
  MODULE_LABELS,
} from "../../lib/campusPlanIncludes";
import { formatMoney } from "../../lib/format";
import { formatResumeLimit, RESUMES_UNLIMITED } from "../../lib/planLimits";
import { errorMessage, fieldErrors } from "../../services/api";
import { admin } from "../../services/endpoints";
import type { AdminPlan, PlanCreate, PlanKind, PlanUpdate } from "../../types";
import { Table, Td } from "./shared";

function isInstitutePlan(plan: AdminPlan) {
  return plan.kind === "institute" || (plan.limits.seats ?? 0) > 0 || Boolean(plan.limits?.campus_saas);
}

function isSaasPlan(plan: AdminPlan) {
  return Boolean(plan.limits?.campus_saas) || isCampusSaasCode(plan.code);
}

function priceLabel(plan: AdminPlan) {
  if (plan.price_cents === 0) return "Free";
  const base = formatMoney(plan.price_cents, plan.currency);
  if (isSaasPlan(plan)) return `${base} / ${plan.interval === "year" ? "year" : plan.interval}`;
  return isInstitutePlan(plan) ? `${base} / student / ${plan.interval}` : `${base} / ${plan.interval}`;
}

function IncludesCell({ plan }: { plan: AdminPlan }) {
  if (isSaasPlan(plan)) {
    const items = includesForPlan(plan);
    const caps = capsSummary(plan.limits as Record<string, unknown>);
    const wl = Boolean(plan.limits?.white_label);
    const setup = Number(plan.limits?.white_label_setup_cents || 0);
    return (
      <div className="max-w-xs space-y-1 text-xs text-slate-600">
        <p className="font-medium text-slate-800">
          {wl ? "White-label premium" : "White-label off"}
          {setup > 0 ? ` · setup ${formatMoney(setup, plan.currency)}` : ""}
        </p>
        <ul className="list-disc space-y-0.5 pl-4">
          {items.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
        {caps.length > 0 ? (
          <p className="pt-1 text-[11px] text-slate-500">{caps.join(" · ")}</p>
        ) : null}
      </div>
    );
  }
  return <span className="text-sm text-slate-600">Unlimited apps, mocks, resumes, live interviews</span>;
}

type DialogState =
  | { mode: "create"; kind: PlanKind }
  | { mode: "edit"; plan: AdminPlan }
  | null;

export function AdminPlansPage() {
  const [dialog, setDialog] = useState<DialogState>(null);
  const [deleting, setDeleting] = useState<AdminPlan | null>(null);
  const { data, isLoading, error } = useQuery({ queryKey: ["admin", "plans"], queryFn: admin.plans });

  if (isLoading) return <Spinner />;
  if (error || !data) return <Alert kind="error">{errorMessage(error)}</Alert>;

  const obsolete = new Set(["starter", "pro", "premium", "campus", "campus_pro"]);
  const sold = data.filter((p) => p.code !== "free" && p.code !== "unlimited" && !obsolete.has(p.code));
  const candidates = sold.filter((p) => !isInstitutePlan(p));
  const saas = sold.filter((p) => isInstitutePlan(p) && isSaasPlan(p));
  const institutes = sold.filter((p) => isInstitutePlan(p) && !isSaasPlan(p));

  return (
    <>
      <PageHeader
        title="Plans"
        description="Candidate packages, Campus OS white-label SaaS tiers, and per-student campus packages."
      />
      <div className="space-y-6">
        <PlanListSection
          title="Candidate packages"
          hint="Same five packages sold to job seekers. Usage is unlimited on every package."
          plans={candidates}
          variant="candidate"
          onAdd={() => setDialog({ mode: "create", kind: "personal" })}
          onEdit={(plan) => setDialog({ mode: "edit", plan })}
          onDelete={setDeleting}
        />
        <PlanListSection
          title="Campus OS — white-label premium packages"
          hint="Yearly institute SaaS (Free → Learning → Growth → Commerce). Edit price, white-label flag / setup fee, and tier caps. Each tier stacks modules from lower tiers."
          plans={saas}
          variant="saas"
          onAdd={() => setDialog({ mode: "create", kind: "institute" })}
          onEdit={(plan) => setDialog({ mode: "edit", plan })}
          onDelete={setDeleting}
        />
        <PlanListSection
          title="Student packages"
          hint="Per-student campus fees. Pay 10% advance (+ GST) when uploading a candidate; remaining after placement."
          plans={institutes}
          variant="student"
          onAdd={() => setDialog({ mode: "create", kind: "institute" })}
          onEdit={(plan) => setDialog({ mode: "edit", plan })}
          onDelete={setDeleting}
        />
      </div>
      {dialog && <PlanDialog state={dialog} onClose={() => setDialog(null)} />}
      {deleting && (
        <DeletePlanDialog plan={deleting} onClose={() => setDeleting(null)} />
      )}
    </>
  );
}

function PlanListSection({
  title,
  hint,
  plans,
  variant,
  onAdd,
  onEdit,
  onDelete,
}: {
  title: string;
  hint: string;
  plans: AdminPlan[];
  variant: "candidate" | "saas" | "student";
  onAdd: () => void;
  onEdit: (plan: AdminPlan) => void;
  onDelete: (plan: AdminPlan) => void;
}) {
  const head =
    variant === "saas"
      ? ["Plan", "Yearly fee", "White-label", "Package includes", "Subscribers", "Status", ""]
      : variant === "student"
        ? ["Plan", "Fee / student", "GST", "Advance", "Includes", "Subscribers", "Status", ""]
        : ["Plan", "Fee", "GST", "Advance", "Includes", "Subscribers", "Status", ""];

  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
          <p className="mt-1 text-sm text-slate-500">{hint}</p>
        </div>
        <Button size="sm" onClick={onAdd}>
          <Plus className="h-4 w-4" aria-hidden /> Add plan
        </Button>
      </div>
      {plans.length === 0 ? (
        <EmptyState icon={<Package className="h-10 w-10" />} title="No plans yet">
          Add a package to show it on the public pricing page when it is on sale.
        </EmptyState>
      ) : (
        <Table head={head}>
          {plans.map((p) => (
            <tr key={p.code} className="hover:bg-slate-50/80">
              <Td>
                <p className="font-medium text-slate-900">{p.name}</p>
                <p className="text-xs text-slate-500">
                  {p.code}
                  {p.limits?.campus_tier ? ` · tier ${p.limits.campus_tier}` : ""}
                </p>
              </Td>
              <Td className="whitespace-nowrap">{priceLabel(p)}</Td>
              {variant === "saas" ? (
                <Td>
                  {p.limits?.white_label ? (
                    <Badge tone="green">Enabled</Badge>
                  ) : (
                    <Badge>Off</Badge>
                  )}
                  {Number(p.limits?.white_label_setup_cents || 0) > 0 ? (
                    <p className="mt-1 text-xs text-slate-500">
                      Setup {formatMoney(Number(p.limits.white_label_setup_cents), p.currency)}
                    </p>
                  ) : null}
                </Td>
              ) : (
                <>
                  <Td>{p.limits.gst_percent ?? 18}%</Td>
                  <Td>{p.limits.advance_percent ?? 10}% on upload</Td>
                </>
              )}
              <Td>
                <IncludesCell plan={p} />
              </Td>
              <Td>{p.subscribers.toLocaleString()}</Td>
              <Td>{p.is_active ? <Badge tone="green">On sale</Badge> : <Badge>Hidden</Badge>}</Td>
              <Td className="whitespace-nowrap">
                <div className="flex justify-end gap-1">
                  <Button size="sm" variant="secondary" onClick={() => onEdit(p)}>Edit</Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Delete ${p.name}`}
                    disabled={p.code === "free"}
                    onClick={() => onDelete(p)}
                  >
                    <Trash2 className="h-4 w-4 text-red-600" aria-hidden />
                  </Button>
                </div>
              </Td>
            </tr>
          ))}
        </Table>
      )}
    </Card>
  );
}

function PlanDialog({ state, onClose }: { state: NonNullable<DialogState>; onClose: () => void }) {
  const client = useQueryClient();
  const toast = useToast();
  const isCreate = state.mode === "create";
  const plan = isCreate ? null : state.plan;
  const institute = isCreate ? state.kind === "institute" : isInstitutePlan(state.plan);
  const saas = !isCreate && plan ? isSaasPlan(plan) : false;
  const free = !isCreate && plan!.price_cents === 0 && plan!.code === "free";

  const [form, setForm] = useState(() => {
    if (isCreate) {
      return {
        code: "",
        name: "",
        price: "",
        applications: String(RESUMES_UNLIMITED),
        mock_interviews: String(RESUMES_UNLIMITED),
        resumes: String(RESUMES_UNLIMITED),
        seats: "1",
        is_active: true,
        sort_order: "100",
        white_label: true,
        white_label_setup: "0",
        locations_max: "",
        staff_seats_max: "",
        courses_max: "",
        tests_max: "",
        certs_per_year_max: "",
        blog_posts_max: "",
        social_accounts_max: "",
        ai_gens_per_month_max: "",
        storage_mb_max: "",
      };
    }
    const lim = plan!.limits;
    return {
      code: plan!.code,
      name: plan!.name,
      price: String(plan!.price_cents / 100),
      applications: String(lim.applications_per_month),
      mock_interviews: String(lim.mock_interviews_per_month ?? 0),
      resumes: String(lim.resumes),
      seats: String(lim.seats ?? (saas ? 0 : 1)),
      is_active: plan!.is_active,
      sort_order: String(plan!.sort_order),
      white_label: Boolean(lim.white_label ?? true),
      white_label_setup: String((Number(lim.white_label_setup_cents) || 0) / 100),
      locations_max: lim.locations_max != null ? String(lim.locations_max) : "",
      staff_seats_max: lim.staff_seats_max != null ? String(lim.staff_seats_max) : "",
      courses_max: lim.courses_max != null ? String(lim.courses_max) : "",
      tests_max: lim.tests_max != null ? String(lim.tests_max) : "",
      certs_per_year_max: lim.certs_per_year_max != null ? String(lim.certs_per_year_max) : "",
      blog_posts_max: lim.blog_posts_max != null ? String(lim.blog_posts_max) : "",
      social_accounts_max: lim.social_accounts_max != null ? String(lim.social_accounts_max) : "",
      ai_gens_per_month_max: lim.ai_gens_per_month_max != null ? String(lim.ai_gens_per_month_max) : "",
      storage_mb_max: lim.storage_mb_max != null ? String(lim.storage_mb_max) : "",
    };
  });

  const set = (key: keyof typeof form) => (value: string | boolean) => setForm((f) => ({ ...f, [key]: value }));

  const body: PlanUpdate = {
    name: form.name.trim(),
    price_cents: Math.round(Number(form.price) * 100),
    applications_per_month: Number(form.applications),
    mock_interviews_per_month: Number(form.mock_interviews),
    resumes_per_month: Number(form.resumes),
    is_active: form.is_active,
    sort_order: Number(form.sort_order),
    ...(institute
      ? {
          seats: Number(form.seats),
          white_label: form.white_label,
          white_label_setup_cents: Math.round(Number(form.white_label_setup || 0) * 100),
        }
      : {}),
    ...(saas
      ? {
          ...(form.locations_max !== "" ? { locations_max: Number(form.locations_max) } : {}),
          ...(form.staff_seats_max !== "" ? { staff_seats_max: Number(form.staff_seats_max) } : {}),
          ...(form.courses_max !== "" ? { courses_max: Number(form.courses_max) } : {}),
          ...(form.tests_max !== "" ? { tests_max: Number(form.tests_max) } : {}),
          ...(form.certs_per_year_max !== "" ? { certs_per_year_max: Number(form.certs_per_year_max) } : {}),
          ...(form.blog_posts_max !== "" ? { blog_posts_max: Number(form.blog_posts_max) } : {}),
          ...(form.social_accounts_max !== "" ? { social_accounts_max: Number(form.social_accounts_max) } : {}),
          ...(form.ai_gens_per_month_max !== "" ? { ai_gens_per_month_max: Number(form.ai_gens_per_month_max) } : {}),
          ...(form.storage_mb_max !== "" ? { storage_mb_max: Number(form.storage_mb_max) } : {}),
        }
      : {}),
  };

  const save = useMutation({
    mutationFn: () => {
      if (isCreate) {
        const createBody: PlanCreate = {
          ...body,
          code: form.code.trim().toLowerCase(),
          kind: institute ? "institute" : "personal",
        };
        return admin.createPlan(createBody);
      }
      return admin.updatePlan(plan!.code, body);
    },
    onSuccess: () => {
      toast.success(isCreate ? "Plan created." : `${body.name} saved.`);
      void client.invalidateQueries({ queryKey: ["admin", "plans"] });
      void client.invalidateQueries({ queryKey: ["plans"] });
      void client.invalidateQueries({ queryKey: ["institute", "plans"] });
      onClose();
    },
  });

  const errors = fieldErrors(save.error);
  const priceChanged = !isCreate && body.price_cents !== plan!.price_cents;
  const numbers = [
    body.price_cents,
    body.applications_per_month,
    body.mock_interviews_per_month,
    body.resumes_per_month,
    ...(institute ? [body.seats ?? 0] : []),
  ];
  const codeOk = isCreate ? /^[a-z][a-z0-9_]*$/.test(form.code.trim()) : true;
  const seatsOk = !institute || saas || (body.seats ?? 0) >= 1;
  const invalid = !body.name || !codeOk || numbers.some((n) => !Number.isInteger(n) || n < 0) || !seatsOk;

  const title = isCreate
    ? `Add ${institute ? "institute" : "candidate"} plan`
    : saas
      ? `Edit Campus OS — ${plan!.name}`
      : `Edit ${plan!.name}`;

  const modules = saas && Array.isArray(plan?.limits?.modules) ? plan!.limits.modules! : [];

  return (
    <Modal
      open
      onClose={onClose}
      title={title}
      wide
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button disabled={invalid} loading={save.isPending} onClick={() => save.mutate()}>
            {isCreate ? "Create plan" : "Save"}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {save.error && !Object.keys(errors).length && <Alert kind="error">{errorMessage(save.error)}</Alert>}
        <p className="text-sm text-slate-500">
          {saas
            ? "White-label Campus OS SaaS package. Yearly platform fee via Razorpay. Modules are stacked by tier; caps below override seed defaults."
            : institute
              ? "Per-student fee. 18% GST applies; campuses pay 10% advance on upload and the balance after placement. Usage is unlimited."
              : "Sold to individual candidates. 18% GST applies; 10% advance on signup / upload and the balance after placement. Usage is unlimited."}
        </p>
        {isCreate && (
          <TextInput
            label="Plan code"
            value={form.code}
            onChange={set("code")}
            maxLength={32}
            hint="Lowercase letters, numbers, and underscores. Shown in checkout URLs."
            error={errors.code}
          />
        )}
        <TextInput label="Name" value={form.name} onChange={set("name")} maxLength={100} error={errors.name} />
        <TextInput
          label={
            saas
              ? `Yearly price (${isCreate ? "INR" : plan!.currency})`
              : institute
                ? `Price per student / month (${isCreate ? "INR" : plan!.currency})`
                : `Price per month (${isCreate ? "INR" : plan!.currency})`
          }
          type="number"
          min={0}
          step="0.01"
          value={form.price}
          onChange={set("price")}
          disabled={free}
          error={errors.price_cents}
          hint={
            free
              ? "The Free plan stays free."
              : priceChanged && plan!.subscribers > 0
                ? `New subscribers pay the new price. The ${plan!.subscribers} current subscriber${plan!.subscribers === 1 ? "" : "s"} keep their price until they change plans.`
                : undefined
          }
        />

        {institute && (
          <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-4 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">White-label premium</h3>
            <Toggle
              label="White-label included"
              checked={form.white_label}
              onChange={set("white_label")}
              hint="Brand name, logo, custom domain / subdomain, and hide platform name."
            />
            <TextInput
              label="White-label setup fee (INR, one-time)"
              type="number"
              min={0}
              step="0.01"
              value={form.white_label_setup}
              onChange={set("white_label_setup")}
              hint="Optional one-time setup charged when enabling white-label (0 = none)."
            />
          </div>
        )}

        {saas && (
          <div className="rounded-lg border border-brand-200 bg-brand-50/40 p-4 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Package includes
              {plan?.limits?.campus_tier ? (
                <span className="ml-2 font-normal text-slate-500">({String(plan.limits.campus_tier)} tier)</span>
              ) : null}
            </h3>
            <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
              {includesForPlan(plan!).map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
            {modules.length > 0 ? (
              <p className="text-xs text-slate-500">
                Modules: {modules.map((m) => MODULE_LABELS[m] || m).join(", ")}
              </p>
            ) : null}
            <p className="text-xs text-slate-500">Module set is fixed by tier; edit caps below.</p>
            <div className="grid gap-3 sm:grid-cols-3">
              {(
                [
                  ["locations_max", "Locations max"],
                  ["staff_seats_max", "Staff seats max"],
                  ["courses_max", "Courses max"],
                  ["tests_max", "Assessments max"],
                  ["certs_per_year_max", "Certificates / year"],
                  ["blog_posts_max", "Blog posts max"],
                  ["social_accounts_max", "Social accounts"],
                  ["ai_gens_per_month_max", "AI gens / month"],
                  ["storage_mb_max", "Storage (MB)"],
                ] as const
              ).map(([key, label]) => (
                <TextInput
                  key={key}
                  label={label}
                  type="number"
                  min={0}
                  value={form[key]}
                  onChange={set(key)}
                />
              ))}
            </div>
          </div>
        )}

        {!saas && (
          <div className="grid gap-4 sm:grid-cols-2">
            {institute && (
              <TextInput
                label="Minimum students"
                type="number"
                min={1}
                value={form.seats}
                onChange={set("seats")}
                error={errors.seats}
                hint="The campus must buy at least this many student seats."
              />
            )}
            <TextInput
              label={institute ? "Applications per student / month" : "Applications per month"}
              type="number"
              min={0}
              value={form.applications}
              onChange={set("applications")}
              error={errors.applications_per_month}
            />
            <TextInput
              label={institute ? "Mock interviews per student / month" : "Mock interviews / month"}
              type="number"
              min={0}
              value={form.mock_interviews}
              onChange={set("mock_interviews")}
              error={errors.mock_interviews_per_month}
              hint="New live mock interview sessions started each calendar month."
            />
            <TextInput
              label={institute ? "Resumes per student / month" : "Resumes / month"}
              type="number"
              min={0}
              value={form.resumes}
              onChange={set("resumes")}
              error={errors.resumes_per_month}
              hint={`New resumes created each calendar month: uploads, styled copies, and AI-tailored versions. Auto-apply copies don't count. ${RESUMES_UNLIMITED.toLocaleString()} means unlimited.`}
            />
            <TextInput
              label="Sort order"
              type="number"
              min={0}
              value={form.sort_order}
              onChange={set("sort_order")}
              hint="Lower numbers appear first on the pricing page."
            />
          </div>
        )}

        {saas && (
          <TextInput
            label="Sort order"
            type="number"
            min={0}
            value={form.sort_order}
            onChange={set("sort_order")}
            hint="Lower numbers appear first."
          />
        )}

        {!saas && institute && Number.isInteger(body.seats) && (body.seats ?? 0) > 0 && (
          <p className="text-sm text-slate-600">
            Amount = {body.price_cents === 0 ? "Free" : `${formatMoney(body.price_cents * (body.seats ?? 0), isCreate ? "INR" : plan!.currency)} / ${isCreate ? "month" : plan!.interval}`}
            {" "}({body.seats} × {formatMoney(body.price_cents, isCreate ? "INR" : plan!.currency)}).{" "}
            Package: {(body.applications_per_month * (body.seats ?? 0)).toLocaleString()} applications / month and{" "}
            {(body.mock_interviews_per_month * (body.seats ?? 0)).toLocaleString()} mock interviews / month, and{" "}
            {formatResumeLimit(body.resumes_per_month)} resumes / month per student.
          </p>
        )}
        <Toggle
          label="On sale"
          checked={form.is_active}
          onChange={set("is_active")}
          hint={
            free
              ? "Everyone falls back to the Free plan, so it can't be hidden."
              : "Hidden plans can't be bought. People already on it keep it."
          }
        />
      </div>
    </Modal>
  );
}

function DeletePlanDialog({ plan, onClose }: { plan: AdminPlan; onClose: () => void }) {
  const client = useQueryClient();
  const toast = useToast();
  const remove = useMutation({
    mutationFn: () => admin.deletePlan(plan.code),
    onSuccess: () => {
      toast.success(`${plan.name} removed.`);
      void client.invalidateQueries({ queryKey: ["admin", "plans"] });
      void client.invalidateQueries({ queryKey: ["plans"] });
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <ConfirmDialog
      open
      danger
      title={`Delete ${plan.name}?`}
      confirmLabel="Delete plan"
      loading={remove.isPending}
      onClose={onClose}
      onConfirm={() => remove.mutate()}
      message={
        plan.subscribers > 0
          ? "This plan has active subscribers. Hide it instead, or wait until no one is on it."
          : "This permanently removes the plan from the catalogue. It only works if nobody has ever subscribed to it."
      }
    />
  );
}
