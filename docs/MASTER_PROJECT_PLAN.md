# ApplyX AI — Master Project Plan

**Source:** ApplyX_AI_Master_Project_Plan_v1.docx (v1.0)
**Extracted:** auto-extract for repository traceability (formatting approximate).
**Status:** Working master plan — not release authorization.

### Owner scope correction (2026-12-08)

1. **MP-MON-12 Employer Contract Management is CLOSED — OUT OF SCOPE.** No employer contracts, placement success fees billed to employers, employer billing, or recruitment/RPO service agreements. Decision: [`monetization/OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md`](./monetization/OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md).
2. **MP-MON-03 Discounts and Promotions is CLOSED — OUT OF SCOPE.** No coupons, promotional campaigns, percentage/fixed discounts, referral discounts, festival offers, or promotional pricing engines. Fixed catalogue pricing remains. Decision: [`monetization/OD_MP_MON_03_DISCOUNTS_PROMOTIONS_OUT_OF_SCOPE.md`](./monetization/OD_MP_MON_03_DISCOUNTS_PROMOTIONS_OUT_OF_SCOPE.md).

Preserve employer/company information, job discovery, portal integration, candidate account creation, job matching, application tracking, AI workforce, GST, checkout/payment infrastructure, financial ledger, partner commissions/payouts, and candidate/institute/partner commercial functionality. VERSION unchanged.

---

APPLYX AI
Master Project Plan
Document type: Product, Technology, Operations and Delivery Master PlanVersion: 1.0Planning baseline: 7 November 2026Status: Working master plan - not a release authorizationProduct: Global Job Intelligence &amp; AI-Powered Career Management Platform with integrated Growth, Sales, Marketing, Monetization and Revenue Operations

## Document control
Item
Detail
Document owner
ApplyX AI Product / Program Sponsor - appointment required
Executive sponsor
To be named
Product owner
To be named
Engineering owner
To be named
Security / privacy owner
To be named
Finance owner
To be named
Current planning date
7 November 2026
Primary repository snapshot
socialapp branch, commit d2f6d08c10c18213483b24e3ab7d46775bfbffc0
Repository condition
105 dirty paths in the latest supplied snapshot; do not assume a clean working tree
Current Alembic head
0041
Current monetization release status
Phase 1 implementation complete, awaiting formal acceptance; Phase 2 NO-GO

## How to use this plan
This is the master program plan. It defines the intended product, boundaries, operating model, architecture, workstreams, sequencing, controls, and acceptance criteria. It is not permission to change production, run migrations, activate payment providers, start Phase 2 checkout implementation, or deploy features. Those actions require the specific approvals and phase gates defined here.
When a fact is not yet decided, it is marked OPEN or TO BE APPROVED. Do not silently convert a recommendation into an approved business rule. Where this plan describes a target architecture, first inspect and extend the current repository; do not rebuild existing capabilities or introduce duplicate services without a reviewed technical justification.

## 1. Executive summary
ApplyX AI is planned as a global job intelligence and career management platform. It should help candidates discover and evaluate jobs, understand employers, prepare application materials, manage applications and recruiter communications, prepare for interviews, evaluate offers, and manage career progress. The platform will combine AI assistance, human Internal Agents, structured workflows, job and company intelligence, communications, learning, assessments, interview support, placement management and post-placement success.
The product also includes an internal Growth and Revenue Operations platform. It will support lead generation, CRM, sales, telecalling, WhatsApp and email operations, digital marketing, social channels, creative production, customer conversion, partnerships, employer revenue, subscriptions, billing, revenue accounting, retention and analytics. These capabilities are internal operating functions; they do not create a third-party developer marketplace or an employer self-service portal.
The operating model is intentionally human-accountable and AI-assisted:
Each candidate is assigned one accountable human Internal Agent and one AI Career Manager.
The AI Career Manager coordinates candidate-specific specialist workers and shared functional worker pools.
Specialist workers have scoped tools, data access, model configuration, memory policy, quality targets, and auditable lifecycle states.
Human Internal Agents remain accountable for operational handling and escalations.
Candidates have visibility into their career journey and control over consent, sensitive data, integrations, applications and other decisions that legally or ethically require their authorization.
Super Admins centrally manage the internal AI workforce, permissions, departments, tools, model routing, quality and lifecycle.
The platform should be delivered as an extensible modular monolith using the existing application and shared data architecture. The implementation baseline described in prior planning is React/Vite/TypeScript, FastAPI/Python, SQLAlchemy/Alembic, PostgreSQL in production, SQLite for local development, Redis/Celery for asynchronous work, and an Electron/Python desktop worker. The exact repository reality must be verified before implementation.
Current delivery position: the monetization catalogue and staff RBAC foundation (Phase 1) is reported as implemented but not formally accepted. The latest supplied gate review is Phase 2 NO-GO. There is no generic orders / order_items implementation or /api/orders checkout flow. The repository is still dirty, documentation is not fully tracked, PostgreSQL migration evidence is missing, the SQLite migration chain currently fails before migration 0041, and the frontend test suite has one deterministic LoginPage accessibility-selector failure. The immediate plan is to close approvals, evidence, and source-control gates before any Phase 2 checkout coding.

## 2. Product vision, objectives and outcomes

### 2.1 Vision
Build one integrated operating platform that combines global job intelligence, AI-powered career execution, human career operations, candidate communication, training and assessment, and internal revenue operations *(employer talent-contract / RPO billing OUT OF SCOPE — MP-MON-12 CLOSED 2026-12-08)*.

### 2.2 Strategic objectives
Give candidates a single trusted view of jobs, companies, applications, communications, interviews, learning and career progress.
Improve job relevance and application quality through verified intelligence, explainable matching and candidate-approved personalization.
Reduce operational workload through coordinated AI workers while keeping humans accountable for exceptions and sensitive decisions.
Provide Super Admins with complete governance over internal users, AI workers, departments, workflows, permissions, quality, usage and costs.
Operate a scalable internal sales and marketing engine for candidate services, institutional relationships and training revenue *(employer talent-contract revenue OUT OF SCOPE — MP-MON-12 CLOSED 2026-12-08)*.
Create auditable monetization foundations for products, services, subscriptions, institution/partner contracts, orders, payments, fulfilment, entitlements and financial reporting *(not employer placement contracts)*.
Protect candidate privacy, ensure data isolation and enforce consent, authorization, audit and retention controls throughout the platform.

### 2.3 Success outcomes
The program should be measured by outcomes, not the number of AI agents or screens shipped. The following are proposed measurement categories; numeric targets must be set by Product and Operations after a reliable baseline exists.
Outcome
Example measures
Accountable owner
Candidate activation
onboarding completion, profile completeness, consent completion
Candidate Operations
Job intelligence quality
verified-job rate, duplicate rate, freshness, fraud detection precision/recall
Job Intelligence
Matching quality
relevance feedback, shortlist acceptance, interview conversion
Product / Matching
Application quality
tailored-document QA, candidate approval, successful submission, duplicate/uncertain submission rate
Application Operations
Career outcomes
interviews, offers, placements, retention and candidate satisfaction
Career Operations
Service quality
SLA attainment, support resolution, complaint and escalation rate
Operations
AI quality
task success, human override, correction rate, hallucination/unsupported-claim rate
AI Governance
Revenue
qualified leads, conversion, recurring revenue, service revenue *(employer contract revenue: OUT OF SCOPE as of 2026-12-08)*
Revenue Operations
Financial integrity
reconciliation completeness, duplicate payments, refund ageing, ledger balance
Finance
Trust and compliance
consent validity, access violations, privacy incidents, audit completeness
Security / Privacy

## 3. Product scope and boundaries

