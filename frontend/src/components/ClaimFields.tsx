import { useState, type FormEvent } from "react";
import { FIELD_LABEL, INCIDENT_KINDS, REQUIREMENT_FIELDS, displayValue } from "../api/labels";
import type { Extracted, PolicyRequirement } from "../api/types";

const ORDER: (keyof Extracted)[] = [
  "claim_type", "incident_kind", "incident_date", "location", "damage_description",
  "third_party_involved", "injuries", "estimated_severity", "other_party", "report_reference",
];
const POLICY_FIELDS = new Set<keyof Extracted>(["other_party", "report_reference"]);

export function ClaimFieldList({ extracted, missing = [], requirements = [] }: {
  extracted: Extracted;
  missing?: string[];
  requirements?: PolicyRequirement[];
}) {
  const asked = new Set(requirements.flatMap((r) => REQUIREMENT_FIELDS[r.key] ?? []));
  const stillNeeded = new Set([
    ...missing,
    ...requirements.filter((r) => !r.satisfied).flatMap((r) => REQUIREMENT_FIELDS[r.key] ?? []),
  ]);
  // Show the policy fields only when the policy asks for them or they have a value.
  const shown = ORDER.filter((f) => !POLICY_FIELDS.has(f) || asked.has(f) || extracted[f]);
  return (
    <dl className="fields">
      {shown.map((field) => {
        const needed = stillNeeded.has(field) && !extracted[field];
        return (
          <div key={field} className={needed ? "field-missing" : undefined}>
            <dt>{FIELD_LABEL[field]}</dt>
            <dd>{needed ? "Still needed" : displayValue(field, extracted[field])}</dd>
          </div>
        );
      })}
    </dl>
  );
}

type Draft = Record<keyof Extracted, string>;

function toDraft(e: Extracted): Draft {
  return {
    claim_type: e.claim_type ?? "",
    incident_date: e.incident_date ?? "",
    location: e.location ?? "",
    damage_description: e.damage_description ?? "",
    third_party_involved: e.third_party_involved,
    injuries: e.injuries,
    estimated_severity: e.estimated_severity ?? "",
    incident_kind: e.incident_kind ?? "",
    other_party: e.other_party ?? "",
    report_reference: e.report_reference ?? "",
  };
}

/** Edit form for the extracted fields. Only changed fields are sent. */
export function ClaimFieldEditor({ extracted, onSave, onCancel, saveLabel = "Save changes", busy }: {
  extracted: Extracted;
  onSave: (changes: Partial<Extracted>) => void;
  onCancel: () => void;
  saveLabel?: string;
  busy?: boolean;
}) {
  const original = toDraft(extracted);
  const [draft, setDraft] = useState<Draft>(original);
  const set = (field: keyof Extracted) => (event: { target: { value: string } }) =>
    setDraft({ ...draft, [field]: event.target.value });

  function submit(event: FormEvent) {
    event.preventDefault();
    const changes: Record<string, string | null> = {};
    for (const field of ORDER) {
      if (draft[field] !== original[field]) changes[field] = draft[field] === "" ? null : draft[field];
    }
    onSave(changes as Partial<Extracted>);
  }

  const today = new Date().toISOString().slice(0, 10);
  return (
    <form className="field-editor" onSubmit={submit}>
      <label>
        {FIELD_LABEL.claim_type}
        <select value={draft.claim_type} onChange={set("claim_type")}>
          <option value="">Choose…</option>
          <option value="motor">Motor</option>
          <option value="home">Home</option>
          <option value="travel">Travel</option>
          <option value="other">Other</option>
        </select>
      </label>
      <label>
        {FIELD_LABEL.incident_kind}
        <select value={draft.incident_kind} onChange={set("incident_kind")}>
          <option value="">Not sure</option>
          {INCIDENT_KINDS.map((k) => <option key={k} value={k}>{displayValue("incident_kind", k)}</option>)}
        </select>
      </label>
      <label>
        {FIELD_LABEL.incident_date}
        <input type="date" max={today} value={draft.incident_date} onChange={set("incident_date")} />
      </label>
      <label className="wide">
        {FIELD_LABEL.location}
        <input value={draft.location} maxLength={200} onChange={set("location")} />
      </label>
      <label className="wide">
        {FIELD_LABEL.damage_description}
        <textarea rows={3} maxLength={1000} value={draft.damage_description} onChange={set("damage_description")} />
      </label>
      {(["third_party_involved", "injuries"] as const).map((field) => (
        <label key={field}>
          {FIELD_LABEL[field]}
          <select value={draft[field]} onChange={set(field)}>
            <option value="unknown">Not sure</option>
            <option value="yes">Yes</option>
            <option value="no">No</option>
          </select>
        </label>
      ))}
      <label>
        {FIELD_LABEL.estimated_severity}
        <select value={draft.estimated_severity} onChange={set("estimated_severity")}>
          <option value="">Not set</option>
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
        </select>
      </label>
      <label className="wide">
        {FIELD_LABEL.other_party}
        <input value={draft.other_party} maxLength={300} placeholder="Name, licence plate or insurer, if known"
               onChange={set("other_party")} />
      </label>
      <label>
        {FIELD_LABEL.report_reference}
        <input value={draft.report_reference} maxLength={100} placeholder="Police or airline report"
               onChange={set("report_reference")} />
      </label>
      <div className="actions wide">
        <button type="submit" className="primary" disabled={busy}>{busy ? "Saving…" : saveLabel}</button>
        <button type="button" onClick={onCancel} disabled={busy}>Cancel</button>
      </div>
    </form>
  );
}
