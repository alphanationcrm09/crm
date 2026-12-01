-- Keep the legacy permission helper consistent with can_crm().
-- Compare JSONB permission leaves instead of casting a permissions object
-- directly to boolean. Also normalize the legacy "edit" action to "update".

CREATE OR REPLACE FUNCTION public.has_crm_permission(section text, action text DEFAULT 'view'::text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path TO 'pg_catalog', 'public'
AS $function$
  SELECT EXISTS (
    SELECT 1
    FROM public.profiles AS p
    WHERE p.id = auth.uid()
      AND p.active = true
      AND (
        p.role = 'Owner'
        OR COALESCE(
          p.permissions -> section -> (
            CASE WHEN action = 'edit' THEN 'update' ELSE action END
          ) = 'true'::jsonb,
          false
        )
        OR COALESCE(
          p.permissions -> section = 'true'::jsonb,
          false
        )
      )
  );
$function$;
