import { createClient } from "npm:@supabase/supabase-js@2";
import { normalizeWebsiteLead, verifyWebsiteSignature } from "../_shared/website-lead-ingest.ts";

const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status,
  headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" },
});

Deno.serve(async (request) => {
  if (request.method !== "POST") return response({ error: "Method not allowed." }, 405);

  const contentLength = Number(request.headers.get("content-length") || "0");
  if (contentLength > 16000) return response({ error: "Request is too large." }, 413);

  const rawBody = await request.text();
  if (!rawBody || new TextEncoder().encode(rawBody).length > 16000) {
    return response({ error: "Request size is invalid." }, 413);
  }

  const signingSecret = Deno.env.get("ALPHA_WEBSITE_INGEST_SECRET") || "";
  const verified = await verifyWebsiteSignature(
    rawBody,
    request.headers.get("x-alpha-timestamp"),
    request.headers.get("x-alpha-signature"),
    signingSecret,
  ).catch(() => false);
  if (!verified) return response({ error: "Unauthorized." }, 401);

  let parsed: unknown;
  try {
    parsed = JSON.parse(rawBody);
  } catch {
    return response({ error: "Invalid JSON." }, 400);
  }

  const lead = normalizeWebsiteLead(parsed);
  if (!lead) return response({ error: "Lead payload failed validation." }, 400);

  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!supabaseUrl || !serviceKey) return response({ error: "Lead intake service is not configured." }, 503);

  const db = createClient(supabaseUrl, serviceKey, {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
  });

  // The CRM's existing unique lead_id is the idempotency key; no campaign_id
  // is set because the current CRM campaigns table is tied to buyer campaigns.
  const externalLeadId = "WEB-" + lead.submissionId.replace(/-/g, "").slice(0, 20).toUpperCase();
  const { data: existing, error: lookupError } = await db
    .from("leads")
    .select("id,lead_id")
    .eq("lead_id", externalLeadId)
    .maybeSingle();
  if (lookupError) return response({ error: "CRM lead lookup failed." }, 503);
  if (existing) return response({ ok: true, duplicate: true, lead_id: existing.id });

  const reviewStatus = lead.stateCode
    ? "Complete contact intake; state, product availability and licensing still require human verification."
    : "Incomplete for state-specific routing; confirm the consumer's state before agent handoff.";

  const notes = [
    "Alpha Nation website submission",
    "Submission type: " + lead.submissionType,
    "Website submission ID: " + lead.submissionId,
    "Campaign: " + lead.campaign,
    "Email: " + (lead.email || "Not provided"),
    "ZIP: " + (lead.zipCode || "Not provided"),
    "Source page: " + lead.sourcePage,
    "Contact consent: yes — " + lead.contactConsentRecordedAt,
    "Consent wording: " + lead.contactConsentText,
    "Marketing consent: no additional marketing consent recorded",
    "Initial review: " + reviewStatus,
    lead.preferredDate ? "Preferred appointment: " + lead.preferredDate + " " + (lead.preferredTime || "") + " (" + (lead.timeZone || "timezone not supplied") + ")" : "",
    "Customer message: " + (lead.message || "None supplied"),
  ].filter(Boolean).join("\n");

  const { data: inserted, error: insertError } = await db
    .from("leads")
    .insert({
      lead_id: externalLeadId,
      customer_name: lead.fullName,
      phone: lead.phone,
      state: lead.stateCode,
      source: "Website",
      campaign_id: null,
      closer_id: null,
      call_status: "New",
      notes,
      team_id: null,
    })
    .select("id,lead_id")
    .single();

  if (insertError?.code === "23505") {
    const { data: duplicate } = await db.from("leads").select("id,lead_id").eq("lead_id", externalLeadId).maybeSingle();
    if (duplicate) return response({ ok: true, duplicate: true, lead_id: duplicate.id });
  }
  if (insertError || !inserted) return response({ error: "CRM lead creation failed." }, 503);

  return response({ ok: true, duplicate: false, lead_id: inserted.id });
});