### 3.1 In scope
Candidate career platform
Candidate onboarding, identity, profile and career history.
Candidate 360-degree profile and controlled document repository.
Job discovery, aggregation, normalization, deduplication, verification and fraud signals.
Company and recruiter intelligence.
Job matching, saved jobs, recommendations and alerts.
Resume, cover letter and supporting-document intelligence; tailored versions with provenance and factuality checks.
Application tracking, submission orchestration, status reconciliation and candidate authorization.
Mail Manager for authorized recruiter/application mailbox workflows.
Recruiter relationship and communication history.
ApplyX Connect collaboration and candidate communication.
Training, learning plans, courses, assessments and testing integrated into the existing candidate experience.
Interview preparation, scheduling support, interview intelligence and feedback.
Offer evaluation and placement coordination.
Post-placement success, career transition and support.
Candidate-facing subscription and individual-service access, subject to approved catalogue and pricing.
Internal operating platform
Super Admin console for organization, departments, role governance, AI workforce, catalogue, pricing, workflow, compliance, analytics and configuration.
Internal Agent workspace for candidate portfolios, tasks, communication, reviews, approvals, CRM and escalations.
Internal candidate 360 management subject to staff authorization, assignment and purpose limitation.
Employer/recruiter/company/college/training institute records managed internally.
Lead generation, enrichment, qualification, CRM, sales pipeline and account management.
Telecalling, WhatsApp, email and campaign operations through approved integrations.
Social media, digital marketing, content and creative workflows.
Customer conversion, onboarding, support, retention and expansion.
~~Employer talent solutions, placement success fees, fixed contracts and managed recruitment/RPO operations.~~ **OUT OF SCOPE (2026-12-08 owner decision — MP-MON-12 CLOSED).** Employer/company records for candidate intelligence remain in scope.
Institutional per-student agreements and training revenue.
Subscription, billing, order, payment, fulfilment, tax, refund, entitlement and revenue operations.
Double-entry ledger, settlement, reconciliation and financial reporting as separately gated finance capabilities.

### 3.2 Out of scope / explicit exclusions
No third-party developer marketplace. New modules, worker types and integrations are governed by the user’s own Super Admin and authorized engineering team.
No employer self-service portal in the planned primary portal set. Employer and recruiter activity is managed by Super Admins and Internal Agents.
No new fourth primary training portal. Learning and training should be integrated into existing candidate experiences and compatible existing workspaces.
No automatic bypass of CAPTCHA, MFA, anti-bot controls, access controls, website terms or application restrictions.
No fabricated candidate credentials, employment history, skills, certifications, recruiter messages, testimonials or marketing claims.
No AI acceptance of job offers, employment contracts or binding commercial commitments on behalf of a candidate or the company.
No AI direct balance edits, arbitrary journal posting, self-approval or uncontrolled payouts.
No storing card PAN or CVV. Use hosted/tokenized payment provider flows and reviewed PCI scope.
No unapproved production prices, provider activation, tax assumptions, refund rules, commission policy or legal-entity assumptions.
No direct employer-contract business: no employer placement success fees, fixed talent contracts, employer billing schedules, or managed recruitment/RPO agreements (MP-MON-12 CLOSED — OUT OF SCOPE, 2026-12-08). Job discovery and employer information for candidates remain in scope.
No discounts/promotions engine: no coupon codes, promotional campaigns, percentage or fixed-value discounts, referral discounts, festival offers, or promotional pricing engines (MP-MON-03 CLOSED — OUT OF SCOPE, 2026-12-08). Catalogue uses fixed approved prices.

### 3.3 Existing workspaces to preserve
The main operating experiences are Super Admin, human Internal Agent and Candidate. Existing Institute and Partner workspaces are compatibility obligations and must be preserved additively. Routes, APIs, permissions, workflows and data used by those workspaces must not be removed or repurposed without an explicit migration plan and approval.

## 4. User groups, roles and portal model
User / role
Primary purpose
Key permissions and restrictions
Super Admin
Govern the platform and operating organization
Configure departments, roles, workers, pricing, products, policies, integrations and system controls; access is audited and separated from routine staff operations
Internal Agent
Human operator accountable for assigned candidate and operational work
Access only through active staff membership, assigned candidate scope, role permissions and purpose-specific authorization; cannot assume Super Admin permissions
Candidate
Manage and view their career journey
Primarily visibility and permission portal; controls applicable consent, sensitive data corrections, integration grants/revocation and application authorization
Institute staff
Manage institution-authorized workflows
Existing workspace and data scope preserved; no implicit access to candidate private records outside approved relationship and consent
Partner staff
Manage partner-authorized referral or channel workflows
Existing workspace preserved; access limited by partner assignment, contract and authorized data scope
Finance / compliance / support specialists
Perform approved specialist functions
Least privilege, separation of duties, audit trail and restricted data access
AI worker
Perform bounded tasks under a designated manager
No self-granted scopes, no self-approval, no direct unrestricted database access, no autonomous high-impact commitments

