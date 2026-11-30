-- Store explicit, separate permission for referral sharing.
-- Existing records default to no third-party referral permission.

begin;

alter table public.leads
  add column if not exists referral_consent boolean not null default false,
  add column if not exists referral_consent_at timestamptz,
  add column if not exists referral_consent_text text,
  add column if not exists referral_consent_source text;

do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conname = 'leads_referral_consent_evidence_check'
      and conrelid = 'public.leads'::regclass
  ) then
    alter table public.leads add constraint leads_referral_consent_evidence_check
      check (
        (referral_consent = false and referral_consent_at is null and referral_consent_text is null and referral_consent_source is null)
        or
        (referral_consent = true and referral_consent_at is not null and referral_consent_text is not null and referral_consent_source in ('public_inquiry_form','public_appointment_form'))
      );
  end if;
end $$;

comment on column public.leads.referral_consent is
  'Separate optional permission to share this specific request with a participating professional, agency or service provider; not general marketing consent.';
comment on column public.leads.referral_consent_text is
  'Exact optional referral-sharing wording accepted by the visitor.';

commit;