export type Role = "policyholder" | "handler" | "admin";
export type ClaimStatus = "draft" | "submitted" | "in_review" | "approved" | "rejected" | "more_info_needed";
export type YesNoUnknown = "yes" | "no" | "unknown";

export interface Extracted {
  claim_type: "motor" | "home" | "travel" | "other" | null;
  incident_date: string | null;
  location: string | null;
  damage_description: string | null;
  third_party_involved: YesNoUnknown;
  injuries: YesNoUnknown;
  estimated_severity: "low" | "medium" | "high" | null;
  incident_kind: string | null;
  other_party: string | null;
  report_reference: string | null;
}

export interface PolicyRequirement {
  key: string;
  clause_ids: string[];
  reason: string;
  satisfied: boolean;
}

export interface DecisionInfo {
  action: string;
  reason: string | null;
  decided_at: string;
}

export interface Photo {
  id: number;
  original_name: string | null;
  content_type: string | null;
  size_bytes: number | null;
  uploaded_at: string;
}

export interface TimelineEntry {
  at: string;
  label: string;
  detail: string | null;
}

export interface Claim {
  id: number;
  status: ClaimStatus;
  original_text: string;
  answers_text: string | null;
  extracted: Extracted;
  missing_fields: string[];
  policy_requirements: PolicyRequirement[];
  follow_up_questions: string[];
  latest_decision: DecisionInfo | null;
  ai_note?: string | null;
  photos: Photo[];
  timeline: TimelineEntry[];
  created_at: string;
}

export interface CoverageClause {
  clause_id: string;
  title: string;
  effect: "covers" | "excludes" | "condition" | "unknown";
  quote: string | null;
}

export interface Coverage {
  indication: "likely_covered" | "possible_exclusion" | "unclear";
  explanation: string;
  clauses: CoverageClause[];
  retrieved: { clause_id: string; title: string; document: string; score: number }[];
  embedding_model: string;
  disclaimer: string;
  dropped?: number;
}

export interface PhotoCheck {
  verdict: "ai_marked" | "illustration" | "suspected_ai" | "screenshot" | "no_concerns" | "unchecked";
  summary: string;
  flagged: boolean;
  mismatch: boolean;
  reasons: string[];
}

export interface RiskFlag {
  kind: "prompt_injection" | "photo";
  summary: string;
  at: string;
}

export interface HandlerClaim extends Omit<Claim, "photos"> {
  photos: (Photo & { authenticity: PhotoCheck | null })[];
  risk_flags: RiskFlag[];
  policyholder_name: string;
  ai_summary: string | null;
  coverage_assessment: Coverage | null;
  decisions: DecisionInfo[];
}

export interface AuditEntry {
  id: number;
  claim_id: number | null;
  actor: string;
  event_type: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface Policy {
  id: number;
  name: string;
  claim_type: string;
  clause_ids: string[];
  embedding_model: string | null;
  created_at: string;
}

export interface Session {
  token: string;
  role: Role;
  name: string;
  email: string;
}
