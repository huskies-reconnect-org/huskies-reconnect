"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, PACK_UPDATED, type Connection, type Icebreaker, type Nudge, type Pack } from "@/lib/api";
import { useRequireSession } from "@/lib/useSession";
import { Avatar } from "@/components/Avatar";
import { PawIcon, PawLoader } from "@/components/PawLogo";

const firstName = (name: string | null) => (name ?? "").split(" ")[0] || "your classmate";

function mailto(c: Connection, body?: string) {
  const subject = `Hi from ${c.course.code}`;
  return `mailto:${c.person.email}?subject=${encodeURIComponent(subject)}${body ? `&body=${encodeURIComponent(body)}` : ""}`;
}

function Shared({ items }: { items: string[] }) {
  if (!items.length) return null;
  return (
    <ul className="flex flex-wrap gap-1.5">
      {items.map((s) => (
        <li key={s} className="rounded-full bg-blush px-2.5 py-1 text-xs font-medium text-husky-ink">{s}</li>
      ))}
    </ul>
  );
}

function PersonHead({ c, size = "md" }: { c: Connection; size?: "sm" | "md" }) {
  return (
    <div className="flex min-w-0 max-w-full items-center gap-3.5">
      <Avatar id={c.person.user_id} name={c.person.full_name} color={c.person.avatar_color} badge={c.person.avatar_badge} size={size} />
      <div className="flex min-w-0 flex-col">
        <span className="flex flex-wrap items-center gap-2 font-semibold">
          {c.person.full_name ?? "Classmate"}
          {c.person.is_demo && <span className="rounded-md bg-sand px-1.5 py-0.5 text-xs font-normal text-muted">Demo profile</span>}
        </span>
        <span className="truncate text-sm text-muted">{c.person.major}</span>
        {c.person.email && (
          <span className="flex min-w-0 items-start gap-1.5 text-sm text-ink">
            <MailIcon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted" />
            <span className="min-w-0 break-all select-all">{c.person.email}</span>
          </span>
        )}
      </div>
    </div>
  );
}

function MailIcon({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={`${className} fill-none stroke-current stroke-2`}>
      <rect x="3" y="5" width="18" height="14" rx="2" /><path d="M3 7l9 6 9-6" strokeLinejoin="round" />
    </svg>
  );
}

/** Opens the student's mail app, addressed and (optionally) with a drafted message. */
function EmailButton({ c, body, primary = false }: { c: Connection; body?: string; primary?: boolean }) {
  if (!c.person.email) return null;
  return (
    <a
      href={mailto(c, body)}
      className={`inline-flex min-h-11 items-center gap-2 self-start rounded-lg px-4 text-sm font-semibold ${
        primary ? "bg-husky text-white hover:bg-husky-deep" : "border border-field bg-white hover:border-ink"
      }`}
    >
      <MailIcon />
      Email {firstName(c.person.full_name)}
    </a>
  );
}

const DEMO_INBOX = "Demo profile: this address has no real inbox.";

