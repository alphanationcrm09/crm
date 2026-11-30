export const ALPHA_CAMPAIGNS = new Set([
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
]);

export type WebsiteLeadPayload = {
  submissionId: string;
  submissionType: "inquiry" | "appointment";
  campaign: string;
  fullName: string;
  phone: string;
  email?: string | null;
  stateCode?: string | null;
  zipCode?: string | null;
  message?: string | null;
  sourcePage: string;
  contactConsent: true;
  contactConsentText: string;
  contactConsentRecordedAt: string;
  preferredDate?: string | null;
  preferredTime?: string | null;
  timeZone?: string | null;
};

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const PHONE_RE = /^[0-9+() .-]{7,32}$/;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function boundedText(value: unknown, maximum: number): string | null {
  if (typeof value !== "string") return null;
  const clean = value.trim();
  return clean.length > 0 && clean.length <= maximum ? clean : null;
}

export function normalizeWebsiteLead(value: unknown): WebsiteLeadPayload | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const input = value as Record<string, unknown>;
  if (typeof input.submissionId !== "string" || !UUID_RE.test(input.submissionId)) return null;
  if (input.submissionType !== "inquiry" && input.submissionType !== "appointment") return null;
  const campaign = boundedText(input.campaign, 80);
  const fullName = boundedText(input.fullName, 120);
  const phone = boundedText(input.phone, 32);
  const sourcePage = boundedText(input.sourcePage, 240);
  const contactConsentText = boundedText(input.contactConsentText, 1200);
  const contactConsentRecordedAt = boundedText(input.contactConsentRecordedAt, 40);
  if (!campaign || !ALPHA_CAMPAIGNS.has(campaign) || !fullName || fullName.length < 2
    || !phone || !PHONE_RE.test(phone) || !sourcePage || !sourcePage.startsWith("/")
    || input.contactConsent !== true || !contactConsentText || !contactConsentRecordedAt) return null;

  const email = input.email === null || input.email === undefined || input.email === ""
    ? null : boundedText(input.email, 254);
  if (input.email && (!email || !EMAIL_RE.test(email))) return null;

  const stateCode = input.stateCode === null || input.stateCode === undefined || input.stateCode === ""
    ? null : boundedText(input.stateCode, 2)?.toUpperCase() ?? null;
  if (input.stateCode && (!stateCode || !/^[A-Z]{2}$/.test(stateCode))) return null;

  const zipCode = input.zipCode === null || input.zipCode === undefined || input.zipCode === ""
    ? null : boundedText(input.zipCode, 10);
  if (input.zipCode && (!zipCode || !/^[0-9]{5}(-[0-9]{4})?$/.test(zipCode))) return null;

  const message = input.message === null || input.message === undefined || input.message === ""
    ? null : boundedText(input.message, 3000);
  if (input.message && !message) return null;

  let preferredDate: string | null = null;
  let preferredTime: string | null = null;
  let timeZone: string | null = null;
  if (input.submissionType === "appointment") {
    preferredDate = boundedText(input.preferredDate, 10);
    preferredTime = boundedText(input.preferredTime, 20);
    timeZone = boundedText(input.timeZone, 80);
    if (!preferredDate || !/^\d{4}-\d{2}-\d{2}$/.test(preferredDate)
      || !preferredTime || !timeZone) return null;
  }

  return {
    submissionId: input.submissionId,
    submissionType: input.submissionType,
    campaign,
    fullName,
    phone,
    email,
    stateCode,
    zipCode,
    message,
    sourcePage,
    contactConsent: true,
    contactConsentText,
    contactConsentRecordedAt,
    preferredDate,
    preferredTime,
    timeZone,
  };
}

function safeEqualHex(expected: string, supplied: string): boolean {
  if (!/^[0-9a-f]{64}$/i.test(expected) || !/^[0-9a-f]{64}$/i.test(supplied)) return false;
  let mismatch = 0;
  for (let index = 0; index < 64; index += 1) {
    mismatch |= expected.charCodeAt(index) ^ supplied.charCodeAt(index);
  }
  return mismatch === 0;
}

function toHex(bytes: Uint8Array): string {
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function verifyWebsiteSignature(
  rawBody: string,
  timestampHeader: string | null,
  signatureHeader: string | null,
  secret: string,
  nowMilliseconds = Date.now(),
): Promise<boolean> {
  if (!timestampHeader || !signatureHeader || secret.length < 32) return false;
  if (!/^\d{10}$/.test(timestampHeader) || !/^v1=[0-9a-f]{64}$/i.test(signatureHeader)) return false;
  const timestamp = Number(timestampHeader);
  const nowSeconds = Math.floor(nowMilliseconds / 1000);
  if (!Number.isSafeInteger(timestamp) || Math.abs(nowSeconds - timestamp) > 300) return false;

  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signed = await crypto.subtle.sign(
    "HMAC",
    key,
    new TextEncoder().encode(timestampHeader + "." + rawBody),
  );
  const expected = toHex(new Uint8Array(signed));
  return safeEqualHex(expected, signatureHeader.slice(3));
}
