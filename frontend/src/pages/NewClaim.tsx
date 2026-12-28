import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { Claim } from "../api/types";
import { ErrorText } from "../components/ui";

const EXAMPLE = "Yesterday evening someone reversed into my parked car outside the Albert Heijn on Breestraat in Leiden. The rear bumper is dented. Nobody was hurt.";

export function NewClaim() {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const claim = await api.post<Claim>("/claims", { text });
      navigate(`/claims/${claim.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start the claim");
      setBusy(false);
    }
  }

  return (
    <div className="page narrow">
      <h1>Report damage</h1>
      <p className="lede">Describe what happened, as you would tell a friend. Mention when and where it happened, what was damaged, and whether anyone was hurt.</p>
      <form onSubmit={submit} className="stack">
        <label className="sr-only" htmlFor="story">What happened?</label>
        <textarea id="story" className="story" rows={8} minLength={10} maxLength={2000} required
                  placeholder={EXAMPLE} value={text} onChange={(e) => setText(e.target.value)} />
        <div className="row-between">
          <span className="muted">{text.length} / 2000</span>
          <button type="submit" className="primary" disabled={busy || text.trim().length < 10}>
            {busy ? "Reading your description…" : "Continue"}
          </button>
        </div>
        <ErrorText error={error} />
        <p className="muted small">Next, you'll see what we understood. You can correct anything before you submit.</p>
      </form>
    </div>
  );
}
