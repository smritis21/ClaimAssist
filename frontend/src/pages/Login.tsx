import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { homeFor, useAuth } from "../auth";
import { ErrorText } from "../components/ui";

const DEMO = [
  { email: "policyholder@claimassist.test", label: "Policyholder", note: "Reports damage" },
  { email: "handler@claimassist.test", label: "Claims handler", note: "Reviews and decides" },
  { email: "admin@claimassist.test", label: "Admin", note: "Audit log and policies" },
];

export function Login() {
  const { session, login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (session) return <Navigate to={homeFor(session.role)} replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const next = await login(email, password);
      navigate(homeFor(next.role));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <div className="login-intro">
        <h1>ClaimAssist</h1>
        <p className="lede">Tell us what happened in your own words. The AI turns it into a claim, and a claims handler decides.</p>
      </div>
      <form className="login-form" onSubmit={submit}>
        <h2>Sign in</h2>
        <label>
          Email
          <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>
          Password
          <input type="password" autoComplete="current-password" required value={password}
                 onChange={(e) => setPassword(e.target.value)} />
        </label>
        <ErrorText error={error} />
        <button type="submit" className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        <div className="demo">
          <p className="muted">Demo accounts (synthetic data, password <code>claimassist-demo</code>):</p>
          <div className="demo-list">
            {DEMO.map((d) => (
              <button key={d.email} type="button" onClick={() => { setEmail(d.email); setPassword("claimassist-demo"); }}>
                <strong>{d.label}</strong>
                <span className="muted">{d.note}</span>
              </button>
            ))}
          </div>
        </div>
      </form>
    </div>
  );
}
