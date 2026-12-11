# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: workforce_closure.spec.ts >> MP-S5 workforce browser acceptance >> 01 STANDARD candidate journey + workforce page
- Location: e2e\workforce_closure.spec.ts:48:3

# Error details

```
Error: expect(page).toHaveURL(expected) failed

Expected pattern: /\/app/
Received string:  "http://127.0.0.1:15173/onboarding"
Timeout: 20000ms

Call log:
  - Expect "toHaveURL" with timeout 20000ms
    6 × locator resolved to <html lang="en">…</html>
      - unexpected value "http://127.0.0.1:15173/login"
    36 × locator resolved to <html lang="en">…</html>
       - unexpected value "http://127.0.0.1:15173/onboarding"

```

```yaml
- banner:
  - link "ApplyXAI":
    - /url: /onboarding
- main:
  - list "Setup progress":
    - listitem:
      - button "Resume"
    - listitem:
      - button "Your profile" [disabled]
    - listitem:
      - button "Job preferences" [disabled]
    - listitem:
      - button "Application answers" [disabled]
  - heading "Resume" [level=1]
  - paragraph: Step 1 of 4 · Upload your resume first — we use it to pre-fill your profile and cover letter.
  - heading "Resume style" [level=2]
  - paragraph: Choose a layout for tailored exports and styled copies. Your default is saved to your profile.
  - listbox "Resume style":
    - option "Classic Single column with underlined section rules. Underlined sections":
      - paragraph: Classic
      - paragraph: Single column with underlined section rules.
      - paragraph: Underlined sections
    - option "Modern Left accent bar on each section heading. Accent bar In use" [selected]:
      - paragraph: Modern
      - paragraph: Left accent bar on each section heading.
      - paragraph: Accent bar
      - paragraph: In use
    - option "Minimal Airy spacing with light dividers. Airy dividers":
      - paragraph: Minimal
      - paragraph: Airy spacing with light dividers.
      - paragraph: Airy dividers
    - option "Professional Centered name and section titles. Centered header":
      - paragraph: Professional
      - paragraph: Centered name and section titles.
      - paragraph: Centered header
    - option "Compact Dense single-column blocks for one page. Dense blocks":
      - paragraph: Compact
      - paragraph: Dense single-column blocks for one page.
      - paragraph: Dense blocks
    - option "Elegant Centered name with italic section titles. Centered elegant":
      - paragraph: Elegant
      - paragraph: Centered name with italic section titles.
      - paragraph: Centered elegant
    - option "Bold Banner name strip and caps section labels. Name banner":
      - paragraph: Bold
      - paragraph: Banner name strip and caps section labels.
      - paragraph: Name banner
    - option "Tech Skills highlighted in a shaded panel. Skills panel":
      - paragraph: Tech
      - paragraph: Skills highlighted in a shaded panel.
      - paragraph: Skills panel
    - option "Creative Accent stripe along the left margin. Side stripe":
      - paragraph: Creative
      - paragraph: Accent stripe along the left margin.
      - paragraph: Side stripe
    - 'option "Executive Split header: name left, contact right. Split header"':
      - paragraph: Executive
      - paragraph: "Split header: name left, contact right."
      - paragraph: Split header
  - paragraph: 0 of 1 new resume this month · PDF or DOCX, up to 5 MB · scanned PDFs use OCR
  - button "Upload resume"
  - status:
    - text: Upload your resume first (PDF or DOCX). Scanned PDFs are read with
    - strong: OCR
    - text: so photos and image-only CVs still fill your profile, experience, education, and application answers.
  - paragraph: No resumes yet
  - text: Choose a PDF or DOCX file to continue setup.
  - button "Continue" [disabled]
```

# Test source

