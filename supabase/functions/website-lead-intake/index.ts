import { createClient } from "npm:@supabase/supabase-js@2";

const MAX_BODY = 12_000;
const MAX_CLOCK_SKEW_SECONDS = 300;
const CAMPAIGNS = new Set([
  "Life Insurance",
  "Final Expense",
  "Home Insurance",
  "Mortgage Protection",
  "Term Life Insurance",
  "Whole Life Insurance",
  "Auto Insurance",
  "ACA Health Insurance",
  "Medicare",
  "Solar",
  "Debt Settlement",
  "General question",
  // Legacy labels retained for older bookmarked forms/submissions.
  "Health Insurance",
  "Debt Relief",
  "Credit Repair",
]);
const CAMPAIGN_ALIASES: Record<string, string> = {
  "Life": "Life Insurance",
  "Auto": "Auto Insurance",
  "Home": "Home Insurance",
  "ACA": "ACA Health Insurance",
  "Health Insurance": "ACA Health Insurance",
  "Term Life": "Term Life Insurance",
  "Whole Life": "Whole Life Insurance",
  "Debt Relief": "Debt Settlement",
};
const REQUIRED_LINE_BY_CAMPAIGN: Record<string, string> = {
  "Life Insurance": "life",
  "Final Expense": "life",
  "Mortgage Protection": "life",
  "Term Life Insurance": "life",
  "Whole Life Insurance": "life",
  "Auto Insurance": "property_casualty",
  "Home Insurance": "property_casualty",
};
const CONSENT_TEXT = {
  "Website inquiry": "I ask Alpha Nation to contact me by phone or email about this specific inquiry using the details I provided. This is not consent to unrelated marketing or automated marketing calls or text messages.",
  "Website appointment": "I ask Alpha Nation to contact me by phone or email about this appointment request using the details I provided. This is not consent to unrelated marketing or automated marketing calls or text messages.",
} as const;
const REFERRAL_CONSENT_TEXT = {
  "Website inquiry": "Optional: I agree Alpha Nation may share my contact details and inquiry with a participating licensed professional, agency, or service provider so they can contact me by phone or email about this specific request. This does not authorize unrelated marketing or automated marketing calls or text messages.",
  "Website appointment": "Optional: I agree Alpha Nation may share my contact details and appointment request with a participating licensed professional, agency, or service provider so they can contact me by phone or email about this appointment request. This does not authorize unrelated marketing or automated marketing calls or text messages.",
} as const;

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status,
  headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" },
});
const fail = (message: string, status = 400) => json({ error: message }, status);

function hexToBytes(value: string): Uint8Array | null {
  if (!/^[a-f0-9]{64}$/i.test(value)) return null;
  const bytes = new Uint8Array(32);
  for (let index = 0; index < 32; index++) {
    bytes[index] = Number.parseInt(value.slice(index * 2, index * 2 + 2), 16);
  }
  return bytes;
}

async function verifySignature(timestamp: string, signature: string, rawBody: string, secret: string) {
  if (!/^\d{10}$/.test(timestamp)) return false;
  const seconds = Number(timestamp);
  if (!Number.isSafeInteger(seconds) || Math.abs(Math.floor(Date.now() / 1000) - seconds) > MAX_CLOCK_SKEW_SECONDS) return false;
  const supplied = hexToBytes(signature);
  if (!supplied) return false;
  const encoder = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    encoder.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["verify"],
  );
  return await crypto.subtle.verify(
    "HMAC",
    key,
    supplied,
    encoder.encode(timestamp + "." + rawBody),
  );
}

function cleanText(value: unknown, max: number) {
  return typeof value === "string" ? value.trim().slice(0, max) : "";
}

function validUuid(value: string) {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
}

