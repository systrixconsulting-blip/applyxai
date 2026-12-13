import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Select, TextInput, TextArea, Toggle } from "../../components/form";
import { Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, EmptyState, InstSettingsPanel, Spinner } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";

type CertTemplateForm = {
  name: string;
  title_line: string;
  subtitle: string;
  body_html: string;
  signatory_name: string;
  signatory_title: string;
  secondary_signatory_name: string;
  secondary_signatory_title: string;
  logo_url: string;
  seal_url: string;
  accent_color: string;
  footer_text: string;
  show_qr: boolean;
  show_verify_url: boolean;
  is_default: boolean;
  status: string;
};

const SAMPLE_CERT = {
  student_name: "Alex Sharma",
  course_title: "Full Stack Development",
  certificate_number: "CERT-2026-001",
  grade: "A+",
  batch_name: "Batch A",
  trainer_name: "Dr. Rao",
  score_percent: "92",
  duration: "6 months",
  skills: "React, Python, SQL",
};

const emptyTemplate = (): CertTemplateForm => ({
  name: "Default",
  title_line: "Certificate of Completion",
  subtitle: "",
  body_html: "This certifies that {student_name} has successfully completed {course_title}.",
  signatory_name: "",
  signatory_title: "Director",
  secondary_signatory_name: "",
  secondary_signatory_title: "",
  logo_url: "",
  seal_url: "",
  accent_color: "#284878",
  footer_text: "",
  show_qr: true,
  show_verify_url: true,
  is_default: true,
  status: "active",
});

function fillPlaceholders(text: string, instituteName: string) {
  const map: Record<string, string> = {
    "{student_name}": SAMPLE_CERT.student_name,
    "{course_title}": SAMPLE_CERT.course_title,
    "{institute_name}": instituteName,
    "{certificate_number}": SAMPLE_CERT.certificate_number,
    "{grade}": SAMPLE_CERT.grade,
    "{score_percent}": SAMPLE_CERT.score_percent,
    "{batch_name}": SAMPLE_CERT.batch_name,
    "{trainer_name}": SAMPLE_CERT.trainer_name,
    "{duration}": SAMPLE_CERT.duration,
    "{skills}": SAMPLE_CERT.skills,
  };
  let out = text || "";
  for (const [key, val] of Object.entries(map)) out = out.split(key).join(val);
  return out.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

function CertificateTemplatePreview({
  form,
  instituteName,
  compact,
}: {
  form: CertTemplateForm;
  instituteName: string;
  compact?: boolean;
}) {
  const accent = form.accent_color?.trim() || "#284878";
  const subtitle = form.subtitle.trim() || instituteName;
  const body = fillPlaceholders(form.body_html, instituteName);
  const issued = new Date().toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" });

  return (
    <div
      className={`relative overflow-hidden rounded-lg bg-[#fcfaf5] shadow-sm ring-1 ring-slate-200 ${
        compact ? "aspect-[12/8.5] w-full" : "mx-auto w-full max-w-3xl aspect-[12/8.5]"
      }`}
      style={{ border: `3px solid ${accent}` }}
    >
      <div className="absolute inset-[6px] flex flex-col items-center px-4 py-3 text-center sm:px-8 sm:py-5" style={{ border: `1px solid ${accent}` }}>
        {form.logo_url ? (
          <img src={form.logo_url} alt="" className="mb-1 h-10 max-w-[140px] object-contain sm:h-12" />
        ) : null}
        <p className={`font-serif font-semibold leading-tight ${compact ? "text-base sm:text-lg" : "text-xl sm:text-2xl"}`} style={{ color: accent }}>
          {form.title_line || "Certificate of Completion"}
        </p>
        <p className={`mt-1 text-slate-600 ${compact ? "text-[10px] sm:text-xs" : "text-sm"}`}>{subtitle}</p>
        <p className={`mt-3 text-slate-500 ${compact ? "text-[9px] sm:text-[10px]" : "text-xs"}`}>This certifies that</p>
        <p className={`mt-1 font-serif font-semibold text-slate-900 ${compact ? "text-lg sm:text-xl" : "text-2xl sm:text-3xl"}`}>
          {SAMPLE_CERT.student_name}
        </p>
        <p className={`mt-2 text-slate-500 ${compact ? "text-[9px] sm:text-[10px]" : "text-xs"}`}>has completed</p>
        <p className={`mt-1 font-medium ${compact ? "text-sm sm:text-base" : "text-lg"}`} style={{ color: accent }}>
          {SAMPLE_CERT.course_title}
        </p>
        <p className={`mt-2 text-slate-500 ${compact ? "text-[9px] leading-snug sm:text-[10px]" : "text-xs"}`}>
          Grade: {SAMPLE_CERT.grade} · Score: {SAMPLE_CERT.score_percent}% · {SAMPLE_CERT.batch_name}
        </p>
        {body ? (
          <p className={`mt-2 max-w-xl text-slate-600 ${compact ? "line-clamp-2 text-[9px] sm:text-[10px]" : "text-xs sm:text-sm"}`}>
            {body}
          </p>
        ) : null}
        <p className={`mt-2 text-slate-500 ${compact ? "text-[9px]" : "text-xs"}`}>
          Issued {issued} · {SAMPLE_CERT.certificate_number}
        </p>
        {form.show_verify_url ? (
          <p className={`mt-0.5 text-slate-400 ${compact ? "text-[8px]" : "text-[10px]"}`}>
            Verify: /verify/SAMPLE-CODE
          </p>
        ) : null}

        <div className={`mt-auto flex w-full items-end justify-between gap-3 pt-3 ${compact ? "px-1" : "px-4"}`}>
          <div className="min-w-0 flex-1">
            {form.signatory_name ? (
              <>
                <p className={`truncate font-medium text-slate-800 ${compact ? "text-[9px]" : "text-xs"}`}>{form.signatory_name}</p>
                {form.signatory_title ? (
                  <p className={`truncate text-slate-500 ${compact ? "text-[8px]" : "text-[10px]"}`}>{form.signatory_title}</p>
                ) : null}
              </>
            ) : (
              <p className={`text-slate-300 ${compact ? "text-[8px]" : "text-[10px]"}`}>Signatory</p>
            )}
          </div>
          {form.seal_url ? (
            <img src={form.seal_url} alt="" className={`object-contain opacity-90 ${compact ? "h-8 w-8" : "h-14 w-14"}`} />
          ) : null}
          <div className="min-w-0 flex-1 text-right">
            {form.secondary_signatory_name ? (
              <>
                <p className={`truncate font-medium text-slate-800 ${compact ? "text-[9px]" : "text-xs"}`}>{form.secondary_signatory_name}</p>
                {form.secondary_signatory_title ? (
                  <p className={`truncate text-slate-500 ${compact ? "text-[8px]" : "text-[10px]"}`}>{form.secondary_signatory_title}</p>
                ) : null}
              </>
            ) : null}
          </div>
        </div>

        {form.footer_text ? (
          <p className={`mt-1 text-slate-400 ${compact ? "text-[8px]" : "text-[10px]"}`}>{form.footer_text}</p>
        ) : null}

        {form.show_qr ? (
          <div
            className={`absolute bottom-3 right-3 grid grid-cols-3 gap-px bg-slate-800 p-0.5 ${compact ? "h-8 w-8" : "h-12 w-12"}`}
            aria-hidden
            title="QR placeholder"
          >
            {Array.from({ length: 9 }).map((_, i) => (
              <span key={i} className={i % 2 === 0 ? "bg-white" : "bg-slate-800"} />
            ))}
          </div>
        ) : null}
      </div>
    </div>
  );
}

export function CampusCertificateSettingsPanel() {
  const toast = useToast();
  const qc = useQueryClient();
  const templates = useQuery({
    queryKey: ["institute", "campus", "certificate-templates"],
    queryFn: () => institute.campus.certificateTemplates(),
  });
  const profile = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const [selectedId, setSelectedId] = useState<string>("");
  const [form, setForm] = useState<CertTemplateForm>(emptyTemplate);
  const [previewOpen, setPreviewOpen] = useState(false);
  const instituteName = useMemo(() => {
    const settings = (profile.data?.settings || {}) as Record<string, unknown>;
    return String(settings.brand_name || profile.data?.name || "Your Institute");
  }, [profile.data]);

  useEffect(() => {
    const items = templates.data?.items || [];
    if (!items.length) return;
    const current = (selectedId && items.find((t) => String(t.id) === selectedId)) || items.find((t) => t.is_default) || items[0];
    if (!current) return;
    setSelectedId(String(current.id));
    setForm({
      name: String(current.name || "Default"),
      title_line: String(current.title_line || "Certificate of Completion"),
      subtitle: String(current.subtitle || ""),
      body_html: String(current.body_html || ""),
      signatory_name: String(current.signatory_name || ""),
      signatory_title: String(current.signatory_title || ""),
      secondary_signatory_name: String(current.secondary_signatory_name || ""),
      secondary_signatory_title: String(current.secondary_signatory_title || ""),
      logo_url: String(current.logo_url || ""),
      seal_url: String(current.seal_url || ""),
      accent_color: String(current.accent_color || "#284878"),
      footer_text: String(current.footer_text || ""),
      show_qr: Boolean(current.show_qr !== false),
      show_verify_url: Boolean(current.show_verify_url !== false),
      is_default: Boolean(current.is_default),
      status: String(current.status || "active"),
    });
  }, [templates.data, selectedId]);

  const save = useMutation({
    mutationFn: () => institute.campus.saveCertificateTemplate(form, selectedId || undefined),
    onSuccess: (res) => {
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "certificate-templates"] });
      if (res.id) setSelectedId(String(res.id));
      toast.success("Certificate template saved.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const createNew = () => {
    setSelectedId("");
    setForm({ ...emptyTemplate(), name: "New template", is_default: false });
  };

  const items = templates.data?.items || [];

  return (
    <div className="space-y-4">
      <InstSettingsPanel
        title="Certificate templates"
        actions={<Button size="sm" variant="secondary" onClick={createNew}>Add template</Button>}
      >
        <p className="mb-4 text-sm text-slate-600">
          Design templates used when issuing certificates. Placeholders: {"{student_name}"}, {"{course_title}"}, {"{institute_name}"}, {"{certificate_number}"}, {"{grade}"}, {"{batch_name}"}, {"{trainer_name}"}.
        </p>
        {templates.isLoading ? (
          <Spinner />
        ) : templates.isError ? (
          <Alert kind="error">{errorMessage(templates.error)}</Alert>
        ) : !items.length && !selectedId ? (
          <EmptyState title="No templates yet">
            <Button className="mt-3" onClick={() => save.mutate()} loading={save.isPending}>
              Create default template
            </Button>
            {save.error ? <p className="mt-2 text-sm text-red-600">{errorMessage(save.error)}</p> : null}
          </EmptyState>
        ) : (
          <div className="grid gap-4 lg:grid-cols-[14rem_minmax(0,1fr)]">
            <ul className="space-y-1">
              {items.map((t) => (
                <li key={String(t.id)}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(String(t.id))}
                    className={`w-full rounded-lg px-3 py-2 text-left text-sm ${
                      selectedId === String(t.id) ? "bg-sky-50 font-medium text-sky-900 ring-1 ring-sky-200" : "hover:bg-slate-50"
                    }`}
                  >
                    {String(t.name)}
                    {t.is_default ? <span className="ml-2 text-[10px] uppercase text-emerald-700">Default</span> : null}
                  </button>
                </li>
              ))}
              {!selectedId ? (
                <li className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">New template (unsaved)</li>
              ) : null}
            </ul>
            <div className="grid gap-3 md:grid-cols-2">
              <TextInput label="Template name" value={form.name} onChange={(v) => setForm((f) => ({ ...f, name: v }))} />
              <Select
                label="Status"
                value={form.status}
                onChange={(v) => setForm((f) => ({ ...f, status: v }))}
                options={[
                  { value: "active", label: "Active" },
                  { value: "archived", label: "Archived" },
                ]}
              />
              <TextInput label="Certificate title" value={form.title_line} onChange={(v) => setForm((f) => ({ ...f, title_line: v }))} />
              <TextInput label="Subtitle" value={form.subtitle} onChange={(v) => setForm((f) => ({ ...f, subtitle: v }))} hint="Defaults to institute name on PDF" />
              <div className="md:col-span-2">
                <TextArea label="Body text / HTML" value={form.body_html} onChange={(v) => setForm((f) => ({ ...f, body_html: v }))} />
              </div>
              <TextInput label="Primary signatory name" value={form.signatory_name} onChange={(v) => setForm((f) => ({ ...f, signatory_name: v }))} />
              <TextInput label="Primary signatory title" value={form.signatory_title} onChange={(v) => setForm((f) => ({ ...f, signatory_title: v }))} />
              <TextInput label="Secondary signatory name" value={form.secondary_signatory_name} onChange={(v) => setForm((f) => ({ ...f, secondary_signatory_name: v }))} />
              <TextInput label="Secondary signatory title" value={form.secondary_signatory_title} onChange={(v) => setForm((f) => ({ ...f, secondary_signatory_title: v }))} />
              <TextInput label="Logo URL" value={form.logo_url} onChange={(v) => setForm((f) => ({ ...f, logo_url: v }))} />
              <TextInput label="Seal / stamp URL" value={form.seal_url} onChange={(v) => setForm((f) => ({ ...f, seal_url: v }))} />
              <TextInput label="Accent color" value={form.accent_color} onChange={(v) => setForm((f) => ({ ...f, accent_color: v }))} hint="#284878" />
              <TextInput label="Footer text" value={form.footer_text} onChange={(v) => setForm((f) => ({ ...f, footer_text: v }))} />
              <Toggle label="Show QR code" checked={form.show_qr} onChange={(v) => setForm((f) => ({ ...f, show_qr: v }))} />
              <Toggle label="Show verify URL" checked={form.show_verify_url} onChange={(v) => setForm((f) => ({ ...f, show_verify_url: v }))} />
              <Toggle label="Default template" checked={form.is_default} onChange={(v) => setForm((f) => ({ ...f, is_default: v }))} />
              <div className="md:col-span-2 space-y-3">
                <div>
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <p className="text-sm font-medium text-slate-800">Live preview</p>
                    <Button type="button" size="sm" variant="secondary" onClick={() => setPreviewOpen(true)}>
                      <Eye className="h-4 w-4" aria-hidden /> Preview full size
                    </Button>
                  </div>
                  <CertificateTemplatePreview form={form} instituteName={instituteName} compact />
                  <p className="mt-1.5 text-[11px] text-slate-500">
                    Sample data ({SAMPLE_CERT.student_name} / {SAMPLE_CERT.course_title}). Updates as you edit — save to keep changes.
                  </p>
                </div>
                <Button onClick={() => save.mutate()} disabled={save.isPending || !form.name.trim()}>
                  {save.isPending ? "Saving…" : selectedId ? "Save template" : "Create template"}
                </Button>
              </div>
            </div>
          </div>
        )}
      </InstSettingsPanel>
      <Alert kind="info">
        Configure templates here, then issue certificates from Certificates → Issue certificate using a selected template.
      </Alert>
      {previewOpen ? (
        <Modal
          open
          onClose={() => setPreviewOpen(false)}
          title={`Preview — ${form.name || "Template"}`}
          size="xl"
          footer={<Button variant="secondary" onClick={() => setPreviewOpen(false)}>Close</Button>}
        >
          <p className="mb-3 text-sm text-slate-500">
            Landscape layout matches the issued PDF. Placeholders are filled with sample values.
          </p>
          <CertificateTemplatePreview form={form} instituteName={instituteName} />
        </Modal>
      ) : null}
    </div>
  );
}