### 4.1 Internal Agent technical boundary
The human Internal Agent is a distinct employee role. It must not be conflated with Super Admin (is_admin), Institute staff, Partner staff or machine integrations.
Human employee UI: /internal/*.
Human employee APIs: /api/staff/*.
Existing machine/integration endpoints under /api/internal/* remain unchanged.
Staff membership should use a membership model (for example staff_members) rather than a lone boolean flag.
Candidate access requires active staff membership, permission, active candidate assignment and appropriate scope.
is_admin alone must not imply staff access.
Revocation should take effect on the next request and invalidate applicable cached authorization.
Separate production accounts for administrative and staff duties are recommended.

## 5. Operating model and department structure

### 5.1 Career platform - 25 departments
No.
Department
Primary responsibility
1
Candidate Onboarding &amp; Intelligence
Intake, identity checks, profile setup, consent and readiness
2
Candidate 360° Management
Unified candidate record, history, documents and operational context
3
AI Career Manager Workforce
Candidate AI Career Managers, specialist workers, task orchestration and reporting
4
Global Job Intelligence
Job sourcing, normalization, freshness, deduplication and indexing
5
Company Intelligence
Company profiles, employer research and organizational signals
6
Social Media Job Intelligence
Authorized social-channel job discovery and source attribution
7
Job Verification &amp; Fraud Detection
Authenticity checks, suspicious patterns, risk labels and human review
8
Job Matching &amp; Recommendation
Candidate-job fit, ranking, explanations and feedback loops
9
Resume &amp; Document Intelligence
Resume parsing, generation, tailoring, versioning and fact validation
10
Digital Presence &amp; Profile Enhancement
Professional profile quality and candidate-approved improvements
11
Application &amp; Submission Management
Application lifecycle, forms, approvals, submission and reconciliation
12
Mail &amp; Recruiter Communication
Mailbox integration, recruiter messages, drafts and follow-ups
13
Recruiter Relationship Intelligence
Recruiter records, relationship history, outreach context and next actions
14
ApplyX Connect
Candidate/internal messaging, channels, threads, tasks and collaboration
15
AI Training &amp; Learning Academy
Learning paths, course access, progress and training recommendations
16
Assessment &amp; Testing Centre
Skills assessments, testing workflows, scoring and verification
17
Interview Intelligence
Preparation, scheduling coordination, feedback and interview insights
18
Career Transition &amp; Promotion Intelligence
Career change, promotion and skill-gap guidance
19
Offer &amp; Placement Management
Offer workflow, candidate decision support and placement coordination
20
Career Success &amp; Post-Placement
Retention, onboarding follow-up and career outcome monitoring
21
Candidate Support &amp; Grievance
Support requests, complaints, resolution and escalation
22
AI Governance &amp; Quality Control
Worker evaluation, quality, safety, monitoring and incident review
23
Compliance, Privacy &amp; Security
Consent, access governance, retention, security and regulatory control
24
Business Intelligence &amp; Analytics
Candidate, product, operations and outcome analytics
25
Platform Operations &amp; Infrastructure
Reliability, deployment, observability, backups and platform support

### 5.2 Growth and Revenue Operations - 18 departments
No.
Department
Primary responsibility
1
Lead Generation &amp; Market Intelligence
Source, profile and prioritize prospective customers and accounts
2
Sales &amp; CRM Management
Pipeline, account ownership, opportunities, tasks and forecasting
3
Telecalling &amp; Voice Operations
Call workflows, follow-ups, dispositions, consent and QA
4
WhatsApp Marketing &amp; Conversation Management
Approved templates, consent-aware messaging and conversation operations
5
Email Marketing &amp; Automation
Segments, campaigns, suppression, automation and deliverability
6
Digital Marketing &amp; Advertising
Campaign planning, spend control, attribution and optimization
7
Social Media Management
Publishing, moderation, community engagement and channel performance
8
Community &amp; Reputation Management
Reviews, reputation, feedback and community support
9
Creative Studio &amp; Content Production
Brand-safe content, design, copy, video and asset approvals
10
Customer Conversion &amp; Success
Qualification, onboarding, activation and service adoption
11
Revenue Intelligence &amp; Business Analytics
Funnel, cohort, pipeline, unit economics and performance analysis
12
Marketing Operations &amp; Automation
Campaign workflows, integrations, data quality and automation governance
13
Product &amp; Monetization Management
Product catalogue, packaging, SKU lifecycle and pricing proposals
14
Subscription, Billing &amp; Payment Operations
Orders, subscriptions, invoices, payments and customer billing support
15
Partnership &amp; Channel Revenue
Partner contracts, referrals, attribution and commissions
16
Employer Intelligence (records only; commercial contracts OUT OF SCOPE)
Employer/company records for candidate intelligence *(MP-MON-12 talent contracts / placement / RPO billing: CLOSED — OUT OF SCOPE 2026-12-08)*
17
Revenue Accounting &amp; Financial Intelligence
Ledger, reconciliation, revenue recognition inputs and finance reporting
18
Customer Expansion &amp; Revenue Retention
Renewal, churn prevention, cross-sell, upsell and account health

### 5.3 Governance of departments
Departments are organizational and accountability boundaries; they do not require one separately deployed microservice each. Each department should have a human accountable owner, defined outcomes, access boundaries, workflow catalogue, AI worker roles where appropriate, service levels and an escalation path. Department creation and changes are controlled by Super Admin and approved through change management.

## 6. AI workforce and human accountability

### 6.1 Candidate-specific workforce
Each candidate is assigned:
One human Internal Agent accountable for human operations, judgment, review and escalation.
One AI Career Manager that acts as the candidate’s coordinating AI lead.
Multiple specialist AI workers (including Mail Manager) that report to or are orchestrated by the AI Career Manager.
Access to shared functional worker pools and the configured functional manager roles, rather than requiring a permanently running process for every candidate.
The AI Career Manager consolidates results, sets task priority, identifies missing information, handles routine workflow coordination, routes exceptions and communicates progress/questions/recommendations/reports to the candidate and the assigned human Internal Agent. The human Internal Agent remains accountable for the service outcome.

### 6.2 Specialist workers
Examples include Job Discovery Worker, Job Verification Worker, Company Research Worker, Profile Completion Worker, Resume Analyst, Resume Tailoring Worker, Match Analyst, Application Preparation Worker, Submission Coordinator, Mail Manager, Recruiter Communication Assistant, Interview Coach, Learning Planner, Assessment Analyst, Offer Comparison Assistant, Placement Coordinator and Candidate Support Assistant.
Worker names and personas should use realistic Indian names, with clearly disclosed AI identity. Names must not imply that the worker is a human employee or impersonate an external person.

### 6.3 Mail Manager requirements
Mail Manager is a critical specialist reporting to the candidate’s AI Career Manager. Its scope includes:
Authorized Gmail or other supported mailbox OAuth integration.
Minimum necessary mailbox scopes and clear permission explanation.
Inbox classification and extraction for job, application, recruiter and interview communications.
Application confirmation tracking and recruiter/application status summaries.
Drafting replies and follow-ups for review.
Interview scheduling coordination and calendar-related suggestions where separately authorized.
Communication summaries for the candidate and assigned human Internal Agent.
Token protection, scope display, disconnect/revocation and data-retention enforcement.
Mail Manager must not send messages, accept commitments or alter calendar events unless the required user authorization and applicable approval are present. Read access must not be treated as send permission.

### 6.4 Super Admin workforce console
Super Admins must be able to:
Create and govern AI designations, job descriptions and departments.
Assign specialist workers to functional managers and define reporting relationships.
Configure instructions, tools, tool scopes, data scopes and permission bundles.
Select primary and fallback AI models using approved provider credentials.
Set memory policy, retention, isolation and sensitive-data exclusions.
Define cost limits, performance targets, quality thresholds and escalation rules.
Activate, pause, suspend, replace and retire worker types and instances.
Inspect a candidate’s authorized workforce, task history, outputs, approvals and operational events.
Compare worker performance across candidates and departments using privacy-safe aggregate analytics.
Approve new worker types before rollout.
No AI worker may grant itself new permissions, create a new worker type in production, approve its own sensitive action, bypass a human control or alter its own audit record.

### 6.5 Worker lifecycle
DRAFT -&gt; TESTING -&gt; APPROVED -&gt; ACTIVE -&gt; PAUSED/SUSPENDED -&gt; RETIRED
Each transition must record actor, timestamp, reason, version, approvals and impact. Model changes, prompt changes, tools, permissions and memory policy must be versioned and tested before activation.

## 7. Core end-to-end workflows

### 7.1 Candidate onboarding and authorization
Candidate creates an account and verifies identity/contact details as required.
Candidate receives clear explanations of data collection, purpose, sharing, retention and available controls.
Candidate completes profile and supplies resume/documents.
System validates profile structure and flags missing or conflicting fields.
Candidate reviews sensitive fields and confirms applicable corrections/authorization.
System assigns an Internal Agent and AI Career Manager through controlled routing.
Candidate sees the assigned team, worker identities, data usage and consent settings.
Candidate can view, correct where available, export where required, revoke integrations and exercise privacy controls.

### 7.2 Job intelligence lifecycle
Collect from approved public, licensed, partner or authorized sources.
Record source identity, capture time, terms/permission basis and provenance.
Normalize job title, employer, location, skills, seniority, employment type, compensation when published and application URL.
Deduplicate using stable identifiers and probabilistic matching with human review for uncertain merges.
Verify freshness and source consistency; identify suspicious content and possible fraud.
Publish only jobs meeting configured quality thresholds; retain risk states and review history.
Match jobs to candidate profiles with explanations and uncertainty indicators.
Collect candidate feedback and use it under an approved evaluation and model-governance policy.

### 7.3 Application lifecycle
Suggested states: DISCOVERED -&gt; MATCHED -&gt; SHORTLISTED -&gt; PREPARING -&gt; AWAITING_CANDIDATE_APPROVAL -&gt; APPROVED -&gt; SUBMITTING -&gt; SUBMITTED -&gt; CONFIRMED, with exception states REJECTED, WITHDRAWN, FAILED, NEEDS_HUMAN, UNKNOWN/RECONCILIATION_REQUIRED and later lifecycle states such as SCREENING, INTERVIEW, OFFER, CLOSED.
Tailor the resume and documents to the job using only verified candidate facts.
Show meaningful differences and allow candidate review where required by policy.
Obtain candidate authorization before each application or within a narrowly scoped, revocable authorization policy approved by Product/Legal.
Internal Agent policy review remains distinct from candidate consent.
Use official or authorized application channels and comply with site restrictions.
If a submission outcome is uncertain, reconcile with the destination and application evidence before retrying; never blindly resubmit.
Unsupported or protected flows route to a human-assisted process.
Candidate alone decides whether to accept or reject an offer.

### 7.4 Mail and recruiter workflow
Candidate explicitly connects a supported account with OAuth.
System records granted scopes, token status, connection time and revocation state.
Mail Manager classifies authorized messages and extracts structured events.
AI Career Manager consolidates status and flags deadlines or scheduling conflicts.
Candidate and Internal Agent receive role-appropriate summaries.
Replies are drafted and reviewed; sending occurs only after required authorization.
Every send, update, integration failure and revocation is auditable.

### 7.5 Internal collaboration - ApplyX Connect
Provide Slack-like collaboration for Super Admins, human Internal Agents, authorized specialists, AI Career Managers, AI workers and candidates. Capabilities include DMs, channels, threads, message reactions, attachments, task references, search, notifications, message status and audit. Every participant must be labelled as human or AI. Candidate-private channels must have strict membership controls; internal notes must not leak into candidate-visible threads. Retention, export, moderation, legal hold and deletion policies require explicit decisions.

### 7.6 Sales and marketing workflow
Generate or import a lead from approved sources and campaigns.
Enrich business/contact data using permitted sources and record provenance.
Deduplicate and assign ownership.
Score fit and route to Sales/Telecalling/Partnership/Employer teams.
Record calls, messages, consent, opt-outs and contact preferences.
Qualify need, budget, authority, timeline and fit without fabricated claims.
Create opportunity, quote or contract through approved pricing and commercial review.
Convert a signed/approved offer into a valid product/order/contract workflow.
Fulfil service, track milestones and customer satisfaction.
Renew, expand or close with clear reason codes and revenue attribution.
Marketing communications must respect channel provider rules, consent, opt-outs, frequency limits, do-not-contact obligations and recording disclosures/consent where applicable.

## 8. Business model and monetization plan

### 8.1 Revenue streams
Segment
Planned model
Notes / approval dependencies
Candidates
Free basic tier + subscriptions + individual services
Product/SKU catalogue, approved pricing and feature entitlements
Employers
**OUT OF SCOPE (2026-12-08)** — MP-MON-12 CLOSED
No direct employer-contract / placement-fee / RPO billing model. Employer records for intelligence remain; no employer self-service portal.
Institutions
Per-student pricing
Institution contract, eligible student census and price approval
Training
Subscription access + individual course purchases
Integrated into existing experience; course/content rights and fulfilment required
Partners
Referral/channel arrangements where contracted
Commission basis, attribution, holdback and payout policy remain open

### 8.2 Monetization platform capabilities
Product catalogue, SKU definitions, versioning, lifecycle and segment eligibility.
Price books, currency, price approval and publication controls.
~~Discounts and promotion policy with approval thresholds.~~ **OUT OF SCOPE (2026-12-08 — MP-MON-03 CLOSED).** Fixed published prices only.
Server-side entitlements and feature limits.
Generic orders and order items.
Checkout sessions and payment provider adapters.
Payment webhooks and confirmation, idempotency and reconciliation.
Subscriptions, renewals, invoices and tax snapshots.
Generic fulfilment jobs and fulfilment events.
Usage metering and consumption records.
Institution contracts, statements and billing schedules *(employer contracts: OUT OF SCOPE — MP-MON-12 CLOSED 2026-12-08)*.
Partner attribution and commission calculation after policy approval.
Double-entry ledger, settlement, refunds, payout approvals and revenue reporting in a separately gated financial workstream.

### 8.3 Existing capabilities to reuse
The current repository has been reported to include billing_service, plans, subscriptions, payments, billing events, Razorpay/Stripe/null provider adapters, usage service, GST service, partner models/service, outreach, company directory, a live_interview_orders pattern, Celery and admin audit. The Phase 1 catalogue/staff foundation is also reported to exist. These must be reverified at the current commit and extended rather than duplicated.
There is currently no generic orders, order_items or /api/orders implementation in the latest supplied snapshot.

### 8.4 Commercial and financial controls
Never expose a draft, unpriced or unapproved price as purchasable.
Candidate catalogue API must return only published, approved and currently eligible products/prices; otherwise return an empty/unavailable result.
No production provider activation as part of Phase 2.
Payment confirmation must come from verified provider webhook/API evidence, not a browser redirect alone.
Verify webhook signatures and use idempotency for events and fulfilment.
An unknown payment outcome must enter reconciliation; do not make blind payment retries.
Double-entry journals must balance; posted journals are immutable; corrections use reversal entries.
AI must never directly edit balances or bypass finance approval.
Refunds, payouts, tax, commission and revenue recognition must follow approved policy and separation of duties.
Never store PAN/CVV; use hosted checkout/tokenized provider controls.

## 9. Target technical architecture

### 9.1 Architecture principles
Modular monolith first; extract services only with evidence and an approved architecture decision.
One authoritative shared relational database with explicit domain ownership and tenant/candidate boundaries.
Reuse existing services and provider adapters; avoid duplicate billing, CRM, audit, workflow and AI gateway capabilities.
API-first, typed contracts, server-side authorization and versioned schemas.
Asynchronous processing for long-running collection, parsing, AI work and notifications.
Idempotent commands and consumers for retried jobs and external events.
Full auditability for sensitive access, approvals, worker actions and financial events.
Privacy by design, least privilege, purpose limitation and candidate isolation.
Feature flags for controlled rollout, with safe defaults and explicit ownership.
Observability, backup, restore and disaster recovery designed before general availability.

### 9.2 Technology baseline to verify
Layer
Planning baseline
Implementation rule
Web frontend
React 19, Vite 8, TypeScript 7, Tailwind 4
Verify package manifests and lockfiles; preserve existing component system and routing
Backend
FastAPI, Python, SQLAlchemy 2, Pydantic v2, Alembic
Extend established routers/services/models; avoid parallel domain stacks
Production database
PostgreSQL
All new migrations must be tested against supported PostgreSQL versions
Local development
SQLite
Keep supported tests portable where feasible; document SQLite-only limitations explicitly
Async processing
Redis, Celery, Celery Beat
Idempotent task handlers, retry policies, dead-letter visibility and task observability
Desktop/worker
Electron + Python worker
Maintain secure IPC, signed updates and least-privilege worker capabilities
AI integration
Existing AI gateway / provider abstraction where present
Centralize model routing, credentials, budgets, safety, logging and fallback policy

### 9.3 Logical domains
Identity, authentication and authorization.
Candidate profile, documents, consent and integrations.
Staff membership, assignments and internal role permissions.
Job, company, recruiter, source and verification intelligence.
Matching, recommendations and feedback.
Applications, application evidence and status reconciliation.
Mail, calendar permissions and communication records.
Training, assessment and interview workflows.
Connect messaging and collaboration.
AI worker registry, assignments, instructions, tool permissions, memory policy, execution and evaluations.
CRM, marketing, sales, employer accounts and institution accounts.
Catalogue, price books, entitlements, orders, payments, subscriptions and fulfilment.
Accounting ledger, tax, settlement, reconciliation and finance approvals.
Audit, consent, policy, notification and analytics.

### 9.4 Integration patterns
OAuth integrations must use explicit scopes, encrypted tokens, connection status and revocation.
External events must be authenticated, validated, deduplicated and stored with source IDs.
Webhooks should be processed through durable event records and idempotent handlers.
Long-running AI tasks should be queued with correlation IDs, deadline, cost budget and cancellation semantics.
Use a transactional outbox for business-critical cross-domain events if approved through OD-17; otherwise document consistency/retry limitations.
Avoid direct database writes from frontend, AI workers or external integrations.

## 10. Data architecture, privacy and security

### 10.1 Candidate data principles
Candidate data is private by default and isolated by candidate identity and authorized relationship.
Staff access requires active membership, role permission, candidate assignment and purpose-specific scope.
Institute and Partner access depends on the valid relationship, contract, scope and candidate authorization where applicable.
Internal Agent operational authority does not override candidate consent or applicable law.
Sensitive personal data changes and decisions must follow candidate correction, approval or authorization rights.
Candidate data should not be used to train shared models unless there is a separately reviewed lawful basis, explicit policy and appropriate consent/controls.

### 10.2 Security requirements
Strong authentication and session security; MFA for privileged accounts.
RBAC plus attribute/relationship checks for candidate-level access.
Tenant/candidate isolation tests at API, service and database layers.
Encryption in transit and at rest, secret management and key rotation.
Secure OAuth token storage and immediate integration revocation.
Rate limiting, input validation, file scanning and upload restrictions.
Audit logging for reads of sensitive records, exports, permission changes and privileged actions.
Security incident response, vulnerability management and dependency scanning.
Backup encryption, restore tests, recovery objectives and disaster recovery exercises.
Least-privilege worker tools; no general shell/database access for routine AI tasks.

### 10.3 Consent and retention controls
Maintain a consent/authorization ledger with purpose, data category, recipient, scope, source, policy version, timestamp, expiry where applicable, withdrawal and resulting action. Separate service terms acceptance from optional marketing consent, mailbox access, calendar access, application authorization, data sharing and model-training permissions. Define retention periods and deletion/anonymization procedures by data category and legal requirement. The exact legal requirements, jurisdiction and legal entity remain subject to Legal review.

### 10.4 AI governance
Evaluate worker outputs against domain-specific test sets before activation.
Keep prompt, model, retrieval source, tool call, input/output metadata and approval history according to approved retention policy.
Mark uncertain or unsupported outputs and require human review for consequential cases.
Prevent prompt injection from external job pages, emails, documents or lead data from overriding system policy or tool permissions.
Keep candidate-specific memory isolated and subject to correction/retention policy.
Measure factuality, task success, policy compliance, cost, latency and human correction rate.
Have a kill switch and worker suspension mechanism.

## 11. Program delivery roadmap
The stages below are a dependency-based sequence, not calendar commitments. Sprint lengths, staffing and delivery dates must be baselined only after the Sponsor/Product/Engineering owners approve scope and capacity.
Stage 0 - Program governance and repository baseline
Purpose: establish reliable control over scope, repository state, architecture and approval process.
Deliverables: - Named Sponsor, Product Owner, Engineering Lead, Security/Privacy Owner and Finance Owner. - Master backlog, requirements traceability and decision register. - Verified architecture and repository map. - Source-control recovery/ownership plan for the current 105 dirty paths. - Documentation tracking policy and authoritative document index. - Environment inventory, test strategy, deployment and rollback standards.
Exit criteria: - Owners assigned; current code and database state recorded. - No destructive Git operation without owner authorization. - Dirty files classified and protected. - Approved scope, security principles and change-control process.
Stage 1 - Monetization Phase 1 acceptance and governance closure
Purpose: formally accept or remediate the catalogue and staff RBAC foundation.
Deliverables: - Formal Phase 1 acceptance or a remediation list with owners and evidence. - Engineering approval for feature flag definitions and ownership (OD-05). - PostgreSQL migration test evidence for migration 0041 and supported version matrix. - SQLite migration-chain failure investigation and documented disposition; do not casually rewrite historical migration 0040. - Frontend LoginPage accessibility-test resolution or approved baseline disposition. - Route-level catalogue/Internal Agent regression tests. - RBAC revocation-next-request test and staff grant operational process. - Documentation tracked in Git and source-control state reconciled.
Exit criteria: - Sponsor/Engineering/Product decisions recorded in the approval packet. - Phase 1 is formally ACCEPTED or explicit conditional acceptance with blockers and owner/date. - Gate evidence reviewed and signed by authorized approvers.
Stage 2 - Monetization Phase 2: order-first checkout foundation
BLOCKED until Phase 2 GO is explicitly signed.
Purpose: create generic order and fulfilment capability while reusing the existing billing/payment spine.
Planned scope: - orders, order_items, order_events, fulfilment jobs/events and minimal subscription/usage events only where justified. - Server-side SKU/version/price resolution; product eligibility, currency and segment checks. - Transactional order creation and checkout session. - Payment adapter integration through existing provider abstraction, restricted to approved CI mock and approved non-production sandbox policy. - Verified webhook/confirmation, event idempotency and payment state machine. - Fulfilment handlers for approved catalogue products; adapt existing live interview order pattern where appropriate. - Candidate and admin order status views, support tooling and audit events. - Legacy billing routes remain unchanged when V2 flag is off; no silent redirects or historical mutation.
Exit criteria: - Automated tests for success, decline, duplicate webhook, replay, timeout, uncertain payment, fulfilment retry, refund request and permission failures. - Candidate cannot purchase draft/unpriced/unapproved product. - Unknown payment state is reconciled, not blindly retried. - Legacy subscription and billing regressions pass. - Staging pilot is explicitly approved; production checkout remains disabled until Phase 3+ release approval.
Stage 3 - Monetization Phase 3: financial integrity and production readiness
Purpose: deliver controlled production financial operations.
Planned scope: - Double-entry ledger and immutable posted journals. - Payment settlement, reconciliation and exceptions. - Refund workflow, payout workflow and separation of duties. - Tax calculation and invoice policy based on approved jurisdiction/entity rules. - Subscription renewals, proration and legacy/new renewal coexistence policy. - Partner commission and attribution policy. - Revenue reporting and audit-ready exports. - PCI scope and payment security review.
Exit criteria: - Finance and Legal signoffs; reconciled end-to-end test evidence. - No unbalanced journals; immutable posting and reversal tests pass. - Provider webhooks verified and idempotent. - Tax, refund, payout, commission, currency and revenue policies approved. - Production go-live checklist and rollback/reconciliation runbooks signed.
Stage 4 - Career platform foundation and operational core
Purpose: complete shared candidate, staff, company and job operations on a stable foundation.
Planned capabilities: - Candidate onboarding and 360 profile. - Staff membership, assignments and portfolio operations. - Job and company ingestion, normalization, deduplication and verification. - Recruiter and employer records managed internally. - Job matching and recommendation baseline. - Candidate notifications, tasks, activity timeline and support case handling. - Candidate authorization and consent centre.
Exit criteria: - End-to-end candidate onboarding and staff assignment. - Strong candidate isolation and permission regression suite. - Job provenance, dedupe and fraud-review states observable. - Candidate-visible status accurately reflects operational state.
Stage 5 - AI Career Manager and specialist workforce
Purpose: introduce governed AI-assisted career execution.
Planned capabilities: - AI worker registry, department mapping, manager hierarchy and worker lifecycle. - Candidate Career Manager assignment and candidate-scoped orchestration. - Shared specialist worker pools and queue orchestration. - Prompt/model/tool versioning, permission bundles and memory policy. - Mail Manager with authorized OAuth integration and review-before-send controls. - Human-in-the-loop exceptions, worker evaluation and cost monitoring.
Exit criteria: - Worker cannot access another candidate’s data. - Worker cannot expand scopes or self-approve. - Sensitive actions require valid candidate authorization and/or human approval. - Human and AI identities are clearly labelled. - Quality, cost and incident telemetry are live.
Stage 6 - Application, interview, learning and placement journeys
Purpose: deliver the core candidate value chain.
Planned capabilities: - Resume and document generation/tailoring with factuality checks. - Approval-based application preparation and authorized submission. - Submission outcome reconciliation and exception handling. - Recruiter communications and interview scheduling support. - ApplyX Connect channels, messages, tasks and notifications. - Training, courses, assessments and interview preparation. - Offer comparison, candidate decision support and placement operations. - Post-placement success and support.
Exit criteria: - Full test candidate journey from onboarding to application/interview/offer/placement workflow. - Candidate control and audit trail demonstrable at every sensitive decision. - No fabricated candidate claims or unauthorized submissions.
Stage 7 - Growth, Sales, Marketing and Revenue Operations
Purpose: operate an internal, AI-assisted acquisition and retention engine.
Planned capabilities: - Unified CRM and staged deduplication/mapping of existing lead/company data. - Lead sourcing, profiling, enrichment, scoring and assignment. - Sales pipeline, call tasks, dispositions and follow-up automation. - Consent-aware WhatsApp, email, voice and social workflows. - Campaign planning, content studio, approval workflow and analytics. - Institution account management *(employer talent-contract sales OUT OF SCOPE — MP-MON-12 CLOSED 2026-12-08)*. - Customer support, conversion, renewal, churn prevention and expansion. - Revenue intelligence, attribution and finance-integrated reporting.
Exit criteria: - Every lead/contact has source, lawful basis or permission status, owner and audit trail. - Opt-outs and contact suppression propagate across channels. - Campaign spend, claims and commercial terms are controlled. - Sales, finance and fulfilment states reconcile.
Stage 8 - Stabilization, scale and general availability
Purpose: harden platform reliability, compliance, operational readiness and user experience.
Planned capabilities: - Performance and capacity testing. - Disaster recovery and restore drills. - Accessibility and cross-browser testing. - Security assessment and penetration testing. - Monitoring, alerting, SLOs and incident response. - Support playbooks, training and knowledge base. - Controlled rollout, cohort monitoring and rollback drills.
Exit criteria: - Production readiness review signed. - Critical/high security issues resolved or risk-accepted by authorized owners. - SLOs, on-call, backup/restore and incident handling tested. - Product, Security, Engineering and Operations authorize general availability.

## 12. Delivery workstreams and key deliverables
Workstream
Core deliverables
Dependencies
Product &amp; UX
Personas, journeys, requirements, workflows, design system, accessibility
Sponsor, research, candidate feedback
Platform Engineering
Modular domain services, APIs, database, frontend, async jobs, deployment
Architecture and repository baseline
Candidate Operations
Candidate 360, assignment, tasks, support, operating procedures
RBAC, consent, staff training
Job Intelligence
Sources, ingestion, normalization, dedupe, verification, search
Source permissions, data quality
AI Workforce
Registry, managers, tools, prompts, memory, evaluation, monitoring
AI gateway, privacy, governance
Application &amp; Career
Resume, application, email, interview, offer, placement
Candidate authorization and external integrations
Connect &amp; Notifications
Chat, channels, tasks, messages, alerts
Identity, access control, retention
Learning &amp; Assessment
Course catalogue, learning paths, tests, scoring
Content rights, assessment integrity
CRM &amp; Growth
Lead, account, campaign, sales, communication, analytics
Consent, unified CRM and provider policy
Monetization
Catalogue, prices, entitlements, orders, payments, fulfilment
Formal phase gates, Finance policy
Finance &amp; Compliance
Ledger, tax, refunds, commissions, settlement, audit
Entity, jurisdiction, provider and finance approvals
Security &amp; Reliability
IAM, audit, privacy, observability, backups, DR
Cross-cutting; required before release

## 13. Project governance, RACI and decision rights

### 13.1 Required accountable roles
Role
Accountability
Executive Sponsor
Business outcomes, funding, scope trade-offs, formal phase acceptance and escalation
Product Owner
Product priorities, requirements, acceptance criteria, candidate experience and product decisions
Engineering Lead
Architecture, implementation, code quality, migration strategy, release safety and technical sign-offs
Security / Privacy Owner
Security controls, privacy impact, consent, access model, incidents and security release gates
Finance Owner
Prices, payments, accounting, tax, refunds, commissions, payouts and financial controls
Operations Lead
Internal Agent operations, service procedures, SLAs, staffing and training
AI Governance Owner
Worker policies, model/tool governance, quality evaluation, monitoring and incidents
QA Lead
Test strategy, regression evidence, traceability and release verification
One person may hold multiple roles only when conflicts of interest and separation-of-duties requirements are reviewed. Approval authority must be explicit and documented.

### 13.2 Decision rights
Product defines user outcomes and product scope; Sponsor resolves strategic priorities and funding.
Engineering approves architecture, migrations, technical flags, release mechanics and source-control strategy.
Security/Privacy approves access, data handling, threat mitigations and privacy-related releases.
Finance approves monetary rules, price publication, provider policy, tax, refund, payout and accounting controls.
Legal/Compliance reviews jurisdiction-specific terms, notices, consent and statutory obligations.
No single AI worker can approve a commercial, financial, privacy or candidate decision that requires a human authority.

### 13.3 RACI summary
Activity
Sponsor
Product
Engineering
Security/Privacy
Finance
Operations/QA
Product strategy and scope
A
R
C
C
C
C
Architecture and technical design
I
C
A/R
C
C
C
Candidate consent and privacy
I
R
C
A
I
C
Catalogue and price publishing
I
R
C
I
A
C
Payment/provider policy
I
C
R
C
A
I
Phase acceptance / GO
A
R
R
C
C
C
Release readiness
I
C
A/R
C
C
R
Worker model/tool governance
I
C
R
A/C
I
C
Legend: A = Accountable, R = Responsible, C = Consulted, I = Informed. Detailed project-specific RACI must be approved after named owners are assigned.

## 14. Current repository and monetization status
This section records the latest user-supplied repository snapshot as of 7 November 2026. It is a point-in-time report, not a guarantee that the repository has not changed since then.

### 14.1 Repository baseline
Item
Latest supplied value
Branch / commit
socialapp @ d2f6d08c10c18213483b24e3ab7d46775bfbffc0
Dirty paths
105 (docs ~46, backend ~27, frontend ~13, other ~19)
Monetization docs
Present as untracked in Git (??) in latest report; do not assume tracked or safely committed
Dev Alembic
0041 (head)
TEST_POSTGRES_URL
Not present
Phase 2 code
None; no generic Order, order_items or /api/orders
Runtime/code changes in latest gate closure session
None: no application code, migrations, flags, provider changes, commits or deploys

### 14.2 Latest gate status
Gate
Status
Evidence / blocker

## 1. Phase 1 formal acceptance
FAIL
No Engineering/Sponsor/Product ACCEPT recorded in repository; chat authorization was Phase 1 implementation GO only

## 2. Foundations
PASS
Migration 0041, services, routes and flags default OFF reported present

## 3. Regression / database
PARTIAL
Vitest 1 failure; SQLite migration chain fails at 0040; PostgreSQL not run

## 4. Documentation
PARTIAL
Documentation tree untracked; some trackers restored during review

## 5. OD-05 feature flag decision
FAIL
Unsigned draft

## 6. Checkout V2 rollout plan
FAIL
Draft; Form C blank

## 7. Non-production provider policy
FAIL
Draft; Form D blank

## 8. Source control
FAIL
105 dirty paths and untracked docs/monetization/

## 9. Explicit Phase 2 GO
FAIL
Form F blank
Verdict: Phase 2 NO-GO - gates remain.

### 14.3 Latest test evidence
Test / command
Result
Interpretation
Focused backend bundle (8 files)
70 passed, exit 0
Focused tests passed; do not confuse with a full backend suite
SQLite migration test
Failed, exit 1
Fails during historical 0039 -&gt; 0040 due SQLite ALTER/constraint limitation; 0041 was not reached
PostgreSQL migration tests
Not run
TEST_POSTGRES_URL unavailable
npm run typecheck
Passed
Frontend typecheck passed
npm test -- --run
147 passed, 1 failed
LoginPage password label selector failure
Isolated LoginPage test
Deterministic failure
getByLabelText(&quot;Password&quot;) does not resolve due label structure in LoginScreen.tsx (no htmlFor; text inside nested span); not proven pre-existing at archived baseline
npm run build
Passed
Frontend build passed
A previous report showed 79 backend tests. The latest supplied gate-closure report shows 70 for its focused eight-file bundle; use the latest exact command/output for the current gate and preserve the earlier result only as historical evidence.

### 14.4 Immediate human actions
Complete the Phase 1 acceptance decision forms with Sponsor, Engineering and Product authority, including acceptance or explicit remediation conditions.
Complete the source-control decision (Form E): classify the 105 dirty paths, decide how documentation will be tracked, assign ownership and protect unrelated changes.
Complete Engineering’s OD-05 feature-flag approval, including owners, defaults, audit and environment policy.
Complete Engineering/Product/Finance Checkout V2 rollout approval (Form C).
Complete Finance/Engineering non-production provider policy (Form D).
Close technical evidence gaps: PostgreSQL migration test, SQLite historical migration disposition, LoginPage test disposition and route-level regression evidence.
Complete explicit Phase 2 GO (Form F) only after all required gates pass.
Cursor instruction: Until Form F is signed by authorized owners and all dependent gates are closed, Cursor must work only on audit, documentation, non-destructive evidence gathering and explicitly authorized remediation. It must not implement Phase 2 checkout, modify feature flags, configure providers, alter production settings, run destructive Git operations or deploy.

## 15. Decision register and unresolved items
The following decisions were identified in the monetization planning and must remain visible until resolved. The register should be maintained in the repository with owner, approver, date, ticket, evidence and downstream impact.
ID
Decision
Current status / required owner
OD-01
Production payment provider policy (Razorpay, Stripe, both by segment, Cashfree or other)
OPEN; Finance + Engineering; non-production policy required before Phase 2 sandbox work
OD-02
Legal entity, functional currency and primary jurisdiction
OPEN; Sponsor + Finance + Legal
OD-03
Authoritative SKU prices and publishing authority
OPEN; Finance + Product; no active prices without approval
OD-04
Legacy plan-to-SKU mapping and backfill
OPEN; Product + Engineering; mapping capability may exist empty; no backfill/redirect without approval
OD-05
Feature flag naming, ownership, environment policy and audit
OPEN; Engineering approval required
OD-06
Internal Agent RBAC technical design and operating model
Business role is distinct; technical approval and staff process remain to be signed
OD-07
Training delivery model
DECIDED: no fourth primary portal; integrated candidate experience; subscription + individual purchase
OD-08
Employer portal
DECIDED: no employer self-service portal; internal management
OD-09
Candidate individual services
DECIDED: individual service SKUs/orders
OD-10
Trial duration and card policy
OPEN; Product + Finance
OD-11
Subscription proration
OPEN; Product + Finance
OD-12
Refund policy
OPEN; Legal + Finance
OD-13
Partner commission basis (gross/net/holdback)
OPEN; Finance
OD-14
Payouts / RazorpayX / payout provider
OPEN; Finance; manual approval default until policy approved
OD-15
GST defaults and tax treatment
OPEN; Finance + accountant/tax adviser
OD-16
API versioning convention
Recommendation: retain existing /api convention; Engineering approval pending
OD-17
Transactional outbox for financial events
OPEN; Engineering architecture decision
OD-18
CRM unification (narrow) — map policy + shared opt-out; no new CRM product
Direction DECIDED; PARTIAL remainders: survivorship/map policy, optional lead↔company identity map with audit, shared email+WhatsApp suppression (silos already exist)
OD-19
AI finance approval thresholds
OPEN; human approval default for sensitive actions
OD-20
AI finance model and credentials
OPEN; reuse scoped AI gateway recommended
OD-21
Tax/accounting jurisdiction
OPEN; Legal + Finance
OD-22
PCI scope
OPEN; Security/Finance review; target hosted checkout without PAN/CVV storage
OD-23
Marketing vs billing consent
OPEN; Legal + Product
Additional decisions needed for full platform delivery include data retention schedules, candidate data export/deletion procedure, messaging retention, supported job-source licensing, social network and email provider permissions, call recording policy, course content rights, model-training policy, service-level objectives and recovery-time/recovery-point objectives.

## 16. Quality assurance and acceptance framework

### 16.1 Test pyramid
Unit tests for domain rules, permissions, pricing, calculations, state transitions and validators.
Service/integration tests for database transactions, queues, providers, OAuth and AI tool adapters.
API tests for authentication, authorization, validation, idempotency and error contracts.
Frontend component and route tests for role-specific behavior, accessibility and error/empty states.
End-to-end tests for candidate, Internal Agent, Super Admin, institute and partner workflows.
Migration tests against supported PostgreSQL versions and SQLite where the project claims support.
Security tests for horizontal access, token handling, prompt injection, upload abuse and privilege escalation.
Performance/load tests for job ingestion, search, AI queues, messaging and payment event bursts.
Recovery tests for backup restore, queue replay and provider uncertainty.

### 16.2 Required cross-cutting acceptance criteria
All APIs enforce server-side authorization; UI visibility alone is not a security boundary.
Candidate-level data is isolated across candidate, staff, institute, partner and AI worker contexts.
Every sensitive action has actor, role, purpose, target, timestamp, result and correlation ID.
Consent and authorization are checked at action time, not only at connection time.
Revocation is effective on the next applicable request and cancels or blocks future work where required.
External events are verified and idempotent.
Retry behavior is safe and uncertainty is represented explicitly.
User-visible statuses are truthful and do not imply success before authoritative confirmation.
Accessibility, responsive layout and clear human-vs-AI identity are tested.
Backward compatibility for existing admin, candidate, institute, partner and machine APIs is proven.

### 16.3 Release gate checklist
A release cannot proceed until:
Requirements and acceptance criteria are linked to implementation and tests.
Code review and migration review are complete.
Security/privacy review is complete for affected data and actions.
Regression suite and supported database matrix pass or have formally accepted exceptions.
Feature flag, owner, default and rollback are documented.
Operational monitoring, alerting and runbooks exist.
Product owner accepts user experience and behavior.
Finance/Legal approvals exist for money, contract, tax or consent changes.
Release notes, support guidance and incident contacts are ready.
Authorized release manager records GO.

## 17. Risk register
Risk
Impact
Mitigation / control
Owner
Dirty/untracked repository state
Loss of work, uncertain baseline, accidental overwrites
Inventory and classify paths; commit only approved owned changes; no reset/clean/stash or mass restore without authorization
Engineering
Premature Phase 2 coding
Financial and architectural rework; bypassed governance
Enforce signed gates and Form F before coding
Sponsor / Engineering
Historical migration incompatibility
Deployability and data migration risk
Reproduce on supported DB versions; separate historical SQLite limitation from new migration correctness
Engineering
Missing PostgreSQL evidence
Production migration failure
Provision test database and run migration matrix
Engineering / QA
Candidate data exposure
Privacy, legal and trust harm
Candidate isolation tests, RBAC/relationship checks, access audit and security review
Security / Engineering
Unclear consent or legal basis
Unauthorized processing or communication
Consent ledger, Legal review, purpose limitation and revocation workflow
Privacy / Product
AI hallucination or fabricated facts
Candidate harm and reputational damage
Source provenance, factuality gates, evaluation, human review and correction mechanisms
AI Governance
Unauthorized application or email
Candidate or employer impact
Candidate authorization, OAuth scope minimization, review-before-send and audit
Product / Operations
Job source licensing/terms risk
Data access interruption or legal exposure
Source registry, permission review, provenance and takedown process
Job Intelligence / Legal
Payment duplication or unknown outcomes
Financial loss and customer disputes
Idempotency, webhook verification, reconciliation and no blind retry
Finance / Engineering
Unapproved tax/pricing assumptions
Incorrect customer charges and reporting
Block publication until approved entity, jurisdiction, currency, price and tax policy exist
Finance
CRM migration/duplicate records
Misrouted leads and inaccurate reporting
Staged mapping, survivorship rules, no merge by name alone, audit and rollback
Revenue Operations
Third-party provider limits/outages
Failed messaging, OAuth or payments
Adapter abstraction, rate limits, retries, circuit breakers and manual exception process
Engineering
AI worker cost escalation
Unsustainable operating cost
Per-worker/per-task budgets, model routing, quotas, monitoring and kill switch
AI Governance / Finance
Unclear accountability
Delayed decisions and risky releases
Assign named owners and decision rights before each phase
Sponsor

## 18. Operational readiness and service management

### 18.1 Environments
Maintain separate local development, CI, staging and production environments with isolated credentials, databases, provider accounts and data. Production data must not be copied into lower environments unless a specifically approved, minimized and anonymized process is used.

### 18.2 Observability
Implement structured logs, metrics, traces and correlation IDs across frontend APIs, workers, provider calls and AI executions. Monitor API availability, queue age, job failure rate, job-source freshness, mail sync health, payment event lag, fulfilment backlog, worker cost, model latency, database health and security alerts.

### 18.3 Runbooks
Required runbooks include deployment/rollback, migration recovery, credential rotation, provider outage, payment uncertainty/reconciliation, candidate privacy request, data incident, AI worker suspension, queue backlog, mail OAuth revocation, message delivery failure, backup restore and disaster recovery.

### 18.4 Support operations
Define support categories, priority, response targets, escalation matrix, ownership and customer communication templates. Internal Agents need operating procedures and training. AI-generated customer-facing content must be reviewed under approved policies and must not overstate job verification, placement guarantees or financial outcomes.

## 19. Project reporting and management cadence
Recommended governance cadence, subject to team capacity:
Weekly delivery review: milestone status, dependencies, risks, decisions and blocked work.
Weekly engineering review: code health, tests, migrations, incidents and architecture decisions.
Biweekly product review: candidate/user feedback, scope, design and acceptance.
Monthly steering review: budget, outcomes, staffing, risks and phase approvals.
Finance review before any commercial, payment, tax, refund, commission or payout release.
Security/privacy review at design and before release for sensitive workflows.
Every status report should include: planned outcome, completed evidence, in-progress work, blockers, decision owner, risk, test result, repository/commit snapshot, migration head, feature-flag state, environment and next permitted action. “Done” means acceptance evidence exists, not merely that code is present.

## 20. Immediate 30-day action plan (dependency-based)
This is a recommended action sequence, not a promise of completion dates. Calendar dates should be assigned only after owners and availability are confirmed.
Priority 1 - Protect and reconcile the current repository
Capture a fresh branch/commit/status snapshot and full dirty-path inventory.
Classify each of the 105 paths as user work, generated output, project documentation, implementation, temporary file or unknown.
Do not discard, reset, clean, stash or mass-restore work without explicit repository-owner authorization.
Decide which docs/monetization/ artifacts are authoritative and track them through normal reviewed Git changes.
Produce a clean handoff report with hashes and evidence.
Priority 2 - Complete Phase 1 human approval
Sponsor, Engineering and Product complete acceptance Form A (including the appropriate subforms and conditions).
Explicitly record whether Phase 1 is accepted, conditionally accepted or rejected for remediation.
Resolve the LoginPage test issue or document an approved exception with rationale and an owner.
Run targeted frontend route tests and staff access/revocation tests.
Priority 3 - Close database and regression evidence
Provision approved PostgreSQL CI/test environment and set TEST_POSTGRES_URL securely.
Run the full migration upgrade from supported baseline to head and relevant downgrade/forward safety tests on PostgreSQL.
Reproduce the SQLite 0039 -&gt; 0040 failure and document whether SQLite is a supported migration target; do not change historical migrations without a reviewed fix strategy.
Record exact test commands, commit, environment and outputs.
Priority 4 - Sign monetization governance decisions
Engineering signs OD-05 feature flag definition, ownership and environment policy.
Engineering, Product and Finance complete Checkout V2 rollout Form C.
Finance and Engineering complete non-production provider policy Form D.
Record all owners and evidence in the decision register.
Priority 5 - Phase 2 authorization decision
Re-run the gate review against the new evidence.
Do not infer approval from draft documents or verbal intent that does not identify authorized approvers and scope.
Complete Form F only when all blocking gates pass.
Only then issue a separate Phase 2 implementation prompt/authorization.

## 21. Cursor and engineering execution rules
Every implementation task should begin by reading the current repository and its governing documents. Cursor must:
Verify branch, commit, dirty status, migration head, relevant feature flags and current test baseline.
Read the current phase plan, gate report, decision register and relevant design docs.
Identify existing services, models, routes, tests and UI before proposing new ones.
Preserve unrelated dirty files and user work; never use destructive Git commands without explicit authorization.
Make minimal, additive changes and avoid unrelated refactors.
Use migrations that preserve existing data and support rollback strategy; never modify production data casually.
Add tests alongside code, including authorization, negative, failure, retry and idempotency cases.
Run relevant tests and report exact commands/results; never claim a suite passed if it was not run.
Update documentation and decision records with evidence, not assumptions.
Stop at a phase gate if required approval is absent; report missing forms and next authorized action.
Never fabricate approvals, provider credentials, prices, legal decisions or repository state.
Never deploy, activate providers, change production flags or modify secrets unless specifically authorized.
For the present snapshot, the next Cursor task is a non-destructive gate-closure and evidence task. It is not a Phase 2 implementation task.

## 22. Definition of program completion
ApplyX AI is ready for general availability only when all of the following are true:
Product scope and user journeys are approved and traceable to tests.
Candidate, Internal Agent, Super Admin, Institute and Partner permissions are correctly separated and tested.
Candidate consent, authorization, privacy and data rights are operational.
Job intelligence has provenance, verification, deduplication and quality controls.
AI workforce is centrally governed, candidate-isolated, evaluated and auditable.
Candidate workflows from onboarding through applications, interviews, offers and post-placement operate end to end.
Communication, CRM, marketing and sales workflows are authorized, consent-aware and auditable.
Monetization products, prices, orders, payments, fulfilment and entitlements work under approved policies.
Financial ledger, reconciliation, refund, payout and tax controls are approved and tested before production financial operations.
Security, performance, accessibility, observability, backups and disaster recovery pass release criteria.
Support and operations teams are trained and runbooks are active.
Product, Engineering, Security/Privacy, Finance and Sponsor approvals are recorded for the production release.

## Appendix A - Required project artifacts
Maintain the following artifacts in the repository under an agreed documentation structure:
Product charter and product requirements document.
User journeys, wireframes and UX acceptance criteria.
Domain architecture and system context diagrams.
Data classification, data-flow map and retention schedule.
API and event catalogue.
Database entity relationship model and migration plan.
RBAC/ABAC permission matrix and staff assignment policy.
Consent and authorization matrix.
AI worker catalogue, hierarchy, prompt/model/tool versions and evaluation reports.
Job source registry and source permission review.
Monetization catalogue, price approval and product entitlement matrix.
Payment provider, webhook and reconciliation design.
Finance ledger, tax, refund, commission and payout policies.
Security threat model and incident response plan.
Test strategy, test evidence and release checklist.
Deployment, rollback, backup, restore and disaster recovery runbooks.
Operations SOPs, Internal Agent handbook and support escalation matrix.
Decision register, risk register, change log and approval packets.

## Appendix B - Suggested domain entity inventory
The exact schema must be derived from the current repository and approved domain model. The following is a planning inventory, not an instruction to create every table as a new model.
Identity: users, sessions, roles, permissions, staff_members, staff_assignments, institute_memberships, partner_memberships.
Candidate: candidate_profiles, candidate_experiences, candidate_skills, candidate_preferences, candidate_documents, consent_records, data_access_events.
Job intelligence: job_sources, source_permissions, companies, recruiters, jobs, job_versions, job_deduplication_links, verification_checks, fraud_signals.
Matching/application: match_results, saved_jobs, applications, application_documents, application_approvals, submission_attempts, submission_events.
Communication: integrations, oauth_grants, encrypted_tokens, mail_sync_events, messages, conversations, channels, participants, attachments, notifications.
AI workforce: worker_definitions, worker_versions, worker_assignments, worker_permissions, worker_executions, tool_calls, model_routes, memory_policies, evaluations, approvals.
Learning/career: courses, course_access, learning_paths, assessments, assessment_attempts, interview_sessions, offers, placements, support_cases.
CRM/growth: leads, contacts, accounts, opportunities, activities, campaigns, channel_consents, suppressions, call_records, partner_referrals, contracts.
Monetization: products, product_versions, price_books, product_prices, plan_sku_mappings, entitlements, orders, order_items, order_events, payments, subscriptions, invoices, fulfilment_jobs, fulfilment_events.
Finance: journal_entries, journal_lines, settlements, reconciliation_items, refunds, payouts, commission_entries, tax_snapshots.
Governance: audit_events, feature_flags, approval_records, policy_versions, incidents, data_retention_jobs.

## Appendix C - Key state and safety invariants
A candidate can only be accessed by an authorized actor within a valid assignment/relationship and permitted purpose.
A candidate integration is usable only while the corresponding grant is active and within granted scopes.
An application cannot transition to an authorized submission state without the required candidate authorization and operational policy checks.
An unknown submission outcome cannot be retried until reconciled.
A job cannot be represented as verified unless its configured verification criteria are met and evidence is recorded.
An AI worker cannot exceed its assigned tools, candidate scope, data scope, budget or approval requirements.
A product cannot be purchased unless the product/version/price is approved, published, effective and eligible for the customer.
A payment is not considered successful based only on a browser redirect.
A payment event cannot create duplicate fulfilment.
A posted journal cannot be edited; correction requires a reversal/correction process.
A candidate or customer opt-out must suppress future applicable marketing communications across integrated channels.
No draft approval document is treated as a signed approval.
No Phase 2 implementation begins until explicit Phase 2 GO is recorded.
End of master project plan