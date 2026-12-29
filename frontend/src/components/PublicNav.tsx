import { Link, NavLink } from "react-router-dom";
import { homeFor, useAuth } from "../auth";

export function Logo() {
  return (
    <Link to="/" className="logo" aria-label="ClaimAssist home">
      <svg viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="8" fill="currentColor" />
        <path d="M9 17l5 5 9-11" stroke="#12B8B0" strokeWidth="3.2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span>ClaimAssist</span>
    </Link>
  );
}

export function PublicNav({ tone = "light" }: { tone?: "light" | "dark" }) {
  const { session } = useAuth();
  return (
    <header className={`public-nav public-nav-${tone}`}>
      <Logo />
      <nav aria-label="Site">
        <a href="/#how">How it works</a>
        <NavLink to="/watch">Watch</NavLink>
        <NavLink to="/pipeline">Pipeline</NavLink>
        <NavLink to="/docs">Docs</NavLink>
        <a href="https://github.com/smritis21/ClaimAssist">GitHub</a>
      </nav>
      <div className="public-nav-actions">
        {session ? (
          <Link className="button button-lamp" to={homeFor(session.role)}>Open my workspace</Link>
        ) : (
          <>
            <Link className="nav-signin" to="/login">Sign in</Link>
            <Link className="button button-lamp" to="/signup">Create account</Link>
          </>
        )}
      </div>
    </header>
  );
}
