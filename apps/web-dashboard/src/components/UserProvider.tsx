"use client";

import { type ReactNode, createContext, useContext } from "react";
import { Problem } from "@/components/Problem";
import { call } from "@/lib/api";
import type { User } from "@/lib/types";
import { useData } from "@/lib/useData";

const UserContext = createContext<User | null>(null);

export function UserProvider({ children }: { children: ReactNode }) {
  // Checked again now and then, because an admin can change a role at any time.
  const { data, error } = useData(() => call<User>("auth/me"), (user) => (user ? 300 : 5));
  if (!data) {
    return (
      <main>
        <Problem message={error} />
        {!error && <p className="quiet">Loading…</p>}
      </main>
    );
  }
  return <UserContext value={data}>{children}</UserContext>;
}

export function useUser(): User {
  const user = useContext(UserContext);
  if (!user) throw new Error("useUser needs a UserProvider");
  return user;
}
