# Website Metrics Connector — Deployment Candidate

Status: source committed to the AI HQ feature branch only. It is NOT deployed and is not connected to the dashboard.

## Project boundary

This function belongs in the Alpha Nation WEBSITE Supabase project:
- Project ref: `fyndiedplgyiowqvkfsk`
- Source path in this repository: `supabase/functions/ai-hq-website-metrics/index.ts`

It must not be deployed to the CRM project. It is kept in the AI HQ feature branch so the integration code and review documentation stay together. Deploy it only with the website project's Supabase CLI link/project selection.

## Authentication and access

- Requires a caller-supplied Supabase access token and validates it through Supabase Auth.
- Uses the website project's public anon key and forwards the caller's JWT to PostgREST.
- The existing RLS policy on `inquiries`, `appointments`, and `agents` calls `private.is_website_staff()`.
- That function requires JWT assurance level `aal2` and an active `public.staff_roles` row with role owner, admin, or staff.
- No service-role key is used and there is no elevated-privilege fallback.
- If RLS denies access, the endpoint fails closed.

## Data returned

Only aggregate status counts for:
- `inquiries.status`
- `appointments.status`
- `agents.status`

The function selects `id` and `created_at` only to provide stable pagination; neither is returned. It does not select names, email addresses, phone numbers, addresses, message content, or other customer-level fields.

The response includes a generated timestamp and explicit flags that no customer-level data was included and no automated actions were executed.

## Required configuration before deployment

1. Confirm the exact origin of the AI HQ dashboard.
2. Set `AI_HQ_ALLOWED_ORIGIN` to that exact origin in the WEBSITE Supabase project's Edge Function secrets.
3. Confirm the website project's standard `SUPABASE_URL` and `SUPABASE_ANON_KEY` Edge Function environment values are present.
4. Do not set or use `SUPABASE_SERVICE_ROLE_KEY`.
5. Deploy to a staging environment first and test:
   - no Authorization header: 401;
   - invalid or expired JWT: 401;
   - valid JWT without `aal2`: RLS must deny access;
   - valid `aal2` JWT without active staff role: RLS must deny access;
   - active staff account with `aal2`: aggregate counts only;
   - browser origin mismatch: 403;
   - large dataset beyond 20,000 visible rows: 413, never partial counts.
6. Compare owner-level totals with independently run, authorized aggregate SQL queries before enabling dashboard display.

Typical deployment commands after review, from a trusted local terminal with Supabase CLI:

```bash
supabase link --project-ref fyndiedplgyiowqvkfsk
supabase functions deploy ai-hq-website-metrics
supabase secrets set AI_HQ_ALLOWED_ORIGIN=https://YOUR-APP-ORIGIN
```

These are instructions only. No deployment has been performed. Do not paste keys, JWTs, or credentials into GitHub, source files, chat, or the browser dashboard.

## Known constraints

- Uses bounded deterministic pagination (maximum 20,000 visible rows per table) and fails closed above that limit.
- It is read-only. It does not manage appointments, contact leads, change agent records, or trigger business actions.
- Website counts are separate from CRM counts. They must not be combined into a single total because they represent different business entities.
- The endpoint must not be called until its exact origin, staging deployment, MFA enforcement, and RLS behavior are verified.
