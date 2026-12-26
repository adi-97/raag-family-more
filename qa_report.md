# Raag — Senior QA Bug & Performance Audit Report

**Audit Date:** 2026-12-26  
**Scope:** Backend (`backend/app`), Web Companion & Family Hub (`web/`), Offline Voice/Rules Fallbacks, Auth/RBAC, Scheduler & Worker  
**Sarvam API Policy:** Strictly **0 external Sarvam API calls** executed (`SARVAM_AGENT=0` enforced across all test runs and verification).

---

## 1. Offline Automated Test Baseline

- **Command Executed:**
  ```powershell
  $env:SARVAM_AGENT="0"; $env:SARVAM_API_KEY=""; backend\.venv\Scripts\python.exe -m pytest backend\tests -q --durations=15
  ```
- **Result:** **526 passed, 0 failed, 1 warning** in **129.79s (2m 09s)**
- **Deprecation Warning Logged:**
  - `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead` (`fastapi/testclient.py:1`)
- **Top Slowest Test Bottlenecks (`0.60s – 1.02s` per test):**
  - `test_sim_voice.py::test_her_spoken_reply_is_heard_in_her_language` (`1.02s` setup)
  - `test_orders.py::test_open_approval_expires_after_an_hour` (`1.01s` setup)
  - `test_orders.py::test_happy_path_end_to_end` (`0.98s` call)
  - `test_users.py::test_claim_demo_family_invite_roles_and_rotate_elder_link` (`0.91s` call — multiple 210,000-round PBKDF2 hashes + full `create_app()` schema init per test fixture)

---

## 2. Summary Severity Matrix

| ID | Category | Severity | Title |
| :--- | :--- | :--- | :--- |
| **BUG-01** | Security / RBAC | **P0 (Critical)** | Unauthenticated RBAC bypass on `/v1/sim/*` & `/v1/clock` leaks PII and mutates claimed families |
| **BUG-02** | Security / RBAC | **P0 (Critical)** | `VIEWER` → `ADMIN` privilege escalation via exposed invite codes & elder `link_token` write bypass |
| **BUG-03** | Functional / Concurrency | **P0 (Critical)** | Answered in-app calls never time out in `ring_timeout()`, permanently deadlocking all future elder calls |
| **BUG-04** | Security / Privacy | **P1 (High)** | `DELETE /v1/auth/me` by family owner silently unclaims private family or leaves family permanently ownerless |
| **BUG-05** | Security / DoS | **P1 (High)** | Unbounded RAM leak (OOM DoS) in `guard.py` `Budget.calls` & unthrottled Sarvam simulator/postcard routes |
| **BUG-06** | Localization / UX | **P1 (High)** | Machine-translation hallucinations ("Curriculum Vitae" for game Resume, "Woman" for Tic-Tac-Toe X/O) & `` mojibake |
| **BUG-07** | Voice / Mobile UX | **P1 (High)** | Microphone recording hangs forever on suspended mobile `AudioContext` + audio pass-through risk in `talk.js` |
| **BUG-08** | Voice / Localization | **P1 (High)** | Missing native TTS voices for Tamil (`ta-IN`), Malayalam (`ml-IN`), and Odia (`od-IN`) — falls back to Kannada voice |
| **BUG-09** | Navigation / UI | **P1 (High)** | Conflicting landing tab (`activity` vs `home`) renders broken section sub-banner on `/family` |
| **BUG-10** | Concurrency / DB | **P2 (Medium)** | TOCTOU race conditions raise unhandled `IntegrityError` in `jobs.enqueue()` and allow dual owners in `claim_family()` |
| **BUG-11** | Rules NLP Fallback | **P2 (Medium)** | Offline `setup_talk.py` misparses `"paune 1 afternoon"` as `00:45`, truncates multi-word cities, and accepts `"25 pm"` |
| **BUG-12** | Frontend Memory Leak | **P2 (Medium)** | Duplicate `setInterval` & `visibilitychange` pollers and unrevoked Blob `ObjectURL`s in `ring.js` |
| **BUG-13** | Config / Test Safety | **P2 (Medium)** | `create_app()` mutates global `os.environ` from `.env`; empty `SARVAM_API_KEY=""` on Windows reloads live key |
| **PERF-01** | Frontend Bundle | **Critical** | Synchronous **536.5 KB** `catalog.js` monolith downloaded and parsed on main thread at startup |
| **PERF-02** | Backend / SQLite | **High** | 3-second `/dashboard` polling storm + `guard.py` writes `last_seen_at` (`COMMIT`) on **every `GET` request** |
| **PERF-03** | Network / Caching | **High** | `Cache-Control: no-cache` forced on immutable multi-script `.woff2` fonts and brand images |
| **PERF-04** | Backend CPU | **Medium** | Unthrottled synchronous `pbkdf2_hmac` (210,000 iterations) can starve Starlette's threadpool |
| **PERF-05** | Database Queries | **Medium** | N+1 query loops inside `/dashboard` (`family_orders`), `/v1/sim/calls`, and `/v1/families/{id}/users` |
| **PERF-06** | Database Schema | **Medium** | Missing composite indexes on hot worker/call polling tables + unpruned sessions, jobs, and SQLite binary blobs |
| **PERF-07** | Frontend Main Thread | **Low/Med** | Deprecated main-thread `ScriptProcessorNode` in `talk.js` & 8 unbundled render-blocking stylesheets |

