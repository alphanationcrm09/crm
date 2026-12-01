-- Team users may work their own lapsed-policy recovery queue, but they must
-- not be able to delete recovery history. Owner/Admin retain full control.

DROP POLICY IF EXISTS lapsed_policies_team_scope ON public.lapsed_policies;

CREATE POLICY lapsed_policies_admin_all
ON public.lapsed_policies
FOR ALL
TO authenticated
USING (public.is_admin_or_owner())
WITH CHECK (public.is_admin_or_owner());

CREATE POLICY lapsed_policies_team_select
ON public.lapsed_policies
FOR SELECT
TO authenticated
USING (
  team_id IS NOT NULL
  AND team_id = public.my_team_id()
);

CREATE POLICY lapsed_policies_team_insert
ON public.lapsed_policies
FOR INSERT
TO authenticated
WITH CHECK (
  team_id IS NOT NULL
  AND team_id = public.my_team_id()
);

CREATE POLICY lapsed_policies_team_update
ON public.lapsed_policies
FOR UPDATE
TO authenticated
USING (
  team_id IS NOT NULL
  AND team_id = public.my_team_id()
)
WITH CHECK (
  team_id IS NOT NULL
  AND team_id = public.my_team_id()
);
