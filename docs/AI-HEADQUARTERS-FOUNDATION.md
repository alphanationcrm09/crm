# Alpha Nation AI Headquarters — Foundation Plan

Status: architecture baseline only. No production code, database, customer records, credentials, or live deployment changed.

## Mission

Build one owner-controlled AI headquarters for Alpha Nation. A central orchestrator receives business goals, delegates work to specialist agents, reads approved company data, records actions, checks outcomes, and reports exceptions. The existing CRM and website remain the systems of record.

## Existing assets inspected

- GitHub: `alphanationcrm09/crm` (main branch; single-file CRM application plus historical backup files).
- GitHub: `alphanationcrm09/alpha-nation-website` (Next.js 16 application; separate Supabase backend; Cloudflare Workers/OpenNext deployment).
- Supabase: `alpha-nation-crm` project, active; CRM tables include policies, buyers, carriers, campaigns, leads, calls, commissions, payments, audit logs and dialer modules.
- Supabase: `Alpha Nation Website` project, active; website tables include carriers, agents, agent licenses, appointments, inquiries and customer policy/quote records.

Do not combine the two Supabase projects or copy customer records between them without a documented data purpose, access policy, and retention rule.

## Zero-dollar operating constraint

The target recurring software spend is $0. Use existing accounts and free tiers only. Do not enable paid APIs, paid hosting, paid AI inference, paid email/SMS/voice, paid advertising, or paid database features.

Important limits:
- A free hosted tier is quota-limited and can change.
- No unlimited, always-on hosted AI model or free production server is assumed.
- Local inference with Ollama has no model API bill, but requires a compatible computer and electricity; the AI is unavailable when that computer is off or disconnected.
- Self-hosted n8n Community is free for internal company workflows under its Sustainable Use License, but requires a computer/server that remains online and must be maintained.
- Cloudflare Workers/Pages, GitHub Actions, and Supabase free allowances must be checked against current quotas before each production design decision.
- ChatGPT subscription access is not an API entitlement. Do not attempt to automate ChatGPT web sessions as a substitute for an authorized model API.
- Phone carrier, dialer, VoIP, SMS, email delivery and paid lead/data sources are outside the $0 guarantee. Keep existing providers only; do not trigger paid usage.

If no always-on machine is available, run the AI brain on demand from the owner's computer and keep cloud-hosted deterministic workflows within free limits. Do not claim 24/7 autonomous operation.

## Architecture

### 1. Owner command centre
A private dashboard showing:
- company status and daily summary;
- department status and task queues;
- new website inquiries and appointment requests;
- CRM exceptions, overdue follow-ups and missing fields;
- buyer/carrier/campaign information requiring review;
- revenue, commission, payout and retention summaries;
- deployment health, test results, errors and audit history;
- approvals, rejected actions and rollback links.

### 2. Central AI CEO / orchestrator
- Receives an owner goal or scheduled task.
- Retrieves only the minimum relevant company knowledge and permitted records.
- Creates tasks for specialist agents.
- Applies role permissions, risk classification, budgets and compliance rules.
- Waits for task results, checks completion and produces a concise report.
- Never invents leads, policies, licenses, approvals, payment status or performance numbers.

### 3. Specialist departments
- CTO / DevOps: repository inspection, code changes on feature branches, tests, build checks, deployment health and rollback preparation.
- CMO / Growth: keyword research, content briefs, website SEO checks, social content drafts and campaign performance analysis.
- CRO / Acquisition: inquiry intake, source tracking, lead qualification using approved fields, assignment recommendations and appointment request routing.
- COO / Operations: CRM hygiene, buyer/campaign coordination, agent capacity summaries, task reminders and QA exception queues.
- CFO / Finance: read-only reconciliation of policy, commission, payout, retention and chargeback data; prepare reports, never initiate payments.
- Customer Care: approved acknowledgement and follow-up drafts, appointment reminders and opt-out handling. Sending requires an existing authorized provider and consent evidence.
- Compliance / QA: checks consent, DNC/opt-out, state/license status, disclosure presence, data minimization and audit completeness; flags issues for human review.

### 4. Shared knowledge and memory
Version-controlled, owner-approved company documents for services, campaigns, carrier rules, buyer terms, states, agent licensing requirements, approved scripts, consent wording, FAQs, escalation paths and operating procedures. Every fact has an owner/source and last-verified date. Customer data remains in its original secured database unless a specific integration is justified.

