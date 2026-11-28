"use client";

import { useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import { api, PACK_UPDATED, type Connection, type Course, type Helper, type Icebreaker } from "@/lib/api";
import { Avatar } from "@/components/Avatar";
import { useTypedText } from "@/components/MatchCard";
import { PawIcon, PawLoader } from "@/components/PawLogo";

const primary = "inline-flex min-h-11 items-center gap-2 rounded-lg bg-husky px-4 text-sm font-semibold text-white hover:bg-husky-deep disabled:opacity-50";
const secondary = "inline-flex min-h-11 items-center gap-2 rounded-lg border border-field bg-white px-4 text-sm font-semibold text-ink disabled:opacity-50";

function Cap({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={`${className} fill-none stroke-current stroke-2`}>
      <path d="M22 10L12 5 2 10l10 5 10-5z" strokeLinejoin="round" />
      <path d="M6 12v5c3 2 9 2 12 0v-5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

type Draft =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "ok"; message: string }
  | { kind: "blocked" }
  | { kind: "error"; message: string };

function HelperCard({ courseId, code, helper: h }: { courseId: string; code: string; helper: Helper }) {
  const [draft, setDraft] = useState<Draft>({ kind: "idle" });
  const [edited, setEdited] = useState<string | null>(null);
  const [link, setLink] = useState({ state: h.connection, id: h.connection_id });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const first = (h.full_name ?? "").split(" ")[0] || "them";

  const typed = useTypedText(draft.kind === "ok" ? draft.message : null);
  const message = edited ?? typed.text;
  const ready = draft.kind === "ok" && !(typed.typing && edited === null);

  const box = useRef<HTMLTextAreaElement>(null);
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight + 2}px`;
  }, [message, draft.kind]);

  async function draftQuestion() {
    setDraft({ kind: "loading" });
    setEdited(null);
    setError(null);
    try {
      const r = await api<Icebreaker>(`/courses/${courseId}/been-there/${h.user_id}/draft`, { method: "POST" });
      setDraft(r.status === "ok" && r.message ? { kind: "ok", message: r.message } : { kind: "blocked" });
    } catch (e) {
      setDraft({ kind: "error", message: (e as Error).message });
    }
  }

  async function send() {
    setBusy(true);
    setError(null);
    try {
      const c = await api<Connection>(`/courses/${courseId}/been-there/${h.user_id}/ask`, {
        method: "POST", body: JSON.stringify({ message: message.trim() }),
      });
      setLink({ state: c.status === "connected" ? "connected" : c.direction === "outgoing" ? "pending_out" : "pending_in", id: c.id });
      setDraft({ kind: "idle" });
      window.dispatchEvent(new Event(PACK_UPDATED));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function accept() {
    if (!link.id) return;
    setBusy(true);
    try {
      await api<Connection>(`/connections/${link.id}/accept`, { method: "POST" });
      setLink({ ...link, state: "connected" });
      window.dispatchEvent(new Event(PACK_UPDATED));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="flex flex-col gap-4 rounded-2xl border border-line bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-center gap-4">
        <Avatar id={h.user_id} name={h.full_name} color={h.avatar_color} badge={h.avatar_badge} />
        <div className="flex min-w-[11rem] flex-1 flex-col gap-0.5">
          <p className="flex flex-wrap items-center gap-2 text-lg font-semibold">
            {h.full_name ?? "A Husky"}
            {h.is_demo && (
              <span className="rounded-md bg-sand px-1.5 py-0.5 text-xs font-normal text-muted" title="Fictional student seeded for the demo">
                Demo profile
              </span>
            )}
          </p>
          <p className="text-sm text-muted">{[h.major, h.grad_year && `Class of ${h.grad_year}`].filter(Boolean).join(" · ")}</p>
        </div>
        <span className="flex items-center gap-1.5 rounded-full bg-ink px-3 py-1.5 text-[13px] font-semibold text-white">
          <Cap className="h-3.5 w-3.5" />
          Took {code} · {h.took}
        </span>
      </div>

      {h.help_note && (
        <div className="flex flex-col gap-1 rounded-xl bg-cream px-4 py-3">
          <span className="text-xs font-semibold uppercase tracking-wider text-muted">Ask me about</span>
          <p className="font-display text-lg font-semibold leading-snug">{h.help_note}</p>
        </div>
      )}

      {h.shared.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label="What you have in common">
          {h.shared.map((reason) => (
            <li key={reason} className="flex items-center gap-1.5 rounded-full bg-blush px-3 py-1.5 text-sm font-medium text-husky-ink">
              <svg viewBox="0 0 24 24" aria-hidden="true" className="h-3.5 w-3.5 fill-none stroke-current stroke-[2.6]"><path d="M5 12.5l4.5 4.5L19 7.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
              {reason}
            </li>
          ))}
        </ul>
      )}

      {link.state === "none" && draft.kind === "idle" && (
        <div className="flex flex-wrap items-center gap-2.5">
          <button onClick={draftQuestion} className={primary}>
            <Cap />
            Ask {first} about {code}
          </button>
        </div>
      )}

      {draft.kind === "loading" && (
        <p className="flex items-center gap-2 text-sm font-medium text-husky-deep" role="status">
          <PawLoader /> Drafting a question…
        </p>
      )}

      {draft.kind === "ok" && link.state === "none" && (
        <div className="flex flex-col gap-3 rounded-xl border border-line bg-cream p-4">
          <label className="flex flex-col gap-2 text-sm font-semibold">
            Your question to {first}
            <textarea
              ref={box}
              rows={3}
              value={message}
              readOnly={typed.typing && edited === null}
              onChange={(e) => setEdited(e.target.value)}
              className="resize-none overflow-hidden rounded-lg border border-field bg-white px-3.5 py-3 text-[15px] font-normal leading-relaxed text-ink"
            />
          </label>
          <div className="flex flex-wrap items-center gap-2.5">
            <button onClick={send} disabled={!ready || busy || !message.trim()} className={primary}>
              <svg viewBox="0 0 24 24" aria-hidden="true" className="h-4 w-4 fill-none stroke-current stroke-2"><path d="M4 12 20 4l-5 16-3.5-6.5z" strokeLinejoin="round" /></svg>
              {busy ? "Sending…" : "Send question"}
            </button>
            <button onClick={draftQuestion} className={secondary}>Regenerate</button>
          </div>
          <p className="text-xs text-muted">
            AI-drafted and safety-checked; edit it to sound like you. {first} sees your question and profile. Contact details are shared only if {first} accepts.
          </p>
        </div>
      )}

      {link.state === "pending_out" && (
        <span className="inline-flex min-h-11 items-center gap-2 self-start rounded-lg bg-sand px-4 text-sm font-semibold text-muted">
          <svg viewBox="0 0 24 24" aria-hidden="true" className="h-4 w-4 fill-none stroke-current stroke-2"><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" strokeLinecap="round" /></svg>
          Question sent
        </span>
      )}
      {link.state === "pending_in" && (
        <button onClick={accept} disabled={busy} className="inline-flex min-h-11 items-center self-start rounded-lg bg-ink px-4 text-sm font-semibold text-white disabled:opacity-50">
          {busy ? "Accepting…" : `${first} wants to connect · Accept`}
        </button>
      )}
      {link.state === "connected" && (
        <Link href="/pack" className="inline-flex min-h-11 items-center gap-2 self-start rounded-lg bg-[#e9f5ee] px-4 text-sm font-semibold text-[#1f5a3a]">
          <svg viewBox="0 0 24 24" aria-hidden="true" className="h-4 w-4 fill-none stroke-current stroke-[2.4]"><path d="M5 12.5l4.5 4.5L19 7.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
          {first} said yes{h.is_demo ? " (demo: accepted automatically)" : ". Reply by email from your pack"}
        </Link>
      )}

      {draft.kind === "blocked" && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-cream p-4 text-sm text-[#3f3a36]">
          <span>We couldn&apos;t draft a question that passed our safety check.</span>
          <button onClick={draftQuestion} className={secondary}>Try again</button>
        </div>
      )}
      {draft.kind === "error" && (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded-xl border border-[#ead9a6] bg-[#fdf6e3] p-4 text-sm text-[#4a3c0b]">
          <span>{draft.message}</span>
          <button onClick={draftQuestion} className="inline-flex min-h-11 items-center rounded-lg border border-[#ead9a6] bg-white px-4 font-semibold">Retry</button>
        </div>
      )}
      {error && <p role="alert" className="rounded-xl border border-[#ead9a6] bg-[#fdf6e3] px-4 py-3 text-sm text-[#4a3c0b]">{error}</p>}
    </li>
  );
}

/** Students who took this course before and offered to help. Shown to current students. */
export function BeenThereList({ courseId, code, helpers }: { courseId: string; code: string; helpers: Helper[] | null }) {
  if (helpers === null) {
    return <p role="status" className="flex items-center gap-2 text-sm text-muted"><PawLoader /> Finding Huskies who&apos;ve been there…</p>;
  }
  return (
    <section className="flex flex-col gap-4" aria-labelledby="been-there-title">
      <div className="flex flex-col gap-1">
        <h2 id="been-there-title" className="font-display text-xl font-semibold">Huskies who&apos;ve taken {code}</h2>
        <p className="text-sm text-muted">
          They took {code} in an earlier semester and offered to help this class. Ask about the projects, the workload or what helped most.
        </p>
      </div>
      {helpers.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-2xl border border-line bg-white px-6 py-10 text-center">
          <PawIcon className="h-10 w-10 fill-[#e3b5bd]" />
          <p className="max-w-md text-sm leading-relaxed text-muted">
            Nobody has offered help for {code} yet. When this semester ends, you can be the first: the next class will find you here.
          </p>
        </div>
      ) : (
        <ul className="flex flex-col gap-4">
          {helpers.map((h) => <HelperCard key={h.user_id} courseId={courseId} code={code} helper={h} />)}
        </ul>
      )}
    </section>
  );
}

/** For a course you've finished: offer to help the next class (opt-in, with a short note). */
export function HelpOffer({ course, onChange }: { course: Course; onChange: (c: Course) => void }) {
  const [note, setNote] = useState(course.help_note ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(open: boolean) {
    setBusy(true);
    setError(null);
    try {
      const c = await api<Course>(`/courses/${course.id}/help`, {
        method: "PUT", body: JSON.stringify({ open_to_help: open, help_note: open ? note.trim() || null : null }),
      });
      if (!open) setNote("");
      onChange(c);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (course.open_to_help) {
    return (
      <section className="hero-in flex flex-col gap-3 rounded-[22px] border border-[#cfe6d8] bg-[#f2faf5] p-5 sm:p-6">
        <div className="flex flex-wrap items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-[#1f6b3a] text-white"><Cap className="h-5 w-5" /></span>
          <div className="flex flex-1 flex-col">
            <h2 className="font-display text-lg font-semibold text-[#1f5a3a]">You&apos;re helping the next {course.code} class</h2>
            <p className="text-sm text-[#2f5a44]">
              Students taking {course.code} next will find you under <strong>Been there</strong>. You decide whom to accept.
            </p>
          </div>
        </div>
        {course.help_note && (
          <p className="rounded-xl bg-white px-4 py-3 text-sm"><span className="font-semibold">Ask me about:</span> {course.help_note}</p>
        )}
        <button onClick={() => save(false)} disabled={busy} className="inline-flex min-h-11 items-center self-start text-sm font-semibold text-[#1f5a3a] underline disabled:opacity-50">
          {busy ? "Saving…" : "Stop offering help"}
        </button>
        {error && <p role="alert" className="text-sm text-[#4a3c0b]">{error}</p>}
      </section>
    );
  }

  return (
    <section className="hero-in flex flex-col gap-4 rounded-[22px] border border-line bg-white p-5 sm:p-6">
      <div className="flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-blush text-husky-deep"><Cap className="h-5 w-5" /></span>
        <div className="flex flex-col gap-1">
          <h2 className="font-display text-xl font-semibold">Help the next {course.code} class?</h2>
          <p className="text-sm leading-relaxed text-muted">
            Next semester&apos;s {course.code} students will see you under <strong className="text-ink">Been there</strong> and can send you a question.
            You choose whom to accept; your email is shared only if you do.
          </p>
        </div>
      </div>
      <label className="flex flex-col gap-2 text-sm font-semibold">
        <span>What can you help with? <span className="font-normal text-muted">(optional)</span></span>
        <input
          value={note}
          onChange={(e) => setNote(e.target.value)}
          maxLength={200}
          placeholder="e.g. the projects, prepping for the midterm, choosing electives"
          className="min-h-11 rounded-lg border border-field bg-white px-3.5 text-[15px] font-normal"
        />
      </label>
      <button onClick={() => save(true)} disabled={busy} className={`${primary} self-start`}>
        <Cap />
        {busy ? "Saving…" : "Yes, I'll help"}
      </button>
      {error && <p role="alert" className="rounded-xl border border-[#ead9a6] bg-[#fdf6e3] px-4 py-3 text-sm text-[#4a3c0b]">{error}</p>}
    </section>
  );
}
