"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
} from "react";

import api from "@/lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);
  const [loading, setLoading] = useState(true);

  async function refreshAccessToken() {
    try {
      const { data } = await api.post("/auth/refresh");

      setAccessToken(data.accessToken);

      return data.accessToken;
    } catch {
      setAccessToken(null);
      setUser(null);

      return null;
    }
  }

  async function login(email, password) {
    const { data } = await api.post("/auth/login", {
      email,
      password,
    });

    setAccessToken(data.accessToken);
    setUser(data.user);

    return data;
  }

  async function register(name, email, password) {
    const { data } = await api.post("/auth/register", {
      name,
      email,
      password,
    });

    setAccessToken(data.accessToken);
    setUser(data.user);

    return data;
  }

  async function logout() {
    try {
      await api.post("/auth/logout");
    } finally {
      setUser(null);
      setAccessToken(null);
    }
  }

  async function fetchUser(token) {
    const { data } = await api.get("/auth/me", {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    setUser(data.user);
  }

  useEffect(() => {
    let active = true;

    async function initializeAuth() {
      try {
        const { data } = await api.post("/auth/refresh");

        if (!active) return;

        setAccessToken(data.accessToken);

        const userResponse = await api.get("/auth/me", {
          headers: {
            Authorization: `Bearer ${data.accessToken}`,
          },
        });

        if (active) {
          setUser(userResponse.data.user);
        }
      } catch {
        if (active) {
          setUser(null);
          setAccessToken(null);
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    initializeAuth();

    return () => {
      active = false;
    };
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        loading,
        login,
        register,
        logout,
        refreshAccessToken,
        fetchUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}