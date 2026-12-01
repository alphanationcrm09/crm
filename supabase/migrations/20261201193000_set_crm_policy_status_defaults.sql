-- Avoid creating new policies with legacy Pending defaults when the CRM
-- presents Not Made / Waiting for Draft / Retention going to its users.

ALTER TABLE public.policies
  ALTER COLUMN first_draft_status SET DEFAULT 'Not Made';

ALTER TABLE public.policies
  ALTER COLUMN commission_status SET DEFAULT 'Waiting for Draft';

ALTER TABLE public.policies
  ALTER COLUMN retention_status SET DEFAULT 'Retention going';
