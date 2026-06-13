"use client";

import React, { createContext, useContext, useState, useEffect, ReactNode } from "react";
import axios, { AxiosInstance } from "axios";

// ── Types ────────────────────────────────────────────────────────────────────

export enum UserRole {
  PUBLIC = "public",
  PUBLISHER = "publisher",
  OPERATOR = "operator",
  REVIEWER = "reviewer",
  SUPERADMIN = "superadmin",
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  organization: string | null;
  is_active: boolean;
  email_verified: boolean;
  created_at: string;
}

interface AuthContextType {
  user: UserProfile | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  api: AxiosInstance;
}

// ── Context Creation ──────────────────────────────────────────────────────────

const AuthContext = createContext<AuthContextType | undefined>(undefined);

// ── API Axios Instance Setup ──────────────────────────────────────────────────

const API_BASE_URL = "http://127.0.0.1:8000/api/v1";

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  // ── Sync authentication from localStorage on boot ──
  useEffect(() => {
    async function loadUser() {
      const storedToken = localStorage.getItem("ckc_access_token");
      if (storedToken) {
        setToken(storedToken);
        api.defaults.headers.common["Authorization"] = `Bearer ${storedToken}`;
        try {
          // Fetch user profile
          const resp = await api.get("/auth/me");
          setUser(resp.data);
        } catch (err) {
          console.error("Failed to authenticate with stored token, wiping.", err);
          localStorage.removeItem("ckc_access_token");
          localStorage.removeItem("ckc_refresh_token");
          delete api.defaults.headers.common["Authorization"];
        }
      }
      setLoading(false);
    }
    loadUser();
  }, []);

  // ── Axios Interceptors for Token Auto-Refresh ──
  useEffect(() => {
    const requestInterceptor = api.interceptors.request.use(
      (config) => {
        const storedToken = localStorage.getItem("ckc_access_token");
        if (storedToken && config.headers) {
          config.headers["Authorization"] = `Bearer ${storedToken}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    const responseInterceptor = api.interceptors.response.use(
      (response) => response,
      async (error) => {
        const originalRequest = error.config;
        
        // Check if 401 and not already retrying
        if (error.response?.status === 401 && !originalRequest._retry) {
          originalRequest._retry = true;
          const storedRefreshToken = localStorage.getItem("ckc_refresh_token");
          
          if (storedRefreshToken) {
            try {
              // Get new tokens from /auth/refresh
              const refreshResponse = await axios.post(`${API_BASE_URL}/auth/refresh`, {
                refresh_token: storedRefreshToken,
              });
              
              const { access_token, refresh_token } = refreshResponse.data;
              
              // Store new tokens
              localStorage.setItem("ckc_access_token", access_token);
              localStorage.setItem("ckc_refresh_token", refresh_token);
              
              // Update state & defaults
              setToken(access_token);
              api.defaults.headers.common["Authorization"] = `Bearer ${access_token}`;
              
              // Retry original request with new token
              originalRequest.headers["Authorization"] = `Bearer ${access_token}`;
              return api(originalRequest);
            } catch (refreshError) {
              console.error("Refresh token expired or invalid, logging out.", refreshError);
              logout();
            }
          } else {
            logout();
          }
        }
        return Promise.reject(error);
      }
    );

    return () => {
      api.interceptors.request.eject(requestInterceptor);
      api.interceptors.response.eject(responseInterceptor);
    };
  }, []);

  // ── Auth Actions ──

  const login = async (email: string, password: string) => {
    setLoading(true);
    try {
      const resp = await api.post("/auth/login", { email, password });
      const { access_token, refresh_token } = resp.data;
      
      localStorage.setItem("ckc_access_token", access_token);
      localStorage.setItem("ckc_refresh_token", refresh_token);
      
      setToken(access_token);
      api.defaults.headers.common["Authorization"] = `Bearer ${access_token}`;
      
      const profileResp = await api.get("/auth/me");
      setUser(profileResp.data);
    } catch (err: any) {
      logout();
      throw new Error(err.response?.data?.detail || "Authentication failed. Please verify credentials.");
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    localStorage.removeItem("ckc_access_token");
    localStorage.removeItem("ckc_refresh_token");
    setToken(null);
    setUser(null);
    delete api.defaults.headers.common["Authorization"];
    setLoading(false);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, logout, api }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
