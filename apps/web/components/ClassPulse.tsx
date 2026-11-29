"use client";

import { useEffect, useState } from "react";
import { api, type Pulse, type PulsePerson } from "@/lib/api";
import { Avatar } from "@/components/Avatar";
import { PawLoader } from "@/components/PawLogo";

type Kind = "interests" | "goals";
type Open = { kind: Kind; label: string; people: PulsePerson[] | null; error?: string };

function People({ open }: { open: Open }) {
  if (open.error) return <p role="alert" className="text-sm text-[#4a3c0b]">{open.error}</p>;
  if (!open.people) return <p role="status" className="flex items-center gap-2 text-sm text-muted"><PawLoader /> Loading…</p>;
  return (
    <ul className="flex flex-col divide-y divide-sand rounded-xl border border-line bg-cream">
      {open.people.map((p) => (
        <li key={p.user_id} className="flex items-center gap-3 px-3 py-2.5">
          <Avatar id={p.user_id} name={p.full_name} color={p.avatar_color} size="sm" />
          <div className="flex min-w-0 flex-1 flex-col">
            <span className="flex flex-wrap items-center gap-1.5 text-sm font-semibold">
              {p.is_me ? "You" : p.full_name ?? "Classmate"}
              {p.is_demo && <span className="rounded bg-sand px-1 text-[11px] font-normal text-muted">Demo profile</span>}
            </span>
            {p.major && <span className="truncate text-xs text-muted">{p.major}</span>}
          </div>
          {p.connection === "connected" && (
            <span className="shrink-0 rounded-full bg-[#e9f5ee] px-2 py-0.5 text-xs font-semibold text-[#1f5a3a]">In your pack</span>
          )}
          {p.connection === "pending" && (
            <span className="shrink-0 rounded-full bg-sand px-2 py-0.5 text-xs font-semibold text-muted">Request pending</span>
          )}
        </li>
      ))}
    </ul>
  );
}

/** What the class is into and looking for. Tap a theme to see who's behind it (themes need 2+ students). */
export function ClassPulse({ courseId, code, alumni }: { courseId: string; code: string; alumni: boolean }) {
  const [pulse, setPulse] = useState<Pulse | null>(null);
  const [open, setOpen] = useState<Open | null>(null);

  useEffect(() => {
    setPulse(null);
    setOpen(null);
    api<Pulse>(`/courses/${courseId}/pulse`).then(setPulse).catch(() => setPulse(null));
  }, [courseId, alumni]);

  if (!pulse || (!pulse.interests.length && !pulse.goals.length)) return null;
  const max = Math.max(1, ...pulse.interests.map((t) => t.count), ...pulse.goals.map((t) => t.count));

  async function toggle(kind: Kind, label: string) {
    if (open?.kind === kind && open.label === label) return setOpen(null);
    setOpen({ kind, label, people: null });
    try {
      const people = await api<PulsePerson[]>(
        `/courses/${courseId}/pulse/people?kind=${kind}&label=${encodeURIComponent(label)}`);
      setOpen((o) => (o?.kind === kind && o.label === label ? { ...o, people } : o));
    } catch (e) {
      setOpen((o) => (o?.kind === kind && o.label === label ? { ...o, error: (e as Error).message } : o));
    }
  }

  const display = (kind: Kind, label: string) =>
    kind === "goals" ? label.charAt(0).toUpperCase() + label.slice(1) : label;

  const bars = (kind: Kind, items: Pulse["interests"], tone: string) => (
    <ul className="flex flex-col gap-1">
      {items.slice(0, 5).map((t) => {
        const isOpen = open?.kind === kind && open.label === t.label;
        return (
          <li key={t.label} className="flex flex-col gap-2">
            <button
              onClick={() => toggle(kind, t.label)}
              aria-expanded={isOpen}
              className={`-mx-2 flex min-h-11 flex-col justify-center gap-1 rounded-lg px-2 py-1.5 text-left transition-colors hover:bg-cream ${isOpen ? "bg-cream" : ""}`}
            >
              <span className="flex w-full items-baseline justify-between gap-3 text-sm">
                <span className="font-medium">{display(kind, t.label)}</span>
                <span className="flex items-center gap-1.5 tabular-nums text-muted">
                  {t.count}
                  <svg viewBox="0 0 24 24" aria-hidden="true" className={`h-3.5 w-3.5 fill-none stroke-current stroke-2 transition-transform ${isOpen ? "rotate-180" : ""}`}>
                    <path d="M6 9l6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </span>
              </span>
              <span className="h-2 w-full overflow-hidden rounded-full bg-sand">
                <span className={`pulse-bar block h-full rounded-full ${tone}`} style={{ width: `${(t.count / max) * 100}%` }} />
              </span>
              <span className="sr-only">{isOpen ? "Hide" : "Show"} who</span>
            </button>
            {isOpen && <People open={open} />}
          </li>
        );
      })}
    </ul>
  );

  return (
    <section className="hero-in flex flex-col gap-5 rounded-[22px] border border-line bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-display text-xl font-semibold">{code} pulse</h2>
        <p className="text-sm text-muted">
          {pulse.with_profiles} of {pulse.members} {alumni ? "alumni" : "classmates"} shared interests
          {pulse.connections > 0 && <> · <span className="font-semibold text-ink">{pulse.connections}</span> connections made here</>}
        </p>
      </div>
      <div className="grid gap-6 sm:grid-cols-2">
        {pulse.interests.length > 0 && (
          <div className="flex flex-col gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted">The class is into</span>
            {bars("interests", pulse.interests, "bg-husky")}
          </div>
        )}
        {pulse.goals.length > 0 && (
          <div className="flex flex-col gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted">Looking for</span>
            {bars("goals", pulse.goals, "bg-ink")}
          </div>
        )}
      </div>
      <p className="text-xs text-muted">Tap a theme to see who&apos;s in it. Themes show once at least 2 classmates share them.</p>
    </section>
  );
}
