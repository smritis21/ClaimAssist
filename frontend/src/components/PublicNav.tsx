import { Link, NavLink } from "react-router-dom";
import { homeFor, useAuth } from "../auth";

export function Logo() {
  return (
    <Link to="/" className="logo" aria-label="ClaimAssist home">
      <svg viewBox="0 0 64 64" aria-hidden="true">
        <path className="logo-shield" d="M32 3 L56 11 V29 C56 45 45.5 55.5 32 61 C18.5 55.5 8 45 8 29 V11 Z" />
        <path className="logo-check" d="M20 32l8.5 8.5L45 23" strokeWidth="6.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <path className="logo-spark" d="M53 1 Q54.44 7.56 61 9 Q54.44 10.44 53 17 Q51.56 10.44 45 9 Q51.56 7.56 53 1 Z" />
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
