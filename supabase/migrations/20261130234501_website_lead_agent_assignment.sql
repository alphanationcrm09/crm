-- Store the verified website-agent assignment on a CRM lead.
-- Assignment is only allowed when the visitor separately consented to referral sharing.

begin;

alter table public.leads
  add column if not exists assigned_agent_id uuid,
  add column if not exists assigned_agent_name text,
  add column if not exists assigned_agent_email text,
  add column if not exists assigned_agent_phone text,
  add column if not exists assigned_agent_state char(2),
  add column if not exists assigned_agent_line_of_authority text,
  add column if not exists agent_assignment_status text not null default 'unassigned';

do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conname = 'leads_agent_assignment_status_check'
      and conrelid = 'public.leads'::regclass
  ) then
    alter table public.leads add constraint leads_agent_assignment_status_check
      check (agent_assignment_status in ('unassigned','assigned','needs_human_review'));
  end if;
  if not exists (
    select 1 from pg_constraint
    where conname = 'leads_agent_assignment_consent_check'
      and conrelid = 'public.leads'::regclass
  ) then
    alter table public.leads add constraint leads_agent_assignment_consent_check
      check (
        (agent_assignment_status = 'assigned'
          and referral_consent = true
          and assigned_agent_id is not null
          and assigned_agent_name is not null
          and assigned_agent_state is not null
          and assigned_agent_line_of_authority is not null)
        or
        (agent_assignment_status <> 'assigned'
          and assigned_agent_id is null
          and assigned_agent_name is null
          and assigned_agent_email is null
          and assigned_agent_phone is null
          and assigned_agent_state is null
          and assigned_agent_line_of_authority is null)
      );
  end if;
end $$;

create index if not exists leads_assigned_agent_status_idx
  on public.leads (assigned_agent_id, agent_assignment_status)
  where assigned_agent_id is not null;

comment on column public.leads.assigned_agent_id is
  'UUID of the verified partner agent from the website agent registry; no cross-project foreign key exists.';
comment on column public.leads.agent_assignment_status is
  'assigned only when referral consent and a current verified state/line-of-authority match are present.';

commit;