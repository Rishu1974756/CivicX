import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiClient, getStoredToken, setStoredToken } from "../api/client";
import type { GoogleCallbackResponse, LoginHistoryEntry, UserProfile } from "../types/api";

interface AuthContextValue {
  user: UserProfile | null;
  loginHistory: LoginHistoryEntry[];
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    full_name: string;
    mobile_number: string;
    email: string;
    password: string;
  }) => Promise<void>;
  completeGoogleLogin: (code: string, state: string) => Promise<GoogleCallbackResponse>;
  completeGoogleLink: (linkToken: string, password: string) => Promise<void>;
  updateProfile: (payload: { full_name: string; mobile_number: string }) => Promise<void>;
  refreshProfile: () => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loginHistory, setLoginHistory] = useState<LoginHistoryEntry[]>([]);
  const [loading, setLoading] = useState<boolean>(Boolean(getStoredToken()));

  const refreshProfile = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoginHistory([]);
      setLoading(false);
      return;
    }
    try {
      const data = await apiClient.getMe();
      setUser(data.user);
      setLoginHistory(data.login_history ?? []);
    } catch {
      setStoredToken(null);
      setUser(null);
      setLoginHistory([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshProfile();
  }, [refreshProfile]);

  const login = useCallback(
    async (email: string, password: string) => {
      const resp = await apiClient.login({ email, password });
      setStoredToken(resp.access_token);
      setUser(resp.user);
      await refreshProfile();
    },
    [refreshProfile],
  );

  const register = useCallback(
    async (payload: {
      full_name: string;
      mobile_number: string;
      email: string;
      password: string;
    }) => {
      const resp = await apiClient.register(payload);
      setStoredToken(resp.access_token);
      setUser(resp.user);
      await refreshProfile();
    },
    [refreshProfile],
  );

  const completeGoogleLogin = useCallback(
    async (code: string, state: string): Promise<GoogleCallbackResponse> => {
      const resp = await apiClient.googleCallback({ code, state });
      if (resp.requires_linking || resp.status === "requires_account_linking" || !resp.access_token || !resp.user) {
        return resp;
      }
      setStoredToken(resp.access_token);
      setUser(resp.user);
      await refreshProfile();
      return resp;
    },
    [refreshProfile],
  );

  const completeGoogleLink = useCallback(
    async (linkToken: string, password: string) => {
      const resp = await apiClient.linkGoogleAccount({ link_token: linkToken, password });
      setStoredToken(resp.access_token);
      setUser(resp.user);
      await refreshProfile();
    },
    [refreshProfile],
  );

  const updateProfile = useCallback(async (payload: { full_name: string; mobile_number: string }) => {
    const updated = await apiClient.updateProfile(payload);
    setUser(updated);
  }, []);

  const logout = useCallback(() => {
    void apiClient.logout().catch(() => {
      // Ignore network failure during logout cleanup
    });
    setStoredToken(null);
    setUser(null);
    setLoginHistory([]);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loginHistory,
        loading,
        login,
        register,
        completeGoogleLogin,
        completeGoogleLink,
        updateProfile,
        refreshProfile,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
