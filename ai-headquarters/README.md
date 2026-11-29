# Alpha Nation AI Headquarters — Local CEO Planner

## Brand palette

The dashboard uses the approved Alpha Nation AI HQ palette:

- Cream `#F5EFE6` — main page background.
- Ink `#251F24` — primary text and high-contrast controls.
- Orchid Pink `#B96D9B` — primary actions, active elements and emphasis.
- Muted Taupe `#D8C9BE` — borders, dividers and secondary status styling.

Supporting surface shades are tints of Cream, Ink and Orchid Pink. The dashboard does not use a separate bright green, blue, or gold status palette.

## Deployment gate

See [DEPLOYMENT-GATE.md](./DEPLOYMENT-GATE.md) for the exact hosting, origin-secret, staging, authorization and security checks required before live deployment.

## Current capability

This first CEO component is a local, deterministic task planner. It routes an owner-written task to a department, assigns a risk label, stores a local JSON queue, and appends an audit event. It does not call an AI model, connect the dashboard to live Supabase data, send messages, make calls, modify customer records, or execute tasks.

## Requirements

- Python 3.10 or newer
- No third-party Python packages

## Run

From this directory:

```sh
python orchestrator.py add "Review website SEO and prepare an improvement list"
python orchestrator.py list
```

Task data is written to `data/tasks.json` and `data/audit.jsonl` on the local machine. These files are excluded from Git.

## Safety model

- Routine requests are queued only; they are not executed.
- Requests matching restricted actions are marked `awaiting_approval`.
- Production, credentials, customer-data and schema-sensitive work is marked for review.
- `execution_enabled` remains false for every task in this milestone.
- Routing is keyword-based and deterministic, not AI reasoning.

## Supabase data integration review

Read the schema, RLS, aggregate baseline, security findings, and proposed safe integration boundary in [DATA-INTEGRATION-REVIEW.md](./DATA-INTEGRATION-REVIEW.md). Both existing Supabase projects were inspected read-only. No database changes or production deployments were made.

## Aggregate data contracts

The dependency-free [data_contracts.py](./data_contracts.py) module validates strict aggregate-only payloads for separate CRM and website sources. It rejects customer-level fields and treats failed or unconnected sources as unavailable rather than zero. See [AGGREGATE-DATA-CONTRACTS.md](./AGGREGATE-DATA-CONTRACTS.md).

## Connector deployment candidates

Two read-only Edge Function source files have been added but are NOT deployed and are NOT connected to the dashboard:

- [CRM metrics connector instructions](./CRM-METRICS-CONNECTOR.md) — reads policy status columns using the caller's CRM JWT and existing CRM RLS.
- [Website metrics connector instructions](./WEBSITE-METRICS-CONNECTOR.md) — reads inquiry, appointment and agent statuses using the caller's website JWT; existing RLS requires MFA assurance level `aal2` and an active staff role.

Connector source paths are in the repository's `supabase/functions/` directory. The website function must be deployed to the WEBSITE Supabase project, while the CRM function belongs in the CRM project. Never use a service-role key for either endpoint. Exact dashboard origin configuration, staging deployment, MFA/RLS tests, and owner verification remain required before live use.

## Current boundary

No AI model is running, no Supabase connector is deployed, no live dashboard data is displayed, and no automated business action is enabled. Outbound messaging, payments, production database writes and regulated insurance actions remain disabled pending separate reviewed authorization.

## Browser connection layer

The dashboard now includes separate CRM and website sign-in panels in `index.html`, with the client adapter in `connectors.js`. It embeds each project's public `sb_publishable_` key (designed for browser use) and still requires an authorized user's own login. Sessions are memory-only (`persistSession: false`); passwords and MFA codes are cleared after sign-in and are not stored. Website sign-in attempts an authenticator MFA challenge when the session is not already at `aal2`.

The browser validates the connector response against the aggregate-only allowlist before rendering counts. The two projects remain separate. This layer is a client adapter only: it does not deploy the Edge Functions, configure CORS origins, or make the endpoints live. Both connectors remain unavailable until deployed and tested in staging with the final dashboard origin. Do not host this owner console publicly without adding an access-control boundary.

## Security hardening and deployment gate

A source-level review confirmed the CRM policy SELECT RLS condition is permission-gated and team-scoped. The CRM metrics connector now applies an additional owner/admin check before returning commission or retention aggregates; failure to verify admin status omits those metrics. Website metrics continue to rely on the website project's existing AAL2 + active staff-role RLS. Both connectors use caller JWTs and no service-role key.

A Deno CI workflow now type-checks both Edge Function entrypoints. The Python workflow covers dashboard structure and data-contract checks. Neither CI workflow proves live Supabase behavior.

**Deployment remains intentionally blocked** until the actual AI HQ hosting origin is known and can be configured as the exact `AI_HQ_ALLOWED_ORIGIN` secret in each Supabase project. The available Supabase integration can deploy functions but does not expose a secret-setting operation. Do not deploy with a wildcard or guessed origin. The CRM and website connector endpoints are not deployed; production databases and existing Edge Functions have not been changed by this AI HQ work.
