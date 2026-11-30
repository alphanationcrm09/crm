# Website-to-CRM consumer lead intake

## Purpose

This Edge Function accepts consumer inquiries from the existing Alpha Nation Website Supabase project and creates idempotent rows in the existing Alpha Nation CRM `public.leads` table. It does not acquire insurance buyers and does not modify the website or CRM production databases as part of this source change.

## Request trust model

- The function is server-to-server only. Do not call it from browser code and do not configure public CORS.
- The website Next.js server signs the exact JSON request body with HMAC-SHA256 using `ALPHA_WEBSITE_INGEST_SECRET`.
- The signature is `v1=<lowercase hex HMAC>` over `<unix timestamp>.<raw request body>`.
- The CRM Edge Function rejects missing/invalid signatures and timestamps outside a five-minute window.
- The CRM service-role key is used only inside the Edge Function and is never returned to the website.
- The function is deployed with platform JWT verification disabled only because its own HMAC verification is the authentication boundary. A deployment without the HMAC secret must fail closed.
- Requests are limited to 16 KB, validate the campaign allowlist, require explicit contact consent and use the website submission UUID as an idempotency key.

## CRM mapping

The current CRM lead schema has no dedicated campaign-name, email or website-submission columns. Until a separately reviewed schema migration is approved, the function uses existing fields:

| CRM field | Mapping |
|---|---|
| `lead_id` | `WEB-` plus a stable prefix of the website submission UUID; unique idempotency key |
| `customer_name` | Website full name |
| `phone` | Website phone |
| `state` | Two-letter state code when supplied |
| `source` | `Website` |
| `campaign_id` | `NULL`; the existing CRM campaigns table is buyer-campaign scoped |
| `call_status` | `New` |
| `notes` | Campaign, email, ZIP, source page, submission ID, contact-consent record, appointment request (when applicable), and an initial review note |
| `team_id` | `NULL` until an explicit owner-approved team-routing map exists |

The note makes clear that state/product availability, licensing and eligibility still require human verification. A complete form submission is not a determination that the consumer is legally eligible or that an agent is licensed for that state/product.

No broad marketing consent is inferred. The stored checkbox only authorizes contact about the specific inquiry or appointment, not unrelated marketing or automated calls/texts.

## Retry and reconciliation

The Website project keeps a `[CRM_SYNC_STATUS:...]` marker in the private `internal_notes` field of the inquiry or appointment record. Successful submissions store the CRM lead identifier; missing configuration or delivery failures are recorded as pending. The private `POST /api/internal/crm-sync` route replays pending records with the same website submission ID, so CRM-side idempotency prevents duplicate leads.

The retry route requires the separate `CRM_SYNC_RETRY_SECRET` header. It is not a public website endpoint. The route exists, but a recurring scheduler is a separate deployment step; do not claim automatic background retries until a scheduled local worker or server scheduler is installed and tested.

## Required configuration

1. Set the same random 32+ character `ALPHA_WEBSITE_INGEST_SECRET` as a Supabase Edge Function secret in CRM and a Cloudflare Worker runtime secret in Website.
2. Configure Website Worker runtime variable `CRM_SUPABASE_URL=https://yzhtisfmlowkcvavgsxd.supabase.co`.
3. Configure Website Worker runtime secret `CRM_SYNC_RETRY_SECRET` (a separate random 32+ character value).
4. Keep the existing `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` only in the CRM Edge Function environment. Do not commit or share those values.
5. Deploy the CRM function with JWT verification disabled only after the HMAC secret is configured. The HMAC check must remain enabled.

## Verification checklist before production enablement

- Deno type-check and unit tests pass.
- Verify valid HMAC, tampered body, missing signature, stale/future timestamp, malformed payload, unapproved campaign and missing consent.
- Submit one test inquiry and one appointment using staging/test data; verify exactly one CRM lead appears for each.
- Retry each same submission and confirm no duplicates.
- Disable CRM sync temporarily; confirm the website request remains stored, its sync marker becomes pending, and the retry route can reconcile it after service recovery.
- Confirm owner/admin visibility in the CRM and confirm ordinary staff see only rows allowed by existing CRM policies.
- Verify no customer message bodies, phone numbers, emails, consent strings, signatures or secrets are written to application logs.
- Do not enable live submissions until business/legal review confirms consent, privacy disclosures, retention and campaign rules.

## Current implementation boundary

This code change adds the Edge Function and website server-side caller. It does not deploy the function, configure secrets, modify production database schema, deploy the website Worker, or install the recurring retry scheduler.
