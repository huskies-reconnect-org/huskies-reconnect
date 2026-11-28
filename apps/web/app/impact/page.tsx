"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError, type Impact } from "@/lib/api";
import { useRequireSession } from "@/lib/useSession";
import { PawLoader } from "@/components/PawLogo";

function Tile({ label, value, note, hero = false }: { label: string; value: string; note?: string; hero?: boolean }) {
  return (
    <div className={`flex flex-col gap-1.5 rounded-2xl p-5 ${hero ? "bg-husky text-white" : "border border-line bg-white"}`}>
      <span className={`text-xs font-semibold uppercase tracking-wider ${hero ? "text-white/85" : "text-muted"}`}>{label}</span>
      <span className="font-display text-4xl font-bold tabular-nums tracking-tight">{value}</span>
      {note && <span className={`text-sm ${hero ? "text-white/90" : "text-muted"}`}>{note}</span>}
    </div>
  );
}

/** Traction for the pitch: admins only (ADMIN_EMAILS on the API). */
export default function ImpactPage() {
  const session = useRequireSession();
  const [data, setData] = useState<Impact | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!session) return;
    api<Impact>("/admin/impact").then(setData).catch((e: Error) =>
      setError(e instanceof ApiError && e.status === 403 ? "This page is for Huskies Reconnect admins." : e.message));
  }, [session]);

  if (!session) return null;
  const max = Math.max(1, ...(data?.top_courses.map((c) => c.connections) ?? [0]));
  const pct = (n: number | null) => (n === null ? "–" : `${Math.round(n * 100)}%`);

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-8 px-4 pb-16 pt-10 sm:px-6">
      <header className="flex flex-col gap-2">
        <Link href="/" className="inline-flex min-h-11 items-center self-start text-sm font-medium text-husky-deep hover:underline">← Home</Link>
        <h1 className="font-display text-3xl font-bold tracking-tight sm:text-[38px]">Impact</h1>
        <p className="max-w-2xl text-muted">
          Are classmates actually connecting, and do those connections last past the semester? Live numbers, real students only.
        </p>
      </header>

      {error && <p role="alert" className="rounded-xl border border-[#ead9a6] bg-[#fdf6e3] p-4 text-sm text-[#4a3c0b]">{error}</p>}
      {!data && !error && <p role="status" className="flex items-center gap-2 text-sm text-muted"><PawLoader /> Counting…</p>}

      {data && (
        <>
          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Tile hero label="Connections that outlived the semester" value={String(data.outlived_semester)}
              note="Pairs still connected after their course ended. The number this product exists for." />
            <Tile label="Connections made" value={String(data.connections)}
              note={`${data.requests_sent} requests sent · ${pct(data.acceptance_rate)} accepted`} />
            <Tile label="Students" value={String(data.students)}
              note={`${data.profiles_complete} with a matchable profile`} />
            <Tile label="Courses in use" value={String(data.courses_in_use)} />
            <Tile label="Pairs sharing 2+ courses" value={String(data.cross_course)} note="Connections that keep meeting again" />
            <Tile label="Demo students" value={String(data.demo_students)} note="Seeded for the showcase. Not counted anywhere on this page." />
          </section>

          {data.top_courses.length > 0 && (
            <section className="flex flex-col gap-4 rounded-[22px] border border-line bg-white p-5 sm:p-6">
              <h2 className="font-display text-xl font-semibold">Connections by course</h2>
              <ul className="flex flex-col gap-3">
                {data.top_courses.map((c) => (
                  <li key={c.code} className="grid grid-cols-[4.5rem_minmax(0,1fr)_auto] items-center gap-3 text-sm"
                    title={`${c.code}: ${c.connections} connections, ${c.members} members`}>
                    <span className="font-display font-bold">{c.code}</span>
                    <span className="h-2.5 overflow-hidden rounded-full bg-sand">
                      <span className="pulse-bar block h-full rounded-full bg-husky" style={{ width: `${(c.connections / max) * 100}%` }} />
                    </span>
                    <span className="tabular-nums text-muted">{c.connections} <span className="hidden sm:inline">· {c.members} members</span></span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </main>
  );
}
