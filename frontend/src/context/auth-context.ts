import { createContext } from "react";

import type { AuthUser } from "../types/api";

export interface AuthContextValue {
    user: AuthUser | null;
    loading: boolean;
    error: string | null;
    refreshUser: () => Promise<void>;
    logout: () => Promise<void>;
}

export const AuthContext = createContext<
    AuthContextValue | undefined
>(undefined);