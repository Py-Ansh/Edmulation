"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
} from "react";

import api from "@/lib/api";

const AuthContext = createContext(null);

let refreshPromise = null;

function requestRefreshToken() {
  if (!refreshPromise) {
    refreshPromise = api
      .post("/auth/refresh")
      .then(({ data }) => {
        if (!data.accessToken) {
          throw new Error("Access token missing from refresh response");
        }

        return data.accessToken;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }

  return refreshPromise;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);
  const [loading, setLoading] = useState(true);

  async function refreshAccessToken() {
    try {
      const token = await requestRefreshToken();

      setAccessToken(token);

      return token;
    } catch (error) {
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
    const currentToken = token || accessToken;

    if (!currentToken) {
      throw new Error("Access token is missing");
    }

    const { data } = await api.get("/auth/me", {
      headers: {
        Authorization: `Bearer ${currentToken}`,
      },
    });

    setUser(data.user);

    return data.user;
  }

  useEffect(() => {
    let active = true;

    async function initializeAuth() {
      try {
        const token = await requestRefreshToken();

        if (!active) return;

        setAccessToken(token);

        const { data } = await api.get("/auth/me", {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        if (active) {
          setUser(data.user);
        }
      } catch (error) {
        if (active) {
          setUser(null);
          setAccessToken(null);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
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