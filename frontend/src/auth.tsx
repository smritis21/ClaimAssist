import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, loadSession, saveSession, setUnauthorizedHandler } from "./api/client";
import type { Role, Session } from "./api/types";

interface AuthValue {
  session: Session | null;
  login: (email: string, password: string) => Promise<Session>;
  logout: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => loadSession());

  const logout = useCallback(() => {
    saveSession(null);
    setSession(null);
  }, []);

  useEffect(() => setUnauthorizedHandler(logout), [logout]);

  const login = useCallback(async (email: string, password: string) => {
    const form = new URLSearchParams({ username: email, password });
    const token = await api.form<{ access_token: string; role: Role }>("/auth/login", form);
    saveSession({ token: token.access_token, role: token.role, name: "", email });
    const me = await api.get<{ name: string; email: string; role: Role }>("/auth/me");
    const next = { token: token.access_token, role: me.role, name: me.name, email: me.email };
    saveSession(next);
    setSession(next);
    return next;
  }, []);

  return <AuthContext.Provider value={{ session, login, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}

export function homeFor(role: Role): string {
  return role === "policyholder" ? "/claims" : role === "handler" ? "/handler" : "/admin";
}
