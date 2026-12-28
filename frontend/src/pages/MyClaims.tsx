import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { formatDate } from "../api/labels";
import type { Claim } from "../api/types";
import { ErrorText, Loading, StatusBadge } from "../components/ui";

function title(claim: Claim): string {
  const type = claim.extracted.claim_type;
  const what = claim.extracted.damage_description ?? claim.original_text;
  return `${type ? type.charAt(0).toUpperCase() + type.slice(1) + ": " : ""}${what}`;
}

export function MyClaims() {
  const [claims, setClaims] = useState<Claim[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.get<Claim[]>("/claims").then(setClaims).catch((e) => setError(e.message));
  }, []);

  return (
    <div className="page narrow">
      <div className="page-head">
        <h1>My claims</h1>
        <Link className="button primary" to="/claims/new">Report damage</Link>
      </div>
      <ErrorText error={error} />
      {!claims && !error && <Loading />}
      {claims && claims.length === 0 && (
        <div className="empty">
          <p>You haven't reported any damage yet.</p>
          <Link to="/claims/new">Describe what happened</Link>
        </div>
      )}
      {claims && claims.length > 0 && (
        <ul className="claim-list">
          {claims.map((claim) => (
            <li key={claim.id}>
              <Link to={`/claims/${claim.id}`}>
                <span className="claim-title">{title(claim)}</span>
                <span className="muted">Claim {claim.id} · started {formatDate(claim.created_at)}</span>
              </Link>
              <StatusBadge status={claim.status} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