---

## 3. Detailed Bug Log

### BUG-01 — Unauthenticated RBAC Bypass on `/v1/sim/*` and `/v1/clock` Routes
- **Severity:** P0 (Critical — Security / Privacy)
- **Location:** [guard.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/guard.py#L11-L72), [sim.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/sim.py#L46-L134), [system.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/system.py#L38-L58)
- **Root Cause:** `guard.py` only enforces family RBAC on URLs matching `FAMILY_PATH = re.compile(r"^/v1/families/(\d+)(?:/|$)")`. Routes mounted under `/v1/sim/*` and `/v1/clock*` bypass `_verdict()` completely even after a family has been claimed by an authenticated owner.
- **Impact & Reproduction:**
  1. Claim family `1` with an owner account so `/v1/families/1/dashboard` returns `401` to anonymous callers.
  2. Call `GET /v1/sim/calls?family_id=1` **without** an `Authorization` header (or as a read-only `VIEWER`).
  3. **Actual:** Returns `200 OK` with full call scripts, phone numbers, and elder `delivery_address` (`ShopOrderPurpose.build_script`), and allows anonymous `POST /v1/sim/calls/{call_id}/answer`, `/no_answer`, and `/checkin` mutations, plus global clock manipulation via `POST /v1/clock`.
  4. **Expected:** Simulator endpoints must resolve `call.family_id` (or `family_id`) through family RBAC and reject unauthenticated or `VIEWER` mutations.

---

### BUG-02 — Privilege Escalation (`VIEWER` → `ADMIN`) & Write Bypass via Exposed Invite Codes and `link_token`
- **Severity:** P0 (Critical — Security / Access Control)
- **Location:** [api/users.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/users.py#L224-L275), [api/users.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/users.py#L371-L387), [services/dashboard.py](file:///d:/Applications/goal-finishing-assistant/backend/app/services/dashboard.py)
- **Root Cause:**
  1. `GET /v1/families/{family_id}/users` allows *any* family member (including `AccountRole.VIEWER`) to view all unaccepted `FamilyInvite.code` tokens (including open `ADMIN` invites created without an email restriction) as well as every elder's `link_token`.
  2. `DELETE /v1/families/{family_id}/users/{user_id}` explicitly permits self-removal (`if actor.id != user_id: _require_family_admin(...)`).
- **Reproduction (`VIEWER` → `ADMIN` Escalation):**
  1. Owner creates a shareable `ADMIN` invite link (`email=None`) and adds a distant relative as `VIEWER`.
  2. `VIEWER` calls `GET /v1/families/{id}/users` and reads `invites[0].code`.
  3. `VIEWER` calls `DELETE /v1/families/{id}/users/{viewer_user_id}` (`204 No Content`) and immediately calls `POST /v1/auth/invites/{admin_code}/accept`.
  4. **Actual:** `VIEWER` rejoins the family with full **`ADMIN`** privileges. Even without an invite, any `VIEWER` receives `elder.link_token` from `/dashboard` and `/users` and can mutate family data via unauthenticated `POST /v1/link/{link_token}/chat`, `/intake`, and `/call`.
  5. **Expected:** Redact `invites` and `link_token` for `VIEWER` accounts (restrict invite code listing to `OWNER`/`ADMIN`).

---

### BUG-03 — Permanent In-App Call Deadlock When an Answered Call Is Abandoned
- **Severity:** P0 (Critical — Core Call Reliability)
- **Location:** [app_call.py](file:///d:/Applications/goal-finishing-assistant/backend/app/services/app_call.py#L67-L73), [app_call.py](file:///d:/Applications/goal-finishing-assistant/backend/app/services/app_call.py#L142-L151)
- **Root Cause:**
  - `ring_timeout()` only times out calls that have **not** been answered yet:
    ```python
    if own.get("answered_at"):
        continue
    ```
  - Meanwhile, `ringing()` fetches only the oldest `IN_PROGRESS` call (`order_by(Call.scheduled_for).limit(1)`).
- **Reproduction:**
  1. Enable `ring_app` for Amma and trigger a medicine reminder call.
  2. On `/link/{token}`, tap **Answer** (`POST /v1/link/{token}/call/{id}/answer`), then close or refresh the browser tab (or lose mobile data) before `POST /end` runs.
  3. Advance time by hours or days.
  4. **Actual:** The call remains `CallStatus.IN_PROGRESS` forever. Every future medicine, check-in, or order confirmation call queued behind it is never returned by `ringing()`, permanently silencing all in-app calls for that elder.
  5. **Expected:** Enforce a maximum active call duration (e.g., 10–15 minutes after `answered_at`) in `ring_timeout()` to auto-finalize abandoned calls via `finish(session, call, now)`.

---

### BUG-04 — Deleting Owner Account (`DELETE /v1/auth/me`) Silently Unclaims Private Family or Orphans Ownership
- **Severity:** P1 (High — Security / Data Governance)
- **Location:** [api/users.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/users.py#L183-L187), [models/users.py](file:///d:/Applications/goal-finishing-assistant/backend/app/models/users.py#L46-L55), [db.py](file:///d:/Applications/goal-finishing-assistant/backend/app/db.py#L54)
- **Root Cause:** While `DELETE /v1/families/{id}/users/{uid}` blocks removing an `OWNER`, `DELETE /v1/auth/me` deletes the `UserAccount` row directly. With `PRAGMA foreign_keys=ON` in SQLite, `FamilyMembership` cascades (`ondelete="CASCADE"`).
- **Impact:**
  - **Single-user family:** `FamilyMembership` count drops to `0`, flipping `users.is_claimed(session, family_id)` back to `False`. All private medical records, bills, phone numbers, and alerts in that family silently revert to **unauthenticated public access**.
  - **Multi-user family:** Remaining `ADMIN`/`CAREGIVER` members are left in a family with zero `OWNER` rows, and `PATCH /v1/families/{id}/users/{uid}` forbids promoting anyone (`"only one owner is supported"`).

---

### BUG-05 — Unbounded Memory-Exhaustion DoS & Missing Sarvam Paths in `guard.py` `Budget`
- **Severity:** P1 (High — Availability / Cost Protection)
- **Location:** [guard.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/guard.py#L12-L67), [sim.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/sim.py#L93-L134)
- **Root Cause:**
  1. **Memory Leak / OOM DoS:** `Budget.calls` (`defaultdict(deque)`) runs in HTTP middleware *before* verifying that `link/<token>` or `families/<id>/members/<id>` exists, and never deletes empty keys from `self.calls`. Sending requests to `POST /v1/link/<random-uuid>/speak` inserts millions of permanent dictionary entries + `deque` objects until process OOM.
  2. **Rate-Limit Bypass:** `VOICE_PATH` (`^/v1/(link/[^/]+|families/\d+/members/\d+|families/\d+/setup)(?:/call/\d+)?/(hear|speak|chat|assist|intake|reply|read)$`) omits `POST /v1/sim/calls/{call_id}/speak`, `POST /v1/sim/calls/{call_id}/hear`, `POST /v1/sim/calls/{call_id}/checkin`, and `POST /v1/families/{id}/postcards` — allowing unlimited unthrottled Sarvam TTS/STT/LLM/Translate invocations on those endpoints.

---

### BUG-06 — Severe Machine-Translation Hallucinations & UTF-8 Mojibake (``) in Elder Games
- **Severity:** P1 (High — Elder UX / Localization Quality)
- **Location:** [garden.js](file:///d:/Applications/goal-finishing-assistant/web/js/garden.js#L147-L316), [games.js](file:///d:/Applications/goal-finishing-assistant/web/js/games.js#L276-L617)
- **Verified Defects:**
  1. **"▶ Resume" button translated as "Curriculum Vitae / Job Résumé":**
     - Bengali ([garden.js:147](file:///d:/Applications/goal-finishing-assistant/web/js/garden.js#L147)): `resume: "▶ জীবনবৃত্তান্ত"` (*Biographical CV*)
     - Odia ([garden.js:259](file:///d:/Applications/goal-finishing-assistant/web/js/garden.js#L259)): `resume: "▶ ନିଜର ବୃତ୍ତିଗତ ଜୀବନର ସାରାଂଶ ଦିଅନ୍ତୁ"` (*"Give a summary of your professional career"*)
     - Telugu ([garden.js:315](file:///d:/Applications/goal-finishing-assistant/web/js/garden.js#L315)): `resume: "▶ సారాంశం"` (*Abstract / Summary*)
     - Gujarati ([garden.js:175](file:///d:/Applications/goal-finishing-assistant/web/js/garden.js#L175)) & Punjabi ([garden.js:287](file:///d:/Applications/goal-finishing-assistant/web/js/garden.js#L287)): transliterated job *Résumé* (`રેઝ્યૂમે` / `ਰੈਜ਼ਿਊਮੇ`)
     - Marathi ([garden.js:231](file:///d:/Applications/goal-finishing-assistant/web/js/garden.js#L231)): raw leaked markup `"▶ >> resume"`, and Odia/Punjabi `pause` left in English `"⏸ paused"`.
  2. **Corrupted UTF-8 Replacement Characters (``) on Sudoku & Crossword Erase Buttons:**
     - Literal `"⌫ . "` mojibake appears in `sErase` and `cwErase` across **6 languages**: Bengali ([games.js:287](file:///d:/Applications/goal-finishing-assistant/web/js/games.js#L287)), Gujarati ([games.js:352](file:///d:/Applications/goal-finishing-assistant/web/js/games.js#L352)), Kannada ([games.js:393](file:///d:/Applications/goal-finishing-assistant/web/js/games.js#L393)), Marathi ([games.js:446](file:///d:/Applications/goal-finishing-assistant/web/js/games.js#L446)), Punjabi ([games.js:552](file:///d:/Applications/goal-finishing-assistant/web/js/games.js#L552)), and Telugu ([games.js:605](file:///d:/Applications/goal-finishing-assistant/web/js/games.js#L605)). Odia `sErase` ([games.js:499](file:///d:/Applications/goal-finishing-assistant/web/js/games.js#L499)) reads `"⌫ ମୁଁ ସ୍ପଷ୍ଟ ଅଛି"` (*"I am clear"*).
  3. **Tic-Tac-Toe `"You (X)"` / `"Opponent (O)"` translated as `"You (Woman/Female)"`:**
     - Machine translation interpreted `(X)` as female sex chromosome in Bengali (`আপনি (মহিলা)`), Gujarati (`તમે (સ્ત્રી)`), Marathi (`तू (स्त्री)` & `प्रतिद्वंद्वी (स्त्री)`), Odia (`ତୁମେ (ମହିଳା)`), and Punjabi (`ਵਿਰੋਧੀ (ਔਰਤ)`).

---

### BUG-07 — Microphone Capture Hangs Forever on Suspended Mobile `AudioContext`
- **Severity:** P1 (High — Mobile Voice UX)
- **Location:** [talk.js](file:///d:/Applications/goal-finishing-assistant/web/js/talk.js#L118-L156)
- **Root Cause:**
  1. `record()` instantiates `new AudioContext()` inside the asynchronous `getUserMedia(...).then(...)` callback (after the user gesture call stack has unwound) and never calls `await ctx.resume()`.
  2. All timeout checks (`WAIT_MS = 5000`, `MAX_MS = 10000`) live *inside* `node.onaudioprocess` instead of an external `setTimeout`.
  3. When mobile Safari / Android WebView starts the context in `"suspended"` state (or when an OS-muted mic delivers no audio callbacks), `onaudioprocess` never fires, `finish()` never runs, the microphone stream tracks stay open, and the UI button stays locked in `state.hearing = true` / `.busy` indefinitely.

---

### BUG-08 — Missing Native TTS Voices for Tamil (`ta-IN`), Malayalam (`ml-IN`), and Odia (`od-IN`)
- **Severity:** P1 (High — Voice Localization)
- **Location:** [sarvam.py](file:///d:/Applications/goal-finishing-assistant/backend/app/sarvam.py#L23-L48)
- **Root Cause:** `TTS_VOICES` maps 8 of the 11 supported languages (`en-IN`, `hi-IN`, `bn-IN`, `gu-IN`, `kn-IN`, `mr-IN`, `pa-IN`, `te-IN`), omitting **`ta-IN` (Tamil — the default language of the entire app and Amma's demo persona)**, **`ml-IN` (Malayalam)**, and **`od-IN` (Odia)**. `voice_for()` silently falls back to `TTS_VOICE = "chaitra_kn_conversation"` (a Kannada voice).

---

### BUG-09 — Conflicting Landing Tab (`activity` vs `home`) Breaks Sub-Navigation Banner on `/family`
- **Severity:** P1 (High — Family Hub Navigation)
- **Location:** [family/app.js](file:///d:/Applications/goal-finishing-assistant/web/js/family/app.js#L60-L74), [family/app.js](file:///d:/Applications/goal-finishing-assistant/web/js/family/app.js#L166-L196), [family.html](file:///d:/Applications/goal-finishing-assistant/web/family.html#L39)
- **Root Cause:** `resolveRoute()` returns `activity` for `/family` (`routeUrl(activity) === "/family"`), whereas `renderSectionBanner()` hides the sub-banner only when `ctx.tab !== home` (`line 169`).
- **Actual Behavior:**
  - Opening `/family` lands on `activity` **with** the section sub-banner visible (`← Home`), an empty subtitle (`TAB_DESC.activity` is undefined), and clicking `← Home` (`data-tab="home"`) navigates to `/family/home`, while clicking the top brand header (`data-nav="home"`) navigates back to `activity` (`/family`).

---

### BUG-10 — TOCTOU Concurrency Races in `jobs.enqueue()` and `claim_family()`
- **Severity:** P2 (Medium — Concurrency / Database Integrity)
- **Location:** [jobs.py](file:///d:/Applications/goal-finishing-assistant/backend/app/jobs.py#L14-L37), [api/users.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/users.py#L211-L221)
- **Root Cause:**
  1. `jobs.enqueue()` runs `SELECT ... WHERE dedupe_key = ?` followed by `INSERT` + `session.flush()` without `SAVEPOINT` / `IntegrityError` recovery (unlike `reminders/engine.py:98` which wraps inserts in `session.begin_nested()`). Concurrent `/v1/tick` calls or webhook triggers with the same `dedupe_key` crash with an unhandled `500 IntegrityError`.
  2. `claim_family()` checks `svc.is_claimed(session, family_id)` before inserting `AccountRole.OWNER`. Because `uq_family_user` only constrains `(family_id, user_id)`, two different users claiming an unclaimed demo family simultaneously both succeed, creating **two `OWNER` rows** for the same family.

---

### BUG-11 — Offline Rules Parser Defects in `setup_talk.py`
- **Severity:** P2 (Medium — Functional Logic when `SARVAM_AGENT=0`)
- **Location:** [setup_talk.py](file:///d:/Applications/goal-finishing-assistant/backend/app/services/setup_talk.py#L126-L152), [setup_talk.py](file:///d:/Applications/goal-finishing-assistant/backend/app/services/setup_talk.py#L219-L260)
- **Verified Edge Cases:**
  1. **`"paune 1"` afternoon bug:** In `times_in("paune ek dopahar")` (12:45 PM), `paune` computes `(hour - 1, 45)` → `(0, 45)`. `_with_period(0, 45, phrase)` checks `if hour < 12 and PM_WORDS.search(phrase) and hour != 0:`, skipping the `+12` shift and returning **`"00:45"` (12:45 AM midnight)** instead of `"12:45"`.
  2. **City extraction false positives & truncation:** `CITY = re.compile(r"\b(?:lives in|stays in|living in|from|in)\s+([A-Z][a-zA-Z]+)")` truncates multi-word cities (`"lives in New Delhi"` → `city="New"`) and matches non-city words after `"in"` (`"speaks in Tamil"` → `city="Tamil"`, `"tablet in Morning"` → `city="Morning"`).
  3. **Invalid 12-hour clock acceptance:** `CLOCK` matches `"25 pm"` and computes `25 % 12 + 12` → `"13:00"`.

---

### BUG-12 — Stacked Polling Intervals & Blob `ObjectURL` Memory Leaks in `ring.js`
- **Severity:** P2 (Medium — Frontend Memory / Network Leak)
- **Location:** [ring.js](file:///d:/Applications/goal-finishing-assistant/web/js/ring.js#L129-L134), [ring.js](file:///d:/Applications/goal-finishing-assistant/web/js/ring.js#L231-L236), [elder.js](file:///d:/Applications/goal-finishing-assistant/web/js/elder.js#L322-L361)
- **Root Cause:**
  1. `watchCalls()` unconditionally registers `setInterval(poll, 10000)` and `document.addEventListener("visibilitychange", poll)` without storing or clearing prior handles. Re-running `load()` (e.g., via `#elder-seed`) stacks duplicate background pollers.
  2. `speakStep()` creates `new Audio(URL.createObjectURL(await res.blob()))` on every spoken line of an in-app call and never calls `URL.revokeObjectURL()`, leaking WAV blobs in browser memory for the lifetime of the elder's tab.

---

### BUG-13 — `create_app()` Global `.env` Side Effect & Windows Empty Env Var Reload
- **Severity:** P2 (Medium — Test Isolation / Operational Safety)
- **Location:** [sarvam.py](file:///d:/Applications/goal-finishing-assistant/backend/app/sarvam.py#L51-L60), [main.py](file:///d:/Applications/goal-finishing-assistant/backend/app/main.py#L60)
- **Root Cause:** `create_app()` unconditionally calls `sarvam.configure()` → `load_env()`, mutating `os.environ` via `os.environ.setdefault(...)`. On Windows PowerShell, setting `$env:SARVAM_API_KEY=""` deletes the variable from the environment block, causing `load_env()` to silently reload the live production key from `backend/.env` unless `SARVAM_AGENT="0"` is also set.

---

## 4. Performance & Scalability Bottlenecks

### PERF-01 — 536.5 KB Synchronous `catalog.js` Monolith Parsed on Startup (Critical Frontend)
- **Location:** [catalog.js](file:///d:/Applications/goal-finishing-assistant/web/js/family/catalog.js), [family/app.js](file:///d:/Applications/goal-finishing-assistant/web/js/family/app.js#L4), [family.html](file:///d:/Applications/goal-finishing-assistant/web/family.html#L18-L25)
- **Measurement:** `web/js/family/catalog.js` is **536,489 bytes (~536.5 KB)** of uncompressed JS arrays spanning all 11 languages.
- **Impact:**
  - Statically imported on the critical path of `app.js` before first paint, yet omitted from `<link rel="modulepreload">` in `family.html` (creating a 3-hop module waterfall: `family.html` → `app.js` → `catalog.js`).
  - >90% of the parsed AST (~485 KB of the other 10 languages) is unused in any given user session, delaying Time-to-Interactive (TTI) on budget Android phones.
- **Recommendation:** Split per-language dictionaries into lazy-loaded `/static/i18n/family.{lang}.json` chunks (keep English keys inline as zero-KB fallback) and serve with content-hashed / `ETag` caching.

---

### PERF-02 — 3-Second `/dashboard` Polling Storm + SQLite Write Lock on Every `GET` Request (High Backend/DB)
- **Location:** [family/app.js](file:///d:/Applications/goal-finishing-assistant/web/js/family/app.js#L26), [family/app.js](file:///d:/Applications/goal-finishing-assistant/web/js/family/app.js#L329-L366), [guard.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/guard.py#L25-L37)
- **Impact:**
  1. **Aggressive Polling (`POLL_MS = 3000`):** Every open Family Hub tab fires **3 HTTP requests every 3 seconds** (`/v1/clock`, `/v1/families/{id}/dashboard`, and `tab.load(ctx)` — e.g., `/activity` or `/users`), totaling **60 HTTP requests/minute per tab**.
  2. **Write Transaction on Every Read (`guard.py:32`):** `_verdict()` calls `users.resolve_session()`, which mutates `row.last_seen_at = now`, followed immediately by `session.commit()`. Every single `GET` poll acquires a **SQLite WAL write lock** in a separate session before the route handler even runs, creating severe lock contention when multiple family members poll alongside the 5-second background worker.
  3. **Heavy Unconditional Dashboard Payload:** `dashboard.build()` executes 12+ queries and Python schedule occurrence expansion across all sections (`upcoming`, `alerts`, `notifications`, `calls`, `care`, `orders`, `closeness`, `joys`, `prefs`, `medical`, `bills`, `app_calls`, etc.) even when no data changed.
- **Recommendation:** Throttle `last_seen_at` writes to at most once every 5–15 minutes (`if now - row.last_seen_at > timedelta(minutes=5)`), increase idle poll interval or switch to SSE / `ETag` (`304 Not Modified`), and load only active tab data.

---

### PERF-03 — `Cache-Control: no-cache` on Large Binary Web Fonts & Brand Assets (High Network)
- **Location:** [main.py](file:///d:/Applications/goal-finishing-assistant/backend/app/main.py#L22-L35)
- **Impact:** `RevalidatedStatic` forces `Cache-Control: no-cache` on **every** `/static/*` response, including large multi-script `.woff2` font files in `web/fonts/` and images (`raag-mark.png` 80 KB, `raag-logo.webp` 51 KB). Mobile browsers must revalidate every font and icon over high-latency cellular networks on each navigation between `/`, `/family`, `/elder`, and `/games`.
- **Recommendation:** Serve `/static/fonts/*` and `/static/img/*` with `Cache-Control: public, max-age=31536000, immutable` (or `max-age=86400`), keeping `no-cache` only for unhashed `.html`/`.js`/`.css` during development.

---

### PERF-04 — Synchronous `PBKDF2_ITERS = 210_000` Hashing Without Auth Rate-Limiting (Medium Backend CPU)
- **Location:** [services/users.py](file:///d:/Applications/goal-finishing-assistant/backend/app/services/users.py#L12-L40), [api/users.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/users.py#L139-L147), [guard.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/guard.py#L13)
- **Impact:** `/v1/auth/login` and `/v1/auth/register` are not covered by `guard.py` rate-limiting. Each call burns ~50–80 ms of pure CPU running 210,000 PBKDF2-HMAC-SHA256 iterations inside Starlette's default 40-worker threadpool (and skips constant-time dummy verification when an email is not found, enabling user-enumeration timing attacks). Concurrent brute-force login requests can saturate the threadpool and stall all sync API endpoints.

---

### PERF-05 — N+1 SQL Query Loops on Hot Endpoints (Medium Database)
- **Locations:**
  1. [services/orders.py](file:///d:/Applications/goal-finishing-assistant/backend/app/services/orders.py#L641-L671): `family_orders()` runs inside every 3-second `/dashboard` poll and calls `order_out()`, executing `session.get(Shop, order.shop_id)` and `session.get(Approval, order.approval_id)` per order (`2N + 1` queries).
  2. [api/sim.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/sim.py#L46-L64): `live_calls()` executes `session.get(Member, c.member_id)` inside a list comprehension (`N + 1` queries).
  3. [services/users.py](file:///d:/Applications/goal-finishing-assistant/backend/app/services/users.py#L71-L82) & [api/users.py](file:///d:/Applications/goal-finishing-assistant/backend/app/api/users.py#L237-L254): `user_families()` and `list_family_users()` run 2 queries per membership instead of batched `WHERE id IN (...)` / `JOIN` queries.

---

### PERF-06 — Missing Composite Indexes & Unbounded Table / SQLite Blob Growth (Medium Database)
- **Location:** [models/core.py](file:///d:/Applications/goal-finishing-assistant/backend/app/models/core.py), [jobs.py](file:///d:/Applications/goal-finishing-assistant/backend/app/jobs.py#L69-L83), [app_call.py](file:///d:/Applications/goal-finishing-assistant/backend/app/services/app_call.py#L67-L73)
- **Impact:**
  - `jobs` defines separate single-column indexes on `status` and `run_at`, missing a composite `(status, run_at)` index for `jobs.claim()` (executed every 5s).
  - `calls` lacks composite indexes `(family_id, provider, status, scheduled_for)` and `(status, scheduled_for)` for `live_calls()`, `ringing()`, and `dispatch_due_calls()`.
  - Completed `jobs`, expired `user_sessions`, historical `notifications`, and up-to-1.5 MB binary rows in `VoiceClip` / `MemberPhoto` have no periodic cleanup or archival policy, causing steady SQLite file bloat and slower WAL checkpoints.

---

### PERF-07 — Main-Thread `ScriptProcessorNode` & Multi-Stylesheet Waterfall (Low/Medium Frontend)
- **Location:** [talk.js](file:///d:/Applications/goal-finishing-assistant/web/js/talk.js#L123), [family.html](file:///d:/Applications/goal-finishing-assistant/web/family.html#L8-L15)
- **Impact:**
  - `ctx.createScriptProcessor(4096, 1, 1)` is deprecated and processes raw PCM audio buffers on the main UI thread; heavy DOM updates during the 3-second dashboard poll can drop audio buffers during speech capture. Prefer `MediaRecorder` or `AudioWorkletNode`.
  - `family.html` loads 8 separate render-blocking CSS files (`fonts.css`, `base.css`, `family.css`, `theme.css`, `vintage.css`, `calm.css`, `kids.css`, `themes.css`), each forced through `Cache-Control: no-cache` revalidation.
