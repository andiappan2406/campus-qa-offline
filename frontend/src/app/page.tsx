import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import Workspace from "./Workspace";
import { backendUrl } from "@/lib/backend";
import type { DemoAccount } from "@/types/account";

export default async function Home() {
  const session = (await cookies()).get("ps7_session");
  if (!session) redirect("/login");

  const response = await fetch(backendUrl("/api/v1/auth/session"), {
    headers: { Cookie: `ps7_session=${session.value}` },
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  }).catch(() => null);
  if (!response?.ok) redirect("/login");

  const account: DemoAccount = await response.json();
  return <Workspace account={account} />;
}
