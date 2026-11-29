# Alpha Nation AI Headquarters — Data Integration Review

**Review date:** 2026-11-29  
**Scope:** Read-only inspection of the existing CRM and website Supabase projects.  
**Status:** Schema and policy discovery completed; no database, Auth, Storage, Edge Function, or production application changes were made.

## Projects verified

| System | Supabase project | Project ref | State |
|---|---|---|---|
| Alpha Nation CRM | alpha-nation-crm | yzhtisfmlowkcvavgsxd | ACTIVE_HEALTHY |
| Alpha Nation Website | Alpha Nation Website | fyndiedplgyiowqvkfsk | ACTIVE_HEALTHY |

Both projects are separate and must remain separate data sources.

## CRM schema map

The CRM contains the following relevant tables:

- Policies and retention: `public.policies`, `public.lapsed_policies`
- Staff and teams: `public.profiles`, `public.teams`
- Buyers and carrier/campaign setup: `public.buyers`, `public.carriers`, `public.campaigns`, `public.agreements`
- Finance: `public.commissions`, `public.payments`, `public.team_payouts`, `public.chargebacks`
- Audit: `public.audit_log`

All inspected CRM public tables had RLS enabled. Policy rules are role/permission-based and use helpers such as `can_crm(...)`, `is_admin_or_owner()`, and team membership checks. Access is not equivalent to unrestricted access for every signed-in user.

### CRM fields that must never enter an AI prompt or browser payload

The policies table contains highly sensitive customer and payment information, including date of birth, contact details, address, health conditions, medications, Social Security number, bank routing/account details, and beneficiary details. The AI HQ must not fetch or transmit these fields.

The initial dashboard contract is aggregate-only:
- counts by policy approval, first-draft, commission, and retention status
- counts of active teams/profiles and buyers/carriers
- finance totals only after field semantics and permissions are independently reviewed
- no policy numbers, names, phone numbers, emails, DOBs, health data, SSNs, bank details, notes, or recording URLs

## Website schema map

Relevant website tables:

- `public.inquiries`: 4 rows observed
- `public.appointments`: 4 rows observed
- `public.agents`: 5 rows observed
- `public.agent_licenses`: licensing records
- `public.carriers`, `public.service_states`

All inspected website public tables had RLS enabled. Website inquiry and appointment records are readable through a staff-only authenticated policy using `private.is_website_staff()`. Anonymous access is limited to public submission and public reference data; anonymous SELECT access to inquiry and appointment records was not found in the inspected policies.

The initial dashboard contract is aggregate-only:
- inquiry counts grouped by status
- appointment counts grouped by status
- agent counts grouped by status
- active service-state and carrier counts, where permitted
- no names, phone numbers, emails, addresses, ZIP codes, messages, notes, consent records, or individual appointment details

## Aggregate-only baseline observed during review

These are point-in-time counts from read-only aggregate SQL on 2026-11-29. They are not a live dashboard feed.

### CRM policies (108 records)

| Metric | Status | Count |
|---|---|---:|
| Approval | Approved | 55 |
| Approval | Submitted | 38 |
| Approval | Declined | 8 |
| Approval | Cancelled | 6 |
| Approval | Denied | 1 |
| First draft | Pending | 66 |
| First draft | Failed | 22 |
| First draft | Cleared | 20 |
| Commission | Waiting for Draft | 31 |
| Commission | Not Payable | 28 |
| Commission | Paid | 25 |
| Commission | Payable | 21 |
| Commission | Chargeback | 3 |
| Retention | Pending | 57 |
| Retention | Retained | 20 |
| Retention | Retention going | 15 |
| Retention | Cancelled | 10 |
| Retention | Can't be Retained | 4 |
| Retention | Chargeback | 2 |

### Website

| Metric | Status | Count |
|---|---|---:|
| Appointments | New | 4 |
| Inquiries | New | 4 |
| Agents | Pending verification | 5 |

No individual customer records were selected for this baseline.

## Security review findings

Supabase Security Advisors were checked on both projects.

### CRM warnings observed
- Publicly executable SECURITY DEFINER functions in the CRM project, including three salon-related functions.
- Authenticated-executable SECURITY DEFINER functions, including CRM permission helpers and policy-related functions.
- Leaked password protection is disabled.

### Website warning observed
- Leaked password protection is disabled.

These are advisor warnings, not proof of exploitation. They require a separate owner-reviewed security remediation task. This integration work will not change function grants, function security modes, Auth settings, or RLS policies.

## Integration design decisions

1. Keep CRM and website connectors separate, with separate project URLs and credentials.
2. Do not place Supabase service-role or secret keys in HTML, JavaScript shipped to browsers, Git, task logs, or model prompts.
3. Do not use a service-role key as a shortcut around RLS. It bypasses RLS.
4. The preferred production design is a server-side, authenticated, read-only access path with explicit allowlisted aggregate queries and verified owner/staff authorization.
5. Use a dedicated read-only database role or carefully scoped server-side access only after its grants and RLS behavior are reviewed. Do not create that role or modify grants as part of this review.
6. Do not send customer-level data to Ollama or any external model. Only pre-aggregated, non-identifying business metrics may be considered for AI summaries.
7. Treat counts as unavailable rather than zero when a query fails or the caller lacks permission.
8. No writes, customer outreach, policy changes, commission changes, payment execution, or production deployment are in scope.

## Next implementation steps

1. Review the existing deployment architecture and authentication boundary for the AI HQ.
2. Design separate CRM and website aggregate interfaces with strict allowlists.
3. Add mock-backed tests for expected aggregate payloads, authorization failures, missing data, and secret redaction.
4. Implement a server-side connector only after the runtime and secret-storage boundary is confirmed.
5. Verify read-only behavior and RLS enforcement before enabling live dashboard data.

## Current completion boundary

Schema discovery, RLS policy inspection, and aggregate-only baseline queries are complete. No live connection has been installed in the AI HQ yet. No Supabase database changes have been made.
