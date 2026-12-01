-- Fix CRM permission checks for nested JSON permission objects.
-- The previous helper attempted to cast an entire nested JSON object to boolean,
-- which raised "cannot cast jsonb object to type boolean" for current Team/Admin profiles.
-- RLS UPDATE policies call the action "edit", while profile permission objects store "update".

CREATE OR REPLACE FUNCTION public.can_crm(section text, action text DEFAULT 'view'::text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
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

-- Older Team profiles were created before the permission UI removed delete access.
-- Normalize only Team permissions that currently contain an enabled delete action.
UPDATE public.profiles AS p
SET permissions = (
  SELECT COALESCE(
    jsonb_object_agg(
      section_item.key,
      CASE
        WHEN jsonb_typeof(section_item.value) = 'object'
        THEN jsonb_set(section_item.value, '{delete}', 'false'::jsonb, true)
        ELSE section_item.value
      END
    ),
    '{}'::jsonb
  )
  FROM jsonb_each(COALESCE(p.permissions, '{}'::jsonb)) AS section_item(key, value)
)
WHERE p.role = 'Team'
  AND EXISTS (
    SELECT 1
    FROM jsonb_each(COALESCE(p.permissions, '{}'::jsonb)) AS section_item(key, value)
    WHERE jsonb_typeof(section_item.value) = 'object'
      AND section_item.value -> 'delete' = 'true'::jsonb
  );