/** "CS5100 ended. Catch up with Maya?" with a one-tap AI draft in the right tone. */
function NudgeCard({ n, c }: { n: Nudge; c: Connection | undefined }) {
  const [state, setState] = useState<{ kind: "idle" | "loading" | "error"; text?: string } | { kind: "ok"; text: string }>({ kind: "idle" });
  const [copied, setCopied] = useState(false);

  async function draft() {
    setState({ kind: "loading" });
    try {
      const r = await api<Icebreaker>(`/courses/${n.course_id}/matches/${n.user_id}/icebreaker`, { method: "POST" });
      setState(r.status === "ok" && r.message ? { kind: "ok", text: r.message } : { kind: "error", text: "We couldn't draft one that passed our safety check. Try again." });
    } catch (e) {
      setState({ kind: "error", text: (e as Error).message });
    }
  }

  return (
    <li className="hero-in flex flex-col gap-4 rounded-2xl border border-line bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {c ? <PersonHead c={c} size="sm" /> : <span />}
        <span className="rounded-full bg-[#fdf3dc] px-3 py-1 text-xs font-semibold text-[#6b5410]">
          {n.kind === "catch_up" ? "Semester ended" : "New shared course"}
        </span>
      </div>
      <p className="font-display text-lg font-semibold leading-snug">{n.text}</p>
      {state.kind === "idle" && (
        <button onClick={draft} className="inline-flex min-h-11 items-center self-start rounded-lg bg-husky px-4 text-sm font-semibold text-white hover:bg-husky-deep">
          {n.kind === "catch_up" ? "Draft a catch-up" : "Draft a hello"}
        </button>
      )}
      {state.kind === "loading" && <p role="status" className="flex items-center gap-2 text-sm text-husky-deep"><PawLoader /> Drafting…</p>}
      {state.kind === "error" && (
        <div className="flex flex-wrap items-center gap-3 text-sm text-[#4a3c0b]">
          <span>{state.text}</span>
          <button onClick={draft} className="inline-flex min-h-11 items-center rounded-lg border border-field bg-white px-4 font-semibold">Try again</button>
        </div>
      )}
      {state.kind === "ok" && (
        <div className="flex flex-col gap-3 rounded-xl bg-cream p-4">
          <p className="whitespace-pre-wrap text-[15px] leading-relaxed">{state.text}</p>
          <div className="flex flex-wrap gap-2.5">
            {c && <EmailButton c={c} body={state.text} primary />}
            <button
              onClick={async () => { try { await navigator.clipboard.writeText(state.text); setCopied(true); } catch {} }}
              className="inline-flex min-h-11 items-center rounded-lg border border-field bg-white px-4 text-sm font-semibold"
            >
              {copied ? "Copied" : "Copy"}
            </button>
            <button onClick={draft} className="inline-flex min-h-11 items-center rounded-lg px-3 text-sm font-semibold text-muted hover:text-ink">Regenerate</button>
          </div>
          <p className="text-xs text-muted">
            Email opens your mail app with this message filled in.{c?.person.is_demo ? ` ${DEMO_INBOX}` : ""}
          </p>
        </div>
      )}
    </li>
  );
}

