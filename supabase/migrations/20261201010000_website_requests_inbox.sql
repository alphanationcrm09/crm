-- Preserve each website inquiry and appointment independently from the CRM lead record.
-- A website request can exist even when its phone number already belongs to a CRM lead.

begin;

create table if not exists public.website_requests (
  id uuid primary key default gen_random_uuid(),
  submission_id uuid not null unique,
  request_type text not null check (request_type in ('inquiry', 'appointment')),
  customer_name text not null,
  phone text not null,
  email text,
  state_code char(2),
  zip_code text,
  city text,
  campaign text not null,
  message text,
  residential_address text,
  beneficiary_name text,
  beneficiary_relationship text,
  coverage_amount numeric(12,2),
  preferred_date date,
  preferred_time text,
  customer_timezone text,
  source text not null check (source in ('Website inquiry', 'Website appointment')),
  contact_consent boolean not null default false,
  contact_consent_at timestamptz,
  contact_consent_text text,
  consent_source text,
  referral_consent boolean not null default false,
  referral_consent_at timestamptz,
  referral_consent_text text,
  referral_consent_source text,
  marketing_consent boolean not null default false,
  assigned_agent_id uuid,
  assigned_agent_name text,
  assigned_agent_email text,
  assigned_agent_phone text,
  assigned_agent_state char(2),
  assigned_agent_line_of_authority text,
  match_status text not null default 'unmatched'
    check (match_status in ('new_lead_created', 'possible_match', 'linked', 'not_a_match', 'unmatched')),
  possible_match_lead_id uuid references public.leads(id) on delete set null,
  linked_lead_id uuid references public.leads(id) on delete set null,
  review_notes text,
  reviewed_by uuid references public.profiles(id) on delete set null,
  reviewed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint website_requests_consent_check check (
    contact_consent = true
    and contact_consent_at is not null
    and contact_consent_text is not null
    and consent_source in ('public_inquiry_form', 'public_appointment_form')
  ),
  constraint website_requests_referral_consent_check check (
    (referral_consent = false and referral_consent_at is null and referral_consent_text is null and referral_consent_source is null)
    or
    (referral_consent = true and referral_consent_at is not null and referral_consent_text is not null
      and referral_consent_source in ('public_inquiry_form', 'public_appointment_form'))
  ),
  constraint website_requests_assignment_consent_check check (
    assigned_agent_id is null
    or (referral_consent = true and assigned_agent_name is not null
      and assigned_agent_state is not null and assigned_agent_line_of_authority is not null)
  ),
  constraint website_requests_match_reference_check check (
    (match_status in ('new_lead_created', 'linked') and linked_lead_id is not null)
    or (match_status in ('possible_match', 'not_a_match', 'unmatched') and linked_lead_id is null)
  ),
  constraint website_requests_possible_match_check check (
    (match_status = 'possible_match' and possible_match_lead_id is not null)
    or (match_status <> 'possible_match' and possible_match_lead_id is null)
  )
);

create index if not exists website_requests_created_at_idx
  on public.website_requests (created_at desc);
create index if not exists website_requests_match_status_idx
  on public.website_requests (match_status, created_at desc);
create index if not exists website_requests_phone_idx
  on public.website_requests (phone);

alter table public.website_requests enable row level security;

revoke all on public.website_requests from anon, authenticated;
grant select on public.website_requests to authenticated;
grant update (match_status, possible_match_lead_id, linked_lead_id, review_notes, reviewed_by, reviewed_at, updated_at)
  on public.website_requests to authenticated;
grant all on public.website_requests to service_role;

drop policy if exists website_requests_owner_admin_select on public.website_requests;
create policy website_requests_owner_admin_select
  on public.website_requests for select to authenticated
  using (public.is_admin_or_owner());

drop policy if exists website_requests_owner_admin_update on public.website_requests;
create policy website_requests_owner_admin_update
  on public.website_requests for update to authenticated
  using (public.is_admin_or_owner())
  with check (public.is_admin_or_owner());

comment on table public.website_requests is
  'Private inbox of website inquiries and appointment requests. Request records are retained independently from CRM leads.';
comment on column public.website_requests.submission_id is
  'Signed website submission UUID. Unique idempotency key for safe retries.';
comment on column public.website_requests.match_status is
  'new_lead_created: intake created and linked a new lead; possible_match: phone matched an existing lead and needs owner/admin review; linked: manually linked after review; not_a_match: reviewer rejected the suggested match; unmatched: no CRM lead linked.';
comment on column public.website_requests.contact_consent is
  'Permission to respond to this specific website request only; not unrelated marketing consent.';
comment on column public.website_requests.referral_consent is
  'Separate optional permission for sharing this specific request with a participating professional.';

commit;
