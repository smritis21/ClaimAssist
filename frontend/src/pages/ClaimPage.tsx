import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import { FIELD_LABEL, formatDate } from "../api/labels";
import type { Claim, Extracted, Photo } from "../api/types";
import { ClaimFieldEditor, ClaimFieldList } from "../components/ClaimFields";
import { AiNote, ErrorText, Loading, PhotoGallery, StatusBadge, Timeline } from "../components/ui";

const EDITABLE = new Set(["draft", "more_info_needed"]);

export function ClaimPage() {
  const { id } = useParams();
  const base = `/claims/${id}`;
  const [claim, setClaim] = useState<Claim | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [answers, setAnswers] = useState("");

  const load = useCallback(() => {
    api.get<Claim>(base).then(setClaim).catch((e) => setError(e.message));
  }, [base]);
  useEffect(load, [load]);

  async function run(label: string, action: () => Promise<Claim>) {
    setBusy(label);
    setError(null);
    try {
      setClaim(await action());
      return true;
    } catch (e) {
      if (e instanceof ApiError && e.missingFields.length) {
        setError(`${e.message} Missing: ${e.missingFields.map((f) => FIELD_LABEL[f] ?? f).join(", ")}.`);
      } else {
        setError(e instanceof Error ? e.message : "Something went wrong");
      }
      return false;
    } finally {
      setBusy(null);
    }
  }

  if (!claim) return <div className="page narrow">{error ? <ErrorText error={error} /> : <Loading />}</div>;

  const editable = EDITABLE.has(claim.status);
  const missing = claim.missing_fields;

  async function sendAnswers(event: FormEvent) {
    event.preventDefault();
    if (await run("answers", () => api.post<Claim>(`${base}/answers`, { answers }))) setAnswers("");
  }

  async function saveFields(changes: Partial<Extracted>) {
    if (!Object.keys(changes).length) return setEditing(false);
    if (await run("save", () => api.put<Claim>(base, changes))) setEditing(false);
  }

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    const form = new FormData();
    Array.from(files).forEach((file) => form.append("files", file));
    await run("upload", () => api.upload<Claim>(`${base}/photos`, form));
  }

  function removePhoto(photo: Photo) {
    run("remove", () => api.delete<Claim>(`${base}/photos/${photo.id}`));
  }

  const decision = claim.latest_decision;
  return (
    <div className="page narrow">
      <p className="back"><Link to="/claims">My claims</Link></p>
      <div className="page-head">
        <h1>Claim {claim.id}</h1>
        <StatusBadge status={claim.status} />
      </div>

      {decision && claim.status !== "submitted" && claim.status !== "in_review" && (
        <div className={`decision-banner decision-${decision.action}`}>
          <strong>
            {decision.action === "approve" && "Your claim is approved."}
            {decision.action === "reject" && "Your claim was not approved."}
            {decision.action === "request_info" && "The claims handler needs more information."}
          </strong>
          {decision.reason && <p>“{decision.reason}”</p>}
          <span className="muted small">{formatDate(decision.decided_at, true)}</span>
        </div>
      )}

      {claim.ai_note && <p className="demo-note" role="status">{claim.ai_note}</p>}

      <section className="block">
        <h2>Your description</h2>
        <blockquote className="customer-words">{claim.original_text}</blockquote>
        {claim.answers_text && (
          <>
            <h3>{claim.status === "draft" ? "Your answers" : "Added information"}</h3>
            <blockquote className="customer-words">{claim.answers_text}</blockquote>
          </>
        )}
      </section>

      {claim.status === "more_info_needed" && (
        <section className="block reply">
          <h2>Reply to the claims handler</h2>
          {decision?.reason && <p className="muted">They asked: “{decision.reason}”</p>}
          <form onSubmit={sendAnswers} className="stack">
            <label htmlFor="reply" className="sr-only">Your reply</label>
            <textarea id="reply" rows={4} maxLength={2000} required value={answers}
                      placeholder="For example: the other driver's licence plate was AB-123-C."
                      onChange={(e) => setAnswers(e.target.value)} />
            <div>
              <button type="submit" className="primary" disabled={!!busy || !answers.trim()}>
                {busy === "answers" ? "Adding…" : "Add to my claim"}
              </button>
            </div>
          </form>
          <p className="muted small">You can also correct details or add photos below. Then click Submit again.</p>
        </section>
      )}

      {editable && claim.status !== "more_info_needed" && missing.length > 0 && claim.follow_up_questions.length > 0 && (
        <AiNote title="A few questions to complete your claim">
          <ol className="questions">
            {claim.follow_up_questions.map((q) => <li key={q}>{q}</li>)}
          </ol>
          <form onSubmit={sendAnswers} className="stack">
            <label htmlFor="answers">Your answers</label>
            <textarea id="answers" rows={4} maxLength={2000} required value={answers}
                      onChange={(e) => setAnswers(e.target.value)} />
            <div>
              <button type="submit" className="primary" disabled={!!busy || !answers.trim()}>
                {busy === "answers" ? "Updating your claim…" : "Send answers"}
              </button>
            </div>
          </form>
        </AiNote>
      )}

      {editable && claim.policy_requirements.some((r) => !r.satisfied) && (
        <section className="block policy-needs">
          <h2>What your policy needs</h2>
          <ul>
            {claim.policy_requirements.filter((r) => !r.satisfied).map((r) => (
              <li key={r.key}>
                <span className="policy-words">{r.reason}</span>
                <span className="muted small">Policy clause {r.clause_ids.join(" and ")}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="block">
        <div className="row-between">
          <h2>What we understood</h2>
          {editable && !editing && (
            <button type="button" className="link-button" onClick={() => setEditing(true)}>Correct details</button>
          )}
        </div>
        {editing ? (
          <ClaimFieldEditor extracted={claim.extracted} onSave={saveFields} onCancel={() => setEditing(false)}
                            busy={busy === "save"} />
        ) : (
          <>
            <ClaimFieldList extracted={claim.extracted} missing={missing} requirements={claim.policy_requirements} />
            {editable && <p className="muted small">The AI filled these in from your description. Check them before you submit.</p>}
          </>
        )}
      </section>

      <section className="block">
        <h2>Photos</h2>
        <PhotoGallery photos={claim.photos} basePath={base} onRemove={editable ? removePhoto : undefined} />
        {editable && claim.photos.length < 5 && (
          <div className="upload-row">
            <label className="upload">
              <input type="file" className="sr-only" accept="image/jpeg,image/png,image/webp" multiple
                     disabled={!!busy} onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
              <span className="button">{busy === "upload" ? "Uploading…" : "Add photos"}</span>
            </label>
            <span className="muted small">JPEG, PNG or WebP, up to 5 MB each, {5 - claim.photos.length} more allowed</span>
          </div>
        )}
      </section>

      <ErrorText error={error} />

      {editable && (
        <div className="submit-bar">
          {missing.length > 0 ? (
            <p className="muted">Still needed before you can submit: {missing.map((f) => FIELD_LABEL[f] ?? f).join(", ")}.</p>
          ) : (
            <p>Everything needed is filled in.</p>
          )}
          <button type="button" className="primary" disabled={!!busy || missing.length > 0}
                  onClick={() => run("submit", () => api.post<Claim>(`${base}/submit`))}>
            {busy === "submit" ? "Submitting…" : claim.status === "more_info_needed" ? "Submit again" : "Submit claim"}
          </button>
        </div>
      )}

      <section className="block">
        <h2>Progress</h2>
        <Timeline entries={claim.timeline} />
      </section>
    </div>
  );
}