export default function PackPage() {
  const session = useRequireSession();
  const [pack, setPack] = useState<Pack | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Pack>("/connections").then(setPack).catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    if (session) load();
  }, [session, load]);

  async function answer(c: Connection, action: "accept" | "decline") {
    setBusy(c.id);
    setError(null);
    try {
      await api(`/connections/${c.id}/${action}`, { method: "POST" });
      window.dispatchEvent(new Event(PACK_UPDATED));
      load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  if (!session) return null;

  const byCourse = new Map<string, Connection[]>();
  for (const c of pack?.connected ?? []) byCourse.set(c.course.id, [...(byCourse.get(c.course.id) ?? []), c]);
  const empty = pack && !pack.incoming.length && !pack.connected.length && !pack.outgoing.length;

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-10 px-4 pb-16 pt-10 sm:px-6">
      <header className="flex flex-col gap-2">
        <h1 className="font-display text-3xl font-bold tracking-tight sm:text-[38px]">Your pack</h1>
        <p className="max-w-2xl text-muted">
          Classmates you&apos;ve connected with, across every course and semester. Contact details are shared only when you both say yes.
        </p>
      </header>

      {error && <p role="alert" className="rounded-xl border border-[#ead9a6] bg-[#fdf6e3] p-4 text-sm text-[#4a3c0b]">{error}</p>}
      {!pack && !error && <p role="status" className="flex items-center gap-2 text-sm text-muted"><PawLoader /> Gathering your pack…</p>}

      {empty && (
        <div className="flex flex-col items-center gap-3 rounded-[22px] border border-line bg-white px-6 py-12 text-center">
          <PawIcon className="h-12 w-12 fill-[#e3b5bd]" />
          <p className="text-lg font-semibold">Your pack is empty, for now.</p>
          <p className="max-w-md text-sm text-muted">Open a course, find a classmate you&apos;d click with, and send them your intro.</p>
          <Link href="/courses" className="mt-1 inline-flex min-h-11 items-center rounded-lg bg-husky px-5 text-sm font-semibold text-white">Find classmates</Link>
        </div>
      )}

      {pack && pack.nudges.length > 0 && (
        <section className="flex flex-col gap-4">
          <h2 className="font-display text-xl font-semibold">Moments to reconnect</h2>
          <ul className="grid gap-4 md:grid-cols-2">
            {pack.nudges.map((n) => (
              <NudgeCard key={`${n.kind}-${n.connection_id}-${n.course_id}`} n={n}
                c={pack.connected.find((c) => c.id === n.connection_id)} />
            ))}
          </ul>
        </section>
      )}

      {pack && pack.incoming.length > 0 && (
        <section className="flex flex-col gap-4">
          <h2 className="font-display text-xl font-semibold">Wants to connect <span className="text-husky">· {pack.incoming.length}</span></h2>
          <ul className="flex flex-col gap-4">
            {pack.incoming.map((c) => (
              <li key={c.id} className="hero-in flex flex-col gap-4 rounded-2xl border border-line bg-white p-5 sm:p-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <PersonHead c={c} />
                  <span className="text-sm text-muted">From {c.course.code}</span>
                </div>
                {c.message && <p className="whitespace-pre-wrap rounded-xl bg-cream px-4 py-3 text-[15px] leading-relaxed">&ldquo;{c.message}&rdquo;</p>}
                <Shared items={c.shared} />
                <div className="flex flex-wrap gap-2.5">
                  <button onClick={() => answer(c, "accept")} disabled={busy === c.id}
                    className="inline-flex min-h-11 items-center rounded-lg bg-husky px-5 text-sm font-semibold text-white hover:bg-husky-deep disabled:opacity-50">
                    Accept and share contact
                  </button>
                  <button onClick={() => answer(c, "decline")} disabled={busy === c.id}
                    className="inline-flex min-h-11 items-center rounded-lg border border-field bg-white px-4 text-sm font-semibold disabled:opacity-50">
                    Not now
                  </button>
                </div>
                <p className="text-xs text-muted">If you choose Not now, {firstName(c.person.full_name)} isn&apos;t told.</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {pack && pack.connected.length > 0 && (
        <section className="flex flex-col gap-5">
          <h2 className="font-display text-xl font-semibold">Your pack <span className="text-muted">· {pack.connected.length}</span></h2>
          {[...byCourse.values()].map((list) => {
            const course = list[0].course;
            return (
              <div key={course.id} className="flex flex-col gap-3">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="rounded-full bg-blush px-2.5 py-1 font-display text-sm font-bold text-husky-deep">{course.code}</span>
                  <span className="text-sm text-muted">{course.title}</span>
                  {course.my_membership && (
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${course.my_membership === "alumni" ? "bg-ink text-white" : "bg-[#e9f5ee] text-[#1f5a3a]"}`}>
                      {course.my_membership === "alumni" ? "Alumni group" : "This semester"}
                    </span>
                  )}
                </div>
                <ul className="grid gap-3 md:grid-cols-2">
                  {list.map((c) => (
                    <li key={c.id} className="flex flex-col gap-3 rounded-2xl border border-line bg-white p-5">
                      <PersonHead c={c} />
                      <Shared items={c.shared} />
                      {c.also_in.length > 0 && <p className="text-sm text-muted">Also in {c.also_in.join(", ")} with you</p>}
                      <EmailButton c={c} />
                      {c.person.is_demo && <p className="text-xs text-muted">{DEMO_INBOX}</p>}
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </section>
      )}

      {pack && pack.outgoing.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="font-display text-xl font-semibold">Waiting to hear back</h2>
          <ul className="flex flex-col divide-y divide-sand overflow-hidden rounded-2xl border border-line bg-white">
            {pack.outgoing.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <PersonHead c={c} size="sm" />
                <span className="text-sm text-muted">Sent from {c.course.code}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