### 5. Integration layer
- Existing CRM Supabase project: CRM data and audit trail.
- Existing website Supabase project: public inquiries, appointment requests, agent and licensing records.
- GitHub: source control, feature branches, pull requests and CI.
- Cloudflare: existing website runtime and free-tier hosting where available.
- n8n Community (self-hosted): optional internal workflow engine when a computer can stay online.
- Ollama: optional local model runtime after hardware compatibility is checked.
- GitHub Actions / Cloudflare scheduled triggers: limited scheduled deterministic checks where quotas permit.

## Autonomy and risk policy

### Automatically allowed after tests
- Read-only reporting and internal summaries.
- SEO metadata/content audits and draft content.
- Non-sensitive dashboard/UI improvements on a feature branch.
- Lint, unit tests, build checks, link checks and health checks.
- Low-risk reversible deployment only after CI passes, a preview is verified, and a rollback path exists.

### Always require owner or qualified human approval
- Production database migrations or changes to RLS/authentication.
- Access to/export of customer personal information.
- Customer-facing marketing or bulk messages.
- Phone/SMS/email activity that could incur charges or create legal obligations.
- Dialer campaign launches, call scripts, lead purchases or list imports.
- Insurance recommendations, quotes, application submission, policy changes or sales decisions.
- Carrier/agent licensing assertions or state availability decisions.
- Payments, commissions, refunds, contracts, hiring and financial commitments.
- Destructive operations, secrets changes, permission changes and irreversible deployments.

### Insurance and telemarketing boundaries
AI may perform administrative intake and appointment coordination under approved consent and privacy rules. Only appropriately licensed human producers perform regulated insurance solicitation, recommendations, quoting/binding and sales activities where required. Respect applicable federal/state telemarketing, TCPA, DNC, opt-out, privacy and carrier/CMS requirements. Do not use AI-generated/prerecorded outbound voice or automated texting without a specific legal and consent review.

## Implementation sequence

1. Baseline and safety: verify repository branches, CI, backups, database policies, account quotas and website launch blockers. No production changes.
2. Read-only intelligence: create the private HQ dashboard, data contracts, department registry, audit events and daily report using safe read-only views.
3. Local AI CEO: add a model adapter that defaults to local Ollama when supported; provide deterministic no-model fallback. No paid API fallback.
4. Workflow automation: add internal n8n workflows or scheduled GitHub/Cloudflare jobs only where the owner has a reliable always-on runtime and free quotas.
5. CTO automation: branch-based code tasks, automated tests, preview verification, deployment checks and rollback.
6. Growth and acquisition: SEO monitoring, content drafts, inquiry intake, lead assignment and appointment workflow with consent safeguards.
7. Operations, finance and customer care: read-only reconciliation first; draft communications; enable approved sending only after provider, consent and cost checks.
8. Controlled autonomy: progressively allow reversible, tested low-risk actions; monitor failures and pause automation on uncertainty.

## Current blockers discovered

- The website repository documentation says the website is a server-rendered Next.js app and must deploy as a Cloudflare Worker via OpenNext, not as a static Pages export.
- The website launch audit lists remaining owner setup, Turnstile secrets/hostname, owner MFA, legal approval and live acceptance tests. Do not bypass these controls.
- The CRM Supabase Security Advisor currently reports warnings for callable SECURITY DEFINER functions, including salon functions and CRM permission/helper functions. Review each function's intended caller and grants before changing anything; do not mass-revoke permissions.
- The CRM Supabase project contains both insurance CRM and salon/barber tables. Keep Alpha Nation AI agents scoped to insurance/BPO tables unless explicitly assigned otherwise.
- Existing website and CRM data are separate. A cross-project integration needs an explicit data contract and least-privilege server-side access.

## Definition of done

- One owner command centre and one orchestrator.
- Department agents share controlled company knowledge and task state.
- Every action is logged with actor, input references, result, risk level and approval state.
- Read-only reports reconcile to the source database.
- Automated tests cover permissions, data isolation, consent and failure paths.
- Code changes are branch-based; deployments are verified and reversible.
- No paid service is activated and no claim of 24/7 operation is made unless a free, reliable runtime is verified.