Deno.serve(async (request: Request) => {
  if (request.method !== "POST") return fail("Method not allowed.", 405);
  const type = request.headers.get("content-type") || "";
  if (!type.toLowerCase().includes("application/json")) return fail("Invalid request.", 400);

  const configuredSecret = Deno.env.get("WEBSITE_TO_CRM_SECRET") || "";
  if (configuredSecret.length < 32) return fail("Lead intake is not configured.", 503);

  const declaredSize = Number(request.headers.get("content-length") || "0");
  if (declaredSize > MAX_BODY) return fail("Request is too large.", 413);
  let rawBody: string;
  try {
    const bytes = new Uint8Array(await request.arrayBuffer());
    if (!bytes.length || bytes.length > MAX_BODY) return fail("Request size is invalid.", 413);
    rawBody = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return fail("Request body is invalid.", 400);
  }

  const timestamp = request.headers.get("x-alpha-timestamp") || "";
  const signature = request.headers.get("x-alpha-signature") || "";
  const valid = await verifySignature(timestamp, signature, rawBody, configuredSecret).catch(() => false);
  if (!valid) return fail("Invalid request signature.", 401);

  let body: Record<string, unknown>;
  try {
    const parsed: unknown = JSON.parse(rawBody);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return fail("Invalid request body.", 400);
    body = parsed as Record<string, unknown>;
  } catch {
    return fail("Invalid request body.", 400);
  }

  const submissionId = cleanText(body.submission_id, 64);
  const name = cleanText(body.full_name, 120);
  const phone = cleanText(body.phone, 32);
  const email = cleanText(body.email, 254);
  const state = cleanText(body.state_code, 2).toUpperCase();
  const zip = cleanText(body.zip_code, 10);
  const city = cleanText(body.city, 100);
  const campaign = cleanText(body.campaign, 80);
  const canonicalCampaign = CAMPAIGN_ALIASES[campaign] || campaign;
  const source = cleanText(body.source, 40) as keyof typeof CONSENT_TEXT;
  const consentText = cleanText(body.contact_consent_text, 600);
  const consentSource = cleanText(body.consent_source, 50);
  const consentAt = cleanText(body.contact_consent_at, 64);
  const referralConsent = body.referral_consent === true;
  const referralConsentText = cleanText(body.referral_consent_text, 600);
  const referralConsentSource = cleanText(body.referral_consent_source, 50);
  const referralConsentAt = cleanText(body.referral_consent_at, 64);
  const digits = phone.replace(/\D/g, "");

  if (!validUuid(submissionId)) return fail("Invalid submission identifier.", 400);
  if (name.length < 2 || !/^[0-9+(). -]{7,32}$/.test(phone) || digits.length < 7 || digits.length > 15) {
    return fail("Contact details are invalid.", 400);
  }
  if (email && (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email))) return fail("Email address is invalid.", 400);
  if (state && !/^[A-Z]{2}$/.test(state)) return fail("State code is invalid.", 400);
  if (zip && !/^\d{5}(-\d{4})?$/.test(zip)) return fail("ZIP code is invalid.", 400);
  if (!CAMPAIGNS.has(canonicalCampaign)) return fail("Campaign is not recognized.", 400);
  if (source !== "Website inquiry" && source !== "Website appointment") return fail("Submission source is invalid.", 400);
  if (body.contact_consent !== true || consentText !== CONSENT_TEXT[source]) return fail("Required contact consent was not recorded.", 400);
  if (consentSource !== (source === "Website inquiry" ? "public_inquiry_form" : "public_appointment_form")) return fail("Consent source is invalid.", 400);
  const consentDate = new Date(consentAt);
  if (Number.isNaN(consentDate.getTime()) || consentDate.getTime() > Date.now() + 300_000) return fail("Consent timestamp is invalid.", 400);
  if (referralConsent) {
    const expectedSource = source === "Website inquiry" ? "public_inquiry_form" : "public_appointment_form";
    const referralDate = new Date(referralConsentAt);
    if (referralConsentText !== REFERRAL_CONSENT_TEXT[source] || referralConsentSource !== expectedSource
      || Number.isNaN(referralDate.getTime()) || referralDate.getTime() > Date.now() + 300_000) {
      return fail("Referral consent evidence is invalid.", 400);
    }
  } else if (referralConsentText || referralConsentSource || referralConsentAt) {
    return fail("Referral consent evidence is inconsistent.", 400);
  }

  let assignedAgent: {
    id: string; name: string; email: string | null; phone: string | null;
    state_code: string; line_of_authority: string;
  } | null = null;
  if (body.assigned_agent !== null && body.assigned_agent !== undefined) {
    if (!body.assigned_agent || typeof body.assigned_agent !== "object" || Array.isArray(body.assigned_agent)) {
      return fail("Agent assignment is invalid.", 400);
    }
    const candidate = body.assigned_agent as Record<string, unknown>;
    const agentId = cleanText(candidate.id, 64);
    const agentName = cleanText(candidate.name, 120);
    const agentEmail = cleanText(candidate.email, 254);
    const agentPhone = cleanText(candidate.phone, 32);
    const agentState = cleanText(candidate.state_code, 2).toUpperCase();
    const agentLine = cleanText(candidate.line_of_authority, 40);
    const requiredLine = REQUIRED_LINE_BY_CAMPAIGN[canonicalCampaign];
    if (!referralConsent || !validUuid(agentId) || !agentName || agentState !== state || !requiredLine || agentLine !== requiredLine) {
      return fail("Agent assignment does not match referral consent, state or campaign authority.", 400);
    }
    if (agentEmail && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(agentEmail)) return fail("Assigned agent email is invalid.", 400);
    if (agentPhone && !/^[0-9+(). -]{7,32}$/.test(agentPhone)) return fail("Assigned agent phone is invalid.", 400);
    assignedAgent = { id: agentId, name: agentName, email: agentEmail || null, phone: agentPhone || null, state_code: agentState, line_of_authority: agentLine };
  }

  const serviceUrl = Deno.env.get("SUPABASE_URL");
  let mappedSecret = "";
  try {
    const secretMap = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") || "{}");
    if (secretMap && typeof secretMap.default === "string") mappedSecret = secretMap.default;
  } catch { /* Fall back to legacy secret environment variables. */ }
  const serviceKey = mappedSecret || Deno.env.get("SUPABASE_SECRET_KEY") || Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || "";
  if (!serviceUrl || !serviceKey) return fail("CRM lead storage is unavailable.", 503);
  const db = createClient(serviceUrl, serviceKey, {
    auth: { autoRefreshToken: false, persistSession: false, detectSessionInUrl: false },
  });

  const isCampaignKnown = CAMPAIGNS.has(canonicalCampaign) && canonicalCampaign !== "General question" && canonicalCampaign !== "Credit Repair";
  const requiresHumanComplianceReview = ["Medicare", "ACA Health Insurance", "Debt Settlement", "Solar"].includes(canonicalCampaign);
  const row = {
    customer_name: name,
    phone,
    email: email || null,
    state: state || null,
    zip_code: zip || null,
    city: city || null,
    source,
    campaign_interest: canonicalCampaign,
    qualification_status: isCampaignKnown && state && referralConsent && assignedAgent && !requiresHumanComplianceReview ? "intake_complete" : "needs_human_review",
    assigned_agent_id: assignedAgent?.id || null,
    assigned_agent_name: assignedAgent?.name || null,
    assigned_agent_email: assignedAgent?.email || null,
    assigned_agent_phone: assignedAgent?.phone || null,
    assigned_agent_state: assignedAgent?.state_code || null,
    assigned_agent_line_of_authority: assignedAgent?.line_of_authority || null,
    agent_assignment_status: assignedAgent ? "assigned" : referralConsent ? "needs_human_review" : "unassigned",
    contact_consent: true,
    contact_consent_at: consentDate.toISOString(),
    contact_consent_text: consentText,
    consent_source: consentSource,
    referral_consent: referralConsent,
    referral_consent_at: referralConsent ? new Date(referralConsentAt).toISOString() : null,
    referral_consent_text: referralConsent ? referralConsentText : null,
    referral_consent_source: referralConsent ? referralConsentSource : null,
    marketing_consent: false,
    website_submission_id: submissionId,
    call_status: "New",
  };

  // Idempotency is based only on the website submission UUID. A matching phone
  // number is not proof that this submission was already processed.
  const { data: existingSubmission, error: lookupError } = await db
    .from("leads")
    .select("id")
    .eq("website_submission_id", submissionId)
    .maybeSingle();
  if (lookupError) {
    console.error("Website lead intake idempotency lookup failed", { code: lookupError.code || "UNKNOWN" });
    return fail("Lead could not be verified.", 503);
  }
  if (existingSubmission) return json({ ok: true, duplicate: true });

  const { error } = await db.from("leads").insert(row);
  if (error?.code === "23505") {
    // A concurrent retry of this exact submission is safe to acknowledge.
    const { data: duplicateSubmission, error: duplicateLookupError } = await db
      .from("leads")
      .select("id")
      .eq("website_submission_id", submissionId)
      .maybeSingle();
    if (!duplicateLookupError && duplicateSubmission) return json({ ok: true, duplicate: true });

    // A different lead already owns this phone number (or another unique key).
    // Never report that as a successful CRM sync.
    console.error("Website lead intake unique conflict", { code: error.code, constraint: error.constraint || "UNKNOWN" });
    return json({ ok: false, error: "LEAD_UNIQUE_CONFLICT" }, 409);
  }
  if (error) {
    // Do not log the payload or customer details.
    console.error("Website lead intake insert failed", { code: error.code || "UNKNOWN" });
    return fail("Lead could not be stored.", 503);
  }
  return json({ ok: true, duplicate: false });
});