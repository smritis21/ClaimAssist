import type { ClaimStatus, Coverage, CoverageClause } from "./types";

export const STATUS_LABEL: Record<ClaimStatus, string> = {
  draft: "Draft",
  submitted: "Submitted",
  in_review: "In review",
  approved: "Approved",
  rejected: "Rejected",
  more_info_needed: "Information needed",
};

export const FIELD_LABEL: Record<string, string> = {
  claim_type: "Type of claim",
  incident_date: "Date it happened",
  location: "Where",
  damage_description: "What was damaged",
  third_party_involved: "Someone else involved",
  injuries: "Anyone hurt",
  estimated_severity: "Severity",
  incident_kind: "What happened",
  other_party: "Who caused it",
  report_reference: "Report number",
  other_party_or_report: "Other driver's details or a police report",
  police_report: "Police report number",
  airline_report: "Airline luggage report",
};

/** Which claim fields answer each policy requirement. */
export const REQUIREMENT_FIELDS: Record<string, string[]> = {
  other_party_or_report: ["other_party", "report_reference"],
  police_report: ["report_reference"],
  airline_report: ["report_reference"],
};

export const INCIDENT_KINDS = [
  "collision", "theft", "vandalism", "glass", "water", "storm", "fire",
  "burglary", "lost_luggage", "medical", "cancellation", "other",
];

export const INDICATION_LABEL: Record<Coverage["indication"], string> = {
  likely_covered: "Likely covered",
  possible_exclusion: "Possible exclusion",
  unclear: "Unclear: check needed",
};

export const EFFECT_LABEL: Record<CoverageClause["effect"], string> = {
  covers: "Covers",
  excludes: "May exclude",
  condition: "Condition",
  unknown: "Check",
};

export function formatDate(value: string | null | undefined, withTime = false): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("en-GB", withTime
    ? { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }
    : { day: "numeric", month: "short", year: "numeric" });
}

export function displayValue(field: string, value: unknown): string {
  if (value === null || value === undefined || value === "") return "Not given";
  if (field === "incident_date") return formatDate(String(value));
  if (value === "unknown") return "Not mentioned";
  const text = String(value).replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}
