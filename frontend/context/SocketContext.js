"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
} from "react";

import { io } from "socket.io-client";
import { useAuth } from "@/context/AuthContext";

const SocketContext = createContext(null);

const SOCKET_URL =
  process.env.NEXT_PUBLIC_SOCKET_URL ||
  process.env.NEXT_PUBLIC_BACKEND_URL ||
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/api\/?$/, "") ||
  "http://localhost:5000";

export function SocketProvider({ children }) {
  const { accessToken, loading } = useAuth();

  const [socket, setSocket] = useState(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (loading || !accessToken) {
      return;
    }

    const socketInstance = io(SOCKET_URL, {
      autoConnect: false,
      auth: {
        token: accessToken,
      },
      transports: ["websocket"],
    });
    socketInstance.on("connect", () => {
      setSocket(socketInstance);
      setConnected(true);
    });

    socketInstance.on("disconnect", () => {
      setConnected(false);
      setSocket(null);
    });

    socketInstance.on("connect_error", (error) => {
      console.error("Socket error:", error.message);
    });

    socketInstance.connect();

    return () => {
      socketInstance.disconnect();
    };
  }, [accessToken, loading]);

  return (
    <SocketContext.Provider
      value={{
        socket,
        connected: connected && Boolean(socket) && Boolean(accessToken),
      }}
    >
      {children}
    </SocketContext.Provider>
  );
}

export function useSocket() {
  return useContext(SocketContext);
}
