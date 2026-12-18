"use client";

import { useState } from "react";
import Link from "next/link";
import { FaBars, FaXmark, FaArrowUpRightFromSquare } from "react-icons/fa6";
import { useAuth } from "@/context/AuthContext";

export default function Navbar() {
  const { user, loading, logout } = useAuth();

  const [menuOpen, setMenuOpen] = useState(false);

  const links = [
    { name: "AI Tutor", href: "/aitutor" },
    { name: "Discover", href: "/explore" },
    { name: "Simulations", href: "/simulations" },
    { name: "Subjects", href: "/subjects" },
    { name: "About", href: "/about" },
  ];

  return (
    <header className="fixed top-0 z-50 w-full border-b border-white/[0.08]">
      <nav className="mx-auto flex h-[60px] items-center justify-between border-b border-white/[0.08] bg-[#080808]/85 px-6 backdrop-blur-xl lg:px-12">

        <Link
          href="/"
          className="text-[23px] font-semibold tracking-[-1.2px] text-white"
        >
          Edmulation
        </Link>

        <div className="hidden items-center gap-10 md:flex">
          {links.map((link) => (
            <Link
              key={link.name}
              href={link.href}
              className="text-[15px] font-medium text-zinc-300 transition-colors duration-200 hover:text-white"
            >
              {link.name}
            </Link>
          ))}
        </div>

        {loading ? (
          <>
          <div className="hidden items-center gap-6 md:flex">
            <div className="h-5 w-20 animate-pulse rounded-md bg-zinc-700"></div>
            <div className="h-5 w-20 animate-pulse rounded-md bg-zinc-700"></div>
          </div>
          </>
        ) : (<>

        {user ? (
          <div className="hidden items-center gap-6 md:flex">
            <Link
              href="/dashboard"
              className="text-sm font-medium text-zinc-300 transition hover:text-white cursor-pointer"
            >
              Dashboard
            </Link>
            <button
              onClick={logout}
              className="text-sm font-medium text-zinc-300 transition hover:text-white cursor-pointer"
            >
              Logout
            </button>
          </div>
        ) : (
          <div className="hidden items-center gap-6 md:flex">
            <Link
              href="/login"
              className="text-[13px] font-medium text-zinc-300 transition hover:text-white"
            >
              Log in
            </Link>

            <Link
              href="/register"
              className="group flex items-center gap-2 rounded-md bg-white px-5 py-[11px] text-[13px] font-semibold !text-black transition hover:bg-zinc-200"
            >
              Get started
              <FaArrowUpRightFromSquare className="text-[10px] transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
            </Link>
          </div>
        )}
        </>)}

        <button
          onClick={() => setMenuOpen(!menuOpen)}
          className="flex h-10 w-10 items-center justify-center rounded-md text-zinc-300 transition hover:bg-white/5 hover:text-white md:hidden"
          aria-label="Toggle navigation"
        >
          {menuOpen ? (
            <FaXmark className="text-xl" />
          ) : (
            <FaBars className="text-lg" />
          )}
        </button>
      </nav>

      {menuOpen && (
        <div className="border-b border-white/10 bg-[#080808] px-6 py-6 md:hidden">
          <div className="flex flex-col gap-6">
            {links.map((link) => (
              <Link
                key={link.name}
                href={link.href}
                onClick={() => setMenuOpen(false)}
                className="text-sm font-medium text-zinc-300 transition hover:text-white"
              >
                {link.name}
              </Link>
            ))}

            <div className="flex items-center gap-6 border-t border-white/10 pt-5">
              <Link href="/login" className="text-sm text-zinc-300">
                Log in
              </Link>

              <Link
                href="/register"
                className="flex items-center gap-2 text-sm font-semibold text-white"
              >
                Get started
                <FaArrowUpRightFromSquare className="text-[10px]" />
              </Link>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
