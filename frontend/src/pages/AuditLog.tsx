import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api/client";
import { formatDate } from "../api/labels";
import type { AuditEntry } from "../api/types";
import { ErrorText, Loading } from "../components/ui";

function describe(details: Record<string, unknown>): string {
  return Object.entries(details)
    .filter(([, v]) => v !== null && v !== undefined && !(Array.isArray(v) && v.length === 0))
    .map(([k, v]) => `${k.replace(/_/g, " ")}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`)
    .join("; ");
}

export function AuditLog() {
  const [entries, setEntries] = useState<AuditEntry[] | null>(null);
  const [claimId, setClaimId] = useState("");
  const [error, setError] = useState<string | null>(null);

  function load(id: string) {
    setEntries(null);
    setError(null);
    api.get<AuditEntry[]>(`/admin/audit-log?limit=500${id ? `&claim_id=${id}` : ""}`)
      .then((list) => setEntries([...list].reverse()))
      .catch((e) => setError(e.message));
  }
  useEffect(() => load(""), []);

  function filter(event: FormEvent) {
    event.preventDefault();
    load(claimId.trim());
  }

  return (
    <div className="page">
      <div className="page-head">
        <h1>Audit log</h1>
      </div>
      <p className="lede">Every AI step and every human decision, newest first. Entries can't be changed or deleted.</p>
      <form className="inline-form" onSubmit={filter}>
        <label htmlFor="claim-filter">Claim number</label>
        <input id="claim-filter" inputMode="numeric" pattern="[0-9]*" value={claimId}
               onChange={(e) => setClaimId(e.target.value)} placeholder="All claims" />
        <button type="submit">Show</button>
      </form>
      <ErrorText error={error} />
      {!entries && !error && <Loading />}
      {entries && entries.length === 0 && <p className="empty">No entries yet.</p>}
      {entries && entries.length > 0 && (
        <table className="audit">
          <thead>
            <tr>
              <th scope="col">When</th>
              <th scope="col">Claim</th>
              <th scope="col">Who</th>
              <th scope="col">What</th>
              <th scope="col">Details</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e) => (
              <tr key={e.id} className={e.actor === "ai" ? "by-ai" : undefined}>
                <td className="nowrap">{formatDate(e.created_at, true)}</td>
                <td>{e.claim_id ?? "–"}</td>
                <td>{e.actor === "ai" ? <span className="ai-mark">AI</span> : e.actor}</td>
                <td>{e.event_type.replace(/_/g, " ")}</td>
                <td className="details">{describe(e.details)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
