import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { TextArea, TextInput } from "../../components/form";
import { Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Button, Spinner, cx } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { admin } from "../../services/endpoints";
import type { CompanyIntelligence } from "../../types";

type EditSection = "profile" | "basic" | "locations" | "careers" | "ats" | "social";

function listToText(value: unknown): string {
  if (Array.isArray(value)) return value.map(String).filter(Boolean).join(", ");
  return value == null ? "" : String(value);
}

function textToList(value: string): string[] {
  return value.split(",").map((p) => p.trim()).filter(Boolean);
}

function boolToSelect(value: boolean | null | undefined): string {
  if (value === true) return "yes";
  if (value === false) return "no";
  return "";
}

function selectToBool(value: string): boolean | null {
  if (value === "yes") return true;
  if (value === "no") return false;
  return null;
}

function EditSectionHeading({ children }: { children: ReactNode }) {
  return <h3 className="text-sm font-semibold text-slate-900">{children}</h3>;
}

function BoolSelect({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  const id = label.replace(/\W+/g, "-").toLowerCase();
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-slate-700">{label}</label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="block w-full rounded-lg border-0 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-inset focus:ring-brand-600"
      >
        <option value="">Unknown</option>
        <option value="yes">Yes</option>
        <option value="no">No</option>
      </select>
    </div>
  );
}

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
  const [section, setSection] = useState<EditSection>("profile");
  const [form, setForm] = useState({
    company_name: "",
    website: "",
    location: "",
    industry: "",
    about: "",
    logo_url: "",
    registered_name: "",
    brand_name: "",
    description: "",
    sub_industry: "",
    company_type: "",
    founded_year: "",
    headquarters: "",
    employee_count_range: "",
    parent_company: "",
    subsidiaries: "",
    operating_status: "",
    cin_registration_number: "",
    stock_symbol: "",
    headquarters_address: "",
    corporate_office: "",
    branch_offices: "",
    country: "",
    state: "",
    city: "",
    pin_zip: "",
    google_maps_url: "",
    place_id: "",
    phone: "",
    street_address: "",
    opening_hours: "",
    google_rating: "",
    google_review_count: "",
    glassdoor_rating: "",
    glassdoor_review_count: "",
    development_centres: "",
    global_delivery_centres: "",
    remote_working_locations: "",
    hiring_locations: "",
    careers_page_url: "",
    job_search_page_url: "",
    current_vacancies_note: "",
    job_categories: "",
    hiring_departments: "",
    experience_levels: "",
    fresher_hiring: "",
    experienced_hiring: "",
    internship_opportunities: "",
    graduate_programmes: "",
    campus_recruitment: "",
    walk_in_interviews: "",
    apprenticeships: "",
    remote_jobs: "",
    hybrid_jobs: "",
    contract_employment: "",
    recruitment_process: "",
    typical_interview_rounds: "",
    recruitment_faqs_url: "",
    public_recruitment_contact: "",
    employee_referral_programme: "",
    ats_provider_name: "",
    ats_portal_url: "",
    job_listing_url_pattern: "",
    application_url_pattern: "",
    registration_page_url: "",
    login_page_url: "",
    candidate_account_required: "",
    guest_application_supported: "",
    email_verification_required: "",
    mobile_otp_required: "",
    captcha_present: "",
    mfa_requirements: "",
    resume_upload_formats: "",
    cover_letter_required: "",
    mandatory_application_fields: "",
    candidate_profile_requirements: "",
    screening_questionnaire: "",
    application_status_tracking: "",
    automation_permission_status: "",
    last_portal_verification_date: "",
    linkedin: "",
    facebook: "",
    twitter: "",
    instagram: "",
    youtube: "",
    github: "",
    glassdoor: "",
  });

  useEffect(() => {
    const d = detail.data;
    if (!company || !d) return;
    const intel = d.intelligence;
    const basic = intel?.basic;
    const locs = intel?.locations;
    const careers = intel?.careers;
    const ats = intel?.ats;
    const social = intel?.social;
    setSection("profile");
    setForm({
      company_name: d.company || company,
      website: d.website || basic?.website || "",
      location: d.location || d.locations?.[0] || locs?.city || "",
      industry: d.industry || basic?.industry || "",
      about: d.about || basic?.description || "",
      logo_url: d.logo_url || basic?.logo_url || "",
      registered_name: basic?.registered_name || "",
      brand_name: basic?.brand_name || "",
      description: basic?.description || d.about || "",
      sub_industry: basic?.sub_industry || "",
      company_type: basic?.company_type || "",
      founded_year: basic?.founded_year != null ? String(basic.founded_year) : "",
      headquarters: basic?.headquarters || "",
      employee_count_range: basic?.employee_count_range || "",
      parent_company: basic?.parent_company || "",
      subsidiaries: listToText(basic?.subsidiaries),
      operating_status: basic?.operating_status || "",
      cin_registration_number: basic?.cin_registration_number || "",
      stock_symbol: basic?.stock_symbol || "",
      headquarters_address: locs?.headquarters_address || "",
      corporate_office: locs?.corporate_office || "",
      branch_offices: listToText(locs?.branch_offices),
      country: locs?.country || "",
      state: locs?.state || "",
      city: locs?.city || "",
      pin_zip: locs?.pin_zip || "",
      google_maps_url: locs?.google_maps_url || "",
      place_id: locs?.place_id || "",
      phone: locs?.phone || "",
      street_address: locs?.street_address || "",
      opening_hours: locs?.opening_hours || "",
      google_rating: intel?.reputation?.google_rating || "",
      google_review_count: intel?.reputation?.google_review_count || "",
      glassdoor_rating: intel?.reputation?.glassdoor_rating || "",
      glassdoor_review_count: intel?.reputation?.glassdoor_review_count || "",
      development_centres: listToText(locs?.development_centres),
      global_delivery_centres: listToText(locs?.global_delivery_centres),
      remote_working_locations: listToText(locs?.remote_working_locations),
      hiring_locations: listToText(locs?.hiring_locations),
      careers_page_url: careers?.careers_page_url || "",
      job_search_page_url: careers?.job_search_page_url || "",
      current_vacancies_note: careers?.current_vacancies_note || "",
      job_categories: listToText(careers?.job_categories),
      hiring_departments: listToText(careers?.hiring_departments),
      experience_levels: listToText(careers?.experience_levels),
      fresher_hiring: boolToSelect(careers?.fresher_hiring),
      experienced_hiring: boolToSelect(careers?.experienced_hiring),
      internship_opportunities: boolToSelect(careers?.internship_opportunities),
      graduate_programmes: boolToSelect(careers?.graduate_programmes),
      campus_recruitment: boolToSelect(careers?.campus_recruitment),
      walk_in_interviews: boolToSelect(careers?.walk_in_interviews),
      apprenticeships: boolToSelect(careers?.apprenticeships),
      remote_jobs: boolToSelect(careers?.remote_jobs),
      hybrid_jobs: boolToSelect(careers?.hybrid_jobs),
      contract_employment: boolToSelect(careers?.contract_employment),
      recruitment_process: careers?.recruitment_process || "",
      typical_interview_rounds: careers?.typical_interview_rounds || "",
      recruitment_faqs_url: careers?.recruitment_faqs_url || "",
      public_recruitment_contact: careers?.public_recruitment_contact || "",
      employee_referral_programme: boolToSelect(careers?.employee_referral_programme),
      ats_provider_name: ats?.provider_name || "",
      ats_portal_url: ats?.portal_url || "",
      job_listing_url_pattern: ats?.job_listing_url_pattern || "",
      application_url_pattern: ats?.application_url_pattern || "",
      registration_page_url: ats?.registration_page_url || "",
      login_page_url: ats?.login_page_url || "",
      candidate_account_required: boolToSelect(ats?.candidate_account_required),
      guest_application_supported: boolToSelect(ats?.guest_application_supported),
      email_verification_required: boolToSelect(ats?.email_verification_required),
      mobile_otp_required: boolToSelect(ats?.mobile_otp_required),
      captcha_present: boolToSelect(ats?.captcha_present),
      mfa_requirements: ats?.mfa_requirements || "",
      resume_upload_formats: listToText(ats?.resume_upload_formats),
      cover_letter_required: boolToSelect(ats?.cover_letter_required),
      mandatory_application_fields: listToText(ats?.mandatory_application_fields),
      candidate_profile_requirements: listToText(ats?.candidate_profile_requirements),
      screening_questionnaire: boolToSelect(ats?.screening_questionnaire),
      application_status_tracking: boolToSelect(ats?.application_status_tracking),
      automation_permission_status: ats?.automation_permission_status || "",
      last_portal_verification_date: ats?.last_portal_verification_date || "",
      linkedin: social?.linkedin || "",
      facebook: social?.facebook || "",
      twitter: social?.twitter || "",
      instagram: social?.instagram || "",
      youtube: social?.youtube || "",
      github: social?.github || "",
      glassdoor: social?.glassdoor || "",
    });
  }, [company, detail.data]);

  const set = (k: keyof typeof form) => (v: string) => setForm((f) => ({ ...f, [k]: v }));

  const save = useMutation({
    mutationFn: () => {
      const founded = form.founded_year.trim() ? Number.parseInt(form.founded_year, 10) : null;
      const intelligence: CompanyIntelligence = {
        basic: {
          registered_name: form.registered_name.trim(),
          brand_name: form.brand_name.trim(),
          logo_url: form.logo_url.trim(),
          website: form.website.trim(),
          description: form.description.trim() || form.about.trim(),
          industry: form.industry.trim(),
          sub_industry: form.sub_industry.trim(),
          company_type: form.company_type.trim(),
          founded_year: Number.isFinite(founded) ? founded : null,
          headquarters: form.headquarters.trim(),
          employee_count_range: form.employee_count_range.trim(),
          parent_company: form.parent_company.trim(),
          subsidiaries: textToList(form.subsidiaries),
          operating_status: form.operating_status.trim(),
          cin_registration_number: form.cin_registration_number.trim(),
          stock_symbol: form.stock_symbol.trim(),
        },
        locations: {
          headquarters_address: form.headquarters_address.trim(),
          corporate_office: form.corporate_office.trim(),
          branch_offices: textToList(form.branch_offices),
          country: form.country.trim(),
          state: form.state.trim(),
          city: form.city.trim(),
          pin_zip: form.pin_zip.trim(),
          google_maps_url: form.google_maps_url.trim(),
          place_id: form.place_id.trim(),
          phone: form.phone.trim(),
          street_address: form.street_address.trim(),
          opening_hours: form.opening_hours.trim(),
          development_centres: textToList(form.development_centres),
          global_delivery_centres: textToList(form.global_delivery_centres),
          remote_working_locations: textToList(form.remote_working_locations),
          hiring_locations: textToList(form.hiring_locations),
        },
        reputation: {
          google_rating: form.google_rating.trim(),
          google_review_count: form.google_review_count.trim(),
          glassdoor_rating: form.glassdoor_rating.trim(),
          glassdoor_review_count: form.glassdoor_review_count.trim(),
          google_price_level: detail.data?.intelligence?.reputation?.google_price_level || "",
          maps_scraped_at: detail.data?.intelligence?.reputation?.maps_scraped_at || "",
        },
        careers: {
          careers_page_url: form.careers_page_url.trim(),
          job_search_page_url: form.job_search_page_url.trim(),
          current_vacancies_note: form.current_vacancies_note.trim(),
          job_categories: textToList(form.job_categories),
          hiring_departments: textToList(form.hiring_departments),
          experience_levels: textToList(form.experience_levels),
          fresher_hiring: selectToBool(form.fresher_hiring),
          experienced_hiring: selectToBool(form.experienced_hiring),
          internship_opportunities: selectToBool(form.internship_opportunities),
          graduate_programmes: selectToBool(form.graduate_programmes),
          campus_recruitment: selectToBool(form.campus_recruitment),
          walk_in_interviews: selectToBool(form.walk_in_interviews),
          apprenticeships: selectToBool(form.apprenticeships),
          remote_jobs: selectToBool(form.remote_jobs),
          hybrid_jobs: selectToBool(form.hybrid_jobs),
          contract_employment: selectToBool(form.contract_employment),
          recruitment_process: form.recruitment_process.trim(),
          typical_interview_rounds: form.typical_interview_rounds.trim(),
          recruitment_faqs_url: form.recruitment_faqs_url.trim(),
          public_recruitment_contact: form.public_recruitment_contact.trim(),
          employee_referral_programme: selectToBool(form.employee_referral_programme),
        },
        ats: {
          provider_name: form.ats_provider_name.trim(),
          portal_url: form.ats_portal_url.trim(),
          job_listing_url_pattern: form.job_listing_url_pattern.trim(),
          application_url_pattern: form.application_url_pattern.trim(),
          registration_page_url: form.registration_page_url.trim(),
          login_page_url: form.login_page_url.trim(),
          candidate_account_required: selectToBool(form.candidate_account_required),
          guest_application_supported: selectToBool(form.guest_application_supported),
          email_verification_required: selectToBool(form.email_verification_required),
          mobile_otp_required: selectToBool(form.mobile_otp_required),
          captcha_present: selectToBool(form.captcha_present),
          mfa_requirements: form.mfa_requirements.trim(),
          resume_upload_formats: textToList(form.resume_upload_formats),
          cover_letter_required: selectToBool(form.cover_letter_required),
          mandatory_application_fields: textToList(form.mandatory_application_fields),
          candidate_profile_requirements: textToList(form.candidate_profile_requirements),
          screening_questionnaire: selectToBool(form.screening_questionnaire),
          application_status_tracking: selectToBool(form.application_status_tracking),
          automation_permission_status: form.automation_permission_status.trim(),
          last_portal_verification_date: form.last_portal_verification_date.trim(),
        },
        social: {
          linkedin: form.linkedin.trim(),
          facebook: form.facebook.trim(),
          twitter: form.twitter.trim(),
          instagram: form.instagram.trim(),
          youtube: form.youtube.trim(),
          github: form.github.trim(),
          glassdoor: form.glassdoor.trim(),
        },
        collected_at: detail.data?.intelligence?.collected_at ?? null,
      };
      return admin.editCompany(company!, {
        company_name: form.company_name.trim(),
        website: form.website.trim(),
        location: form.location.trim(),
        industry: form.industry.trim(),
        about: form.about.trim() || form.description.trim(),
        logo_url: form.logo_url.trim(),
        intelligence,
      });
    },
    onSuccess: (saved) => {
      toast.success("Company information saved.");
      void client.invalidateQueries({ queryKey: ["admin"] });
      onSaved?.(saved.company || form.company_name);
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const tabs: { id: EditSection; label: string }[] = [
    { id: "profile", label: "Profile" },
    { id: "basic", label: "Basic" },
    { id: "locations", label: "Locations" },
    { id: "careers", label: "Careers" },
    { id: "ats", label: "ATS" },
    { id: "social", label: "Social" },
  ];

  return (
    <Modal
      open={company !== null}
      onClose={onClose}
      title="Edit company information"
      size="xl"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button loading={save.isPending} disabled={!form.company_name.trim() || save.isPending} onClick={() => save.mutate()}>
            Save all
          </Button>
        </>
      }
    >
      {detail.isLoading ? (
        <Spinner />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-1.5 border-b border-slate-100 pb-3">
            {tabs.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setSection(t.id)}
                className={cx(
                  "rounded-md px-2.5 py-1 text-xs font-medium ring-1 ring-inset transition-colors",
                  section === t.id
                    ? "bg-slate-900 text-white ring-slate-900"
                    : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50",
                )}
              >
                {t.label}
              </button>
            ))}
          </div>

          {section === "profile" ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <EditSectionHeading>Directory profile</EditSectionHeading>
              <div className="sm:col-span-2 grid gap-3 sm:grid-cols-2">
                <TextInput label="Company name" value={form.company_name} onChange={set("company_name")} />
                <TextInput label="Website" value={form.website} onChange={set("website")} placeholder="https://company.com" />
                <TextInput label="Location" value={form.location} onChange={set("location")} />
                <TextInput label="Industry" value={form.industry} onChange={set("industry")} />
                <TextInput label="Logo URL" value={form.logo_url} onChange={set("logo_url")} placeholder="https://…" className="sm:col-span-2" />
                <div className="sm:col-span-2">
                  <TextArea label="About" value={form.about} onChange={set("about")} rows={4} />
                </div>
              </div>
            </div>
          ) : null}

          {section === "basic" ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2"><EditSectionHeading>Basic information</EditSectionHeading></div>
              <TextInput label="Registered company name" value={form.registered_name} onChange={set("registered_name")} />
              <TextInput label="Brand / trading name" value={form.brand_name} onChange={set("brand_name")} />
              <TextInput label="Sub-industry" value={form.sub_industry} onChange={set("sub_industry")} />
              <TextInput label="Company type" value={form.company_type} onChange={set("company_type")} />
              <TextInput label="Founded year" value={form.founded_year} onChange={set("founded_year")} inputMode="numeric" />
              <TextInput label="Headquarters" value={form.headquarters} onChange={set("headquarters")} />
              <TextInput label="Employee count / size range" value={form.employee_count_range} onChange={set("employee_count_range")} />
              <TextInput label="Parent company" value={form.parent_company} onChange={set("parent_company")} />
              <TextInput label="Subsidiaries (comma-separated)" value={form.subsidiaries} onChange={set("subsidiaries")} className="sm:col-span-2" />
              <TextInput label="Operating status" value={form.operating_status} onChange={set("operating_status")} />
              <TextInput label="CIN / registration number" value={form.cin_registration_number} onChange={set("cin_registration_number")} />
              <TextInput label="Stock symbol" value={form.stock_symbol} onChange={set("stock_symbol")} />
              <div className="sm:col-span-2">
                <TextArea label="Company description" value={form.description} onChange={set("description")} rows={3} />
              </div>
            </div>
          ) : null}

          {section === "locations" ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2"><EditSectionHeading>Locations</EditSectionHeading></div>
              <TextInput label="Headquarters address" value={form.headquarters_address} onChange={set("headquarters_address")} className="sm:col-span-2" />
              <TextInput label="Corporate office" value={form.corporate_office} onChange={set("corporate_office")} className="sm:col-span-2" />
              <TextInput label="Country" value={form.country} onChange={set("country")} />
              <TextInput label="State" value={form.state} onChange={set("state")} />
              <TextInput label="City" value={form.city} onChange={set("city")} />
              <TextInput label="PIN / ZIP" value={form.pin_zip} onChange={set("pin_zip")} />
              <TextInput label="Google Maps URL" value={form.google_maps_url} onChange={set("google_maps_url")} className="sm:col-span-2" />
              <TextInput label="Place ID" value={form.place_id} onChange={set("place_id")} />
              <TextInput label="Phone" value={form.phone} onChange={set("phone")} />
              <TextInput label="Street address" value={form.street_address} onChange={set("street_address")} className="sm:col-span-2" />
              <TextInput label="Opening hours" value={form.opening_hours} onChange={set("opening_hours")} className="sm:col-span-2" />
              <TextInput label="Google rating" value={form.google_rating} onChange={set("google_rating")} />
              <TextInput label="Google review count" value={form.google_review_count} onChange={set("google_review_count")} />
              <TextInput label="Glassdoor rating" value={form.glassdoor_rating} onChange={set("glassdoor_rating")} />
              <TextInput label="Glassdoor review count" value={form.glassdoor_review_count} onChange={set("glassdoor_review_count")} />
              <TextInput label="Branch offices (comma-separated)" value={form.branch_offices} onChange={set("branch_offices")} className="sm:col-span-2" />
              <TextInput label="Development centres" value={form.development_centres} onChange={set("development_centres")} className="sm:col-span-2" />
              <TextInput label="Global delivery centres" value={form.global_delivery_centres} onChange={set("global_delivery_centres")} className="sm:col-span-2" />
              <TextInput label="Remote working locations" value={form.remote_working_locations} onChange={set("remote_working_locations")} className="sm:col-span-2" />
              <TextInput label="Hiring locations" value={form.hiring_locations} onChange={set("hiring_locations")} className="sm:col-span-2" />
            </div>
          ) : null}

          {section === "careers" ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2"><EditSectionHeading>Careers & recruitment</EditSectionHeading></div>
              <TextInput label="Careers page URL" value={form.careers_page_url} onChange={set("careers_page_url")} className="sm:col-span-2" />
              <TextInput label="Job search page URL" value={form.job_search_page_url} onChange={set("job_search_page_url")} className="sm:col-span-2" />
              <TextInput label="Current vacancies note" value={form.current_vacancies_note} onChange={set("current_vacancies_note")} className="sm:col-span-2" />
              <TextInput label="Job categories" value={form.job_categories} onChange={set("job_categories")} />
              <TextInput label="Hiring departments" value={form.hiring_departments} onChange={set("hiring_departments")} />
              <TextInput label="Experience levels" value={form.experience_levels} onChange={set("experience_levels")} className="sm:col-span-2" />
              <BoolSelect label="Fresher hiring" value={form.fresher_hiring} onChange={set("fresher_hiring")} />
              <BoolSelect label="Experienced hiring" value={form.experienced_hiring} onChange={set("experienced_hiring")} />
              <BoolSelect label="Internships" value={form.internship_opportunities} onChange={set("internship_opportunities")} />
              <BoolSelect label="Graduate programmes" value={form.graduate_programmes} onChange={set("graduate_programmes")} />
              <BoolSelect label="Campus recruitment" value={form.campus_recruitment} onChange={set("campus_recruitment")} />
              <BoolSelect label="Walk-in interviews" value={form.walk_in_interviews} onChange={set("walk_in_interviews")} />
              <BoolSelect label="Apprenticeships" value={form.apprenticeships} onChange={set("apprenticeships")} />
              <BoolSelect label="Remote jobs" value={form.remote_jobs} onChange={set("remote_jobs")} />
              <BoolSelect label="Hybrid jobs" value={form.hybrid_jobs} onChange={set("hybrid_jobs")} />
              <BoolSelect label="Contract employment" value={form.contract_employment} onChange={set("contract_employment")} />
              <BoolSelect label="Employee referral programme" value={form.employee_referral_programme} onChange={set("employee_referral_programme")} />
              <TextInput label="Recruitment FAQs URL" value={form.recruitment_faqs_url} onChange={set("recruitment_faqs_url")} />
              <TextInput label="Public recruitment contact" value={form.public_recruitment_contact} onChange={set("public_recruitment_contact")} className="sm:col-span-2" />
              <div className="sm:col-span-2">
                <TextArea label="Recruitment process" value={form.recruitment_process} onChange={set("recruitment_process")} rows={3} />
              </div>
              <TextInput label="Typical interview rounds" value={form.typical_interview_rounds} onChange={set("typical_interview_rounds")} className="sm:col-span-2" />
            </div>
          ) : null}

          {section === "ats" ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2"><EditSectionHeading>ATS & application portal</EditSectionHeading></div>
              <TextInput label="ATS provider" value={form.ats_provider_name} onChange={set("ats_provider_name")} />
              <TextInput label="Automation permission status" value={form.automation_permission_status} onChange={set("automation_permission_status")} />
              <TextInput label="ATS portal URL" value={form.ats_portal_url} onChange={set("ats_portal_url")} className="sm:col-span-2" />
              <TextInput label="Job listing URL pattern" value={form.job_listing_url_pattern} onChange={set("job_listing_url_pattern")} className="sm:col-span-2" />
              <TextInput label="Application URL pattern" value={form.application_url_pattern} onChange={set("application_url_pattern")} className="sm:col-span-2" />
              <TextInput label="Registration page URL" value={form.registration_page_url} onChange={set("registration_page_url")} className="sm:col-span-2" />
              <TextInput label="Login page URL" value={form.login_page_url} onChange={set("login_page_url")} className="sm:col-span-2" />
              <BoolSelect label="Candidate account required" value={form.candidate_account_required} onChange={set("candidate_account_required")} />
              <BoolSelect label="Guest application supported" value={form.guest_application_supported} onChange={set("guest_application_supported")} />
              <BoolSelect label="Email verification required" value={form.email_verification_required} onChange={set("email_verification_required")} />
              <BoolSelect label="Mobile OTP required" value={form.mobile_otp_required} onChange={set("mobile_otp_required")} />
              <BoolSelect label="CAPTCHA present" value={form.captcha_present} onChange={set("captcha_present")} />
              <BoolSelect label="Cover letter required" value={form.cover_letter_required} onChange={set("cover_letter_required")} />
              <BoolSelect label="Screening questionnaire" value={form.screening_questionnaire} onChange={set("screening_questionnaire")} />
              <BoolSelect label="Application status tracking" value={form.application_status_tracking} onChange={set("application_status_tracking")} />
              <TextInput label="MFA requirements" value={form.mfa_requirements} onChange={set("mfa_requirements")} />
              <TextInput label="Last portal verification date" value={form.last_portal_verification_date} onChange={set("last_portal_verification_date")} />
              <TextInput label="Resume upload formats" value={form.resume_upload_formats} onChange={set("resume_upload_formats")} className="sm:col-span-2" />
              <TextInput label="Mandatory application fields" value={form.mandatory_application_fields} onChange={set("mandatory_application_fields")} className="sm:col-span-2" />
              <TextInput label="Candidate profile requirements" value={form.candidate_profile_requirements} onChange={set("candidate_profile_requirements")} className="sm:col-span-2" />
            </div>
          ) : null}

          {section === "social" ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2"><EditSectionHeading>Social media</EditSectionHeading></div>
              <TextInput label="LinkedIn" value={form.linkedin} onChange={set("linkedin")} placeholder="https://linkedin.com/company/…" />
              <TextInput label="Facebook" value={form.facebook} onChange={set("facebook")} />
              <TextInput label="X / Twitter" value={form.twitter} onChange={set("twitter")} />
              <TextInput label="Instagram" value={form.instagram} onChange={set("instagram")} />
              <TextInput label="YouTube" value={form.youtube} onChange={set("youtube")} />
              <TextInput label="GitHub" value={form.github} onChange={set("github")} />
              <TextInput label="Glassdoor" value={form.glassdoor} onChange={set("glassdoor")} placeholder="https://www.glassdoor.com/Overview/…" />
            </div>
          ) : null}
        </div>
      )}
    </Modal>
  );
}