export function CampusZoomSettingsPanel() {
  const toast = useToast();
  const qc = useQueryClient();
  const zoom = useQuery({ queryKey: ["institute", "campus", "zoom"], queryFn: () => institute.campus.zoom() });
  const [form, setForm] = useState({ account_id: "", client_id: "", client_secret: "", enabled: false });
  const [guideOpen, setGuideOpen] = useState(true);
  useEffect(() => {
    if (!zoom.data) return;
    setForm((f) => ({
      account_id: String(zoom.data.account_id || f.account_id || ""),
      client_id: String(zoom.data.client_id || f.client_id || ""),
      client_secret: f.client_secret,
      enabled: Boolean(zoom.data.enabled),
    }));
  }, [zoom.data]);
  const save = useMutation({
    mutationFn: () => institute.campus.saveZoom(form),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "zoom"] });
      toast.success("Zoom settings saved.");
      setForm((f) => ({ ...f, client_secret: "" }));
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const ready =
    Boolean(zoom.data?.account_id) &&
    Boolean(zoom.data?.client_id) &&
    Boolean(zoom.data?.client_secret_configured);

  return (
    <div className="space-y-6">
      <InstSettingsPanel
        title="Setup guide"
        actions={
          <Button type="button" size="sm" variant="ghost" onClick={() => setGuideOpen((v) => !v)}>
            {guideOpen ? "Hide" : "Show"}
          </Button>
        }
      >
        <p className="mb-3 text-sm text-slate-600">
          Live classes can create Zoom meetings automatically when Zoom is enabled. Use a{" "}
          <strong className="font-medium text-slate-800">Server-to-Server OAuth</strong> app (not a user OAuth app).
        </p>
        {guideOpen ? (
          <ol className="space-y-3 text-sm text-slate-700">
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">1. Open Zoom App Marketplace</p>
              <p className="mt-1 text-slate-600">
                Sign in as a Zoom account admin, then go to{" "}
                <a
                  href="https://marketplace.zoom.us/develop/create"
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-sky-700 hover:underline"
                >
                  marketplace.zoom.us/develop/create
                </a>
                .
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">2. Create a Server-to-Server OAuth app</p>
              <p className="mt-1 text-slate-600">
                Choose <span className="font-medium">Server-to-Server OAuth</span>, name it (e.g. Campus Live Classes), and complete the basic information / developer contact fields Zoom asks for.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">3. Add meeting scopes</p>
              <p className="mt-1 text-slate-600">On the Scopes tab, add at least:</p>
              <ul className="mt-2 list-inside list-disc space-y-1 font-mono text-xs text-slate-800">
                <li>meeting:write:admin</li>
                <li>meeting:read:admin</li>
                <li>user:read:admin</li>
              </ul>
              <p className="mt-2 text-xs text-slate-500">Save scopes, then continue activation if Zoom prompts you.</p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">4. Copy credentials</p>
              <p className="mt-1 text-slate-600">
                From the App Credentials page, copy <span className="font-medium">Account ID</span>,{" "}
                <span className="font-medium">Client ID</span>, and <span className="font-medium">Client Secret</span> into the form below.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">5. Enable and save</p>
              <p className="mt-1 text-slate-600">
                Paste the values, turn <span className="font-medium">Enabled</span> on, and click Save Zoom. New online/hybrid live classes can then create a Zoom meeting join link automatically.
              </p>
            </li>
          </ol>
        ) : null}
        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <Badge tone={ready ? "green" : "amber"}>{ready ? "Credentials saved" : "Credentials incomplete"}</Badge>
          <a
            href="https://developers.zoom.us/docs/internal-apps/create/"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-sky-700 hover:underline"
          >
            Zoom docs: create Server-to-Server app
          </a>
        </div>
      </InstSettingsPanel>

      <InstSettingsPanel
        title="Zoom"
        actions={
          <Badge tone={zoom.data?.enabled ? "green" : "amber"}>{zoom.data?.enabled ? "Enabled" : "Off"}</Badge>
        }
      >
        <p className="mb-4 text-sm text-slate-600">
          Institute Zoom Server-to-Server OAuth credentials for creating live class meetings.
        </p>
        {zoom.isLoading ? (
          <Spinner />
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            <TextInput
              label="Account ID"
              value={form.account_id}
              onChange={(v) => setForm((z) => ({ ...z, account_id: v }))}
              hint="From Zoom App Credentials"
            />
            <TextInput
              label="Client ID"
              value={form.client_id}
              onChange={(v) => setForm((z) => ({ ...z, client_id: v }))}
              hint="From Zoom App Credentials"
            />
            <TextInput
              label="Client secret"
              type="password"
              value={form.client_secret}
              onChange={(v) => setForm((z) => ({ ...z, client_secret: v }))}
              configured={Boolean(zoom.data?.client_secret_configured)}
              configuredMessage="Secret saved"
              hint="Leave blank to keep the saved secret"
            />
            <Toggle
              label="Enabled"
              checked={form.enabled}
              onChange={(v) => setForm((z) => ({ ...z, enabled: v }))}
              hint="When on, live classes can create Zoom meetings"
            />
            <Button onClick={() => save.mutate()} disabled={save.isPending} loading={save.isPending}>
              Save Zoom
            </Button>
          </div>
        )}
      </InstSettingsPanel>
    </div>
  );
}

