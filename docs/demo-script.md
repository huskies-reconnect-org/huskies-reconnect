# Demo script: NU Launch Labs showcase, Dec 5

About **6 minutes** of clicking and talking. For a 2-minute slot, skip steps 3, 4 and 8.
Live site: https://huskies-reconnect.vercel.app

## Before you present (T-10 min)

1. Run the go / no-go check. It wakes the Render API (free tier sleeps after ~15 idle minutes):
   ```bash
   cd apps/api && source .venv/bin/activate
   python scripts/predemo_check.py --presenter <your NU email>
   ```
   Fix anything marked FAIL (each line says how), then rerun until it says **GO**.
2. **Sign in ahead of time** in the browser you'll present from. Don't depend on a login email arriving on stage.
3. Open two tabs: **Home** (signed in) and **/login** (to show the NU-only rule).
4. Your profile should already mention specific AI/ML interests, and you should already be in **CS5100**, so matches appear (the check verifies both).
5. Check **Impact → Simulated cohort** loads (seeded once with `python scripts/seed_sim.py --yes`; no AI calls). Write the **Live pilot** numbers into slide 6 of the deck on Dec 4.
6. Budget: Gemini's free tier allows **15 AI calls per minute for the whole app**. Plan on 4–5 drafts total (Draft intro, Ask Rohan, Draft a catch-up), and don't spam Regenerate. Connecting, Pack, pulse and Impact use no AI.

## Showcase version (4 minutes, matches slide 5 of the deck)

For the Launch Lab slot: 10 minutes total, about 4 for the demo. Start already signed in, on Home.

| # | Click | Say |
|---|---|---|
| 01 | **Courses** → CS5100 → tap **Research** on the pulse → **Draft intro** on Maya → **Send to Maya** | "One tap shows who's behind each theme. Every match says why, and every AI draft passes three safety checks. Maya is a demo student, so she accepts instantly; real students choose." |
| 02 | **Been there** tab → **Ask Rohan about CS5100** → **Send question** | "Every semester, students start a course knowing nobody who's taken it. These Huskies took it last spring and offered to help." |
| 03 | **Pack** → "CS5200 has ended. Catch up with Jordan?" → **Draft a catch-up** → **Email Jordan** | "The class ended; the connection didn't." (the moment that shows it works) |
| 04 | Back to CS5100 → **Simulate semester end** → type "the search project" → **Yes, I'll help** | "Next spring, I'm the one under Been there. Every semester adds helpers for the next one." |

If asked about numbers: **Impact** (link on Home) → **Live pilot** shows real students only; **Simulated cohort** is labeled test data (160 fictional students), never presented as usage.

## The full flow (6 minutes, for longer slots)

| # | Click | Say (short version) |
|---|---|---|
| 1 | *(no click)* | "Canvas shows you exactly who's in your class. When the semester ends, that's gone. Huskies Reconnect keeps those connections, and brings them back when they matter." |
| 2 | **/login tab**: type a `@gmail.com` address → Get my code | "Only Northeastern students get in. This is checked on the server too, by a Supabase signup hook, not just here." Switch to the signed-in tab. |
| 3 | **Edit profile** | "You describe your interests and goals. We turn that into an embedding with Gemini, a vector that captures meaning, so 'NLP' and 'language models' land close together." |
| 4 | **Your courses** (or search "5100") → **CS5100 → See classmates**. Tap **Research** on the **CS5100 pulse** card | "Here's what the class is into and looking for, and one tap shows who: everyone in CS5100 who wants to do research. A theme only shows once at least two classmates share it." |
| 5 | Point at **Strong / Good / Possible**, **Why you match** and a **Demo profile** tag | "Classmates are ranked by how much you actually have in common, and every match says why: shared interests, shared goals. No black box. These are seeded demo students, and they're labeled honestly." |
| 6 | **Draft intro** on **Maya** → **Send to Maya** | "It drafts a short intro from what you share, and every draft passes three safety layers. Then you send it as a connection request. Nobody's email is shown until both people say yes, and a 'not now' is never shown to the sender." Maya is a demo student, so she accepts instantly. |
| 7 | Still on CS5100: the **Been there** tab → **Ask Rohan about CS5100** (third card) → **Send question** | "Every semester, students start a course knowing nobody who's taken it. These Huskies took CS5100 last spring and said they're happy to help. One tap drafts a specific question from what they offered to help with, and it goes through the same consent flow." |
| 8 | **Pack** in the header (red badge = 3 waiting) | "Your pack is everyone you've connected with, by course: Maya just joined it. That's the network that's supposed to survive finals. And look at the top: **'CS5200 has ended. Catch up with Jordan?'** That class finished, but the connection didn't." Click **Draft a catch-up** once to show the reconnecting tone. Then on **Aisha's** request (one of three waiting): **Accept and share contact**. "Consent both ways: Aisha only sees my email now." |
| 9 | Back to **CS5100** → **Simulate semester end** (dashed "Demo controls" box) → type "the search project" → **Yes, I'll help** | "And here's the loop. When my semester ends, CS5100 becomes my alumni group, and I'm asked to help the next class. Next spring, I'm the one under Been there. Every semester adds helpers for the one after it." |
| 10 | *(no click)* | "Match, connect with consent, ask someone who's been there, stay connected, reconnect at the right moment. Live on Vercel, Render, Supabase and Gemini." (If asked about traction or business model: **Impact** link on Home.) |