export function CompanyProfilingModal({
  company,
  initialName,
  initialWebsite,
  onClose,
  onReady,
}: {
  company: string | null;
  initialName: string;
  initialWebsite: string;
  onClose: () => void;
  onReady: (savedName: string, website: string) => void;
}) {
  const client = useQueryClient();
  const toast = useToast();
  const [form, setForm] = useState({ company_name: initialName, website: initialWebsite });
  useEffect(() => {
    if (company) setForm({ company_name: initialName || company, website: initialWebsite || "" });
  }, [company, initialName, initialWebsite]);

  const websiteOk = /^https?:\/\/.+/i.test(form.website.trim());
  const nameOk = Boolean(form.company_name.trim());
  const detail = useQuery({
    queryKey: ["admin", "company", company],
    queryFn: () => admin.company(company!),
    enabled: company !== null,
  });
  const saveAndStart = useMutation({
    mutationFn: async () => {
      const d = detail.data;
      const website = form.website.trim();
      const companyName = form.company_name.trim();
      const saved = await admin.editCompany(company!, {
        company_name: companyName,
        website,
        location: d?.location || "",
        industry: d?.industry || "",
        about: d?.about || "",
      });
      return { saved, website, companyName };
    },
    onSuccess: ({ saved, website, companyName }) => {
      toast.success("Details saved — starting profiling.");
      void client.invalidateQueries({ queryKey: ["admin"] });
      onReady(saved.company || companyName, website);
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <Modal
      open={company !== null}
      onClose={onClose}
      title="Before profiling"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            loading={saveAndStart.isPending || detail.isLoading}
            disabled={!nameOk || !websiteOk || saveAndStart.isPending}
            onClick={() => saveAndStart.mutate()}
          >
            Save & start profiling
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <p className="text-sm text-slate-600">
          Company profiling crawls the company website and public web pages. Name and website are required.
        </p>
        <TextInput label="Company name" value={form.company_name} onChange={(v) => setForm((f) => ({ ...f, company_name: v }))} />
        <TextInput
          label="Website"
          value={form.website}
          onChange={(v) => setForm((f) => ({ ...f, website: v }))}
          placeholder="https://company.com"
        />
        {form.website.trim() && !websiteOk ? (
          <p className="text-xs text-red-600">Website must start with http:// or https://</p>
        ) : null}
      </div>
    </Modal>
  );
}

/** Map requested hours to the crawl bands the backend supports. */
export function crawlHoursToTier(hours: number): "hot" | "normal" | "quiet" | "paused" {
  if (!Number.isFinite(hours) || hours <= 0) return "paused";
  if (hours <= 6) return "hot";
  if (hours <= 72) return "normal";
  return "quiet";
}

export function CompanyApproveCrawlModal({
  open,
  companyName,
  initialHours = 24,
  loading,
  onClose,
  onConfirm,
}: {
  open: boolean;
  companyName: string;
  initialHours?: number;
  loading?: boolean;
  onClose: () => void;
  onConfirm: (hours: number) => void;
}) {
  const [hours, setHours] = useState(String(initialHours));
  useEffect(() => {
    if (open) setHours(String(initialHours));
  }, [open, initialHours]);
  const parsed = Number.parseInt(hours, 10);
  const valid = Number.isFinite(parsed) && parsed > 0 && parsed <= 24 * 30;
  const presets = [
    { hours: 3, label: "3 hours" },
    { hours: 24, label: "24 hours" },
    { hours: 168, label: "7 days" },
  ] as const;

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Approve & enable crawl"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={loading}>
            Cancel
          </Button>
          <Button
            loading={loading}
            disabled={!valid || loading}
            onClick={() => onConfirm(parsed)}
          >
            Approve &amp; enable crawl
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          Approve <strong>{companyName}</strong> as a company career source, then schedule how often we search for new jobs.
        </p>
        <div>
          <label htmlFor="company-crawl-hours" className="mb-1 block text-sm font-medium text-slate-700">
            Search for jobs every
          </label>
          <div className="flex items-center gap-2">
            <input
              id="company-crawl-hours"
              type="number"
              min={1}
              max={720}
              step={1}
              inputMode="numeric"
              value={hours}
              onChange={(e) => setHours(e.target.value)}
              className="w-24 rounded-lg border-0 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-inset focus:ring-brand-600"
            />
            <span className="text-sm text-slate-600">hours</span>
          </div>
          {!valid ? (
            <p className="mt-1 text-xs text-red-600">Enter a whole number of hours between 1 and 720.</p>
          ) : null}
        </div>
        <div className="flex flex-wrap gap-1.5">
          {presets.map((p) => (
            <button
              key={p.hours}
              type="button"
              className="rounded-md px-2 py-1 text-xs font-medium text-slate-600 ring-1 ring-inset ring-slate-300 hover:bg-slate-50"
              onClick={() => setHours(String(p.hours))}
            >
              {p.label}
            </button>
          ))}
        </div>
        <p className="text-xs text-slate-500">
          Schedule uses crawl bands: ≤6h → every 3 hours, ≤72h → every 24 hours, otherwise every 7 days.
        </p>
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
