-- The CRM policy form uses "Not Made" as its customer-facing label for a draft
-- that has not yet cleared. Keep legacy "Pending" rows valid while allowing the
-- exact value written by the form.

ALTER TABLE public.policies
  DROP CONSTRAINT IF EXISTS policies_first_draft_status_check;

ALTER TABLE public.policies
  ADD CONSTRAINT policies_first_draft_status_check
  CHECK (
    first_draft_status = ANY (
      ARRAY['Pending', 'Not Made', 'Cleared', 'Failed']::text[]
    )
  );
