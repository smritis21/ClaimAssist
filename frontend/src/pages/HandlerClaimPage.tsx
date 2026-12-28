import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { EFFECT_LABEL, INDICATION_LABEL, formatDate } from "../api/labels";
import type { Coverage, Extracted, HandlerClaim, PhotoCheck } from "../api/types";
import { ClaimFieldEditor, ClaimFieldList } from "../components/ClaimFields";
import { AiNote, ErrorText, Loading, PhotoGallery, StatusBadge } from "../components/ui";

const DECIDABLE = new Set(["submitted", "in_review"]);
const DECISION_WORDS: Record<string, string> = {
  approve: "Approved", reject: "Rejected", request_info: "Asked for information", edit: "Corrected details",
};

function CoveragePanel({ coverage, onRerun, busy }: { coverage: Coverage | null; onRerun?: () => void; busy: boolean }) {
  const rerun = onRerun && (
    <button type="button" className="link-button" onClick={onRerun} disabled={busy}>
      {busy ? "Checking…" : "Run the check again"}
    </button>
  );
  if (!coverage) {
    return <AiNote title="Policy check" footer={rerun}><p className="muted">No policy check yet.</p></AiNote>;
  }
  return (
    <AiNote title="Policy check" footer={<><span>{coverage.disclaimer}</span>{rerun}</>}>
      <p className={`indication indication-${coverage.indication}`}>{INDICATION_LABEL[coverage.indication]}</p>
      {coverage.explanation && <p>{coverage.explanation}</p>}
      {coverage.clauses.length > 0 && (
        <ul className="clauses">
          {coverage.clauses.map((c) => (
            <li key={c.clause_id} className={`clause clause-${c.effect}`}>
              <div className="clause-head">
                <span className="clause-effect">{EFFECT_LABEL[c.effect]}</span>
                <strong>{c.clause_id}</strong> {c.title}
              </div>
              {c.quote && <blockquote className="policy-words">{c.quote}</blockquote>}
            </li>
          ))}
        </ul>
      )}
      <details>
        <summary>Clauses the search found ({coverage.retrieved.length})</summary>
        <ul className="retrieved">
          {coverage.retrieved.map((r) => (
            <li key={r.clause_id}>
              <span>{r.clause_id} {r.title}</span>
              <span className="muted">{r.document}, similarity {r.score.toFixed(2)}</span>
            </li>
          ))}
        </ul>
        <p className="muted small">
          Search: {coverage.embedding_model}
          {coverage.dropped ? `. ${coverage.dropped} AI reference(s) not found in the policy were removed.` : ""}
        </p>
      </details>
    </AiNote>
  );
}

