import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { deleteMyAccount } from "../services/api";

const TOKEN_KEY = "agri_auth_token";
const API_BASE = import.meta.env.VITE_API_BASE || "";
const USER_HISTORY_PREFIX = "agri_query_history_user_";
const historyKeyForUser = (u: Pick<User, "id">) => `${USER_HISTORY_PREFIX}${u.id}`;

const clearLegacyHistoryStorage = () => {
  const keysToRemove: string[] = [];
  for (let i = 0; i < localStorage.length; i += 1) {
    const key = localStorage.key(i);
    if (!key) continue;
    if (
      key === "agri_query_history" ||
      (key.startsWith("agri_query_history_") && !key.startsWith(USER_HISTORY_PREFIX))
    ) {
      keysToRemove.push(key);
    }
  }
  keysToRemove.forEach((key) => localStorage.removeItem(key));
};

interface User {
  id: number;
  username: string;
  email: string;
  created_at: string;
  phone_number?: string;
}

interface TokenPayload {
  access_token: string;
  token_type: string;
  user: User;
}

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  isGuest: boolean;
  isLoading: boolean;
  queryHistory: string[];
  addToHistory: (query: string) => void;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string, phone?: string) => Promise<void>;
  loginAsGuest: () => Promise<void>;
  logout: () => void;
  deleteAccount: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isGuest, setIsGuest] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [queryHistory, setQueryHistory] = useState<string[]>([]);
  const [isHistoryHydrated, setIsHistoryHydrated] = useState(false);

  // Clean up old non-user-scoped history keys once.
  useEffect(() => {
    clearLegacyHistoryStorage();
  }, []);

  // Load history for the currently authenticated user.
  useEffect(() => {
    setIsHistoryHydrated(false);

    if (!user || isGuest) {
      setQueryHistory([]);
      setIsHistoryHydrated(true);
      return;
    }

    const saved = localStorage.getItem(historyKeyForUser(user));
    if (!saved) {
      setQueryHistory([]);
      setIsHistoryHydrated(true);
      return;
    }

    try {
      setQueryHistory(JSON.parse(saved));
    } catch {
      setQueryHistory([]);
    }

    setIsHistoryHydrated(true);
  }, [user, isGuest]);

  // Persist history only after current user's history has been hydrated.
  useEffect(() => {
    if (!user || isGuest || !isHistoryHydrated) {
      return;
    }

    const key = historyKeyForUser(user);
    if (queryHistory.length === 0) {
      localStorage.removeItem(key);
      return;
    }

    localStorage.setItem(key, JSON.stringify(queryHistory));
  }, [queryHistory, user, isGuest, isHistoryHydrated]);

  // Verify stored token on mount
  useEffect(() => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) {
      setIsLoading(false);
      return;
    }
    fetch(`${API_BASE}/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((r) => {
        if (!r.ok) throw new Error("Token invalid");
        return r.json();
      })
      .then((u: User) => {
        setUser(u);
        setIsGuest(false);
      })
      .catch(() => {
        localStorage.removeItem(TOKEN_KEY);
        setIsGuest(false);
      })
      .finally(() => setIsLoading(false));
  }, []);

  const addToHistory = useCallback((query: string) => {
    if (!isGuest) {  // Only track history for authenticated users
      setQueryHistory(prev => {
        const newHistory = [query, ...prev.filter(q => q !== query)].slice(0, 10);
        return newHistory;
      });
    }
  }, [isGuest]);

  const storeToken = (token: string) =>
    localStorage.setItem(TOKEN_KEY, token);

  const login = useCallback(async (username: string, password: string) => {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.detail || "Login failed");
    }
    const { access_token, user }: TokenPayload = await res.json();
    storeToken(access_token);
    // Reset before switching identity to avoid transient carryover.
    setQueryHistory([]);
    setUser(user);
    setIsGuest(false);
  }, []);

  const register = useCallback(
    async (username: string, email: string, password: string, phone?: string) => {
      const body = phone 
        ? { username, email, password, phone_number: phone }
        : { username, email, password };
      
      const res = await fetch(`${API_BASE}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Registration failed");
      }
      const { access_token, user }: TokenPayload = await res.json();
      storeToken(access_token);
      // Reset before switching identity to avoid transient carryover.
      setQueryHistory([]);
      setUser(user);
      setIsGuest(false);
    },
    []
  );

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
    setIsGuest(false);
    setQueryHistory([]);
  }, []);

  const deleteAccount = useCallback(async () => {
    await deleteMyAccount();
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
    setIsGuest(false);
    setQueryHistory([]);
  }, []);

  const loginAsGuest = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: "guest", password: "guest_agrikg_2026" }),
      });
      if (res.ok) {
        const { access_token } = await res.json();
        storeToken(access_token);
      }
    } catch (_) {}
    setQueryHistory([]);
    setUser({
      id: -1,
      username: "Guest User",
      email: "guest@agrikg.local",
      created_at: new Date().toISOString(),
    });
    setIsGuest(true);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user && !isGuest,
        isGuest,
        isLoading,
        queryHistory,
        addToHistory,
        login,
        register,
        loginAsGuest,
        logout,
        deleteAccount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
