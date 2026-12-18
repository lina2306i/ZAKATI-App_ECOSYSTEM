import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, clearTokens, isAuthenticated, saveTokens } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadProfile = useCallback(async () => {
    if (!isAuthenticated()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const profile = await api.getProfile();
      setUser(profile);
      setError("");
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const login = async (email, password) => {
    setError("");
    const tokens = await api.login({ email, password });
    saveTokens(tokens);
    await loadProfile();
    return tokens;
  };

  const register = async (payload) => {
    setError("");
    const tokens = await api.register(payload);
    saveTokens(tokens);
    await loadProfile();
    return tokens;
  };

  const logout = () => {
    clearTokens();
    setUser(null);
  };

  const value = useMemo(
    () => ({ user, loading, error, setError, login, register, logout, reload: loadProfile }),
    [user, loading, error, loadProfile]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
