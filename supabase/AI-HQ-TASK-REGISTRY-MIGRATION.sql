-- Alpha Nation AI HQ shared task registry (review draft).
-- This file is not applied by CI. It only becomes a timestamped migration
-- through the prepare-ai-hq-task-registry workflow.

create schema if not exists private;
revoke all on schema private from public, anon, authenticated, service_role;
grant usage on schema private to authenticated;

-- Safe AI HQ permission check. Do not call the legacy can_crm() helper for
-- nested ai_hq JSON because its fallback casts the whole JSON object to bool.
create or replace function private.can_ai_hq(p_action text)
returns boolean
language sql
stable
security definer
set search_path = ''
as $function$
  select exists (
    select 1
    from public.profiles p
    where p.id = (select auth.uid())
      and p.active = true
      and (
        p.role = 'Owner'
        or coalesce((p.permissions -> 'ai_hq' ->> p_action)::boolean, false)
      )
  )
$function$;

revoke all on function private.can_ai_hq(text)
  from public, anon, authenticated, service_role;
grant execute on function private.can_ai_hq(text) to authenticated;

create table public.ai_hq_tasks (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  description text not null default '',
  department text not null,
  status text not null default 'queued',
  priority text not null default 'normal',
  created_by uuid not null default auth.uid()
    references public.profiles(id) on delete restrict,
  assigned_to uuid null
    references public.profiles(id) on delete set null,
  due_at timestamptz null,
  plan jsonb not null default '{}'::jsonb,
  approval_required boolean not null default true,
  approval_status text not null default 'pending',
  execution_enabled boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),

  constraint ai_hq_tasks_title_length
    check (char_length(btrim(title)) between 1 and 180),
  constraint ai_hq_tasks_description_length
    check (char_length(description) <= 4000),
  constraint ai_hq_tasks_department
    check (department in (
      'ceo', 'marketing', 'acquisition', 'operations',
      'finance', 'technology', 'customer_care', 'compliance'
    )),
  constraint ai_hq_tasks_status
    check (status in (
      'queued', 'in_progress', 'blocked',
      'awaiting_approval', 'completed', 'cancelled'
    )),
  constraint ai_hq_tasks_priority
    check (priority in ('low', 'normal', 'high', 'urgent')),
  constraint ai_hq_tasks_plan_object
    check (jsonb_typeof(plan) = 'object' and pg_column_size(plan) <= 32768),
  constraint ai_hq_tasks_approval_status
    check (approval_status in ('pending', 'approved', 'rejected')),
  constraint ai_hq_tasks_new_tasks_require_approval
    check (approval_required = true),
  constraint ai_hq_tasks_execution_locked
    check (execution_enabled = false)
);

create index ai_hq_tasks_created_at_idx
  on public.ai_hq_tasks (created_at desc);
create index ai_hq_tasks_department_status_idx
  on public.ai_hq_tasks (department, status, created_at desc);
create index ai_hq_tasks_assigned_to_idx
  on public.ai_hq_tasks (assigned_to);

create table public.ai_hq_task_events (
  id uuid primary key default gen_random_uuid(),
  task_id uuid not null
    references public.ai_hq_tasks(id) on delete restrict,
  actor_id uuid not null
    references public.profiles(id) on delete restrict,
  event_type text not null,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),

  constraint ai_hq_task_events_type
    check (event_type in (
      'created', 'status_changed', 'assigned',
      'plan_updated', 'approval_decision', 'updated'
    )),
  constraint ai_hq_task_events_details_object
    check (jsonb_typeof(details) = 'object' and pg_column_size(details) <= 4096)
);

create index ai_hq_task_events_task_created_idx
  on public.ai_hq_task_events (task_id, created_at desc);

comment on table public.ai_hq_tasks is
  'Shared Alpha Nation AI HQ work queue. Planning only; execution_enabled is permanently false.';
comment on table public.ai_hq_task_events is
  'Append-only metadata history for AI HQ tasks. Do not store customer or policy details here.';

-- Remove inherited/default table privileges, including anonymous and service-role
-- access. The dashboard uses the authenticated owner's/staff JWT and RLS.
revoke all on table public.ai_hq_tasks from public, anon, authenticated, service_role;
grant select, insert, update on table public.ai_hq_tasks to authenticated;

revoke all on table public.ai_hq_task_events from public, anon, authenticated, service_role;
grant select on table public.ai_hq_task_events to authenticated;

alter table public.ai_hq_tasks enable row level security;
alter table public.ai_hq_task_events enable row level security;

create policy ai_hq_tasks_select
  on public.ai_hq_tasks
  for select
  to authenticated
  using (
    (select private.can_ai_hq('view'))
    or (select private.can_ai_hq('edit'))
    or (
      exists (
        select 1
        from public.profiles p
        where p.id = (select auth.uid())
          and p.active = true
      )
      and (
        created_by = (select auth.uid())
        or assigned_to = (select auth.uid())
      )
    )
  );

create policy ai_hq_tasks_insert
  on public.ai_hq_tasks
  for insert
  to authenticated
  with check (
    (select private.can_ai_hq('edit'))
    and created_by = (select auth.uid())
    and approval_required = true
    and approval_status = 'pending'
    and execution_enabled = false
  );

