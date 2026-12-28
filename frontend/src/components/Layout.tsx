import { Navigate, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { Logo } from "./PublicNav";

const NAV = {
  policyholder: [{ to: "/claims", label: "My claims" }, { to: "/claims/new", label: "Report damage" }],
  handler: [{ to: "/handler", label: "Claims queue" }],
  admin: [{ to: "/admin", label: "Audit log" }, { to: "/admin/policies", label: "Policies" }],
};

const ROLE_NAME = { policyholder: "Policyholder", handler: "Claims handler", admin: "Admin" };

export function Layout() {
  const { session, logout } = useAuth();
  const navigate = useNavigate();
  if (!session) return <Navigate to="/login" replace />;
  return (
    <div className={`app app-${session.role}`}>
      <a className="skip" href="#main">Skip to content</a>
      <header className="topbar">
        <Logo />
        <nav aria-label="Main">
          {NAV[session.role].map((item) => (
            <NavLink key={item.to} to={item.to} end>{item.label}</NavLink>
          ))}
        </nav>
        <div className="who">
          <span>{session.name}</span>
          <span className="muted">{ROLE_NAME[session.role]}</span>
          <button type="button" className="link-button" onClick={() => { logout(); navigate("/"); }}>
            Sign out
          </button>
        </div>
      </header>
      <main id="main">
        <Outlet />
      </main>
    </div>
  );
}
