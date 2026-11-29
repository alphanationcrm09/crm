# Alpha Nation AI HQ — Deployment Gate

## Current state

The dashboard and read-only connector source are in the development branch. The dashboard is not deployed, and neither metrics Edge Function is deployed. Production CRM and website databases have not been modified.

## Required before deployment

1. Choose and verify the final HTTPS origin that will serve `ai-headquarters/index.html`.
2. Ensure the owner console is hosted only on a controlled origin. Do not use a guessed or temporary URL.
3. Configure the exact origin as `AI_HQ_ALLOWED_ORIGIN` in the CRM project and separately in the website project using an authorized Supabase project settings interface.
4. Verify the secret is not committed to Git, exposed in browser code, or set to a wildcard.
5. Deploy `ai-hq-crm-metrics` only to the CRM project.
6. Deploy `ai-hq-website-metrics` only to the website project.
7. Test with a non-admin CRM user, CRM owner/admin with MFA, website staff without AAL2, and website staff with AAL2.
8. Confirm no customer-level fields are returned and that financial metrics remain hidden for unauthorized CRM users.
9. Review Supabase Security Advisor findings before production launch.

## Current tooling limitation

The connected Supabase management actions available to this workflow support function deployment and project inspection but do not expose a project-secret-setting operation. Therefore the exact origin secret cannot currently be configured through the available integration. Do not deploy the connectors with wildcard CORS, guessed origin values, or weakened authentication.

## AI runtime and automation gate

The local Ollama adapter is source code only. Install and run a local model on a suitable machine before enabling model calls. Keep task execution disabled until every tool has an explicit permission boundary, audit trail, timeout, retry policy, and owner approval rule.

## Production safety

- No service-role key in browser code.
- No customer PII in AI prompts or aggregate dashboards.
- No automatic outbound campaigns, calls, payments, commission updates, or production database writes.
- Use a staging project or test records for end-to-end verification.
- Keep the development pull request separate from production until review and verification are complete.
