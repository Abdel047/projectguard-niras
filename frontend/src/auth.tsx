import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, post, tokenStore, type Role, type User } from "./api";

interface AuthState {
  user: User | null;
  ready: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  can: (...roles: Role[]) => boolean;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!tokenStore.get()) { setReady(true); return; }
    api<User>("/api/auth/me").then(setUser).catch(() => tokenStore.clear()).finally(() => setReady(true));
    const onLogout = () => setUser(null);
    window.addEventListener("pg-logout", onLogout);
    return () => window.removeEventListener("pg-logout", onLogout);
  }, []);

  const login = async (username: string, password: string) => {
    const r = await post<{ access_token: string; user: User }>("/api/auth/login", { username, password });
    tokenStore.set(r.access_token);
    setUser(r.user);
  };
  const logout = () => { tokenStore.clear(); setUser(null); };
  // UI skjuler handlinger efter rolle; den egentlige kontrol sker i API'et.
  const can = (...roles: Role[]) => !!user && roles.includes(user.role);

  return <Ctx.Provider value={{ user, ready, login, logout, can }}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useAuth uden AuthProvider");
  return c;
}
