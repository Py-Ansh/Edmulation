import Navbar from "@/components/Navbar";
import "./globals.css";
import ParticleBackground from "@/components/ParticleBackground";
import { AuthProvider } from "@/context/AuthContext";
import { SocketProvider } from "@/context/SocketContext";
import Footer from "@/components/Footer";

export const metadata = {
  title: "Physics AI",
  description: "Interactive physics simulations powered by AI.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className="dark">
      <body>
        <AuthProvider>
          <SocketProvider>
            <Navbar />
            {children}
            <Footer />
          </SocketProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