const SOCIAL_NETWORK_OPTIONS = [
  {
    value: "whatsapp",
    label: "WhatsApp Business",
    region: "India essential",
    authUrl: "https://developers.facebook.com/docs/whatsapp/cloud-api/get-started",
    steps: [
      "Create / use a Meta Business account and WhatsApp Business API app.",
      "Add a phone number and complete business verification if Meta asks.",
      "Copy a permanent System User / Cloud API access token.",
      "Paste the token here (Cloud ID can also be saved under Settings → WhatsApp).",
    ],
    help: "Most-used channel in India for student updates. Prefer permanent Cloud API token.",
  },
  {
    value: "instagram",
    label: "Instagram",
    region: "India essential",
    authUrl: "https://developers.facebook.com/apps/",
    steps: [
      "Create a Meta app and add Instagram Graph / Instagram API product.",
      "Connect your Instagram Professional account to a Facebook Page.",
      "Generate a long-lived Page / Instagram access token with publish permissions.",
      "Paste the token here. Put Instagram user/page id in Account name if useful.",
    ],
    help: "Reels and campus visuals — Meta Instagram Graph token required for Connected.",
  },
  {
    value: "youtube",
    label: "YouTube",
    region: "India essential",
    authUrl: "https://console.cloud.google.com/apis/credentials",
    steps: [
      "Open Google Cloud Console and create a project for your institute.",
      "Enable YouTube Data API v3.",
      "Create OAuth client or API credentials; authorize the campus YouTube channel.",
      "Paste an OAuth access token (or refresh-backed token) here.",
    ],
    help: "Course intros and demo videos — YouTube Data API credentials.",
  },
  {
    value: "facebook",
    label: "Facebook",
    region: "India essential",
    authUrl: "https://developers.facebook.com/apps/",
    steps: [
      "Create a Meta app with Facebook Login / Pages product.",
      "Add pages_manage_posts and pages_read_engagement permissions.",
      "Generate a Page access token for your campus Facebook Page.",
      "Paste the Page token here. Optionally set external Page ID when publishing.",
    ],
    help: "Page posts and events — use a Page access token, not a short user token.",
  },
  {
    value: "linkedin",
    label: "LinkedIn",
    region: "India essential",
    authUrl: "https://www.linkedin.com/developers/apps",
    steps: [
      "Create a LinkedIn developer app linked to your company page.",
      "Request Share on LinkedIn / Community Management products as needed.",
      "Complete OAuth and generate a member or organization access token.",
      "Paste the token here. Organization URN can go in Account name / later external id.",
    ],
    help: "Placements and B2B branding — LinkedIn Marketing / Share token.",
  },
  {
    value: "telegram",
    label: "Telegram",
    region: "India popular",
    authUrl: "https://my.telegram.org/apps",
    steps: [
      "Create a bot with @BotFather in Telegram and copy the bot token.",
      "Or create an API app at my.telegram.org for channel posting tools.",
      "Add the bot as admin to your campus channel/group if posting as channel.",
      "Paste the bot token here as the access token.",
    ],
    help: "Broadcast channels and batch updates — BotFather token is typical.",
  },
  {
    value: "sharechat",
    label: "ShareChat",
    region: "India popular",
    authUrl: "https://sharechat.com/",
    steps: [
      "Use your institute ShareChat creator / business account.",
      "Open ShareChat Partner / creator tools (or agency dashboard if provided).",
      "Generate an API or posting token if your partner account exposes one.",
      "Paste that token here. If API access is unavailable, keep Local only for planning.",
    ],
    help: "Regional / vernacular reach in India — connect when partner API token is available.",
  },
  {
    value: "google_business",
    label: "Google Business",
    region: "India popular",
    authUrl: "https://developers.google.com/my-business",
    steps: [
      "Verify your campus location on Google Business Profile.",
      "Enable Business Profile APIs in Google Cloud and create OAuth credentials.",
      "Authorize the Google account that manages the listing.",
      "Paste the OAuth access token here for Connected status.",
    ],
    help: "Local SEO, reviews, and campus updates on Google Search / Maps.",
  },
  {
    value: "x",
    label: "X (Twitter)",
    region: "India popular",
    authUrl: "https://developer.twitter.com/en/portal/dashboard",
    steps: [
      "Create a developer project/app on the X developer portal.",
      "Enable Read and Write (and tweet.write) permissions.",
      "Generate a user access token and secret / Bearer as your workflow allows.",
      "Paste the user access token here.",
    ],
    help: "Announcements and threads — X API user token with write access.",
  },
  {
    value: "threads",
    label: "Threads",
    region: "Growing in India",
    authUrl: "https://developers.facebook.com/docs/threads",
    steps: [
      "Use a Meta app with Threads API access for your Instagram professional account.",
      "Complete Meta app review for Threads publishing if required.",
      "Generate a Threads user access token.",
      "Paste the token here.",
    ],
    help: "Text-first Meta network linked to Instagram — Threads API token.",
  },
  {
    value: "snapchat",
    label: "Snapchat",
    region: "Growing in India",
    authUrl: "https://kit.snapchat.com/",
    steps: [
      "Create a Snap Kit / Marketing API app for your brand.",
      "Request the scopes your campus content needs.",
      "Generate an access token from the Snap developer console.",
      "Paste the token here.",
    ],
    help: "Youth / stories audiences — Snap Kit or Ads API token.",
  },
  {
    value: "pinterest",
    label: "Pinterest",
    region: "Growing in India",
    authUrl: "https://developers.pinterest.com/",
    steps: [
      "Create a Pinterest developer app for your business account.",
      "Request pins:write (and boards:read) scopes.",
      "Complete OAuth and copy the access token.",
      "Paste the token here.",
    ],
    help: "Visual course catalogues and campus life pins.",
  },
] as const;

