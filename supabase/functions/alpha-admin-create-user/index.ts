import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Content-Type": "application/json",
};
const out = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: cors });

const adminManagedSections = new Set([
  "policies",
  "applications",
  "leads",
  "calls",
  "buyers",
  "carriers",
  "campaigns",
  "quote_calculator",
]);
const permissionActions = new Set(["view", "create", "update", "delete"]);

function isSafeTeamPermissions(value: unknown): value is Record<string, Record<string, boolean>> {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  return Object.entries(value as Record<string, unknown>).every(([section, access]) => {
    if (!adminManagedSections.has(section) || !access || typeof access !== "object" || Array.isArray(access)) {
      return false;
    }
    const actions = Object.entries(access as Record<string, unknown>);
    return actions.every(([action, enabled]) =>
      permissionActions.has(action)
      && typeof enabled === "boolean"
      && !(action === "delete" && enabled === true)
    );
  });
}

Deno.serve(async (req) => {
  try {
    if (req.method === "OPTIONS") return new Response("ok", { status: 200, headers: cors });
    if (req.method !== "POST") return out({ error: "POST required" }, 405);

    const authorization = req.headers.get("Authorization");
    if (!authorization) return out({ error: "Unauthorized" }, 401);

    const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
    const supabaseUrl = Deno.env.get("SUPABASE_URL");
    if (!serviceKey || !supabaseUrl) return out({ error: "User management is not configured" }, 503);

    const admin = createClient(supabaseUrl, serviceKey, {
      auth: { autoRefreshToken: false, persistSession: false },
    });
    const token = authorization.replace(/^Bearer\s+/i, "");
    const { data: { user }, error: userError } = await admin.auth.getUser(token);
    if (userError || !user) return out({ error: "Unauthorized" }, 401);

    const { data: actor, error: actorError } = await admin
      .from("profiles")
      .select("role,active")
      .eq("id", user.id)
      .single();

    if (actorError || !actor?.active || !["Owner", "Admin"].includes(actor.role)) {
      return out({ error: "Owner or Admin access required" }, 403);
    }

    const body = await req.json().catch(() => null);
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return out({ error: "Invalid request body" }, 400);
    }

    const email = String(body.email || "").trim().toLowerCase();
    const password = String(body.password || "");
    const full_name = String(body.full_name || "").trim();
    const team_id = body.team_id || null;
    const requestedRole = String(body.role || "Team");

    if (!email || !password || !full_name) {
      return out({ error: "Name, email and password are required" }, 400);
    }
    if (password.length < 8) return out({ error: "Password must be at least 8 characters" }, 400);
    if (!["Team", "Admin"].includes(requestedRole)) return out({ error: "Invalid role" }, 400);
    if (actor.role !== "Owner" && requestedRole !== "Team") {
      return out({ error: "Admins may create Team accounts only" }, 403);
    }
    if (requestedRole === "Team" && !team_id) {
      return out({ error: "A team is required for Team users" }, 400);
    }

    const permissions = body.permissions && typeof body.permissions === "object" && !Array.isArray(body.permissions)
      ? body.permissions
      : {};
    if (actor.role === "Admin" && !isSafeTeamPermissions(permissions)) {
      return out({ error: "Admins may grant only Team view/create/update permissions for approved CRM modules" }, 403);
    }

    if (team_id) {
      const { data: team, error: teamError } = await admin
        .from("teams")
        .select("id")
        .eq("id", team_id)
        .eq("active", true)
        .single();
      if (teamError || !team) return out({ error: "Invalid or inactive team" }, 400);
    }

    const role = actor.role === "Owner" && requestedRole === "Admin" ? "Admin" : "Team";
    const { data: created, error: createError } = await admin.auth.admin.createUser({
      email,
      password,
      email_confirm: true,
      user_metadata: { full_name },
    });
    if (createError || !created.user) {
      return out({ error: createError?.message || "Could not create user" }, 400);
    }

    const { error: profileError } = await admin.from("profiles").upsert({
      id: created.user.id,
      email,
      full_name,
      role,
      active: true,
      team_id,
      permissions,
    }, { onConflict: "id" });

    if (profileError) {
      await admin.auth.admin.deleteUser(created.user.id);
      return out({ error: profileError.message }, 400);
    }

    return out({ ok: true, user_id: created.user.id });
  } catch (error) {
    return out({ error: error instanceof Error ? error.message : "Unexpected error" }, 500);
  }
});
