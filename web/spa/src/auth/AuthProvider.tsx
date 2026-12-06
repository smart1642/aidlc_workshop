// Login state (11-web.md 2.1): checking -> need_login (button) | done (name, rqa_role) |
// failed (sign in again). Role checks for screens use the same rank as `require_role()`.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import type { Endpoints, Me } from "../api/endpoints";
import { ROLE_RANK } from "../constants";
import { TEXT } from "../messages";
import type { TokenSource } from "./tokens";

/** Fired by the fetch wrapper when a request is 401 after the refresh retry. */
export const UNAUTHORIZED_EVENT = "rqa:unauthorized";

export type AuthState =
  | { status: "checking" }
  | { status: "need_login" }
  | { status: "done"; me: Me }
  | { status: "failed" };

interface AuthContextValue {
  state: AuthState;
  api: Endpoints;
  signIn: () => void;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (value === null) throw new Error("useAuth outside AuthProvider");
  return value;
}

/** No token -> need_login; a token and a readable `/api/auth/me` -> done; else failed. */
export async function resolveState(tokens: TokenSource, api: Endpoints): Promise<AuthState> {
  const token = await tokens.getToken(false);
  if (token === null) return { status: "need_login" };
  try {
    return { status: "done", me: await api.me() };
  } catch {
    return { status: "failed" };
  }
}

export function AuthProvider(props: { tokens: TokenSource; api: Endpoints; children: ReactNode }) {
  const { tokens, api } = props;
  const [state, setState] = useState<AuthState>({ status: "checking" });

  const check = useCallback(() => resolveState(tokens, api).then(setState), [tokens, api]);

  useEffect(() => {
    let alive = true;
    void resolveState(tokens, api).then((next) => {
      if (alive) setState(next);
    });
    const onUnauthorized = () => setState({ status: "need_login" });
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => {
      alive = false;
      window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    };
  }, [tokens, api]);

  const signIn = useCallback(() => {
    setState({ status: "checking" });
    tokens.signIn().then(check, () => setState({ status: "failed" }));
  }, [tokens, check]);

  const signOut = useCallback(() => {
    tokens.signOut().finally(() => setState({ status: "need_login" }));
  }, [tokens]);

  return (
    <AuthContext.Provider value={{ state, api, signIn, signOut }}>
      {props.children}
    </AuthContext.Provider>
  );
}

export function hasRole(role: string, min: string): boolean {
  return (ROLE_RANK[role] ?? 0) >= (ROLE_RANK[min] ?? Number.MAX_SAFE_INTEGER);
}

export function RequireAuth(props: { children: ReactNode }) {
  const { state, signIn } = useAuth();
  switch (state.status) {
    case "checking":
      return (
        <p role="status" className="center">
          {TEXT.checking}
        </p>
      );
    case "need_login":
      return (
        <div className="center">
          <p>{TEXT.needLogin}</p>
          <button type="button" onClick={signIn}>
            {TEXT.login}
          </button>
        </div>
      );
    case "failed":
      return (
        <div className="center">
          <p role="alert">{TEXT.loginFailed}</p>
          <button type="button" onClick={signIn}>
            {TEXT.loginAgain}
          </button>
        </div>
      );
    default:
      return <>{props.children}</>;
  }
}

export function RequireRole(props: { min: string; children: ReactNode }) {
  const { state } = useAuth();
  if (state.status !== "done" || !hasRole(state.me.rqa_role, props.min)) {
    return <p role="alert">{TEXT.roleDenied}</p>;
  }
  return <>{props.children}</>;
}
