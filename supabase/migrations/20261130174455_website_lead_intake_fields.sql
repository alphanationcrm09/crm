-- Add explicit campaign and consent evidence for new website-sourced CRM leads.
-- Existing lead rows retain the default not_reviewed / no-consent values.

begin;

alter table public.leads
  add column if not exists email text,
  add column if not exists zip_code text,
  add column if not exists city text,
  add column if not exists campaign_interest text,
  add column if not exists qualification_status text not null default 'not_reviewed',
  add column if not exists contact_consent boolean not null default false,
  add column if not exists contact_consent_at timestamptz,
  add column if not exists contact_consent_text text,
  add column if not exists consent_source text,
  add column if not exists marketing_consent boolean not null default false,
  add column if not exists website_submission_id uuid;

do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conname = 'leads_qualification_status_check'
      and conrelid = 'public.leads'::regclass
  ) then
    alter table public.leads add constraint leads_qualification_status_check
      check (qualification_status in ('not_reviewed','intake_complete','qualified','not_qualified','needs_human_review'));
  end if;
end $$;

create unique index if not exists leads_website_submission_id_uidx
  on public.leads (website_submission_id)
  where website_submission_id is not null;

comment on column public.leads.campaign_interest is
  'Consumer-facing Alpha Nation campaign label; campaign_id remains nullable until CRM campaign records are configured.';
comment on column public.leads.qualification_status is
  'intake_complete means required form fields and contact consent were verified; it is not a coverage or service eligibility decision.';
comment on column public.leads.contact_consent is
  'Permission for a response to this specific inquiry only; not consent for unrelated marketing or automated calls/texts.';
comment on column public.leads.marketing_consent is
  'Separate explicit marketing consent. Website lead intake sets this false.';
comment on column public.leads.website_submission_id is
  'Signed website submission idempotency key to prevent duplicate lead creation.';

commit;