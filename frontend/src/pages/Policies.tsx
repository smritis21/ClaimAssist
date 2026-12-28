import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api/client";
import { formatDate } from "../api/labels";
import type { Policy } from "../api/types";
import { ErrorText, Loading } from "../components/ui";

const TEMPLATE = `## X-1.1 Clause title
What the clause says.

## X-2.1 Next clause
...`;

export function Policies() {
  const [policies, setPolicies] = useState<Policy[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ name: "", claim_type: "other", content: "" });
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<string | null>(null);

  const load = () => api.get<Policy[]>("/admin/policies").then(setPolicies).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      const policy = await api.post<Policy>("/admin/policies", form);
      setSaved(`Indexed "${policy.name}" with ${policy.clause_ids.length} clauses.`);
      setForm({ name: "", claim_type: "other", content: "" });
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not index the policy");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <h1>Policies</h1>
      <p className="lede">The policy check searches these clauses. Each claim is only checked against the policy for its type.</p>
      {!policies && !error && <Loading />}
      {policies && (
        <table className="policies">
          <thead>
            <tr>
              <th scope="col">Policy</th>
              <th scope="col">Claim type</th>
              <th scope="col">Clauses</th>
              <th scope="col">Indexed</th>
            </tr>
          </thead>
          <tbody>
            {policies.map((p) => (
              <tr key={p.id}>
                <td>{p.name}</td>
                <td>{p.claim_type}</td>
                <td className="clause-ids">{p.clause_ids.join(", ")}</td>
                <td className="nowrap">{formatDate(p.created_at)}<div className="muted small">{p.embedding_model}</div></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <form className="block policy-form" onSubmit={submit}>
        <h2>Add or replace a policy</h2>
        <p className="muted small">Start each clause with <code>## ID Title</code>. A policy with the same name is replaced.</p>
        <div className="row">
          <label>
            Name
            <input required maxLength={200} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </label>
          <label>
            Claim type
            <select value={form.claim_type} onChange={(e) => setForm({ ...form, claim_type: e.target.value })}>
              {["motor", "home", "travel", "other", "general"].map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </label>
        </div>
        <label>
          Policy text
          <textarea rows={10} required minLength={20} placeholder={TEMPLATE} value={form.content}
                    onChange={(e) => setForm({ ...form, content: e.target.value })} />
        </label>
        <ErrorText error={error} />
        {saved && <p className="success" role="status">{saved}</p>}
        <div><button type="submit" className="primary" disabled={busy}>{busy ? "Indexing…" : "Index policy"}</button></div>
      </form>
    </div>
  );
}
