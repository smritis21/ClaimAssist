import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { homeFor, useAuth } from "../auth";
import { ErrorText } from "../components/ui";
import { AuthShell } from "./Login";

export function Signup() {
  const { session, register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (session) return <Navigate to={homeFor(session.role)} replace />;

  const longEnough = form.password.length >= 8;
  const mixed = /[^A-Za-z]/.test(form.password) && /[A-Za-z]/.test(form.password);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register(form.name, form.email, form.password);
      navigate("/claims/new");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not create the account");
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Create your account" intro="It takes a minute. Then you can report damage straight away.">
      <form className="stack" onSubmit={submit}>
        <label>
          Your name
          <input autoComplete="name" required minLength={2} maxLength={100} value={form.name}
                 onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        <label>
          Email
          <input type="email" autoComplete="email" required value={form.email}
                 onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </label>
        <label>
          Password
          <input type="password" autoComplete="new-password" required minLength={8} value={form.password}
                 aria-describedby="password-rules" onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </label>
        <ul id="password-rules" className="rules">
          <li className={longEnough ? "rule-ok" : undefined}>At least 8 characters</li>
          <li className={mixed ? "rule-ok" : undefined}>Letters and at least one number or symbol</li>
        </ul>
        <ErrorText error={error} />
        <button type="submit" className="primary button-big" disabled={busy || !longEnough || !mixed}>
          {busy ? "Creating your account…" : "Create account"}
        </button>
        <p className="muted small">This is a demo with synthetic data. Don't use a real password or real personal details.</p>
      </form>
      <p className="auth-switch">Already have an account? <Link to="/login">Sign in</Link></p>
    </AuthShell>
  );
}
