/**
 * Auth state seam for Mr-Pong navigation guards.
 *
 * SCRUM-74 scope: this provides a clean, typed auth context/hook that the
 * Expo Router root layout uses to switch between the `(auth)` stack and the
 * `(tabs)` group. The current implementation holds session state in memory
 * with a placeholder sign-in; it is intentionally shaped so a later ticket
 * can back it with Supabase Auth (`@supabase/supabase-js`) without changing
 * the public surface consumed by the router.
 *
 * `getAccessToken` matches `services/api`'s `AccessTokenProvider` contract so
 * the API client can be wired to the live session when auth is implemented.
 */
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";

export interface AuthSession {
  readonly userId: string;
  readonly accessToken: string;
}

export interface AuthState {
  /** Whether a session is currently established. */
  readonly isAuthenticated: boolean;
  /** True while the initial session restore is in flight. */
  readonly isLoading: boolean;
  readonly session: AuthSession | null;
  /** Placeholder sign-in. Replace with Supabase Auth in a follow-up ticket. */
  signIn: (session?: AuthSession) => void;
  signOut: () => void;
  /** Supabase-compatible token provider for `services/api` `createApi`. */
  getAccessToken: () => Promise<string | null>;
}

const PLACEHOLDER_SESSION: AuthSession = {
  userId: "placeholder-user",
  accessToken: "placeholder-access-token",
};

/**
 * Pure, render-free session-state transitions shared by `AuthProvider`.
 *
 * Extracted so the auth lifecycle (sign-in default/custom session, sign-out,
 * and the `getAccessToken` token-provider contract for `services/api`) can be
 * unit-tested without a React renderer. The provider owns the React state and
 * delegates the actual transitions here.
 */
export const authModel = {
  /** Resolve the next session for `signIn(next?)`. */
  nextSession(next?: AuthSession): AuthSession {
    return next ?? PLACEHOLDER_SESSION;
  },
  /** Whether a session value counts as authenticated. */
  isAuthenticated(session: AuthSession | null): boolean {
    return session !== null;
  },
  /** `AccessTokenProvider` value for a given session. */
  accessToken(session: AuthSession | null): string | null {
    return session?.accessToken ?? null;
  },
} as const;

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: PropsWithChildren) {
  // `isLoading` starts false because there is no async session store yet.
  // A Supabase-backed implementation should flip this to `true` until the
  // persisted session has been restored.
  const [isLoading] = useState(false);
  const [session, setSession] = useState<AuthSession | null>(null);

  const signIn = useCallback((next?: AuthSession) => {
    setSession(authModel.nextSession(next));
  }, []);

  const signOut = useCallback(() => {
    setSession(null);
  }, []);

  const getAccessToken = useCallback(async () => {
    return authModel.accessToken(session);
  }, [session]);

  const value = useMemo<AuthState>(
    () => ({
      isAuthenticated: authModel.isAuthenticated(session),
      isLoading,
      session,
      signIn,
      signOut,
      getAccessToken,
    }),
    [session, isLoading, signIn, signOut, getAccessToken],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Access the current auth state. Throws if used outside `AuthProvider`. */
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (ctx === null) {
    throw new Error("useAuth must be used within an <AuthProvider>");
  }
  return ctx;
}
