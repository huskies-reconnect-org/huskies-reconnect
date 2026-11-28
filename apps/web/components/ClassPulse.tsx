"use client";

import { useEffect, useState } from "react";
import { api, type Pulse } from "@/lib/api";

/** What the class is into and looking for. Anonymized: themes need 2+ students. */
export function ClassPulse({ courseId, code, alumni }: { courseId: string; code: string; alumni: boolean }) {
  const [pulse, setPulse] = useState<Pulse | null>(null);

  useEffect(() => {
    setPulse(null);
    api<Pulse>(`/courses/${courseId}/pulse`).then(setPulse).catch(() => setPulse(null));
  }, [courseId, alumni]);

  if (!pulse || (!pulse.interests.length && !pulse.goals.length)) return null;
  const max = Math.max(1, ...pulse.interests.map((t) => t.count), ...pulse.goals.map((t) => t.count));

  const bars = (items: Pulse["interests"], tone: string) => (
    <ul className="flex flex-col gap-2.5">
      {items.slice(0, 5).map((t) => (
        <li key={t.label} className="flex flex-col gap-1">
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <span className="font-medium">{t.label}</span>
            <span className="tabular-nums text-muted">{t.count}</span>
          </div>
          <span className="h-2 overflow-hidden rounded-full bg-sand">
            <span className={`pulse-bar block h-full rounded-full ${tone}`} style={{ width: `${(t.count / max) * 100}%` }} />
          </span>
        </li>
      ))}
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
          <div className="flex flex-col gap-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted">The class is into</span>
            {bars(pulse.interests, "bg-husky")}
          </div>
        )}
        {pulse.goals.length > 0 && (
          <div className="flex flex-col gap-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted">Looking for</span>
            {bars(pulse.goals.map((g) => ({ ...g, label: g.label.charAt(0).toUpperCase() + g.label.slice(1) })), "bg-ink")}
          </div>
        )}
      </div>
      <p className="text-xs text-muted">Anonymous: a theme shows only when at least 2 classmates share it.</p>
    </section>
  );
}