function PhotoCheckNote({ check }: { check: PhotoCheck | null }) {
  if (!check) return null;
  return (
    <details className={check.flagged ? "photo-check photo-check-flagged" : "photo-check"}>
      <summary>
        <span className="ai-mark" aria-hidden="true">AI</span> {check.summary}
      </summary>
      <ul>{check.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
    </details>
  );
}

export function HandlerClaimPage() {
  const { id } = useParams();
  const base = `/handler/claims/${id}`;
  const [claim, setClaim] = useState<HandlerClaim | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [reason, setReason] = useState("");

  const load = useCallback(() => {
    api.get<HandlerClaim>(base).then(setClaim).catch((e) => setError(e.message));
  }, [base]);
  useEffect(load, [load]);

  async function run(label: string, path: string, body?: unknown) {
    setBusy(label);
    setError(null);
    try {
      setClaim(await api.post<HandlerClaim>(path, body));
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      return false;
    } finally {
      setBusy(null);
    }
  }

  async function decide(action: "approve" | "reject" | "request_info") {
    if (await run(action, `${base}/decision`, { action, reason: reason.trim() || null })) setReason("");
  }

  async function saveEdit(changes: Partial<Extracted>) {
    if (!Object.keys(changes).length) {
      setError("Nothing was changed, so no correction was saved.");
      return setEditing(false);
    }
    if (await run("edit", `${base}/decision`, { action: "edit", changes })) setEditing(false);
  }

  if (!claim) return <div className="page">{error ? <ErrorText error={error} /> : <Loading />}</div>;
  const decidable = DECIDABLE.has(claim.status);

  return (
    <div className="page">
      <p className="back"><Link to="/handler">Claims queue</Link></p>
      <div className="page-head">
        <h1>Claim {claim.id} <span className="muted thin">from {claim.policyholder_name}</span></h1>
        <StatusBadge status={claim.status} />
      </div>

      {claim.risk_flags.length > 0 && (
        <section className="risk" aria-label="Flags to check">
          <h2>Check before deciding</h2>
          <ul>
            {claim.risk_flags.map((flag, i) => (
              <li key={i}>{flag.summary}</li>
            ))}
          </ul>
          <p className="muted small">Raised by automated checks. They can be wrong, so look at the claim yourself; the flag alone is not a reason to reject.</p>
        </section>
      )}

      {claim.ai_note && <p className="demo-note" role="status">{claim.ai_note}</p>}

      <div className="split">
        <div className="split-main">
          {claim.ai_summary && (
            <AiNote title="Summary"><p>{claim.ai_summary}</p></AiNote>
          )}

          <section className="block">
            <h2>In the policyholder's words</h2>
            <blockquote className="customer-words">{claim.original_text}</blockquote>
            {claim.answers_text && <blockquote className="customer-words">{claim.answers_text}</blockquote>}
          </section>

          <section className="block">
            <div className="row-between">
              <h2>Claim details</h2>
              {decidable && !editing && (
                <button type="button" className="link-button" onClick={() => setEditing(true)}>Correct details</button>
              )}
            </div>
            {editing
              ? <ClaimFieldEditor extracted={claim.extracted} onSave={saveEdit} onCancel={() => setEditing(false)}
                                  saveLabel="Save correction" busy={busy === "edit"} />
              : <ClaimFieldList extracted={claim.extracted} requirements={claim.policy_requirements} />}
          </section>

          <section className="block">
            <h2>Photos</h2>
            <PhotoGallery photos={claim.photos} basePath={base}
                          extra={(photo) => <PhotoCheckNote check={photo.authenticity} />} />
          </section>
        </div>

        <aside className="split-side">
          <CoveragePanel coverage={claim.coverage_assessment} busy={busy === "coverage"}
                         onRerun={decidable ? () => run("coverage", `${base}/coverage-check`) : undefined} />

          <section className="decide">
            <h2>Your decision</h2>
            {claim.status === "submitted" && (
              <button type="button" onClick={() => run("review", `${base}/review`)} disabled={!!busy}>
                Start review
              </button>
            )}
            {decidable ? (
              <>
                <label htmlFor="reason">Reason</label>
                <textarea id="reason" rows={3} maxLength={1000} value={reason}
                          placeholder="Required to reject or to ask for information. The policyholder sees it."
                          onChange={(e) => setReason(e.target.value)} />
                <div className="decide-buttons">
                  <button type="button" className="approve" disabled={!!busy} onClick={() => decide("approve")}>Approve</button>
                  <button type="button" disabled={!!busy || !reason.trim()} onClick={() => decide("request_info")}>Ask for information</button>
                  <button type="button" className="reject" disabled={!!busy || !reason.trim()} onClick={() => decide("reject")}>Reject</button>
                </div>
              </>
            ) : (
              <p className="muted">
                {claim.status === "more_info_needed"
                  ? "Waiting for the policyholder to add information."
                  : "A final decision has been made."}
              </p>
            )}
            <ErrorText error={error} />
          </section>

          {claim.decisions.length > 0 && (
            <section className="block">
              <h2>History</h2>
              <ol className="history">
                {claim.decisions.map((d, i) => (
                  <li key={i}>
                    <strong>{DECISION_WORDS[d.action] ?? d.action}</strong>
                    <span className="muted small"> {formatDate(d.decided_at, true)}</span>
                    {d.reason && <p>“{d.reason}”</p>}
                  </li>
                ))}
              </ol>
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}
