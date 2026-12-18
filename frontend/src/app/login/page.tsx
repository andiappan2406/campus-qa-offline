"use client";

import { useState, type FormEvent } from "react";
import { Logo } from "@/components/Logo";

export default function Login() {
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setError("");
    setPending(true);
    try {
      const response = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: fields.get("username"),
          password: fields.get("password"),
        }),
      });
      if (response.ok) {
        window.location.replace("/");
        return;
      }
      const body = await response.json();
      setError(typeof body.detail === "string" ? body.detail : "Enter a valid roll number or staff ID and password.");
    } catch {
      setError("The sign-in service is unavailable. Try again.");
    }
    setPending(false);
  }

  return (
    <main className="grid min-h-dvh items-stretch bg-slate-950 text-slate-100 lg:grid-cols-[1.15fr_1fr]">
      <div aria-hidden="true" className="hidden bg-[url('/images/bg-main.jpg')] bg-cover bg-center lg:block">
        <div className="h-full bg-gradient-to-r from-slate-950/25 to-slate-950/85" />
      </div>
      <section className="flex min-h-dvh items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-9 flex items-center gap-3 text-sm font-semibold tracking-wide">
            <Logo size={38} />
            <span>AMYPO Q&amp;A</span>
          </div>
          <h1 className="mb-2 text-3xl font-semibold tracking-tight">Sign in</h1>
          <p className="mb-7 text-sm text-slate-400">Use your student roll number or staff ID.</p>
          <form onSubmit={signIn} className="space-y-5">
            <label className="block text-sm font-medium">
              Roll number or staff ID
              <input name="username" type="text" autoComplete="username" autoCapitalize="none"
                spellCheck={false} required maxLength={32} placeholder="2023CSE001 or t001"
                className="mt-2 block w-full rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-slate-100 placeholder:text-slate-500 focus-visible:outline-2 focus-visible:outline-sky-400" />
            </label>
            <label className="block text-sm font-medium">
              Password
              <input name="password" type="password" autoComplete="current-password" required maxLength={64}
                className="mt-2 block w-full rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-slate-100 focus-visible:outline-2 focus-visible:outline-sky-400" />
            </label>
            {error && <p role="alert" className="text-sm text-rose-300">{error}</p>}
            <button type="submit" disabled={pending}
              className="w-full rounded-xl bg-sky-400 px-4 py-3 font-semibold text-slate-950 transition-colors hover:bg-sky-300 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-sky-400 disabled:opacity-60">
              {pending ? "Signing in…" : "Sign in"}
            </button>
          </form>
        </div>
      </section>
    </main>
  );
}
