-- Alpha Nation CRM foundation hardening:
-- - route client policy reads through a team-scoped, masked RPC
-- - prevent Team edits from changing Owner/Admin-only payout metadata
-- - scope lapsed-policy recovery records to their team
-- - let Admins manage Team accounts without granting Owner/Admin escalation

CREATE OR REPLACE FUNCTION public.is_safe_team_permissions(p_permissions jsonb)
RETURNS boolean
LANGUAGE sql
IMMUTABLE
SET search_path = pg_catalog
AS $function$
  SELECT CASE
    WHEN p_permissions IS NULL OR jsonb_typeof(p_permissions) <> 'object' THEN false
    ELSE NOT EXISTS (
      SELECT 1
      FROM jsonb_each(p_permissions) AS sections(section_key, section_value)
      WHERE sections.section_key NOT IN (
        'policies', 'applications', 'leads', 'calls',
        'buyers', 'carriers', 'campaigns', 'quote_calculator'
      )
      OR CASE
        WHEN jsonb_typeof(sections.section_value) <> 'object' THEN true
        ELSE
          EXISTS (
            SELECT 1
            FROM jsonb_each(sections.section_value) AS actions(action_key, action_value)
            WHERE actions.action_key NOT IN ('view', 'create', 'update', 'delete')
               OR jsonb_typeof(actions.action_value) <> 'boolean'
          )
          OR sections.section_value ->> 'delete' = 'true'
      END
    )
  END;
$function$;

-- Owners retain full profile management. Admins can read the roster and
-- update non-self Team profiles only; their permission payload cannot grant
-- deletion, User Management, Team Management, or Owner/Admin privileges.
DROP POLICY IF EXISTS profiles_self_select ON public.profiles;
DROP POLICY IF EXISTS profiles_admin_update ON public.profiles;
DROP POLICY IF EXISTS profiles_self_or_admin_select ON public.profiles;
DROP POLICY IF EXISTS profiles_owner_update ON public.profiles;
DROP POLICY IF EXISTS profiles_admin_update_team_only ON public.profiles;

CREATE POLICY profiles_self_or_admin_select
ON public.profiles
FOR SELECT
TO authenticated
USING (id = auth.uid() OR public.is_admin_or_owner());

CREATE POLICY profiles_owner_update
ON public.profiles
FOR UPDATE
TO authenticated
USING (public.is_owner())
WITH CHECK (public.is_owner());

CREATE POLICY profiles_admin_update_team_only
ON public.profiles
FOR UPDATE
TO authenticated
USING (
  public.is_admin_or_owner()
  AND NOT public.is_owner()
  AND id <> auth.uid()
  AND role = 'Team'
)
WITH CHECK (
  public.is_admin_or_owner()
  AND NOT public.is_owner()
  AND id <> auth.uid()
  AND role = 'Team'
  AND public.is_safe_team_permissions(permissions)
);

-- Admins may read team names to create and assign Team accounts. Other
-- Team users still see only their own team unless explicitly permitted.
DROP POLICY IF EXISTS teams_permission_select ON public.teams;
CREATE POLICY teams_permission_select
ON public.teams
FOR SELECT
TO authenticated
USING (
  public.is_admin_or_owner()
  OR public.can_crm('teams'::text, 'view'::text)
  OR id = public.my_team_id()
);

-- Add team ownership to the recovery queue. Existing linked rows inherit the
-- originating policy's team; unassigned records remain Owner/Admin-only.
ALTER TABLE public.lapsed_policies
  ADD COLUMN IF NOT EXISTS team_id uuid REFERENCES public.teams(id) ON DELETE SET NULL;

UPDATE public.lapsed_policies AS lp
SET team_id = p.team_id
FROM public.policies AS p
WHERE lp.policy_id = p.id
  AND lp.team_id IS NULL
  AND p.team_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS lapsed_policies_team_id_created_at_idx
  ON public.lapsed_policies(team_id, created_at DESC);

DROP POLICY IF EXISTS "Authenticated users can add lapsed policies" ON public.lapsed_policies;
DROP POLICY IF EXISTS "Authenticated users can delete lapsed policies" ON public.lapsed_policies;
DROP POLICY IF EXISTS "Authenticated users can update lapsed policies" ON public.lapsed_policies;
DROP POLICY IF EXISTS "Authenticated users can view lapsed policies" ON public.lapsed_policies;
DROP POLICY IF EXISTS lapsed_policies_team_scope ON public.lapsed_policies;

CREATE POLICY lapsed_policies_team_scope
ON public.lapsed_policies
FOR ALL
TO authenticated
USING (
  public.is_admin_or_owner()
  OR (team_id IS NOT NULL AND team_id = public.my_team_id())
)
WITH CHECK (
  public.is_admin_or_owner()
  OR (team_id IS NOT NULL AND team_id = public.my_team_id())
);

