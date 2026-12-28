import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/ibm-plex-serif/400.css";
import "@fontsource/ibm-plex-serif/400-italic.css";
import "./styles.css";
import { StrictMode, type ReactElement } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import type { Role } from "./api/types";
import { AuthProvider, homeFor, useAuth } from "./auth";
import { Layout } from "./components/Layout";
import { AuditLog } from "./pages/AuditLog";
import { ClaimPage } from "./pages/ClaimPage";
import { HandlerClaimPage } from "./pages/HandlerClaimPage";
import { HandlerQueue } from "./pages/HandlerQueue";
import { Login } from "./pages/Login";
import { MyClaims } from "./pages/MyClaims";
import { NewClaim } from "./pages/NewClaim";
import { Policies } from "./pages/Policies";

function Only({ role, children }: { role: Role; children: ReactElement }) {
  const { session } = useAuth();
  if (!session) return <Navigate to="/login" replace />;
  if (session.role !== role) return <Navigate to={homeFor(session.role)} replace />;
  return children;
}

function Home() {
  const { session } = useAuth();
  return <Navigate to={session ? homeFor(session.role) : "/login"} replace />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<Layout />}>
            <Route path="/claims" element={<Only role="policyholder"><MyClaims /></Only>} />
            <Route path="/claims/new" element={<Only role="policyholder"><NewClaim /></Only>} />
            <Route path="/claims/:id" element={<Only role="policyholder"><ClaimPage /></Only>} />
            <Route path="/handler" element={<Only role="handler"><HandlerQueue /></Only>} />
            <Route path="/handler/:id" element={<Only role="handler"><HandlerClaimPage /></Only>} />
            <Route path="/admin" element={<Only role="admin"><AuditLog /></Only>} />
            <Route path="/admin/policies" element={<Only role="admin"><Policies /></Only>} />
          </Route>
          <Route path="*" element={<Home />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </StrictMode>,
);
