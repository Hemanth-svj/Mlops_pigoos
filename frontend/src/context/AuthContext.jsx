import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  fetchCurrentUser,
  loginWithCredentials,
  logoutSession,
} from "../api/authService";
import { TOKEN_STORAGE_KEY } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_STORAGE_KEY));
  const [isLoading, setIsLoading] = useState(true);

  const clearAuth = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    let active = true;

    async function verifyStoredToken() {
      const stored = localStorage.getItem(TOKEN_STORAGE_KEY);
      if (!stored) {
        if (active) setIsLoading(false);
        return;
      }
      try {
        const profile = await fetchCurrentUser();
        if (active) {
          setUser(profile);
          setToken(stored);
        }
      } catch {
        if (active) clearAuth();
      } finally {
        if (active) setIsLoading(false);
      }
    }

    verifyStoredToken();
    return () => {
      active = false;
    };
  }, [clearAuth]);

  useEffect(() => {
    const handleUnauthorized = () => clearAuth();
    window.addEventListener("pigfarm:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("pigfarm:unauthorized", handleUnauthorized);
  }, [clearAuth]);

  const login = useCallback(async ({ username, password }) => {
    const response = await loginWithCredentials({ username, password });
    localStorage.setItem(TOKEN_STORAGE_KEY, response.access_token);
    setToken(response.access_token);
    const verifiedUser = await fetchCurrentUser();
    setUser(verifiedUser);
    return verifiedUser;
  }, []);

  const logout = useCallback(async () => {
    await logoutSession();
    clearAuth();
  }, [clearAuth]);

  const hasRole = useCallback(
    (allowedRoles) => {
      if (!user) return false;
      if (!allowedRoles || allowedRoles.length === 0) return true;
      return allowedRoles.includes(user.role);
    },
    [user]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: Boolean(user && token),
        isLoading,
        login,
        logout,
        hasRole,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