-- The old RPC already masked buyer and payout details for Team users. Expand
-- it only with CRM fields actually needed by forms, reports, audit history and
-- recovery sync. SSN, bank numbers, health history and medications are omitted.
DROP FUNCTION IF EXISTS public.get_policy_records();

CREATE FUNCTION public.get_policy_records()
RETURNS TABLE(
  id uuid,
  customer_name text,
  state text,
  carrier_id uuid,
  buyer_id uuid,
  campaign_id uuid,
  product text,
  plan_type text,
  coverage_amount numeric,
  premium numeric,
  policy_number text,
  effective_date date,
  submitted_at timestamptz,
  approved_at timestamptz,
  approval_status text,
  first_draft_date date,
  first_draft_status text,
  first_premium_amount numeric,
  commission_status text,
  agreed_payout numeric,
  agreement_id uuid,
  agreement_version integer,
  commission_amount numeric,
  chargeback_amount numeric,
  retention_status text,
  retention_month integer,
  notes text,
  created_at timestamptz,
  updated_at timestamptz,
  team_id uuid,
  phone text,
  display_policy_id text,
  premium_frequency text,
  draft_schedule text,
  retention_due_date date,
  internal_notes text
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $function$
  SELECT
    p.id,
    p.customer_name,
    p.state,
    p.carrier_id,
    CASE WHEN public.is_admin_or_owner() THEN p.buyer_id ELSE NULL::uuid END,
    p.campaign_id,
    p.product,
    p.plan_type,
    p.coverage_amount,
    p.premium,
    p.policy_number,
    p.effective_date,
    p.submitted_at,
    p.approved_at,
    p.approval_status,
    p.first_draft_date,
    p.first_draft_status,
    p.first_premium_amount,
    p.commission_status,
    CASE WHEN public.is_admin_or_owner() THEN p.agreed_payout ELSE NULL::numeric END,
    CASE WHEN public.is_admin_or_owner() THEN p.agreement_id ELSE NULL::uuid END,
    CASE WHEN public.is_admin_or_owner() THEN p.agreement_version ELSE NULL::integer END,
    CASE WHEN public.is_admin_or_owner() THEN p.commission_amount ELSE NULL::numeric END,
    p.chargeback_amount,
    p.retention_status,
    p.retention_month,
    p.notes,
    p.created_at,
    p.updated_at,
    p.team_id,
    p.phone,
    p.display_policy_id,
    p.premium_frequency,
    p.draft_schedule,
    p.retention_due_date,
    CASE WHEN public.is_admin_or_owner() THEN p.internal_notes ELSE NULL::text END
  FROM public.policies AS p
  WHERE public.can_crm('policies'::text, 'view'::text)
    AND (
      public.is_admin_or_owner()
      OR p.team_id = public.my_team_id()
    )
  ORDER BY p.created_at DESC
  LIMIT 5000;
$function$;

REVOKE ALL ON FUNCTION public.get_policy_records() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_policy_records() TO authenticated;

-- Keep direct table access unavailable to browser sessions. The CRM uses the
-- safe RPC for reads; id/updated_at remain available for post-save verification
-- and id-based mutations.
REVOKE SELECT ON TABLE public.policies FROM PUBLIC, anon, authenticated;
GRANT SELECT (id, updated_at) ON TABLE public.policies TO authenticated;

-- Team users must not be able to overwrite buyer/payout/internal-note fields
-- that the safe RPC intentionally masks. Preserve existing values on UPDATE
-- and force these fields to NULL on INSERT.
CREATE OR REPLACE FUNCTION public.protect_team_policy_private_fields()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $function$
BEGIN
  IF NOT public.is_admin_or_owner() THEN
    IF TG_OP = 'INSERT' THEN
      NEW.buyer_id := NULL;
      NEW.agreed_payout := NULL;
      NEW.agreement_id := NULL;
      NEW.agreement_version := NULL;
      NEW.commission_amount := NULL;
      NEW.internal_notes := NULL;
    ELSE
      NEW.buyer_id := OLD.buyer_id;
      NEW.agreed_payout := OLD.agreed_payout;
      NEW.agreement_id := OLD.agreement_id;
      NEW.agreement_version := OLD.agreement_version;
      NEW.commission_amount := OLD.commission_amount;
      NEW.internal_notes := OLD.internal_notes;
    END IF;
  END IF;
  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION public.protect_team_policy_private_fields() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS protect_team_policy_private_fields ON public.policies;
CREATE TRIGGER protect_team_policy_private_fields
BEFORE INSERT OR UPDATE ON public.policies
FOR EACH ROW
EXECUTE FUNCTION public.protect_team_policy_private_fields();
