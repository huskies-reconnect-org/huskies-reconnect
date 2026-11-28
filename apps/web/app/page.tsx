"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type Me, type PackSummary } from "@/lib/api";
import { useRequireSession } from "@/lib/useSession";
import { MotionQuote } from "@/components/MotionQuote";
import { HighFiveHuskies } from "@/components/HighFiveHuskies";

export default function Home() {
  const session = useRequireSession();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pack, setPack] = useState<PackSummary | null>(null);

  useEffect(() => {
    if (!session) return;
    api<Me>("/me").then(setMe).catch((e: Error) => setError(e.message));
    api<PackSummary>("/connections/summary").then(setPack).catch(() => {});
  }, [session]);

  if (!session) return null;

  const firstName = me?.full_name?.trim().split(/\s+/)[0];

  return (
    <main className="mx-auto flex w-full flex-1 max-w-5xl flex-col gap-8 px-4 pb-16 pt-10 sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="font-display text-3xl font-bold tracking-tight sm:text-[38px]">
          Welcome{firstName ? ` back, ${firstName}` : ""}
        </h1>
        <p className="text-muted">Signed in as {session.user.email}</p>
      </header>

      {error && (
        <p role="alert" className="rounded-xl border border-[#ead9a6] bg-[#fdf6e3] p-4 text-sm text-[#4a3c0b]">{error}</p>
      )}

      {me && !me.profile_complete && (
        <p className="rounded-2xl border border-[#f1c9d0] bg-blush px-5 py-4 text-[15px] text-husky-ink">
          Add your interests and goals so we can find classmates worth meeting.
        </p>
      )}

      <section className="flex flex-col items-center gap-6 overflow-hidden rounded-[22px] border border-line bg-white px-6 py-9 sm:px-12 sm:py-10 lg:flex-row lg:justify-between lg:gap-10">
        <div className="w-full min-w-0 flex-1">
          <p className="text-sm font-semibold uppercase tracking-wider text-husky-deep">Why Huskies Reconnect</p>
          <MotionQuote size="lg" className="mt-4" />
        </div>
        <HighFiveHuskies className="-my-4 [zoom:0.85] sm:[zoom:1]" />
      </section>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Link
          href="/courses"
          className="group flex flex-col gap-3 rounded-2xl bg-husky p-6 text-white transition-colors hover:bg-husky-deep"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true" className="h-8 w-8 fill-none stroke-white stroke-2">
            <path d="M4 19V5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z" strokeLinejoin="round" />
            <path d="M9 7h6" strokeLinecap="round" />
          </svg>
          <span className="font-display text-2xl font-bold">Your courses</span>
          <span className="text-[15px] text-white/85">Join your classes and see the classmates worth meeting.</span>
          <span className="mt-auto pt-2 text-sm font-semibold">Open →</span>
        </Link>
        <Link
          href="/pack"
          className="flex flex-col gap-3 rounded-2xl border border-line bg-white p-6 transition-shadow hover:shadow-[0_8px_24px_rgba(26,26,26,0.07)]"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true" className="h-8 w-8 fill-none stroke-ink stroke-2">
            <circle cx="8" cy="9" r="3" />
            <circle cx="16" cy="9" r="3" />
            <path d="M2.5 19c0-3 2.5-4.5 5.5-4.5s5.5 1.5 5.5 4.5M13 15c.9-.3 1.9-.5 3-.5 3 0 5.5 1.5 5.5 4.5" strokeLinecap="round" />
          </svg>
          <span className="flex items-center gap-2 font-display text-2xl font-bold">
            Your pack
            {pack && pack.incoming > 0 && (
              <span className="rounded-full bg-husky px-2 py-0.5 font-sans text-xs font-bold text-white">{pack.incoming} new</span>
            )}
          </span>
          <span className="text-[15px] text-muted">
            {pack && pack.connected > 0
              ? `${pack.connected} ${pack.connected === 1 ? "connection" : "connections"} that last beyond the semester.`
              : "Classmates you connect with stay here, semester after semester."}
          </span>
          <span className="mt-auto pt-2 text-sm font-semibold text-husky-deep">Open →</span>
        </Link>
        <Link
          href="/profile"
          className="flex flex-col gap-3 rounded-2xl border border-line bg-white p-6 transition-shadow hover:shadow-[0_8px_24px_rgba(26,26,26,0.07)]"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true" className="h-8 w-8 fill-none stroke-ink stroke-2">
            <circle cx="12" cy="8" r="4" />
            <path d="M4 21c0-4 4-6 8-6s8 2 8 6" strokeLinecap="round" />
          </svg>
          <span className="font-display text-2xl font-bold">
            {me?.profile_complete ? "Edit profile" : "Complete your profile"}
          </span>
          <span className="text-[15px] text-muted">Specific interests and goals get you better matches.</span>
          <span className="mt-auto pt-2 text-sm font-semibold text-husky-deep">Open →</span>
        </Link>
      </div>

      {me?.is_admin && (
        <Link href="/impact" className="inline-flex min-h-11 items-center gap-2 self-start rounded-lg border border-dashed border-field px-4 text-sm font-semibold text-muted hover:text-ink">
          Impact dashboard (admins) →
        </Link>
      )}
    </main>
  );
}
