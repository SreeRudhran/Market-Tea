"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Moon, Sun } from "lucide-react";

const NAV_LINKS = [
  { href: "/", label: "Today" },
  { href: "/history", label: "History" },
  { href: "/backtest", label: "Backtest" },
  { href: "/evals", label: "Evals" },
  { href: "/about", label: "About" },
];

export function Navbar() {
  const pathname = usePathname();
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem("mt-theme");
    const isDark = saved === "dark";
    setDark(isDark);
    document.documentElement.classList.toggle("dark", isDark);
  }, []);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("mt-theme", next ? "dark" : "light");
  };

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-canvas/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
        <Link href="/" className="group flex items-center gap-2.5">
          <span
            className="h-2.5 w-2.5 rounded-full bg-accent transition group-hover:scale-110"
            aria-hidden="true"
          />
          <span className="font-serif text-xl font-medium tracking-tight text-ink">
            Market Tea
          </span>
        </Link>

        <nav className="flex items-center gap-1 sm:gap-1.5">
          {NAV_LINKS.map((item) => {
            const active =
              item.href === "/" ? pathname === "/" : pathname?.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-full px-3 py-1.5 text-sm transition ${
                  active
                    ? "bg-surface-card font-medium text-ink"
                    : "text-ink-muted hover:bg-surface-soft hover:text-ink"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle color theme"
            className="ml-2 rounded-full border border-line bg-surface p-2 text-ink-muted transition hover:border-ink-soft hover:text-ink"
          >
            {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
          </button>
        </nav>
      </div>
    </header>
  );
}
