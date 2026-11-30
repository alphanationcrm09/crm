import {
  normalizeWebsiteLead,
  verifyWebsiteSignature,
} from "../_shared/website-lead-ingest.ts";

const SECRET = "alpha-nation-test-secret-with-at-least-32-characters";
const VALID = {
  submissionId: "d290f1ee-6c54-4b01-90e6-d701748f0851",
  submissionType: "inquiry",
  campaign: "Final Expense",
  fullName: "Jordan Example",
  phone: "+1 202 555 0123",
  email: "jordan@example.com",
  stateCode: "TX",
  zipCode: "75001",
  message: "Please contact me about Final Expense.",
  sourcePage: "/final-expense",
  contactConsent: true,
  contactConsentText: "I ask Alpha Nation to contact me about this specific inquiry by phone or email.",
  contactConsentRecordedAt: "2026-11-30T17:00:00.000Z",
};

async function sign(body: string, timestamp: string): Promise<string> {
  const key = await crypto.subtle.importKey(
    "raw", new TextEncoder().encode(SECRET),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"],
  );
  const bytes = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(timestamp + "." + body)));
  return "v1=" + Array.from(bytes, (value) => value.toString(16).padStart(2, "0")).join("");
}

Deno.test("normalizes a valid consumer website lead", () => {
  const result = normalizeWebsiteLead(VALID);
  if (!result || result.campaign !== "Final Expense" || result.contactConsent !== true) {
    throw new Error("Valid consumer lead was rejected.");
  }
});

Deno.test("rejects campaigns outside Alpha Nation's allowlist", () => {
  const result = normalizeWebsiteLead({ ...VALID, campaign: "Unapproved product" });
  if (result !== null) throw new Error("Unapproved campaign was accepted.");
});

Deno.test("rejects missing contact consent", () => {
  const result = normalizeWebsiteLead({ ...VALID, contactConsent: false });
  if (result !== null) throw new Error("A lead without contact consent was accepted.");
});

Deno.test("requires a valid two-letter state when supplied", () => {
  const result = normalizeWebsiteLead({ ...VALID, stateCode: "Texas" });
  if (result !== null) throw new Error("Invalid state code was accepted.");
});

Deno.test("rejects stale HMAC timestamps", async () => {
  const raw = JSON.stringify(VALID);
  const timestamp = "1796057000";
  const signature = await sign(raw, timestamp);
  const valid = await verifyWebsiteSignature(raw, timestamp, signature, SECRET, Date.parse("2026-11-30T17:00:00Z"));
  if (valid) throw new Error("Stale signature timestamp was accepted.");
});

Deno.test("accepts a correctly signed current request", async () => {
  const raw = JSON.stringify(VALID);
  const timestamp = String(Math.floor(Date.now() / 1000));
  const signature = await sign(raw, timestamp);
  const valid = await verifyWebsiteSignature(raw, timestamp, signature, SECRET);
  if (!valid) throw new Error("Valid HMAC signature was rejected.");
});

Deno.test("rejects a modified body with the original signature", async () => {
  const raw = JSON.stringify(VALID);
  const timestamp = String(Math.floor(Date.now() / 1000));
  const signature = await sign(raw, timestamp);
  const valid = await verifyWebsiteSignature(raw + " ", timestamp, signature, SECRET);
  if (valid) throw new Error("Modified request body was accepted.");
});
