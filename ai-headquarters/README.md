# Alpha Nation AI Headquarters — Local CEO Planner

## Current capability

This first CEO component is a local, deterministic task planner. It routes an owner-written task to a department, assigns a risk label, stores a local JSON queue, and appends an audit event. It does not call an AI model, connect to the CRM, send messages, make calls, modify customer records, or execute tasks.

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

## Next integration milestone

Add a model adapter behind a permission-checked interface, then add read-only CRM data contracts. Keep outbound messaging, payments, production database writes and regulated insurance actions disabled unless a separate reviewed authorization flow is implemented.

## Supabase data integration review

Read the schema, RLS, aggregate baseline, security findings, and proposed safe integration boundary in [DATA-INTEGRATION-REVIEW.md](./DATA-INTEGRATION-REVIEW.md). The two existing Supabase projects were inspected read-only. No live connector, database change, secret, or customer-level data access has been added.


## Aggregate data contract foundation

The dependency-free [data_contracts.py](./data_contracts.py) module validates strict aggregate-only payloads for separate CRM and website sources. It rejects customer-level fields and treats failed or unconnected sources as unavailable rather than zero. It does not connect to Supabase or make network requests. See [AGGREGATE-DATA-CONTRACTS.md](./AGGREGATE-DATA-CONTRACTS.md) for the implementation boundary and tests.
