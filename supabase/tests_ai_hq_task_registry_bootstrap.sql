-- Isolated RLS integration-test bootstrap. Never used against production.
do $bootstrap$
begin
  create role anon nologin;
exception when duplicate_object then null;
end
$bootstrap$;
do $bootstrap$
begin
  create role authenticated nologin;
exception when duplicate_object then null;
end
$bootstrap$;
do $bootstrap$
begin
  create role service_role nologin bypassrls;
exception when duplicate_object then null;
end
$bootstrap$;

create schema auth;
create or replace function auth.uid()
returns uuid
language sql
stable
as $function$
  select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
$function$;
grant usage on schema auth to authenticated;
grant execute on function auth.uid() to authenticated;

create table public.profiles (
  id uuid primary key,
  role text not null,
  active boolean not null default true,
  permissions jsonb not null default '{}'::jsonb
);

insert into public.profiles (id, role, active, permissions) values
  ('00000000-0000-4000-8000-000000000001', 'Owner', true, '{}'::jsonb),
  ('00000000-0000-4000-8000-000000000002', 'Admin', true, '{}'::jsonb),
  ('00000000-0000-4000-8000-000000000003', 'Admin', true, '{"ai_hq":{"view":true}}'::jsonb),
  ('00000000-0000-4000-8000-000000000004', 'Admin', true, '{"ai_hq":{"edit":true}}'::jsonb),
  ('00000000-0000-4000-8000-000000000005', 'Team', true, '{}'::jsonb),
  ('00000000-0000-4000-8000-000000000006', 'Team', false, '{}'::jsonb),
  ('00000000-0000-4000-8000-000000000007', 'Admin', true, '{"ai_hq":{"approve":true,"edit":true}}'::jsonb);

-- Mirror the CRM's existing "read own profile" privilege and RLS behavior.
grant select on public.profiles to authenticated;
alter table public.profiles enable row level security;
create policy test_profiles_self_select
  on public.profiles
  for select
  to authenticated
  using (id = auth.uid());

create or replace function public.can_crm(section text, action text default 'view')
returns boolean
language sql
stable
security definer
set search_path = public
as $function$
  select exists (
    select 1
    from public.profiles p
    where p.id = auth.uid()
      and p.active = true
      and (
        p.role = 'Owner'
        or coalesce((p.permissions -> section ->> action)::boolean, false)
        or coalesce((p.permissions -> section)::boolean, false)
      )
  )
$function$;
grant execute on function public.can_crm(text, text) to authenticated;