**Right after the demo:**
1. Press **Undo semester end** on **CS5100**; this also withdraws your "I'll help" offer. Never press it on CS5200: your pack's "catch up with Jordan" depends on CS5200 staying ended.
2. Reset your pack to its starting point, so Maya shows **Connect** again, Rohan shows **Ask** again and Aisha's request is waiting again:
   ```bash
   python scripts/reset_demo_connections.py --presenter <your NU email> --yes
   ```
   (`predemo_check.py` fails until the pack is back to its starting point.)

**Your starting pack** (all demo students, labeled "Demo profile"): Jordan and Priya from CS5200 (ended), Daniel and Ethan from CS5100, and requests from Aisha, Sofia and Lucas waiting for you. Defined in `apps/api/app/demo_pack.py`. The **Impact** page never counts demo students, so its numbers are real students only.

## If something goes wrong

| What you see | Do this |
|---|---|
| Pages load but data spins for ~50 s | Render was asleep. Say "free-tier server waking up" and keep talking; it recovers. (The pre-check prevents this if it ran within 15 minutes.) |
| "The AI is busy right now. Try again in N seconds." | That's the rate limit working as designed. Say so ("we hit Gemini's free-tier limit, and the app tells you exactly when to retry"), then move on to step 7 or retry after the wait. |
| "We couldn't draft an intro that passed our safety check" | Click **Try again** once. This is the safety layer refusing a draft, which is itself worth pointing out. |
| No classmates under CS5100 | Your profile is too vague or you're not in the course. Edit the profile with specific interests (NLP, LLMs, robotics…) and save. |
| Signed out unexpectedly | Use the pre-opened signed-in browser profile; don't wait for an email on stage. |
| Pressed **Leave CS5100** by accident | Go to **Courses** and press **Join** on CS5100. Your profile is unchanged, so the same matches come back. |
| Vercel itself is down | Run locally (`npm run dev` in `apps/web`, `uvicorn` in `apps/api`) at http://localhost:3000. |

## Likely questions

- **How is matching done?** Gemini embeddings of interests and goals (768 dimensions) in Postgres with pgvector, cosine similarity within the course, and a relevance bar of 0.82.
- **What stops spam or abuse?** NU-only sign-in, a per-user limit of 10 AI drafts per 10 minutes, safety checks on every draft, and the student copies and sends the message themselves; nothing is sent automatically.
- **Is my data shared?** Classmates see your name, major, interests and goals. Your email is shown only to someone you've both agreed to connect with.
- **What's Been there?** Students who finished a course opt in to help the next class, with a short "ask me about" note. Later students see them on the course page and ask through the same consent-based request. It grows by itself: every semester's alumni become the next semester's helpers.
- **Are the Impact numbers real?** Yes: real signed-up students only. Demo profiles and anything they touch are excluded.
- **What happens at semester end?** The course becomes an alumni group; former classmates still see each other and intros switch to reconnecting. (A scheduler would do this automatically; the demo uses a button.)
