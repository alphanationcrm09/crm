// Alpha Nation AI HQ — website aggregate metrics connector
// Deploy this function to the WEBSITE Supabase project (not the CRM project).
// Uses the caller's JWT and the public anon key. Never use a service-role key.

import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const corsHeaders = (origin: string) => ({
  "Access-Control-Allow-Origin": origin,
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Vary": "Origin",
});

const SOURCES = [
  { metric: "inquiries", table: "inquiries" },
  { metric: "appointments", table: "appointments" },
  { metric: "agents", table: "agents" },
] as const;

const json = (body: unknown, status: number, headers: Record<string, string>) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { ...headers, "Content-Type": "application/json", "Cache-Control": "no-store" },
  });

Deno.serve(async (req: Request) => {
  const configuredOrigin = Deno.env.get("AI_HQ_ALLOWED_ORIGIN");
  const origin = req.headers.get("origin") ?? "";

  if (!configuredOrigin || origin !== configuredOrigin) {
    return json({ error: "Origin not allowed or connector not configured." }, 403, { "Vary": "Origin" });
  }

  const headers = corsHeaders(configuredOrigin);
  if (req.method === "OPTIONS") return new Response("ok", { headers });
  if (req.method !== "GET") return json({ error: "Method not allowed." }, 405, headers);

  const authorization = req.headers.get("authorization") ?? "";
  const tokenMatch = authorization.match(/^Bearer\\s+(.+)$/i);
  if (!tokenMatch) return json({ error: "Authentication required." }, 401, headers);

  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY");
  if (!supabaseUrl || !anonKey) {
    return json({ error: "Connector environment is incomplete." }, 503, headers);
  }

  const supabase = createClient(supabaseUrl, anonKey, {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
    global: { headers: { Authorization: authorization } },
  });

  const { data: authData, error: authError } = await supabase.auth.getUser(tokenMatch[1]);
  if (authError || !authData.user) return json({ error: "Invalid or expired session." }, 401, headers);

  // The website's existing RLS policy calls private.is_website_staff():
  // aal2 is required and the user must have an active staff_roles row.
  // No service-role fallback is permitted.
  const metrics: Array<{ metric: string; category: string; total: number }> = [];

  for (const source of SOURCES) {
    const counts = new Map<string, number>();
    let offset = 0;
    const pageSize = 500;
    let finished = false;

    while (!finished) {
      const { data, error } = await supabase
        .from(source.table)
        .select("id,created_at,status")
        .order("created_at", { ascending: true })
        .order("id", { ascending: true })
        .range(offset, offset + pageSize - 1);

      if (error) {
        // RLS remains authoritative; never elevate privileges to bypass it.
        return json({ error: "Website metrics unavailable. Staff MFA access is required." }, 403, headers);
      }

      for (const row of data ?? []) {
        const raw = (row as Record<string, unknown>).status;
        const category = typeof raw === "string" && raw.trim() ? raw.trim().slice(0, 80) : "Unspecified";
        counts.set(category, (counts.get(category) ?? 0) + 1);
      }

      const received = data?.length ?? 0;
      offset += received;
      finished = received < pageSize;
      if (offset > 20000) return json({ error: "Dataset exceeds connector safety limit." }, 413, headers);
    }

    for (const [category, total] of counts.entries()) {
      metrics.push({ metric: source.metric, category, total });
    }
  }

  return json({
    source: "website",
    generated_at: new Date().toISOString(),
    metrics,
    record_level_data_included: false,
    customer_level_data_included: false,
    automated_actions_executed: 0,
  }, 200, headers);
});
