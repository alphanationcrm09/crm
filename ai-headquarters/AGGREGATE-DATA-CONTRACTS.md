# Aggregate data contract — implementation notes

## Implemented module

`data_contracts.py` is a dependency-free Python validation layer for future server-side source adapters. It does not make network requests or connect to Supabase.

### Allowed aggregate groups

CRM:
- `policies`
- `draft_status`
- `commission_status`
- `retention_status`

Website:
- `appointments`
- `inquiries`
- `agents`

Every row must contain exactly three keys: `metric`, `category`, and `total`. Extra keys are rejected, including any customer-level field. Totals must be non-negative integers. Payloads are bounded to 100 rows per source and category labels to 80 characters.

### Failure behavior

A source that is not connected or cannot be read is represented as `status: unavailable` with `metrics: null`. It is never represented as zero. CRM and website summaries stay separate; there is no join of customer records.

### Safety invariants

- No Supabase URL, API key, service-role key, JWT, or credential is stored here.
- No browser-side database access is introduced.
- No database writes, RPC calls, customer-level reads, or outbound actions are implemented.
- No raw data is sent to a language model.
- The snapshot reports `customer_level_data_included: false` and `automated_actions_executed: 0`.

## Why no Edge Function was deployed

The CRM project already contains numerous active Edge Functions for the dialer, user administration, and related operations. The website project currently has no Edge Functions. Deploying or replacing functions in either live project without an agreed authentication and deployment boundary would create avoidable production risk.

The next deployment step requires an owner-reviewed choice of hosting boundary and a narrowly scoped read-only database role or equivalent permission design. Do not use a service-role key as a shortcut around RLS.

## Tests

Run from the repository root:

```sh
python -m unittest discover -s ai-headquarters/tests -v
```

Tests cover allowlists, exact field shapes, row-level data rejection, invalid counts, bounded responses, unavailable-source behavior, and separation of CRM and website data.
