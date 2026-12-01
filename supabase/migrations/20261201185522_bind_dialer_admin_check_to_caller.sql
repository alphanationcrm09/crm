-- Bind dialer admin checks to the authenticated caller.
-- Keep the legacy UUID argument for compatibility with RLS/API call sites,
-- but never let an authenticated client evaluate another user's privileges.

CREATE OR REPLACE FUNCTION public.dialer_is_admin(uid uuid DEFAULT auth.uid())
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path TO 'pg_catalog', 'public'
AS $function$
  SELECT CASE
    WHEN auth.uid() IS NULL THEN false
    ELSE
      EXISTS (
        SELECT 1
        FROM public.dialer_access
        WHERE user_id = auth.uid()
          AND active = true
          AND role IN ('admin', 'manager', 'supervisor')
      )
      OR EXISTS (
        SELECT 1
        FROM public.profiles
        WHERE id = auth.uid()
          AND active = true
          AND role IN ('Owner', 'Admin')
      )
  END;
$function$;

COMMENT ON FUNCTION public.dialer_is_admin(uuid)
IS 'Checks admin access for the currently authenticated user only. The legacy UUID parameter is retained for compatibility and intentionally ignored.';
