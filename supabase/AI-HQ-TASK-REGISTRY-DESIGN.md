# AI HQ shared task registry — design draft

**Status:** Design only. No production database objects have been created or changed.

## Goals

Replace the browser-only demonstration queue with a shared, authenticated task register for Alpha Nation's owner and specifically authorized staff. Keep the registry separate from CRM policies, leads, customers, commissions and the public website inquiry database.

The first version stores work requests, plans, assignments, status and an append-only event history. It does not run tasks.

## Existing CRM authorization

The CRM already has `public.profiles` with `role`, `active`, `team_id` and JSONB `permissions`, plus the existing `public.can_crm(section, action)` authorization helper.

The current active profile roles include Owner, Admin and Team. The inspected permission sets do **not** currently grant an `ai_hq` permission. Therefore:
- Owner access is inherited from the existing `can_crm` helper.
- Admin or other staff access must be explicitly granted `permissions.ai_hq.view` and/or `permissions.ai_hq.edit` by an Owner.
- Do not assume every Admin or Team user automatically has access.
- Do not use user-editable `user_metadata` as an authorization source.

The registry will reuse `public.profiles` and its `permissions` JSON, but it will not call the existing `public.can_crm()` helper. A read-only inspection found that helper can cast a nested JSON object to boolean when the requested action is absent. The migration therefore creates a private `private.can_ai_hq(action)` SECURITY DEFINER helper that safely reads only `permissions.ai_hq.<action>`, checks `profiles.active`, and gives Owner automatic access. It does not alter the CRM-wide helper.

## Proposed objects

### `public.ai_hq_tasks`

| Column | Purpose |
| --- | --- |
| `id` | UUID primary key |
| `title` | Required short task title, capped at 180 characters |
| `description` | Task request, capped at 4,000 characters |
| `department` | One of `ceo`, `marketing`, `acquisition`, `operations`, `finance`, `technology`, `customer_care`, `compliance` |
| `status` | `queued`, `in_progress`, `blocked`, `awaiting_approval`, `completed`, `cancelled` |
| `priority` | `low`, `normal`, `high`, `urgent` |
| `created_by` | Authenticated creator; defaults to `auth.uid()` |
| `assigned_to` | Optional staff profile UUID |
| `due_at` | Optional due timestamp |
| `plan` | JSON object containing the planning output only |
| `approval_required` | Defaults to true |
| `approval_status` | `pending`, `approved`, `rejected`, or `not_required` |
| `execution_enabled` | Defaults to false and has a database CHECK that only permits false |
| `created_at`, `updated_at` | Server-managed timestamps |

Indexes: `created_at DESC`, `(department, status, created_at DESC)`, and `assigned_to`.

### `public.ai_hq_task_events`

An append-only history with UUID primary key, task UUID, actor profile UUID, event type, JSON object details, and server-generated timestamp. Event types include `created`, `status_changed`, `assigned`, `plan_updated`, `approval_decision`, and `updated`.

A narrowly scoped trigger should append events when tasks are inserted or updated. Event records are never edited or deleted through the application. The trigger must capture only operational metadata and must not duplicate customer details or full task descriptions into the event log.

## Access control

- Enable RLS on both tables.
- Revoke all privileges on both tables from `anon`.
- Grant `authenticated` only the table operations listed below; never grant DELETE or TRUNCATE.
- Tasks: authenticated users with `ai_hq.view` can read. The creator, assignee, or a user with view permission can see the task; the Owner/explicit `ai_hq.edit` permission controls create and update.
- Insert: require `created_by = auth.uid()`, active profile authorization, and `execution_enabled = false`.
- Update: require active `ai_hq.edit` permission in both USING and WITH CHECK. Keep the execution flag permanently false. The first release should keep write access to authorized owners/managers; agent status-only updates can be a later, separately tested permission.
- Events: authenticated users can read only events for tasks they are allowed to see. Do not grant direct INSERT, UPDATE or DELETE on the event table. A private, fixed-purpose trigger writer may append the event; if a SECURITY DEFINER trigger is used, put it in an unexposed schema, set an empty/fixed search path, use only schema-qualified object names, verify the caller with `auth.uid()`, revoke public execute, and test its behavior under real JWT roles.
- Do not use a service-role key in the dashboard or local bridge.
- Do not create an AI HQ-specific role that bypasses the existing profile/permission system.

## Data and automation boundaries

- Never put customer names, phone numbers, dates of birth, policy numbers, lead records, call recordings, credentials or other customer-level information in the task title, description, plan or event details.
- Use only aggregate or operational context that is approved for AI planning.
- Approval status is a workflow field only. Approving a task does not execute it.
- The database CHECK constraint on `execution_enabled` must remain false. No CRM writes, emails, SMS, phone calls, payouts, policy binding or deployments are enabled by this registry.
- Local demo tasks already in the browser are not automatically imported; the owner will choose which clean task briefs to create in the shared registry.

## Test requirements before any production migration

1. Anonymous requests cannot select, insert, update or delete either table.
2. Owner can create, view and update tasks.
3. Admin without `ai_hq` permission cannot read or change tasks.
4. Admin with explicit `ai_hq.view` can read but cannot change tasks.
5. Admin with explicit `ai_hq.edit` can create and update tasks.
6. A user cannot spoof `created_by`, impersonate another actor, or set `execution_enabled = true`.
7. A user without view permission cannot read task events for another task.
8. The task event trigger records the correct actor and event type; callers cannot edit or delete events.
9. Deactivation of a profile immediately blocks registry access through the authorization helper.
10. Security, performance and database health checks report no new critical findings.

## Implementation gate

The Windows workstation did not have a usable Supabase CLI. The npm package download was incomplete (the Windows shim was present without the companion binary), and no local timestamped migration was created.

A repository workflow, `.github/workflows/prepare-ai-hq-task-registry.yml`, now uses the official Supabase CLI 3.4.0 on a GitHub-hosted runner to run `supabase migration new ai_hq_shared_task_registry`, copy this reviewed draft into the CLI-generated timestamped file, and upload that file as a short-lived review artifact. The workflow has no Supabase credentials, does not link a hosted project, and never runs `db push` or applies DDL.

The 11 static checks in `supabase/tests_ai_hq_task_registry.py` pass locally. Live RLS tests against a disposable/test database are still required before production review. **Do not apply this DDL to the production CRM until the Owner explicitly approves that production database change.**
