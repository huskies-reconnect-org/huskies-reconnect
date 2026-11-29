"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import { api, PACK_UPDATED, type Me, type PackSummary } from "@/lib/api";
import { supabase } from "@/lib/supabase";
import { Avatar } from "@/components/Avatar";
import { Wordmark } from "@/components/PawLogo";

/** The profile page fires this after saving, so the avatar updates without a reload. */
export const PROFILE_UPDATED = "huskies:profile-updated";

function nameFromEmail(email: string | undefined): string {
  return (email ?? "").split("@")[0].split(/[._-]+/).filter(Boolean).join(" ");
}

const LINKS = [
  { href: "/", label: "Home" },
  { href: "/courses", label: "Courses" },
  { href: "/pack", label: "Pack" },
];

export function NavBar() {
  const pathname = usePathname();
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [me, setMe] = useState<Me | null>(null);
  const [incoming, setIncoming] = useState(0);
  const [open, setOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  // Read-only view of the session for the avatar; page-level guards still handle redirects.
  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const { data: sub } = supabase.auth.onAuthStateChange((_event, s) => setSession(s));
    return () => sub.subscription.unsubscribe();
  }, []);

  // Name and avatar look for the account button.
  const userId = session?.user.id;
  useEffect(() => {
    if (!userId) return setMe(null);
    api<Me>("/me").then(setMe).catch(() => {});
    const onUpdate = (e: Event) => setMe((e as CustomEvent<Me>).detail);
    window.addEventListener(PROFILE_UPDATED, onUpdate);
    return () => window.removeEventListener(PROFILE_UPDATED, onUpdate);
  }, [userId]);

  // Requests waiting for you, shown as a badge on Pack. Refreshed on navigation and on changes.
  useEffect(() => {
    if (!userId) return;
    const refresh = () => api<PackSummary>("/connections/summary").then((s) => setIncoming(s.incoming)).catch(() => {});
    refresh();
    window.addEventListener(PACK_UPDATED, refresh);
    return () => window.removeEventListener(PACK_UPDATED, refresh);
  }, [userId, pathname]);

  useEffect(() => setOpen(false), [pathname]);

  useEffect(() => {
    if (!open) return;
    function onClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setOpen(false);
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  async function signOut() {
    await supabase.auth.signOut();
    router.replace("/login");
  }

  if (pathname === "/login" || !session) return null;

  const email = session.user.email;

  return (
    <nav className="border-b border-line bg-white/90 backdrop-blur">
      {/* Phone: logo and avatar on top, links centered below. Wider: logo | links centered | avatar. */}
      <div className="grid w-full grid-cols-[1fr_auto] items-center gap-x-6 gap-y-1.5 px-4 py-3 sm:grid-cols-[1fr_auto_1fr] sm:px-6 lg:px-10">
        <Link href="/" className="group inline-flex min-h-11 items-center justify-self-start text-ink">
          <Wordmark />
        </Link>
        <div className="col-span-2 row-start-2 flex justify-center gap-1 sm:col-span-1 sm:col-start-2 sm:row-start-1">
          {LINKS.map((l) => {
            const active = l.href === "/" ? pathname === "/" : pathname.startsWith(l.href);
            return (
              <Link
                key={l.href}
                href={l.href}
                aria-current={active ? "page" : undefined}
                className={`inline-flex min-h-11 items-center rounded-lg px-3.5 text-[15px] ${
                  active ? "bg-sand font-semibold text-ink" : "font-medium text-muted hover:text-ink"
                }`}
              >
                {l.label}
                {l.href === "/pack" && incoming > 0 && (
                  <span className="ml-1.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-husky px-1.5 text-xs font-bold text-white">
                    {incoming}
                    <span className="sr-only"> new requests</span>
                  </span>
                )}
              </Link>
            );
          })}
        </div>
        <div className="relative col-start-2 row-start-1 justify-self-end sm:col-start-3" ref={menuRef}>
          <button
            onClick={() => setOpen((o) => !o)}
            aria-haspopup="menu"
            aria-expanded={open}
            aria-label="Account menu"
            className="flex rounded-full"
          >
            <Avatar id={session.user.id} name={me?.full_name || nameFromEmail(email)} color={me?.avatar_color} size="sm" />
          </button>
          {open && (
            <div
              role="menu"
              className="absolute right-0 top-[52px] z-20 flex w-60 flex-col rounded-2xl border border-line bg-white p-2 text-ink shadow-[0_12px_32px_rgba(26,26,26,0.12)]"
            >
              <p className="mb-1.5 truncate border-b border-sand px-3 pb-3 pt-2 text-sm text-muted">{email}</p>
              <Link role="menuitem" href="/profile" className="flex min-h-11 items-center rounded-lg px-3 text-[15px] hover:bg-sand">
                Edit profile
              </Link>
              <button
                role="menuitem"
                onClick={signOut}
                className="flex min-h-11 items-center rounded-lg px-3 text-left text-[15px] hover:bg-sand"
              >
                Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    </nav>
  );
}
