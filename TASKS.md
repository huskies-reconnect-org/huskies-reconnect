# Huskies Reconnect: Task Board 🐾

Solo build. **Demo: Dec 5, 2026.**

Goal: one working flow on the deployed site: **sign in → join course → see a match → get an icebreaker.**
Simplified or preloaded pieces are fine where they don't weaken that flow. Progress log: [`PROGRESS.md`](PROGRESS.md).

## To-do (in order)

1. [x] **Ship the foundation**
   - [x] Email sending via Resend from `login@huskiesreconnect.app` (custom domain verified)
   - [x] Frontend deployed to Vercel: https://huskies-reconnect.vercel.app
   - [x] Render env vars confirmed (`/health/ready` returns ok)
   - [x] PR #7 merged into `main`
2. [x] **Course join:** list + join endpoints, one page with Join buttons, preloaded course list
3. [x] **Profile + embeddings:** form (major, interests, goals), embedding via Gemini API stored in pgvector
4. [x] **Matching page:** pgvector similarity among classmates in the same course
5. [x] **Demo classmates:** ~8 seeded students with realistic profiles (`is_demo` flag)
6. [x] **Icebreaker:** "Draft intro" button → Gemini → safety check → shown on screen
7. [x] **Stretch, only if time allows:** "Simulate semester end" button (course becomes an alumni group)
8. [ ] **Rehearsal:** full pass on the deployed site, bug fixes, demo script
9. [x] **UI polish: Helly's UI set (#25–#30).** Chosen over the port of Shaad's components (PR #24, closed unmerged; branch kept for reference). PR #2 stays open; it isn't merged as is.
   - [x] #25 design tokens, fonts, nav bar (merged Nov 25)
   - [x] #26 match card with editable intro (merged Nov 26)
   - [x] #27 course page and alumni banner (merged Nov 26)
   - [x] #28 courses list (merged Nov 26)
   - [x] #29 login and code screens (merged Nov 26)
   - [x] #30 home page (merged Nov 26)
   - [x] Tap targets to 44px for the phone demo (Helly's follow-up commits)
   - [ ] Rerun `predemo_check.py` against the new login page
10. [x] **Small additions (cutoff Nov 28):** Leave course (API #33, button #34), red header and simple footer (#35), login-page motif (#36)
11. [x] **Match the reference designs** (login, code screen, profile with avatar color and badge, paw motion): #38, #39. Footer and red header from #35 removed; motif from #36 replaced by the animated illustration.
12. [x] **Connect loop** (#44): why you match, consent-based connection requests, Your Pack with reconnect nudges, class pulse, admin Impact. Live Nov 28.
13. [x] **Demo starting pack + real-only Impact:** presenter's pack pre-filled with demo students (Jordan/Priya from CS5200, Daniel/Ethan from CS5100, Aisha's request waiting); Impact excludes demo students everywhere; catch-up nudges sort first.
   - [x] Poornima approved → #46 merged, starting pack seeded on production (Nov 28)
   - [ ] Pilot week: Poornima invites 15–25 real NU classmates to sign up before Dec 5 (real Impact numbers)
14. [x] **Been there** (#48): students who finished a course opt in to help the next class; current students see them in a "Been there" tab on the course page and ask via an AI-drafted question sent as a consent request. Not in the Pack page (Poornima: keep Pack uncluttered).
   - [x] Poornima approved → migration applied, #48 merged, demo students re-seeded (11), pack reset (Nov 28)
15. [x] **Review fixes (#50, live Nov 28):** centered header links, course search, Been there switch above the pulse, tap a pulse theme to see who, catch-up drafts for connected pairs below the match bar, 3 waiting requests in the starting pack

## Deliberately out of scope for Dec 5
- LangGraph pipeline orchestration and LangSmith tracing
- Real resurfacing scheduler (#7 simulates it)
- Match feedback tracking (accepted / ignored)
- Course search
- Responsive design and visual polish beyond "clean and usable"

## How work lands
- Small PRs, merged into `main` quickly; `main` is always deployable and is what Vercel and Render deploy.
- Every completed item gets a dated entry in `PROGRESS.md`.
