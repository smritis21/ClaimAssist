import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { INDICATION_LABEL, STATUS_LABEL, formatDate } from "../api/labels";
import type { ClaimStatus, HandlerClaim } from "../api/types";
import { ErrorText, Loading, StatusBadge } from "../components/ui";

const FILTERS: (ClaimStatus | "")[] = ["", "submitted", "in_review", "more_info_needed", "approved", "rejected"];

export function HandlerQueue() {
  const [filter, setFilter] = useState<ClaimStatus | "">("submitted");
  const [claims, setClaims] = useState<HandlerClaim[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setClaims(null);
    api.get<HandlerClaim[]>(`/handler/claims${filter ? `?status=${filter}` : ""}`)
      .then(setClaims).catch((e) => setError(e.message));
  }, [filter]);

  return (
    <div className="page">
      <div className="page-head">
        <h1>Claims queue</h1>
      </div>
      <div className="filters" role="group" aria-label="Filter by status">
        {FILTERS.map((f) => (
          <button key={f || "all"} type="button" aria-pressed={filter === f}
                  className={filter === f ? "chip chip-on" : "chip"} onClick={() => setFilter(f)}>
            {f ? STATUS_LABEL[f] : "All"}
          </button>
        ))}
      </div>
      <ErrorText error={error} />
      {!claims && !error && <Loading />}
      {claims && claims.length === 0 && <p className="empty">No claims here. New claims appear when policyholders submit them.</p>}
      {claims && claims.length > 0 && (
        <table className="queue">
          <thead>
            <tr>
              <th scope="col">Claim</th>
              <th scope="col">Policyholder</th>
              <th scope="col">AI summary</th>
              <th scope="col">Policy check</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((c) => (
              <tr key={c.id}>
                <td>
                  <Link to={`/handler/${c.id}`}>Claim {c.id}</Link>
                  {c.risk_flags.length > 0 && (
                    <div className="flag-count">{c.risk_flags.length} flag{c.risk_flags.length > 1 ? "s" : ""} to check</div>
                  )}
                  <div className="muted small">{formatDate(c.created_at)}</div>
                </td>
                <td>{c.policyholder_name}</td>
                <td className="summary-cell">{c.ai_summary ?? <span className="muted">No summary</span>}</td>
                <td>
                  {c.coverage_assessment
                    ? <span className={`indication indication-${c.coverage_assessment.indication}`}>
                        {INDICATION_LABEL[c.coverage_assessment.indication]}
                      </span>
                    : <span className="muted">Not run</span>}
                </td>
                <td><StatusBadge status={c.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
