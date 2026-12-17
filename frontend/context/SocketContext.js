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

const SOCKET_URL = process.env.NEXT_PUBLIC_SOCKET_URL;

export function SocketProvider({ children }) {
  const { accessToken, loading } = useAuth();

  const [socket, setSocket] = useState(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (loading || !accessToken) {
      setSocket(null);
      setConnected(false);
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
      setConnected(true);
    });

    socketInstance.on("disconnect", () => {
      setConnected(false);
    });

    socketInstance.on("connect_error", (error) => {
      console.error("Socket error:", error.message);
    });

    socketInstance.connect();

    setSocket(socketInstance);

    return () => {
      socketInstance.disconnect();
      setSocket(null);
      setConnected(false);
    };
  }, [accessToken, loading]);

  return (
    <SocketContext.Provider
      value={{
        socket,
        connected,
      }}
    >
      {children}
    </SocketContext.Provider>
  );
}

export function useSocket() {
  return useContext(SocketContext);
}