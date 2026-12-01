-- Team policy inserts must retain non-null finance defaults.
-- The public policy RPC masks these fields from Team users, and the update path
-- continues to preserve any existing Owner/Admin finance values.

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
      NEW.agreed_payout := 0;
      NEW.agreement_id := NULL;
      NEW.agreement_version := NULL;
      NEW.commission_amount := NULL;
      NEW.chargeback_amount := 0;
      NEW.internal_notes := NULL;
    ELSE
      NEW.buyer_id := OLD.buyer_id;
      NEW.agreed_payout := OLD.agreed_payout;
      NEW.agreement_id := OLD.agreement_id;
      NEW.agreement_version := OLD.agreement_version;
      NEW.commission_amount := OLD.commission_amount;
      NEW.chargeback_amount := OLD.chargeback_amount;
      NEW.internal_notes := OLD.internal_notes;
    END IF;
  END IF;
  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION public.protect_team_policy_private_fields() FROM PUBLIC, anon, authenticated;
