import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";
import { Header } from "@/components/Header";
import { UserProvider } from "@/components/UserProvider";
import { TOKEN_COOKIE } from "@/lib/server";

export default async function SignedInLayout({ children }: { children: ReactNode }) {
  // Only saves a visitor the detour. The API checks the token on every request.
  if (!(await cookies()).has(TOKEN_COOKIE)) redirect("/login");
  return (
    <UserProvider>
      <Header />
      <main>{children}</main>
    </UserProvider>
  );
}
