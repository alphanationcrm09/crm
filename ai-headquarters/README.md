# Alpha Nation AI Headquarters

## Brand system

The dashboard now uses the approved Alpha Nation AI HQ palette:

- Midnight Navy `#142B4A` — brand structure, navigation and primary controls.
- Glacier White `#F4F8FC` — page canvas and workspace surfaces.
- Orchid Pink `#C078A2` and Soft Rose `#E8B8D1` — highlights and selected states.
- Slate Ink `#202B3A` — body text.

The wolf emblem is an inline SVG vector mark in `index.html`. No raster logo file or base64 image is embedded in the dashboard.

## Current working capabilities

- Bespoke owner command-room interface with the original inline Alpha Nation wolf emblem, dedicated Overview, Departments, Activity, Tasks, Reports, Connections and Local AI navigation, plus eight individual department workspaces.
- Overview metrics distinguish department count, planning-role availability, authenticated business connections and task execution. It does not display sample task counts or simulated activity as real work.
- Eight selectable planning roles: the AI CEO uses a validated built-in consumer customer-acquisition playbook; seven specialist roles share one local Ollama model. These remain planning roles until the execution scheduler and business integrations are implemented and verified.
- Department-specific prompts; the CEO playbook covers the existing insurance and non-insurance campaigns and treats 100 qualified leads/month and 30-40% agent conversion as owner goals, not forecasts or guarantees.
- The legacy local browser planner remains hidden from the owner overview. It is not a persistent task registry and does not execute business actions.
- Separate CRM and Website Supabase sign-in panels.
- CRM and Website aggregate-only Edge Function connectors.
- Browser-side allowlist validation before rendering aggregate metrics.
- CRM finance aggregates remain restricted to authorized owner/admin users with AAL2.
- Website metrics use the caller's JWT, active staff authorization and AAL2 checks.
- Cloudflare Access is required for the private owner console.


## Secure website-to-CRM lead intake

See [CRM-WEBSITE-LEAD-INGEST.md](./CRM-WEBSITE-LEAD-INGEST.md) for the HMAC-authenticated, idempotent consumer lead handoff, required runtime secrets, private reconciliation endpoint, and production verification gates. The ingestion function is source code only until configured and deployed; do not show CRM delivery as live before an end-to-end test.

## Customer-acquisition mission

Alpha Nation AI is being developed to attract and capture US consumers for these existing campaigns: Life Insurance, Final Expense, Home Insurance, Mortgage Protection, Term Life Insurance, Whole Life Insurance, Auto Insurance, ACA Health Insurance, Medicare, Solar and Debt Settlement. Alpha Nation already has its website, CRM, buyer relationships and agent/carrier relationships; the AI HQ's commercial mission is consumer customer acquisition, not finding insurance buyers.

The owner goals are 100 qualified leads per month and 30-40% downstream conversion by appropriately licensed agents. These are targets only. No traffic, ranking, lead volume or conversion result is guaranteed or fabricated.

The intended customer path is: organic discovery → campaign-specific website page → consent-aware visitor assistance → qualification by campaign and supported service/state → secure, idempotent CRM delivery → licensed-agent handoff → measured outcome. The current branch establishes the dashboard structure and planning scope; website AI, CRM write integration, persistent execution queue, automated publishing, Search Console and social platform connections remain implementation work and must not be represented as live until independently tested.

## Automation and approval boundaries

- Local Qwen is available only while the owner's computer and local runtime are available. Public website form capture must remain server-side and independent of the laptop.
- Routine educational content can be prepared automatically; production publication requires the configured compliance review and approval workflow.
- Insurance, Medicare, ACA, solar and debt-settlement claims, contact consent, state/product eligibility and licensed-agent routing require campaign-specific checks.
- Customer contact, marketing calls/texts, CRM writes, production website changes and paid spend must use explicit authorization, recorded consent where required, audit logging and recovery controls.
- No autonomous production actions are enabled by the planning API.

## Live integration status verified 2026-11-30

Supabase project status was checked through the connected management integration:

- CRM project `yzhtisfmlowkcvavgsxd`: `ACTIVE_HEALTHY`; `ai-hq-crm-metrics` is `ACTIVE`, version 1, JWT verification enabled.
- Website project `fyndiedplgyiowqvkfsk`: `ACTIVE_HEALTHY`; `ai-hq-website-metrics` is `ACTIVE`, version 2, JWT verification enabled.

An ACTIVE function status does not prove a successful browser sign-in or a correct CORS origin. Live account-level verification still requires an authorized CRM user and an authorized Website staff user with MFA. Never paste passwords or MFA codes into source control or chat.

## AI agent runtime status

The eight departments are selectable in `agent_runtime.py`. The CEO uses a built-in, validated operating playbook so its 30-day roadmap does not depend on slow long-form inference. The seven specialist departments share one local Ollama model; this is not eight separate models and is not a cloud runtime. Every role is planning-only, the Ollama adapter is restricted to localhost, department output is validated, and no business actions are executed.

Windows setup: run `powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-AlphaNationAI.ps1` from this folder to verify prerequisites, create a private local token and start the bridge. The launcher opens the token file in Notepad for entry into the dashboard.

Run `python agent_runtime.py agents` to list roles, `python agent_runtime.py health` to check the model, and `python agent_runtime.py plan --agent marketing \"Review website SEO\"` to request a sample plan. Do not represent agents as live until the local model has been installed and tested on the owner's machine, the interface is connected to an authenticated local bridge, and health, audit, timeout, permission and approval controls have passed.

## Safety boundary

- No service-role key is exposed in browser code.
- No customer-level records are sent to an AI model.
- No automated calls, SMS, email campaigns, payments, policy binding, commission updates or production database writes are enabled.
- Production changes and regulated insurance actions require explicit human approval and tested controls.
- Keep Cloudflare Access enabled.
- Do not merge the draft development PR until the new Worker deployment and live browser checks are confirmed.

## Local AI dashboard bridge

The dashboard can call the local planning runtime through `local_bridge.py`. The bridge binds only to `127.0.0.1:8765`, requires a 32+ character bearer token, accepts requests only from the exact private dashboard origin, and exposes only model health, role listing, and planning. It has no business-system write credentials. Setup instructions are in `LOCAL-AI-BRIDGE.md`. Do not expose this port through router forwarding or a public tunnel.

## Local task planner

From this directory:

```sh
python orchestrator.py add "Review website SEO and prepare an improvement list"
python orchestrator.py list
python department_manager.py departments
python department_manager.py report
python model_client.py check
python agent_runtime.py agents
python agent_runtime.py health
python agent_runtime.py plan --agent ceo "Prepare this week's company priorities"
python -m unittest discover -s tests -v
```

Task data is local to the machine and excluded from Git. Task routing is deterministic keyword matching, not AI reasoning.
