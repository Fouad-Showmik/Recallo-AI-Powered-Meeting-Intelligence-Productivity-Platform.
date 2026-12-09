import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";

import type { ReactNode } from "react";

import { ApiError } from "../api/client";
import { getCurrentUser, logoutUser } from "../api/auth";

import {
  AuthContext,
  type AuthContextValue,
} from "./auth-context";

export function AuthProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [user, setUser] = useState<AuthContextValue["user"]>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshUser = useCallback(async () => {
    try {
      // Await the external request before updating React state.
      const currentUser = await getCurrentUser();

      setUser(currentUser);
      setError(null);
    } catch (err) {
      setUser(null);

      if (err instanceof ApiError && err.status === 401) {
        setError(null);
      } else {
        setError(
          err instanceof Error
            ? err.message
            : "Unable to verify your session.",
        );
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } finally {
      setUser(null);
      setError(null);
    }
  }, []);

  useEffect(() => {
    let active = true;

    getCurrentUser()
      .then((currentUser) => {
        if (!active) return;

        setUser(currentUser);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;

        setUser(null);

        if (err instanceof ApiError && err.status === 401) {
          setError(null);
        } else {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to verify your session.",
          );
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      loading,
      error,
      refreshUser,
      logout,
    }),
    [user, loading, error, refreshUser, logout],
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}