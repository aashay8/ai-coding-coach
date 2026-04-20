import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";

import { api, tokenStore } from "./api";
import type { User } from "./api";

type AuthState =
  | { status: "loading"; user: null }
  | { status: "anon"; user: null }
  | { status: "authed"; user: User };

type AuthContextValue = AuthState & {
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(() => ({
    status: tokenStore.get() ? "loading" : "anon",
    user: null,
  }));

  // On mount (or whenever a token appears), validate it against /auth/me.
  // If the token is stale the backend returns 401 and we drop it.
  useEffect(() => {
    if (state.status !== "loading") return;
    let cancelled = false;
    api
      .me()
      .then((user) => {
        if (!cancelled) setState({ status: "authed", user });
      })
      .catch(() => {
        if (cancelled) return;
        tokenStore.clear();
        setState({ status: "anon", user: null });
      });
    return () => {
      cancelled = true;
    };
  }, [state.status]);

  const login = useCallback(async (email: string, password: string) => {
    const tok = await api.login(email, password);
    tokenStore.set(tok.access_token);
    const user = await api.me();
    setState({ status: "authed", user });
  }, []);

  const register = useCallback(async (email: string, password: string) => {
    await api.register(email, password);
    // Register returns the user but not a token; log in immediately so the
    // user lands in an authed state rather than "account made, now log in".
    await login(email, password);
  }, [login]);

  const logout = useCallback(() => {
    tokenStore.clear();
    setState({ status: "anon", user: null });
  }, []);

  return (
    <AuthContext.Provider value={{ ...state, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
