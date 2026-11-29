# CRM Metrics Connector — Deployment Candidate

Status: source committed to the AI HQ feature branch only. It is NOT deployed and is not connected to the dashboard.

## What it does

- Requires a caller-supplied Supabase access token.
- Validates the token with Supabase Auth.
- Uses the public anon key and forwards the caller's JWT to PostgREST.
- Reads only approved status columns from `public.policies`.
- Lets the existing `policies_permission_select` RLS policy decide which policy rows the caller can see. Team-scoped users therefore receive only the rows already visible to them.
- Returns policy approval and first-draft status counts to users permitted by the existing policy RLS.
- Returns commission and retention aggregates only when the authenticated caller passes the existing `is_admin_or_owner()` check. If that check errors or returns false, financial metrics are omitted rather than exposed.
- Returns no policy IDs, names, contact details, dates of birth, addresses, health details, SSNs, banking data, or other customer-level fields.
- Performs no writes and triggers no business actions.

## Why the website is not included yet

The website's staff policy requires an MFA-authenticated JWT with `aal2` and an active row in `public.staff_roles`. A separate website-project connector must preserve that policy and use only the website's own project credentials. It should be implemented and tested separately rather than combining two projects or weakening either project's RLS.

## Required configuration before deployment

1. Confirm the exact production origin used by the AI HQ dashboard.
2. Set `AI_HQ_ALLOWED_ORIGIN` to that exact origin in the CRM Supabase Edge Function secrets.
3. Confirm the project's standard `SUPABASE_URL` and `SUPABASE_ANON_KEY` Edge Function environment values are present.
4. Do not set or use `SUPABASE_SERVICE_ROLE_KEY`.
5. Deploy only to a test/staging project first, then test with:
   - no Authorization header (must return 401);
   - expired/invalid JWT (must return 401);
   - valid user without policy view permission (must return no data);
   - valid team-scoped user (must see only the rows allowed by RLS);
   - owner/admin with the appropriate permissions;
   - browser origin not matching the configured origin (must return 403).
6. Compare owner-level aggregate counts with a separately run, authorized SQL aggregate query before enabling the dashboard.

Typical deployment command after review:

```bash
supabase functions deploy ai-hq-crm-metrics
supabase secrets set AI_HQ_ALLOWED_ORIGIN=https://YOUR-APP-ORIGIN
```

Do not paste keys or JWTs into GitHub, source files, chat, or the browser dashboard. The deployment commands are instructions only; no deployment has been performed.

## Known constraints

- The endpoint currently uses bounded pagination (maximum 20,000 visible policy rows per status query) and fails closed above that limit.
- Counts are computed per authenticated caller, so team-scoped users should not interpret them as company-wide totals.
- Financial aggregates are owner/admin-only; team-level staff do not receive commission or retention counts.
- The connector is read-only. It does not enable AI decisions, outreach, policy changes, payments, or task execution.
- The endpoint must not be called until its exact allowed origin, authentication behavior, and staging tests have been verified.
