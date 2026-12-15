import Navbar from "@/components/Navbar";
import "./globals.css";
import ParticleBackground from "@/components/ParticleBackground";
import { AuthProvider } from "@/context/AuthContext";

export const metadata = {
  title: "Physics AI",
  description: "Interactive physics simulations powered by AI.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className="dark">
      <body>
        <AuthProvider>
          <Navbar />
          <ParticleBackground />
          <main className="app-shell">
            {children}
          </main>
        </AuthProvider>
      </body>
    </html>
  );
}
