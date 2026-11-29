# Alpha Nation AI HQ — Deployment and activation gate

## Verified state (2026-11-30)

- GitHub development branch: `feat/alpha-nation-ai-hq-foundation`.
- Draft PR #4 remains open and unmerged.
- CRM Supabase project is `ACTIVE_HEALTHY`; `ai-hq-crm-metrics` is ACTIVE (version 1, JWT verification on).
- Website Supabase project is `ACTIVE_HEALTHY`; `ai-hq-website-metrics` is ACTIVE (version 2, JWT verification on).
- The dashboard has separate browser sign-in panels and strict aggregate response validation.
- Cloudflare Access must remain enabled on the owner console.

## Required deployment verification

1. Confirm Cloudflare's Git integration is building the intended branch and the configured root directory is `ai-headquarters`.
2. Confirm the latest commit has a successful Cloudflare Worker deployment, not only a GitHub Actions test run.
3. Open the Worker through Cloudflare Access and verify the updated Glacier White / Midnight Navy / Orchid UI and inline SVG wolf.
4. Sign in with an authorized CRM staff account and verify aggregate policy metrics.
5. Test CRM finance visibility using an authorized owner/admin with AAL2 and a non-admin account.
6. Sign in to the Website project with authorized staff and verify MFA/AAL2 behavior and aggregate inquiry/appointment metrics.
7. Confirm failed authentication, missing CORS origin, invalid payloads and unavailable sources remain visibly disconnected; never convert errors into zero counts.
8. Confirm no customer-level fields are rendered or sent to an AI model.

## Origin secret

The Edge Functions are deployed and ACTIVE, but the configured `AI_HQ_ALLOWED_ORIGIN` value cannot be read through the connected Supabase tools. Verify in each Supabase project's Edge Function secrets settings that it exactly matches the deployed HTTPS Worker origin. Do not use a wildcard, guessed origin, or disable authentication.

## AI runtime activation

The local adapter uses Ollama at `127.0.0.1:11434` and defaults to `qwen2.5:3b`. It must be installed and running on the intended host, with the model installed, before planning requests can use it. A browser-hosted Cloudflare Worker cannot reach a user's localhost machine as a shared server runtime.

The current model adapter is planning-only. Before any department agent is considered live, it needs:
- a defined department prompt and permitted data/tools;
- authenticated server-side runtime, with secrets kept out of the browser;
- per-tool authorization and least-privilege credentials;
- immutable audit logging and traceable task ownership;
- timeouts, bounded retries, idempotency and failure handling;
- human approval for external communications, customer records, insurance decisions, payments, commissions and production changes;
- end-to-end tests using synthetic records.

Do not turn on outbound calls, SMS, email, policy changes, payments or autonomous production writes as part of a visual deployment.

## Existing security findings

The CRM Security Advisor currently reports callable SECURITY DEFINER functions in the existing application and disabled leaked-password protection. These findings require a separate function-by-function impact review. Do not bulk-revoke functions or change auth settings as part of the AI HQ visual rollout, because existing CRM and salon workflows could break.
