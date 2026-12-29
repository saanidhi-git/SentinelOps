"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useUser } from "@/components/UserProvider";

export function Header() {
  const user = useUser();
  const path = usePathname();

  async function signOut() {
    await fetch("/api/session", { method: "DELETE" });
    window.location.assign("/login");
  }

  return (
    <header className="top">
      <Link href="/" className="brand">
        SentinelOps
      </Link>
      <nav>
        <Link href="/" aria-current={path.startsWith("/accuracy") ? undefined : "page"}>
          Incidents
        </Link>
        <Link href="/accuracy" aria-current={path === "/accuracy" ? "page" : undefined}>
          Accuracy
        </Link>
      </nav>
      <span className="quiet">
        {user.username} ({user.role})
      </span>
      <button type="button" className="plain" onClick={signOut}>
        Sign out
      </button>
    </header>
  );
}