```ts
  1   | /**
  2   |  * MP-S5 acceptance-gate Playwright certification against synthetic identities.
  3   |  * Requires ephemeral or local Vite+API with seeded users and E2E_SYNTHETIC_READY=1.
  4   |  * Credentials stay in env — never written into evidence artifacts.
  5   |  */
  6   | import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
  7   | import fs from "node:fs";
  8   | import path from "node:path";
  9   | import { fileURLToPath } from "node:url";
  10  | import { loginAs, SYNTHETIC, expectRedirectToLogin } from "./helpers/synthetic";
  11  | 
  12  | const evidenceDir = path.resolve(
  13  |   path.dirname(fileURLToPath(import.meta.url)),
  14  |   "../../docs/mp-s5/evidence/browser",
  15  | );
  16  | const ready = Boolean(process.env.E2E_SYNTHETIC_READY);
  17  | 
  18  | async function csrfHeaders(page: Page): Promise<Record<string, string>> {
  19  |   const cookies = await page.context().cookies();
  20  |   const csrf = cookies.find((c) => /csrf/i.test(c.name));
  21  |   return csrf ? { "X-CSRF-Token": csrf.value } : {};
  22  | }
  23  | 
  24  | async function apiJson(page: Page, method: string, url: string, data?: unknown) {
  25  |   const headers = await csrfHeaders(page);
  26  |   const resp = await page.request.fetch(url, {
  27  |     method,
  28  |     headers: { "Content-Type": "application/json", ...headers },
  29  |     data: data === undefined ? undefined : JSON.stringify(data),
  30  |   });
  31  |   const body = await resp.json().catch(() => ({}));
  32  |   return { status: resp.status(), body };
  33  | }
  34  | 
  35  | test.describe("MP-S5 workforce browser acceptance", () => {
  36  |   test.beforeAll(() => {
  37  |     fs.mkdirSync(evidenceDir, { recursive: true });
  38  |   });
  39  | 
  40  |   test("20 auth: unauthenticated protected routes redirect to login", async ({ page }) => {
  41  |     await expectRedirectToLogin(page, "/app");
  42  |     await expectRedirectToLogin(page, "/app/workforce");
  43  |     await expectRedirectToLogin(page, "/admin/workforce");
  44  |     await expectRedirectToLogin(page, "/internal");
  45  |     await page.screenshot({ path: path.join(evidenceDir, "20_unauth_redirect.png"), fullPage: true });
  46  |   });
  47  | 
  48  |   test("01 STANDARD candidate journey + workforce page", async ({ page }) => {
  49  |     test.skip(!ready, "Seed synthetic identities and set E2E_SYNTHETIC_READY=1");
  50  |     await loginAs(page, SYNTHETIC.candidate2);
> 51  |     await expect(page).toHaveURL(/\/app/, { timeout: 20_000 });
      |                        ^ Error: expect(page).toHaveURL(expected) failed
  52  |     await page.goto("/app");
  53  |     await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible({ timeout: 15_000 });
  54  |     await page.goto("/app/jobs");
  55  |     await expect(page).toHaveURL(/\/app\/jobs/);
  56  |     await page.goto("/app/applications");
  57  |     await expect(page).toHaveURL(/\/app\/applications/);
  58  |     await page.goto("/app/workforce");
  59  |     await expect(page.getByText(/STANDARD|existing ApplyX/i).first()).toBeVisible({ timeout: 15_000 });
  60  |     await page.screenshot({ path: path.join(evidenceDir, "01_standard_journey.png"), fullPage: true });
  61  |   });
  62  | 
  63  |   test("02-04 Internal Agent HYBRID selection and WORKFORCE assignment", async ({ page }) => {
  64  |     test.skip(!ready, "Seed synthetic identities and set E2E_SYNTHETIC_READY=1");
  65  |     await loginAs(page, SYNTHETIC.agent);
  66  |     await expect(page).toHaveURL(/\/internal/, { timeout: 20_000 });
  67  |     await page.screenshot({ path: path.join(evidenceDir, "02_internal_agent_home.png"), fullPage: true });
  68  | 
  69  |     // Resolve assigned candidate id via API (same cookies as browser).
  70  |     const list = await apiJson(page, "GET", "/api/staff/candidates");
  71  |     expect(list.status).toBeLessThan(400);
  72  |     const items = list.body?.data?.items || list.body?.items || [];
  73  |     const cand = items.find((c: { email?: string }) => c.email === SYNTHETIC.candidate) || items[0];
  74  |     expect(cand?.id || cand?.user_id).toBeTruthy();
  75  |     const candidateId = String(cand.id || cand.user_id);
  76  | 
  77  |     await page.goto(`/internal/candidates/${candidateId}`);
  78  |     await page.screenshot({ path: path.join(evidenceDir, "02_candidate_detail.png"), fullPage: true });
  79  | 
  80  |     const hybrid = await apiJson(page, "POST", `/api/staff/candidates/${candidateId}/service-mode`, {
  81  |       operating_mode: "HYBRID",
  82  |       reason: "playwright hybrid assign",
  83  |       enabled_workers: ["career_analyst", "resume_specialist", "cover_letter_specialist"],
  84  |       workforce_eligible: true,
  85  |     });
  86  |     expect(hybrid.status).toBeLessThan(400);
  87  |     await page.screenshot({ path: path.join(evidenceDir, "03_hybrid_assigned.png"), fullPage: true });
  88  | 
  89  |     const workforce = await apiJson(page, "POST", `/api/staff/candidates/${candidateId}/service-mode`, {
  90  |       operating_mode: "WORKFORCE",
  91  |       reason: "playwright workforce assign",
  92  |       workforce_eligible: true,
  93  |     });
  94  |     expect(workforce.status).toBeLessThan(400);
  95  |     await page.screenshot({ path: path.join(evidenceDir, "04_workforce_assigned.png"), fullPage: true });
  96  |   });
  97  | 
  98  |   test("05-13 candidate objective, progress, approvals, documents, tracking", async ({ page }) => {
  99  |     test.skip(!ready, "Seed synthetic identities and set E2E_SYNTHETIC_READY=1");
  100 |     await loginAs(page, SYNTHETIC.candidate);
  101 |     await expect(page).toHaveURL(/\/app/, { timeout: 20_000 });
  102 | 
  103 |     // Grant consent then open workforce workspace
  104 |     await page.goto("/app/workforce");
  105 |     const grant = page.getByRole("button", { name: /grant consent/i });
  106 |     if (await grant.count()) {
  107 |       await grant.first().click();
  108 |     }
  109 |     await expect(page.locator("body")).toContainText(/WORKFORCE|HYBRID|consent|objective|Approval|Quality/i, {
  110 |       timeout: 20_000,
  111 |     });
  112 |     await page.screenshot({ path: path.join(evidenceDir, "05_workforce_workspace.png"), fullPage: true });
  113 | 
  114 |     const objective = page.getByLabel(/aiming for|objective|career/i);
  115 |     if (await objective.count()) {
  116 |       await objective.first().fill("Seeking Software Engineer roles via Playwright certification");
  117 |       await page.getByRole("button", { name: /career analyst|ask career/i }).click();
  118 |       await page.waitForTimeout(1500);
  119 |     } else {
  120 |       await apiJson(page, "POST", "/api/ai/goals", {
  121 |         text: "Seeking Software Engineer roles via Playwright certification",
  122 |       });
  123 |     }
  124 |     await page.screenshot({ path: path.join(evidenceDir, "06_career_objective.png"), fullPage: true });
  125 | 
  126 |     // Drive mock vertical if a workflow exists
  127 |     const overview = await apiJson(page, "GET", "/api/ai/workforce");
  128 |     const workflows = overview.body?.data?.workflows || overview.body?.workflows || [];
  129 |     if (workflows[0]?.id) {
  130 |       await apiJson(page, "POST", `/api/ai/workflows/${workflows[0].id}/run-mock-vertical`, {});
  131 |     }
  132 |     await page.reload();
  133 |     await page.screenshot({ path: path.join(evidenceDir, "07_worker_progress.png"), fullPage: true });
  134 | 
  135 |     const approvals = await apiJson(page, "GET", "/api/ai/approvals");
  136 |     await page.screenshot({ path: path.join(evidenceDir, "08_09_approvals_portal.png"), fullPage: true });
  137 |     const approvalItems = approvals.body?.data?.items || approvals.body?.items || [];
  138 |     for (const a of approvalItems.slice(0, 2)) {
  139 |       // Prefer task approve endpoint when waiting tasks exist
  140 |       void a;
  141 |     }
  142 |     const ov2 = await apiJson(page, "GET", "/api/ai/workforce");
  143 |     const waiting = (ov2.body?.data?.tasks || ov2.body?.tasks || []).filter(
  144 |       (t: { status: string }) => t.status === "WAITING_FOR_APPROVAL",
  145 |     );
  146 |     for (const t of waiting.slice(0, 3)) {
  147 |       await apiJson(page, "POST", `/api/ai/tasks/${t.id}/approve`, { approve: true });
  148 |     }
  149 |     await page.reload();
  150 |     await page.screenshot({ path: path.join(evidenceDir, "10_12_after_approvals.png"), fullPage: true });
  151 | 
```