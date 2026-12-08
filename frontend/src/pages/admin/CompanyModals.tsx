import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { TextInput } from "../../components/form";
import { Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Button } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { admin } from "../../services/endpoints";

export function CompanyEditModal({
  company,
  onClose,
  onSaved,
}: {
  company: string | null;
  onClose: () => void;
  onSaved?: (name: string) => void;
}) {
  const client = useQueryClient();
  const toast = useToast();
  const detail = useQuery({
    queryKey: ["admin", "company", company],
    queryFn: () => admin.company(company!),
    enabled: company !== null,
  });
  const [form, setForm] = useState({ company_name: "", website: "", location: "", industry: "", about: "" });
  useEffect(() => {
    const d = detail.data;
    if (company && d) {
      setForm({
        company_name: d.company || company,
        website: d.website ?? "",
        location: d.location || d.locations?.[0] || "",
        industry: d.industry ?? "",
        about: d.about ?? "",
      });
    }
  }, [company, detail.data]);
  const set = (k: keyof typeof form) => (v: string) => setForm((f) => ({ ...f, [k]: v }));
  const save = useMutation({
    mutationFn: () => admin.editCompany(company!, form),
    onSuccess: (saved) => {
      toast.success("Company saved.");
      void client.invalidateQueries({ queryKey: ["admin"] });
      onSaved?.(saved.company || form.company_name);
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Modal
      open={company !== null}
      onClose={onClose}
      title="Edit company"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button loading={save.isPending} disabled={!form.company_name.trim()} onClick={() => save.mutate()}>
            Save
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <TextInput label="Name" value={form.company_name} onChange={set("company_name")} />
        <TextInput label="Website" value={form.website} onChange={set("website")} placeholder="https://company.com" />
        <TextInput label="Location" value={form.location} onChange={set("location")} />
        <TextInput label="Industry" value={form.industry} onChange={set("industry")} />
        <TextInput label="About" value={form.about} onChange={set("about")} />
      </div>
    </Modal>
  );
}

export function CompanyMergeModal({
  company,
  onClose,
  onMerged,
}: {
  company: string | null;
  onClose: () => void;
  onMerged?: (kept: string) => void;
}) {
  const client = useQueryClient();
  const toast = useToast();
  const [target, setTarget] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const merge = useMutation({
    mutationFn: () => admin.mergeCompanies({ source: company!, target: target.trim() }),
    onSuccess: (r) => {
      toast.success(`Merged. ${r.jobs_moved} job(s) and ${r.search_filters_updated} search filter(s) now use "${r.company}".`);
      void client.invalidateQueries({ queryKey: ["admin"] });
      setTarget("");
      setConfirmed(false);
      onMerged?.(r.company);
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Modal
      open={company !== null}
      onClose={onClose}
      title="Merge company"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            variant="danger"
            loading={merge.isPending}
            disabled={!target.trim() || !confirmed}
            onClick={() => merge.mutate()}
          >
            Merge
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <p className="text-sm text-slate-600">
          Every job and saved search filter named <strong>{company}</strong> moves to the company you type below, and this
          entry is removed.
        </p>
        <TextInput label="Keep this company name" value={target} onChange={setTarget} placeholder="Exactly as it should read" />
        <label className="flex items-start gap-2 text-sm text-slate-700">
          <input type="checkbox" className="mt-1" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
          <span>I understand this cannot be undone.</span>
        </label>
      </div>
    </Modal>
  );
}