create policy ai_hq_tasks_update
  on public.ai_hq_tasks
  for update
  to authenticated
  using ((select private.can_ai_hq('edit')))
  with check (
    (select private.can_ai_hq('edit'))
    and execution_enabled = false
  );

create policy ai_hq_task_events_select
  on public.ai_hq_task_events
  for select
  to authenticated
  using (
    exists (
      select 1
      from public.ai_hq_tasks t
      where t.id = ai_hq_task_events.task_id
    )
  );

-- updated_at is database-managed; this trigger is invoker-security and can
-- only modify the row already authorized by ai_hq_tasks RLS.
create or replace function private.touch_ai_hq_task_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $function$
begin
  new.updated_at := pg_catalog.now();
  return new;
end;
$function$;

revoke all on function private.touch_ai_hq_task_updated_at()
  from public, anon, authenticated, service_role;

create trigger ai_hq_tasks_touch_updated_at
  before update on public.ai_hq_tasks
  for each row execute function private.touch_ai_hq_task_updated_at();

-- The event writer is intentionally a narrow SECURITY DEFINER trigger:
-- authenticated users have no direct INSERT/UPDATE/DELETE grant on the event
-- table. The function uses a fixed empty search_path, qualified objects,
-- auth.uid() for actor identity, and records metadata only (never task text).
create or replace function private.record_ai_hq_task_event()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_actor uuid := auth.uid();
  v_event_type text := 'updated';
  v_details jsonb := '{}'::jsonb;
  v_change_count integer := 0;
begin
  if v_actor is null then
    raise exception 'An authenticated actor is required for AI HQ task events';
  end if;

  if tg_op = 'INSERT' then
    v_event_type := 'created';
    v_details := jsonb_build_object(
      'department', new.department,
      'status', new.status,
      'priority', new.priority,
      'approval_status', new.approval_status
    );
  else
    if new.status is distinct from old.status then
      v_details := v_details || jsonb_build_object(
        'status', jsonb_build_object('from', old.status, 'to', new.status)
      );
      v_change_count := v_change_count + 1;
      v_event_type := 'status_changed';
    end if;

    if new.assigned_to is distinct from old.assigned_to then
      v_details := v_details || jsonb_build_object(
        'assigned_to_changed', true
      );
      v_change_count := v_change_count + 1;
      if v_change_count = 1 then v_event_type := 'assigned'; end if;
    end if;

    if new.approval_status is distinct from old.approval_status then
      v_details := v_details || jsonb_build_object(
        'approval_status', jsonb_build_object(
          'from', old.approval_status, 'to', new.approval_status
        )
      );
      v_change_count := v_change_count + 1;
      if v_change_count = 1 then v_event_type := 'approval_decision'; end if;
    end if;

    if new.plan is distinct from old.plan then
      v_details := v_details || jsonb_build_object('plan_updated', true);
      v_change_count := v_change_count + 1;
      if v_change_count = 1 then v_event_type := 'plan_updated'; end if;
    end if;

    if new.title is distinct from old.title then
      v_details := v_details || jsonb_build_object('title_changed', true);
      v_change_count := v_change_count + 1;
    end if;

    if new.description is distinct from old.description then
      v_details := v_details || jsonb_build_object('description_changed', true);
      v_change_count := v_change_count + 1;
    end if;

    if new.priority is distinct from old.priority then
      v_details := v_details || jsonb_build_object('priority_changed', true);
      v_change_count := v_change_count + 1;
    end if;

    if v_change_count > 1 then
      v_event_type := 'updated';
    end if;
  end if;

  insert into public.ai_hq_task_events (task_id, actor_id, event_type, details)
  values (new.id, v_actor, v_event_type, v_details);

  return new;
end;
$function$;

revoke all on function private.record_ai_hq_task_event()
  from public, anon, authenticated, service_role;

create trigger ai_hq_tasks_record_event
  after insert or update on public.ai_hq_tasks
  for each row execute function private.record_ai_hq_task_event();

-- A caller must have explicit ai_hq.approve permission to alter approval
-- decisions or remove the approval requirement. Owner is automatically
-- authorized by the existing public.can_crm helper; staff are not.
create or replace function private.guard_ai_hq_task_approval()
returns trigger
language plpgsql
set search_path = ''
as $function$
begin
  if new.id is distinct from old.id
     or new.created_by is distinct from old.created_by
     or new.created_at is distinct from old.created_at then
    raise exception 'AI HQ task identity and creator fields are immutable';
  end if;

  if new.approval_required is distinct from old.approval_required then
    raise exception 'AI HQ tasks always require human approval';
  end if;

  if new.approval_status is distinct from old.approval_status then
    if not (select private.can_ai_hq('approve')) then
      raise exception 'AI HQ approval permission is required for approval decisions';
    end if;
  end if;

  if new.status in ('in_progress', 'completed')
     and new.approval_status is distinct from 'approved' then
    raise exception 'AI HQ tasks must be approved before work starts or completes';
  end if;

  if new.execution_enabled is distinct from false then
    raise exception 'AI HQ task execution is disabled';
  end if;

  return new;
end;
$function$;

revoke all on function private.guard_ai_hq_task_approval()
  from public, anon, authenticated, service_role;

create trigger ai_hq_tasks_guard_approval
  before update on public.ai_hq_tasks
  for each row execute function private.guard_ai_hq_task_approval();