const ALL_SOCIAL_NETWORK_VALUES = SOCIAL_NETWORK_OPTIONS.map((n) => n.value);

function socialAuthBadge(row: Record<string, unknown> | undefined) {
  if (!row) return <Badge tone="slate">Not connected</Badge>;
  if (row.authenticated || row.connected || String(row.status) === "connected") {
    return <Badge tone="green">Connected</Badge>;
  }
  if (String(row.status) === "local" || String(row.auth_mode) === "local") {
    return <Badge tone="amber">Local only</Badge>;
  }
  return <Badge tone="slate">Not connected</Badge>;
}

export function CampusSocialSettingsPanel() {
  const toast = useToast();
  const qc = useQueryClient();
  const accounts = useQuery({
    queryKey: ["institute", "campus", "social-accounts"],
    queryFn: () => institute.campus.socialAccounts(),
  });
  const profile = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const [network, setNetwork] = useState("whatsapp");
  const [accountName, setAccountName] = useState("");
  const [token, setToken] = useState("");
  const [selectedAuto, setSelectedAuto] = useState<string[]>([...ALL_SOCIAL_NETWORK_VALUES]);
  const [guideOpen, setGuideOpen] = useState(true);
  const [guideNetwork, setGuideNetwork] = useState("whatsapp");

  const accountByNetwork = useMemo(() => {
    const map = new Map<string, Record<string, unknown>>();
    for (const a of accounts.data?.items || []) {
      const key = String(a.network || "").toLowerCase();
      const prev = map.get(key);
      const auth = Boolean(a.authenticated || a.connected);
      if (!prev || auth) map.set(key, a);
    }
    return map;
  }, [accounts.data]);

  const selectedNetworkMeta = SOCIAL_NETWORK_OPTIONS.find((n) => n.value === network) || SOCIAL_NETWORK_OPTIONS[0];
  const guideMeta = SOCIAL_NETWORK_OPTIONS.find((n) => n.value === guideNetwork) || SOCIAL_NETWORK_OPTIONS[0];
  const authenticatedCount = SOCIAL_NETWORK_OPTIONS.filter((n) => {
    const row = accountByNetwork.get(n.value);
    return Boolean(row?.authenticated || row?.connected);
  }).length;

  const connect = useMutation({
    mutationFn: () =>
      institute.campus.connectSocial({
        network,
        account_name: accountName || undefined,
        access_token: token,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "social-accounts"] });
      toast.success("Account authenticated and connected.");
      setToken("");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const autoConnect = useMutation({
    mutationFn: (networks: string[]) =>
      institute.campus.autoConnectSocial({
        networks,
        account_name: String(profile.data?.name || "").trim() || undefined,
      }),
    onSuccess: (res) => {
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "social-accounts"] });
      const n = res.created?.length || 0;
      if (n) toast.success(`Added ${n} local placeholder${n === 1 ? "" : "s"} (not authenticated).`);
      else toast.success("Selected networks already have an account row.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const oauthStart = useMutation({
    mutationFn: (net: string) => institute.campus.socialOauthStart(net),
    onSuccess: (res) => {
      if (res.authorize_url) {
        window.location.href = res.authorize_url;
        return;
      }
      toast.error(res.message || "OAuth is not available for this network. Add app keys below or paste a token.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  type AppDraft = { client_id: string; client_secret: string; redirect_uri: string };
  const storedApps = (profile.data?.settings?.social_apps || {}) as Record<string, { client_id?: string; redirect_uri?: string; client_secret_configured?: boolean }>;
  const [appDrafts, setAppDrafts] = useState<Record<string, AppDraft>>({});
  const [sandbox, setSandbox] = useState(false);
  useEffect(() => {
    const next: Record<string, AppDraft> = {};
    for (const n of SOCIAL_NETWORK_OPTIONS) {
      const row = storedApps[n.value] || {};
      next[n.value] = {
        client_id: String(row.client_id || ""),
        client_secret: "",
        redirect_uri: String(row.redirect_uri || ""),
      };
    }
    setAppDrafts(next);
    setSandbox(Boolean(profile.data?.settings?.social_sandbox));
  }, [profile.data]);

  const saveApps = useMutation({
    mutationFn: () => {
      const social_apps: Record<string, Record<string, string>> = {};
      for (const [key, draft] of Object.entries(appDrafts)) {
        const payload: Record<string, string> = {
          client_id: draft.client_id,
          redirect_uri: draft.redirect_uri,
        };
        if (draft.client_secret.trim()) payload.client_secret = draft.client_secret.trim();
        social_apps[key] = payload;
      }
      return institute.saveSettings({ social_apps, social_sandbox: sandbox });
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["institute", "profile"] });
      toast.success("Social app credentials saved.");
      setAppDrafts((prev) => {
        const cleared = { ...prev };
        for (const k of Object.keys(cleared)) cleared[k] = { ...cleared[k], client_secret: "" };
        return cleared;
      });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const toggleAutoNetwork = (value: string) => {
    setSelectedAuto((prev) => (prev.includes(value) ? prev.filter((x) => x !== value) : [...prev, value]));
  };

  return (
    <div className="space-y-6">
      <InstSettingsPanel title="App credentials (BYOK)">
        <Alert kind="info">
          Supply your own developer app client id, secret, and redirect URI per network. Then use <strong className="font-medium">Connect with OAuth</strong> in the accounts list. Token paste remains an advanced fallback.
        </Alert>
        <div className="mt-4 space-y-3">
          {SOCIAL_NETWORK_OPTIONS.map((n) => {
            const draft = appDrafts[n.value] || { client_id: "", client_secret: "", redirect_uri: "" };
            const configured = Boolean(storedApps[n.value]?.client_secret_configured);
            return (
              <div key={n.value} className="rounded-lg border border-slate-200 p-3">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-slate-900">{n.label}</p>
                  <Badge tone={configured || draft.client_id ? "green" : "slate"}>
                    {configured ? "Secret saved" : draft.client_id ? "Id set" : "Not configured"}
                  </Badge>
                </div>
                <div className="grid gap-2 md:grid-cols-3">
                  <TextInput
                    label="Client id"
                    value={draft.client_id}
                    onChange={(v) => setAppDrafts((prev) => ({ ...prev, [n.value]: { ...draft, client_id: v } }))}
                  />
                  <TextInput
                    label="Client secret"
                    type="password"
                    value={draft.client_secret}
                    onChange={(v) => setAppDrafts((prev) => ({ ...prev, [n.value]: { ...draft, client_secret: v } }))}
                    hint={configured ? "Leave blank to keep saved secret" : undefined}
                  />
                  <TextInput
                    label="Redirect URI"
                    value={draft.redirect_uri}
                    onChange={(v) => setAppDrafts((prev) => ({ ...prev, [n.value]: { ...draft, redirect_uri: v } }))}
                    hint="Must match your developer app"
                  />
                </div>
                <div className="mt-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    loading={oauthStart.isPending}
                    onClick={() => oauthStart.mutate(n.value)}
                  >
                    Connect with OAuth
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Toggle
            label="Sandbox (mark deliveries as simulated only)"
            checked={sandbox}
            onChange={setSandbox}
          />
          <Button type="button" loading={saveApps.isPending} onClick={() => saveApps.mutate()}>
            Save app credentials
          </Button>
        </div>
      </InstSettingsPanel>

      <InstSettingsPanel
        title="Setup guide — social in India"
        actions={
          <Button type="button" size="sm" variant="ghost" onClick={() => setGuideOpen((v) => !v)}>
            {guideOpen ? "Hide" : "Show"}
          </Button>
        }
      >
        <p className="mb-3 text-sm text-slate-600">
          Connect the networks Indian campuses use most: WhatsApp, Instagram, YouTube, Facebook, LinkedIn, Telegram, ShareChat, Google Business, plus X, Threads, Snapchat, and Pinterest.
          <strong className="font-medium text-slate-800"> Connected</strong> only after you paste a real access token from that network’s developer / business portal.
        </p>
        {guideOpen ? (
          <div className="space-y-4">
            <ol className="grid gap-2 text-sm text-slate-700 sm:grid-cols-2">
              {[
                "Pick a network below and open its developer / business portal.",
                "Create an app (or business asset) for your institute brand.",
                "Authorize scopes that allow posting or messaging.",
                "Copy the access token and paste it in Authenticate below.",
                "Click Connect with token — status must show Connected (green).",
                "Optional: add Local only placeholders for Social Studio planning.",
              ].map((step, idx) => (
                <li key={step} className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                  <span className="font-semibold text-slate-900">{idx + 1}. </span>
                  {step}
                </li>
              ))}
            </ol>
            <div>
              <p className="mb-2 text-sm font-medium text-slate-900">Per-network steps</p>
              <div className="mb-3 flex flex-wrap gap-1">
                {SOCIAL_NETWORK_OPTIONS.map((n) => (
                  <button
                    key={n.value}
                    type="button"
                    onClick={() => {
                      setGuideNetwork(n.value);
                      setNetwork(n.value);
                    }}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                      guideNetwork === n.value ? "bg-slate-900 text-white" : "bg-white text-slate-700 ring-1 ring-slate-200"
                    }`}
                  >
                    {n.label}
                  </button>
                ))}
              </div>
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-slate-900">{guideMeta.label}</p>
                    <p className="text-xs text-slate-500">{guideMeta.region} · {guideMeta.help}</p>
                  </div>
                  <a
                    href={guideMeta.authUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex rounded-md bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800"
                  >
                    Open portal
                  </a>
                </div>
                <ol className="mt-3 list-decimal space-y-1.5 pl-4 text-sm text-slate-700">
                  {guideMeta.steps.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ol>
              </div>
            </div>
            <p className="text-xs text-slate-500">
              Tip: WhatsApp Cloud credentials can also be stored under Settings → WhatsApp for fee reminders; Social Studio still needs a Connected WhatsApp row (token) to target posts.
            </p>
          </div>
        ) : null}
        <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-500">
          <Badge tone={authenticatedCount ? "green" : "amber"}>
            {authenticatedCount}/{SOCIAL_NETWORK_OPTIONS.length} authenticated
          </Badge>
        </div>
      </InstSettingsPanel>

      <InstSettingsPanel title="Social accounts">
        <Alert kind="info">
          <strong className="font-medium">Connected</strong> = access token saved after portal authorization.
          <strong className="font-medium"> Local only</strong> = placeholder for studio previews (not authenticated).
        </Alert>

        <div className="mt-5 mb-5 rounded-lg bg-slate-50 p-4 ring-1 ring-slate-200/80">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-slate-900">Networks (India + global)</p>
              <p className="mt-0.5 text-xs text-slate-500">
                Open each portal, then paste the token. Use local placeholders only for drafting.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => setSelectedAuto([...ALL_SOCIAL_NETWORK_VALUES])}>
                Select all
              </Button>
              <Button
                size="sm"
                variant="secondary"
                loading={autoConnect.isPending}
                disabled={autoConnect.isPending || selectedAuto.length === 0}
                onClick={() => autoConnect.mutate(selectedAuto)}
              >
                Add local placeholders
              </Button>
            </div>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {SOCIAL_NETWORK_OPTIONS.map((n) => {
              const row = accountByNetwork.get(n.value);
              const authenticated = Boolean(row?.authenticated || row?.connected);
              const checked = selectedAuto.includes(n.value);
              return (
                <div
                  key={n.value}
                  className={`flex flex-col gap-2 rounded-lg bg-white px-3 py-2.5 text-sm ring-1 ${
                    authenticated ? "ring-emerald-200" : row ? "ring-amber-200" : "ring-slate-200"
                  }`}
                >
                  <label className="flex cursor-pointer items-center justify-between gap-2">
                    <span className="flex min-w-0 items-center gap-2">
                      <input type="checkbox" checked={checked} onChange={() => toggleAutoNetwork(n.value)} />
                      <span className="min-w-0">
                        <span className="font-medium text-slate-800">{n.label}</span>
                        <span className="mt-0.5 block text-[10px] uppercase tracking-wide text-slate-400">{n.region}</span>
                      </span>
                    </span>
                    {socialAuthBadge(row)}
                  </label>
                  <div className="flex flex-wrap gap-2">
                    <a
                      href={n.authUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center rounded-md bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800"
                      onClick={() => {
                        setNetwork(n.value);
                        setGuideNetwork(n.value);
                      }}
                    >
                      Open portal
                    </a>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setNetwork(n.value);
                        setGuideNetwork(n.value);
                        toast.success(`Paste the ${n.label} access token below, then Connect.`);
                      }}
                    >
                      Use token
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <p className="mb-2 text-sm font-medium text-slate-800">Authenticate with access token</p>
        <p className="mb-3 text-xs text-slate-500">{selectedNetworkMeta.help}</p>
        <div className="grid gap-3 md:grid-cols-3">
          <Select
            label="Network"
            value={network}
            onChange={setNetwork}
            options={SOCIAL_NETWORK_OPTIONS.map((n) => ({ value: n.value, label: n.label }))}
          />
          <TextInput label="Account name" value={accountName} onChange={setAccountName} hint="Page, channel, or handle name" />
          <TextInput
            label="Access token *"
            type="password"
            value={token}
            onChange={setToken}
            hint="Required for Connected status"
          />
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button onClick={() => connect.mutate()} disabled={connect.isPending || !token.trim()} loading={connect.isPending}>
            Connect with token
          </Button>
          <a
            href={selectedNetworkMeta.authUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center justify-center rounded-lg px-4 py-2 text-sm font-medium text-sky-800 ring-1 ring-sky-200 hover:bg-sky-50"
          >
            Open {selectedNetworkMeta.label} portal
          </a>
        </div>

        <ul className="mt-4 divide-y text-sm text-slate-600">
          {(accounts.data?.items || []).map((a) => (
            <li key={String(a.id)} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span>
                {SOCIAL_NETWORK_OPTIONS.find((n) => n.value === String(a.network).toLowerCase())?.label || String(a.network)}
                {" · "}
                {String(a.account_name)}
              </span>
              {socialAuthBadge(a)}
            </li>
          ))}
          {!accounts.data?.items?.length ? <li className="py-2 text-slate-400">No accounts yet</li> : null}
        </ul>
      </InstSettingsPanel>
    </div>
  );
}

export function CampusWhatsappSettingsPanel() {
  const toast = useToast();
  const qc = useQueryClient();
  const wa = useQuery({ queryKey: ["institute", "campus", "whatsapp"], queryFn: () => institute.campus.whatsapp() });
  const [form, setForm] = useState({
    phone_number_id: "",
    waba_id: "",
    access_token: "",
    enabled: false,
    fee_reminder_template: "fee_reminder",
  });
  const [testPhone, setTestPhone] = useState("");
  const [guideOpen, setGuideOpen] = useState(true);
  useEffect(() => {
    if (!wa.data) return;
    setForm((f) => ({
      phone_number_id: String(wa.data.phone_number_id || f.phone_number_id || ""),
      waba_id: String(wa.data.waba_id || f.waba_id || ""),
      access_token: f.access_token,
      enabled: Boolean(wa.data.enabled),
      fee_reminder_template: String(wa.data.fee_reminder_template || f.fee_reminder_template || "fee_reminder"),
    }));
  }, [wa.data]);
  const save = useMutation({
    mutationFn: () => institute.campus.saveWhatsapp(form),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "whatsapp"] });
      toast.success("WhatsApp Cloud saved.");
      setForm((f) => ({ ...f, access_token: "" }));
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const test = useMutation({
    mutationFn: () => institute.campus.whatsappTest({ to_phone: testPhone, template_name: "hello_world" }),
    onSuccess: () => toast.success("Test send accepted."),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const ready =
    Boolean(wa.data?.phone_number_id) &&
    Boolean(wa.data?.waba_id) &&
    Boolean(wa.data?.access_token_configured);

  return (
    <div className="space-y-6">
      <InstSettingsPanel
        title="Setup guide — WhatsApp Cloud"
        actions={
          <Button type="button" size="sm" variant="ghost" onClick={() => setGuideOpen((v) => !v)}>
            {guideOpen ? "Hide" : "Show"}
          </Button>
        }
      >
        <p className="mb-3 text-sm text-slate-600">
          Fee reminders and campus WhatsApp messages use Meta’s{" "}
          <strong className="font-medium text-slate-800">WhatsApp Cloud API</strong> (not the consumer WhatsApp app).
          You need a Meta Business account, a WhatsApp Business Account (WABA), and a phone number registered on Cloud API.
        </p>
        {guideOpen ? (
          <ol className="space-y-3 text-sm text-slate-700">
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">1. Open Meta for Developers</p>
              <p className="mt-1 text-slate-600">
                Sign in with a Meta Business admin account, then start from{" "}
                <a
                  href="https://developers.facebook.com/docs/whatsapp/cloud-api/get-started"
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-sky-700 hover:underline"
                >
                  WhatsApp Cloud API get started
                </a>{" "}
                or create an app at{" "}
                <a
                  href="https://developers.facebook.com/apps/"
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-sky-700 hover:underline"
                >
                  developers.facebook.com/apps
                </a>
                .
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">2. Create / select a Meta app with WhatsApp</p>
              <p className="mt-1 text-slate-600">
                Add the <span className="font-medium">WhatsApp</span> product to your app and link it to your Meta Business Portfolio.
                Complete business verification if Meta asks — required for production messaging in India.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">3. Add a phone number to WhatsApp Cloud</p>
              <p className="mt-1 text-slate-600">
                In the app’s WhatsApp → API Setup, add or select a phone number. Copy the{" "}
                <span className="font-medium">Phone number ID</span> (numeric) shown next to the number — that is not the +91 mobile itself.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">4. Copy WABA ID</p>
              <p className="mt-1 text-slate-600">
                On the same API Setup page (or Business Settings → WhatsApp Accounts), copy the{" "}
                <span className="font-medium">WhatsApp Business Account ID (WABA ID)</span>.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">5. Create a permanent access token</p>
              <p className="mt-1 text-slate-600">
                Temporary tokens from API Setup expire quickly. Prefer a{" "}
                <span className="font-medium">System User</span> token in Meta Business Settings with WhatsApp permissions{" "}
                <span className="font-mono text-xs">whatsapp_business_messaging</span> and{" "}
                <span className="font-mono text-xs">whatsapp_business_management</span>. Paste that token below.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">6. Approve message templates</p>
              <p className="mt-1 text-slate-600">
                Outside the 24-hour customer-care window you must use approved templates (e.g. fee reminders). Create templates in WhatsApp Manager and wait for Meta approval. The test below uses Meta’s sample{" "}
                <span className="font-mono text-xs">hello_world</span> template when available on your WABA.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">7. Save, enable, and test</p>
              <p className="mt-1 text-slate-600">
                Fill Phone number ID, WABA ID, and Access token → turn Enabled on → Save → send a test to an E.164 number such as{" "}
                <span className="font-mono text-xs">+9198XXXXXXXX</span>.
              </p>
            </li>
          </ol>
        ) : null}
        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <Badge tone={ready ? "green" : "amber"}>{ready ? "Credentials saved" : "Credentials incomplete"}</Badge>
          <a
            href="https://business.facebook.com/latest/whatsapp_manager/"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-sky-700 hover:underline"
          >
            WhatsApp Manager
          </a>
          <a
            href="https://developers.facebook.com/docs/whatsapp/cloud-api/get-started"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-sky-700 hover:underline"
          >
            Cloud API docs
          </a>
        </div>
      </InstSettingsPanel>

      <InstSettingsPanel
        title="WhatsApp Cloud"
        actions={<Badge tone={wa.data?.enabled ? "green" : "amber"}>{wa.data?.enabled ? "Enabled" : "Off"}</Badge>}
      >
        <p className="mb-4 text-sm text-slate-600">Meta Cloud API credentials for fee reminders and campus messaging.</p>
        {wa.isLoading ? (
          <Spinner />
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            <TextInput
              label="Phone number ID"
              value={form.phone_number_id}
              onChange={(v) => setForm((f) => ({ ...f, phone_number_id: v }))}
              hint="From WhatsApp → API Setup (numeric ID)"
            />
            <TextInput
              label="WABA ID"
              value={form.waba_id}
              onChange={(v) => setForm((f) => ({ ...f, waba_id: v }))}
              hint="WhatsApp Business Account ID"
            />
            <TextInput
              label="Access token"
              type="password"
              value={form.access_token}
              onChange={(v) => setForm((f) => ({ ...f, access_token: v }))}
              configured={Boolean(wa.data?.access_token_configured)}
              configuredMessage="Token saved"
              hint="Prefer a permanent System User token"
            />
            <Toggle
              label="Enabled"
              checked={form.enabled}
              onChange={(v) => setForm((f) => ({ ...f, enabled: v }))}
              hint="When on, campus can send Cloud API messages"
            />
            <div className="md:col-span-2">
              <TextInput
                label="Fee reminder template name"
                value={form.fee_reminder_template}
                onChange={(v) => setForm((f) => ({ ...f, fee_reminder_template: v }))}
                hint="Approved Meta template for automated fee reminders (default: fee_reminder)"
              />
            </div>
            <Button onClick={() => save.mutate()} disabled={save.isPending} loading={save.isPending}>
              Save
            </Button>
          </div>
        )}
      </InstSettingsPanel>

      <InstSettingsPanel title="Test send">
        <p className="mb-3 text-sm text-slate-600">
          Sends Meta’s <span className="font-mono text-xs">hello_world</span> template when it exists on your WABA. Use E.164 format.
        </p>
        <TextInput
          label="To phone (E.164)"
          value={testPhone}
          onChange={setTestPhone}
          placeholder="+919876543210"
          hint="Include country code, e.g. +91…"
        />
        <Button className="mt-3" onClick={() => test.mutate()} disabled={test.isPending || !testPhone} loading={test.isPending}>
          Send hello_world
        </Button>
      </InstSettingsPanel>
    </div>
  );
}

export function CampusPaymentsSettingsPanel() {
  const toast = useToast();
  const qc = useQueryClient();
  const pay = useQuery({ queryKey: ["institute", "campus", "payments-byok"], queryFn: () => institute.campus.paymentsByok() });
  const [form, setForm] = useState({ key_id: "", key_secret: "", webhook_secret: "", enabled: false });
  const [guideOpen, setGuideOpen] = useState(true);
  useEffect(() => {
    if (!pay.data) return;
    setForm((f) => ({
      key_id: String(pay.data.key_id || f.key_id || ""),
      key_secret: f.key_secret,
      webhook_secret: f.webhook_secret,
      enabled: Boolean(pay.data.enabled),
    }));
  }, [pay.data]);
  const save = useMutation({
    mutationFn: () => institute.campus.savePaymentsByok(form),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "payments-byok"] });
      toast.success("Campus payment gateway saved.");
      setForm((f) => ({ ...f, key_secret: "", webhook_secret: "" }));
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const webhookUrl = String(pay.data?.webhook_url || "");
  const ready = Boolean(pay.data?.key_id) && Boolean(pay.data?.key_secret_configured);

  return (
    <div className="space-y-6">
      <InstSettingsPanel
        title="Setup guide — Razorpay (BYOK)"
        actions={
          <Button type="button" size="sm" variant="ghost" onClick={() => setGuideOpen((v) => !v)}>
            {guideOpen ? "Hide" : "Show"}
          </Button>
        }
      >
        <p className="mb-3 text-sm text-slate-600">
          Campus fee collection uses <strong className="font-medium text-slate-800">your institute’s Razorpay account</strong> (bring your own keys).
          Money settles to your Razorpay bank account; refunds and disputes stay your responsibility.
        </p>
        {guideOpen ? (
          <ol className="space-y-3 text-sm text-slate-700">
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">1. Create / open a Razorpay account</p>
              <p className="mt-1 text-slate-600">
                Sign up or log in at{" "}
                <a
                  href="https://dashboard.razorpay.com/"
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-sky-700 hover:underline"
                >
                  dashboard.razorpay.com
                </a>
                . Complete KYC (business / institute documents) so live payments can be activated in India.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">2. Generate API keys</p>
              <p className="mt-1 text-slate-600">
                Go to <span className="font-medium">Account & Settings → API Keys</span> (or Developers → API Keys). Create a key pair and copy{" "}
                <span className="font-medium">Key ID</span> and <span className="font-medium">Key Secret</span>.
                Use <span className="font-medium">Test</span> keys while trying the flow; switch to <span className="font-medium">Live</span> keys for real student fees.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">3. Paste keys below and enable</p>
              <p className="mt-1 text-slate-600">
                Enter Key ID and Key Secret, turn <span className="font-medium">Enabled</span> on, then Save gateway.
                Leave secret fields blank later if they already show “Secret saved”.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">4. Add a webhook in Razorpay</p>
              <p className="mt-1 text-slate-600">
                In Razorpay → <span className="font-medium">Account & Settings → Webhooks</span>, add an endpoint using the Webhook URL shown after enable.
                Subscribe at least to payment success / failure events (e.g.{" "}
                <span className="font-mono text-xs">payment.captured</span>,{" "}
                <span className="font-mono text-xs">payment.failed</span>, order paid if you use orders).
              </p>
              {webhookUrl ? (
                <p className="mt-2 break-all rounded-md bg-white px-2 py-1.5 font-mono text-xs text-slate-800 ring-1 ring-slate-200">
                  {webhookUrl}
                </p>
              ) : (
                <p className="mt-2 text-xs text-slate-500">Webhook URL appears here after you enable and save once.</p>
              )}
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">5. Copy the webhook secret</p>
              <p className="mt-1 text-slate-600">
                When Razorpay creates the webhook, it shows a <span className="font-medium">Webhook secret</span>. Paste it below so payment callbacks can be verified.
                Save gateway again after adding the secret.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">6. Collect a test fee</p>
              <p className="mt-1 text-slate-600">
                Create a student fee / pay link from Payments, complete a test checkout with Razorpay test cards, and confirm the fee status updates.
                Then switch to Live keys for production.
              </p>
            </li>
          </ol>
        ) : null}
        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <Badge tone={ready ? "green" : "amber"}>{ready ? "Keys saved" : "Keys incomplete"}</Badge>
          <a
            href="https://dashboard.razorpay.com/app/keys"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-sky-700 hover:underline"
          >
            Razorpay API keys
          </a>
          <a
            href="https://dashboard.razorpay.com/app/webhooks"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-sky-700 hover:underline"
          >
            Webhooks
          </a>
          <a
            href="https://razorpay.com/docs/payments/"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-sky-700 hover:underline"
          >
            Docs
          </a>
        </div>
      </InstSettingsPanel>

      <InstSettingsPanel
        title="Payments (Razorpay BYOK)"
        actions={<Badge tone={pay.data?.enabled ? "green" : "amber"}>{pay.data?.enabled ? "Enabled" : "Off"}</Badge>}
      >
        <p className="mb-4 text-sm text-slate-600">
          Institute Razorpay keys for campus fee collection. Refunds remain institute responsibility.
        </p>
        {pay.isLoading ? (
          <Spinner />
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            <TextInput
              label="Key ID"
              value={form.key_id}
              onChange={(v) => setForm((p) => ({ ...p, key_id: v }))}
              hint="Starts with rzp_test_ or rzp_live_"
              placeholder="rzp_live_…"
            />
            <TextInput
              label="Key secret"
              type="password"
              value={form.key_secret}
              onChange={(v) => setForm((p) => ({ ...p, key_secret: v }))}
              configured={Boolean(pay.data?.key_secret_configured)}
              configuredMessage="Secret saved"
              hint="Leave blank to keep the saved secret"
            />
            <TextInput
              label="Webhook secret"
              type="password"
              value={form.webhook_secret}
              onChange={(v) => setForm((p) => ({ ...p, webhook_secret: v }))}
              configured={Boolean(pay.data?.webhook_secret_configured)}
              configuredMessage="Webhook secret saved"
              hint="From Razorpay webhook settings"
            />
            <Toggle
              label="Enabled"
              checked={form.enabled}
              onChange={(v) => setForm((p) => ({ ...p, enabled: v }))}
              hint="When on, campus fees can use this Razorpay account"
            />
            <div className="md:col-span-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
              <p className="text-xs font-medium text-slate-700">Webhook URL</p>
              <p className="mt-0.5 break-all font-mono text-xs text-slate-600">
                {webhookUrl || "Saved after first enable — then paste this into Razorpay Webhooks"}
              </p>
            </div>
            <Button onClick={() => save.mutate()} disabled={save.isPending} loading={save.isPending}>
              Save gateway
            </Button>
          </div>
        )}
      </InstSettingsPanel>
    </div>
  );
}

export function CampusOpenAiSettingsPanel() {
  const toast = useToast();
  const qc = useQueryClient();
  const ai = useQuery({ queryKey: ["institute", "campus", "ai-keys"], queryFn: () => institute.campus.aiKeys() });
  const [form, setForm] = useState({
    enabled: true,
    api_key: "",
    base_url: "https://api.openai.com/v1",
    model: "gpt-4o-mini",
    clear_key: false,
  });
  const [guideOpen, setGuideOpen] = useState(true);
  useEffect(() => {
    if (!ai.data) return;
    setForm((f) => ({
      ...f,
      enabled: ai.data.enabled !== false,
      base_url: String(ai.data.base_url || f.base_url || "https://api.openai.com/v1"),
      model: String(ai.data.model || f.model || "gpt-4o-mini"),
    }));
  }, [ai.data]);
  const save = useMutation({
    mutationFn: () =>
      institute.campus.saveAiKeys({
        enabled: form.enabled,
        base_url: form.base_url,
        model: form.model,
        ...(form.clear_key ? { clear_key: true } : form.api_key ? { api_key: form.api_key } : {}),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "ai-keys"] });
      toast.success("OpenAI settings saved.");
      setForm((f) => ({ ...f, api_key: "", clear_key: false }));
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const ready = Boolean(ai.data?.api_key_configured) && ai.data?.enabled !== false;

  return (
    <div className="space-y-6">
      <InstSettingsPanel
        title="Setup guide — OpenAI (campus BYOK)"
        actions={
          <Button type="button" size="sm" variant="ghost" onClick={() => setGuideOpen((v) => !v)}>
            {guideOpen ? "Hide" : "Show"}
          </Button>
        }
      >
        <p className="mb-3 text-sm text-slate-600">
          Social Studio AI drafts, AI site copy, and other campus AI tools use{" "}
          <strong className="font-medium text-slate-800">only this institute key</strong> — never ApplyXAI’s shared platform key.
          Billing for tokens is on your OpenAI (or compatible) account.
        </p>
        {guideOpen ? (
          <ol className="space-y-3 text-sm text-slate-700">
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">1. Create an OpenAI account</p>
              <p className="mt-1 text-slate-600">
                Sign up or log in at{" "}
                <a
                  href="https://platform.openai.com/"
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-sky-700 hover:underline"
                >
                  platform.openai.com
                </a>
                . Add a payment method under Billing so API calls are not blocked.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">2. Create an API key</p>
              <p className="mt-1 text-slate-600">
                Open{" "}
                <a
                  href="https://platform.openai.com/api-keys"
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-sky-700 hover:underline"
                >
                  API keys
                </a>
                , create a secret key for this campus, and copy it once (it starts with <span className="font-mono text-xs">sk-</span>).
                Store it safely — OpenAI will not show the full key again.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">3. Paste the key below</p>
              <p className="mt-1 text-slate-600">
                Keep <span className="font-medium">Enabled</span> on, paste the API key, leave Base URL as{" "}
                <span className="font-mono text-xs">https://api.openai.com/v1</span> unless you use a compatible proxy, and pick a model
                (default <span className="font-mono text-xs">gpt-4o-mini</span> is a good low-cost choice for drafts).
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">4. Save and try a campus AI feature</p>
              <p className="mt-1 text-slate-600">
                Click Save, then try <span className="font-medium">Social Studio → AI-guided post</span> or{" "}
                <span className="font-medium">CMS → AI site</span>. If you see “Add your OpenAI key”, refresh settings and confirm the badge shows Key configured.
              </p>
            </li>
            <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
              <p className="font-medium text-slate-900">5. Optional: Azure / compatible endpoint</p>
              <p className="mt-1 text-slate-600">
                If you use Azure OpenAI or another OpenAI-compatible gateway, set Base URL to that endpoint and use the model name your provider expects.
                The key must still be yours — campus AI never falls back to the platform key.
              </p>
            </li>
          </ol>
        ) : null}
        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <Badge tone={ready ? "green" : "amber"}>{ready ? "Key configured" : "Key not set"}</Badge>
          <a
            href="https://platform.openai.com/api-keys"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-sky-700 hover:underline"
          >
            Create API key
          </a>
          <a
            href="https://platform.openai.com/settings/organization/billing"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-sky-700 hover:underline"
          >
            Billing
          </a>
          <a
            href="https://platform.openai.com/docs/models"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-sky-700 hover:underline"
          >
            Models
          </a>
        </div>
      </InstSettingsPanel>

      <InstSettingsPanel
        title="OpenAI"
        actions={
          <Badge tone={ready ? "green" : "amber"}>
            {ready ? "Key configured" : "Not set"}
          </Badge>
        }
      >
        <p className="mb-4 text-sm text-slate-600">
          Campus AI features (Social Studio drafts, AI site) use only this institute key — never the platform shared key.
        </p>
        {ai.isLoading ? (
          <Spinner />
        ) : ai.error ? (
          <Alert kind="error">{errorMessage(ai.error)}</Alert>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            <Toggle
              label="Enabled"
              checked={form.enabled}
              onChange={(v) => setForm((f) => ({ ...f, enabled: v }))}
              hint="Off disables all campus AI that needs this key"
            />
            <TextInput
              label="API key"
              type="password"
              value={form.api_key}
              onChange={(v) => setForm((f) => ({ ...f, api_key: v, clear_key: false }))}
              configured={Boolean(ai.data?.api_key_configured)}
              configuredMessage="Key saved"
              hint="Leave blank to keep the saved key"
            />
            <TextInput
              label="Base URL"
              value={form.base_url}
              onChange={(v) => setForm((f) => ({ ...f, base_url: v }))}
              hint="Default: https://api.openai.com/v1"
            />
            <TextInput
              label="Model"
              value={form.model}
              onChange={(v) => setForm((f) => ({ ...f, model: v }))}
              hint="e.g. gpt-4o-mini, gpt-4o"
            />
            <div className="flex flex-wrap gap-2 md:col-span-2">
              <Button onClick={() => save.mutate()} disabled={save.isPending} loading={save.isPending}>
                Save
              </Button>
              {ai.data?.api_key_configured ? (
                <Button
                  variant="secondary"
                  onClick={() =>
                    institute.campus
                      .saveAiKeys({ enabled: form.enabled, base_url: form.base_url, model: form.model, clear_key: true })
                      .then(() => {
                        void qc.invalidateQueries({ queryKey: ["institute", "campus", "ai-keys"] });
                        toast.success("OpenAI key cleared.");
                      })
                      .catch((e) => toast.error(errorMessage(e)))
                  }
                  disabled={save.isPending}
                >
                  Clear key
                </Button>
              ) : null}
            </div>
          </div>
        )}
      </InstSettingsPanel>
    </div>
  );
}

const AI_SITE_TONES = [
  { id: "", label: "Default" },
  { id: "professional", label: "Professional" },
  { id: "friendly", label: "Friendly" },
  { id: "ambitious", label: "Ambitious" },
  { id: "local", label: "Local / community" },
] as const;

const AI_SITE_THEMES = ["ocean", "forest", "sunset", "slate", "ink"] as const;

type AiSiteFields = {
  site_seo_title: string;
  site_headline: string;
  site_tagline: string;
  frontend_theme: string;
};

const emptyAiSiteFields = (): AiSiteFields => ({
  site_seo_title: "",
  site_headline: "",
  site_tagline: "",
  frontend_theme: "ocean",
});

function SiteCopyPreview({ fields, label }: { fields: AiSiteFields; label: string }) {
  return (
    <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-2 text-lg font-semibold text-slate-900">{fields.site_headline || "—"}</p>
      <p className="mt-1 text-sm text-slate-600">{fields.site_tagline || "No tagline yet."}</p>
      <p className="mt-3 text-xs text-slate-500">
        SEO: {fields.site_seo_title || "—"} · Theme: {fields.frontend_theme || "ocean"}
      </p>
    </div>
  );
}

export function CampusAiSiteSettingsPanel() {
  const toast = useToast();
  const qc = useQueryClient();
  const status = useQuery({ queryKey: ["institute", "campus", "ai-site"], queryFn: () => institute.campus.aiSiteStatus() });
  const aiKeys = useQuery({ queryKey: ["institute", "campus", "ai-keys"], queryFn: () => institute.campus.aiKeys() });
  const aiReady = Boolean(aiKeys.data?.api_key_configured && aiKeys.data?.enabled !== false);

  const [brief, setBrief] = useState("");
  const [tone, setTone] = useState("");
  const [draft, setDraft] = useState<AiSiteFields>(emptyAiSiteFields());
  const [hasDraft, setHasDraft] = useState(false);

  useEffect(() => {
    if (!status.data?.current || hasDraft) return;
    setDraft({
      site_seo_title: status.data.current.site_seo_title || "",
      site_headline: status.data.current.site_headline || "",
      site_tagline: status.data.current.site_tagline || "",
      frontend_theme: status.data.current.frontend_theme || "ocean",
    });
  }, [status.data, hasDraft]);

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["institute", "campus", "ai-site"] });
    void qc.invalidateQueries({ queryKey: ["institute", "profile"] });
  };

  const generate = useMutation({
    mutationFn: () => institute.campus.aiSite({ brief, tone, apply: false }),
    onSuccess: (data) => {
      const d = data.draft || {};
      setDraft({
        site_seo_title: String(d.site_seo_title || ""),
        site_headline: String(d.site_headline || ""),
        site_tagline: String(d.site_tagline || ""),
        frontend_theme: String(d.frontend_theme || "ocean"),
      });
      setHasDraft(true);
      toast.success("Draft ready — review and apply.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const apply = useMutation({
    mutationFn: () =>
      institute.campus.aiSiteApply({
        fields: draft,
        brief: brief || "Manual edit",
        source: hasDraft ? "ai" : "manual",
      }),
    onSuccess: () => {
      invalidate();
      setHasDraft(false);
      toast.success("Homepage copy applied.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const restore = useMutation({
    mutationFn: (id: string) => institute.campus.aiSiteRestore(id),
    onSuccess: (data) => {
      invalidate();
      if (data.applied) {
        setDraft({
          site_seo_title: String(data.applied.site_seo_title || ""),
          site_headline: String(data.applied.site_headline || ""),
          site_tagline: String(data.applied.site_tagline || ""),
          frontend_theme: String(data.applied.frontend_theme || "ocean"),
        });
      }
      setHasDraft(false);
      toast.success("Restored from history.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const current = status.data?.current;
  const history = status.data?.history || [];

  return (
    <div className="space-y-6">
      <InstSettingsPanel title="AI site">
        <p className="mb-4 text-sm text-slate-600">
          Generate homepage SEO title, headline, tagline, and theme. Preview first, edit if needed, then apply. Uses your institute OpenAI key.
        </p>
        {!aiReady ? (
          <Alert kind="warning">
            Add an OpenAI key in Settings → OpenAI before generating. You can still edit and apply copy manually.
          </Alert>
        ) : null}

        {status.isLoading ? <Spinner /> : null}
        {current ? (
          <div className="mb-4">
            <SiteCopyPreview
              label="Live now"
              fields={{
                site_seo_title: current.site_seo_title,
                site_headline: current.site_headline,
                site_tagline: current.site_tagline,
                frontend_theme: current.frontend_theme,
              }}
            />
          </div>
        ) : null}

        <TextArea
          label="Brief"
          value={brief}
          onChange={setBrief}
          hint="Describe your institute, courses, city, and what students should feel."
        />
        <div className="mt-3">
          <p className="mb-2 text-sm font-medium text-slate-700">Tone</p>
          <div className="flex flex-wrap gap-2">
            {AI_SITE_TONES.map((t) => (
              <Button key={t.id || "default"} size="sm" variant={tone === t.id ? "primary" : "secondary"} onClick={() => setTone(t.id)}>
                {t.label}
              </Button>
            ))}
          </div>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button onClick={() => generate.mutate()} disabled={generate.isPending || !brief.trim() || !aiReady} loading={generate.isPending}>
            Generate draft
          </Button>
        </div>
      </InstSettingsPanel>

      <InstSettingsPanel title="Edit & apply">
        <div className="grid gap-3 md:grid-cols-2">
          <TextInput label="Headline" value={draft.site_headline} onChange={(v) => { setDraft((d) => ({ ...d, site_headline: v })); setHasDraft(true); }} />
          <TextInput label="SEO title" value={draft.site_seo_title} onChange={(v) => { setDraft((d) => ({ ...d, site_seo_title: v })); setHasDraft(true); }} />
          <TextArea label="Tagline" value={draft.site_tagline} onChange={(v) => { setDraft((d) => ({ ...d, site_tagline: v })); setHasDraft(true); }} />
          <div>
            <p className="mb-2 text-sm font-medium text-slate-700">Theme</p>
            <div className="flex flex-wrap gap-2">
              {AI_SITE_THEMES.map((th) => (
                <Button
                  key={th}
                  size="sm"
                  variant={draft.frontend_theme === th ? "primary" : "secondary"}
                  onClick={() => {
                    setDraft((d) => ({ ...d, frontend_theme: th }));
                    setHasDraft(true);
                  }}
                >
                  {th}
                </Button>
              ))}
            </div>
          </div>
        </div>
        <div className="mt-4">
          <SiteCopyPreview label="Draft preview" fields={draft} />
        </div>
        <Button
          className="mt-4"
          onClick={() => apply.mutate()}
          disabled={apply.isPending || !draft.site_headline.trim()}
          loading={apply.isPending}
        >
          Apply to site
        </Button>
      </InstSettingsPanel>

      <InstSettingsPanel title="History">
        {history.length === 0 ? (
          <p className="text-sm text-slate-500">No generations yet. Applied versions will appear here so you can restore them.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {history.map((h) => {
              const applied = (h.applied || {}) as Partial<AiSiteFields>;
              const when = h.created_at ? new Date(h.created_at).toLocaleString() : "";
              return (
                <li key={h.id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-900">{applied.site_headline || "Untitled"}</p>
                    <p className="mt-0.5 line-clamp-2 text-sm text-slate-600">{applied.site_tagline || h.brief}</p>
                    <p className="mt-1 text-xs text-slate-500">
                      {when}
                      {h.source ? ` · ${h.source}` : ""}
                      {h.brief ? ` · “${h.brief.slice(0, 80)}${h.brief.length > 80 ? "…" : ""}”` : ""}
                    </p>
                  </div>
                  <Button size="sm" variant="secondary" onClick={() => restore.mutate(h.id)} disabled={restore.isPending}>
                    Restore
                  </Button>
                </li>
              );
            })}
          </ul>
        )}
      </InstSettingsPanel>
    </div>
  );
}
