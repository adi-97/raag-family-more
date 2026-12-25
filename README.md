<p align="center">
  <img src="web/img/raag-logo.webp" alt="Raag logo" width="280">
</p>

# Raag

**Where care sounds like family.**

Raag is a care app for Indian families with an ageing parent. Instead of sending silent push notifications that get swiped away or ignored, Raag **phones the parent in her own language**, plays a loved one's voice note, listens to her answer, and makes sure everyday care actually happens.

---

## Why it was built

Millions of Indian adults live in a different city—or a different time zone—from their ageing parents. Staying on top of daily medicines, blood-pressure readings, doctor visits, utility bills, and household needs usually breaks down for three reasons:

1. **Notifications don't work for elders.** Many older parents prefer basic phones, struggle with tiny smartphone text, or dismiss app alerts without reading them. A warm voice call in their mother tongue feels natural and effortless.
2. **Care falls on one overwhelmed person.** Reminders, medical reports, house bills, and groceries end up scattered across WhatsApp chats, notebooks, and memory—with no shared visibility into whether a tablet was actually taken or a bill was paid.
3. **Care apps often forget warmth and dignity.** Checking on an elder shouldn't feel clinical or intrusive. Raag blends practical follow-through with family closeness—opening medicine calls with a grandchild's voice, saving bedtime stories Paati tells, and nudging family members when it has been too long since a real phone conversation.

Built for the **Sarvam AI Hackathon ("Call Family More" track)**.

---

## What it does

| Section | What families get |
|---|---|
| **Raag Homepage** (`/`) | A clear visual hub with role selection (*Family Admin* vs *Amma*) and direct entry into every part of the app. The ☰ menu is grouped into Screens, Look, Account and Help. |
| **Family Hub** (`/family`) | A calm overview grouping daily caregiving into **Care & Calls**, **Health**, **Home & Money**, and **Family**, with live elder wellbeing status at a glance. |
| **Elder's Companion Screen** (`/elder`) | A large-type, notebook-styled page for the parent. She can tap a family member's card or speak in her language (*"Priya-ku phone pannu"*) to place a call, listen to grandchildren's voice postcards (with a 🔊 "hear it in my language" button), ask for riddles or old songs, and record memories or family recipes. Tabs: Talk, Today, Family, Messages, News, Favourites and Voice. The page refreshes itself every 30 seconds, so new postcards appear without a reload. |
| **Amma's Today** (`/elder`, ☀️ tab) | A large clock and date in her language, today's weather for her town (rain and heat warnings, read aloud with 🔊), and her own to-do list. She can add, tick, hear and remove items, and family members can add items for her, translated into her language. |
| **News** (`/elder`, 📰 tab) | The top five headlines in her language, read aloud on request, with a link to the full paper (for example The Hindu in English). |
| **Gentle Mind Games** (`/games`) | Calm, timer-free **Tic-Tac-Toe**, **Sudoku** (4×4 & 9×9), **Mini Crosswords**, and **Jasmine Garden** (a gentle maze where she gathers jasmine buds) with large tactile controls in her language. |
| **Today** | One look at whether everyone is okay, unhandled alerts, pending order approvals, a shared family calendar, and Amma's to-do list. Urgent alerts play a chime and show a browser notification. |
| **Calls to Parents** | Voice call check-ins, full call outcome history, consent controls, and a gentle nudge when nobody has had a real chat with Amma recently. |
| **Reminders** | Schedules across Health, Bills & Home, Kids, and Family—delivered as phone calls for elders and notifications for adults. |
| **Medical Records** | Emergency health profile (blood group, allergies, doctor), medicine schedules, BP and sugar trend charts, visit history, and consultation booking handoffs (Practo, Apollo 24\|7, or clinic links). Saying *"bought 10 Amlodipine tablets for ₹240"* tops up the tablet count and logs the expense, both worked out in code. |
| **House Bills & Expenses** | Electricity, water, gas, internet, and insurance due dates with payment app handoffs (Paytm, PhonePe, provider portals) and automatic monthly expense tracking—including cash expenses mentioned on evening calls. |
| **Needs & Orders** | Requests from a parent (such as groceries or dosa batter) turned into cash-on-delivery phone orders to trusted local shops, with automatic budget limits and family approval guardrails. |
| **Family, Postcards & Stories** | Family member profiles, voice postcards from grandchildren, and recorded stories preserved in the elder's own words. Each postcard can be heard aloud in the reader's own language. |
| **Customize** (`/family/settings`) | Everything is configurable from JSON-backed settings: the assistant's name, Amma's nickname (Amma, Paati, Meemaw…), what the grandchildren call her, her town for the weather, and a theme for each person (castle, garden, chalkboard, notebook, night and more). |
| **Sneham, the assistant** | A waving doodle on every screen (start page, family app, Amma's page, games). It pops out and says hello in your language each time a page opens, waves now and then while resting, and opens the Sneham chat when tapped. |
| **For kids** (`/family/kids`) | A Kids corner for ages 6–17 inside the family app, with a simple mode and a teen mode, and a listen-only mode for little ones. Kids write or speak to Paati, get her stories as short kid cards, swap riddles, tick off daily tasks for stars and streaks, and learn a Tamil, Hindi or Malayalam word a day by saying it aloud. Kids never place calls: "I want to call Paati" just asks a parent. It needs a parent's consent and stores no audio. |

### How it differs from a reminder app

- **It calls, it doesn't push.** A spoken *"aama, eduthutten"* ("yes, I took it") marks a medicine done—no typing or app navigation required.
- **It tracks real outcomes.** Every check-in resolves as *done*, *later*, *said no*, or *missed*, alerting the family only when attention is genuinely needed.
- **It respects the parent's peace and autonomy.**
  - Quiet hours between 20:00 and 09:00 (except scheduled medicines).
  - Items due within 30 minutes merge into a single call, capped at 4 calls per day.
  - Every call discloses upfront that it is an AI helper and stops whenever asked.
- **It looks out for her safety.** Listens for emergency phrases (*"I fell"*, chest pain) and common scam patterns (OTP requests, *"digital arrest"*), while keeping a human in the loop for every payment and booking.
- **It speaks her language.** Tamil by default, with 11 Indian languages in all (see [Languages](#languages)).

---

## Languages

Every family member picks their own language, and Raag translates between them. Amma hears and speaks hers; her children read theirs.

| Language | Native name | Code | Screens |
|---|---|---|---|
| Tamil (default) | தமிழ் | `ta-IN` | Fully translated |
| English | English | `en-IN` | Fully translated |
| Hindi | हिन्दी | `hi-IN` | Fully translated |
| Malayalam | മലയാളം | `ml-IN` | Fully translated |
| Bengali | বাংলা | `bn-IN` | Fully translated |
| Gujarati | ગુજરાતી | `gu-IN` | Fully translated |
| Kannada | ಕನ್ನಡ | `kn-IN` | Fully translated |
| Marathi | मराठी | `mr-IN` | Fully translated |
| Odia | ଓଡ଼ିଆ | `od-IN` | Fully translated |
| Punjabi | ਪੰਜਾਬੀ | `pa-IN` | Fully translated |
| Telugu | తెలుగు | `te-IN` | Fully translated |

- In all 11 languages, Saaras listens, Sarvam-105B understands and replies, Sarvam Translate translates and Bulbul speaks.
- Saaras `codemix` handles mixed speech such as Tanglish and Hinglish.
- Every screen string ships in all 11 languages. The family app's 742 strings live in `web/js/family/catalog.js`, so screens need no translation calls at run time. Dates in Punjabi and Odia use Raag's own month and weekday names, because browsers lack them.
- Raag replies in the language she actually used. Text typed in another script is detected in code, and Latin-script text is checked with Sarvam Language ID, so an English question gets an English answer.
- When a family member writes Amma a to-do or a message in another language, it is translated into hers.
- In Tamil, Malayalam and other South Indian languages the app is called **Ragam** (ராகம், രാഗം).

---

## Sarvam products it uses

Every product below is called live by the running app. Nothing on this list is planned or mocked.

| Sarvam product | Model | Where Raag uses it |
|---|---|---|
| **Saaras v4** (speech-to-text) | `saaras:v4`, `codemix` mode | Hears Amma on her page and in the Android app (after "Hey Raag") in all 11 languages, including mixed Tanglish and Hinglish, and transcribes voice postcards for the family |
| **Sarvam Prism** (decisions) | `sarvam-prism` | A fast path for the most common request: *"Priya kitta pesanum"* or *"Rahul ko phone lagao"* is matched to the right family member in about 0.2 s. Below 0.85 confidence it falls back to Sarvam-105B, and code still checks the pick |
| **Sarvam Language ID** | `text.identify_language` | Picks the reply language when she writes in Latin script |
| **Sarvam-105B** (tool calling) | `sarvam-105b` | **Sneham**, Raag's assistant on every screen: in Amma's chat it understands what she means and picks exactly one tool (reply, call a family member, pass a message, start a riddle, memory, recipe, song, news or game, or continue the current one); for the family it saves updates, answers how-to questions and opens screens |
| **Sarvam-105B** (structured extraction) | `sarvam-105b` | Turns what she says into care records (BP and sugar readings, mood, medicines taken, expenses, needs, stories). Every item must quote her exact words, or code drops it |
| **Sarvam Translate** | `sarvam-translate:v1` | Translates her memories, recipes and messages for family members who read another language, and their postcards back for her |
| **Bulbul v4** (text-to-speech) | `bulbul:v4-flash`, voice `chaitra` | Speaks every reply, postcard, riddle and news item aloud in her language, in one warm voice across all languages |

### Live Work Slip

Every Sarvam call is timed. `/chat` and `/hear` return a `work_slip` (for example `sarvam-105b · plan · 420 ms`), `/speak` sends it in the `X-Work-Slip` header, and `GET /v1/sarvam/recent` lists the last 50 calls for the family activity view. Failures, empty answers and model suggestions that code rejected are written to `backend/data/sarvam.log` (or the path in `SARVAM_LOG`), one JSON line each. Successful calls are not logged.

### Check it yourself

```
cd backend
.venv/Scripts/python.exe sarvam_check.py
```

The script makes real, billed Sarvam calls. It runs each product once (Bulbul speaks a Tamil sentence, Saaras hears it back, Sarvam-105B picks a tool, Sarvam Translate translates a memory) and prints a pass/fail and latency table:

```
OK  bulbul:v4-flash (Bulbul speaks)             400 ms
OK  saaras:v4 (Saaras listens)                  256 ms
OK  sarvam-105b (understands, picks a tool)     287 ms
OK  sarvam-translate:v1 (Tamil to English)      725 ms
```

---

## How a turn flows

```
Amma speaks ─▶ Saaras v4 ─▶ text ─▶ Sarvam-105B picks one tool ─▶ code checks it ─▶ act ─▶ Bulbul v4 speaks the reply
                                      │                              │
                                      │                              ├─ call / message: her words must be quoted, the person must be her family
                                      │                              ├─ care record: numbers and facts must appear in what she said
                                      │                              └─ money, bookings, doses: Python rules, never the model
                                      └─ family reads it, translated by Sarvam Translate
```

## Three promises

1. **Code checks money and doses.** Sarvam understands her words; Python decides what is saved, paid or called. A booking needs a matching family approval and a price under the limit.
2. **Her privacy stays hers.** "Don't tell the children" keeps a record private, raw audio is never stored after transcription, and deleting the family removes every record.
3. **The AI always says it is an AI.** Every call opens by saying so and stops if anyone objects. No calls between 20:00 and 09:00, except scheduled medicines.

---

## Run it

Windows: double-click `start-windows.bat`. Anywhere else:

```
cd backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev]"
cp .env.example .env        # add SARVAM_API_KEY
.venv/Scripts/python.exe -m uvicorn --factory app.main:create_app --port 8765
```

Open `http://127.0.0.1:8765/` and press **Start demo family**. Without a key, Raag still runs on its offline rules and the device voice.

Tests: `.venv/Scripts/python.exe -m pytest -q`. The tests never call Sarvam or any other outside service.

| Setting | Default | What it does |
|---|---|---|
| `SARVAM_API_KEY` | none | Turns on the Sarvam products |
| `SARVAM_AGENT` | `1` | Set to `0` to run with no Sarvam calls at all (no credits used) |
| `NEWS_FEED` | `1` | Set to `0` to switch off the headline fetch |
| `WEATHER_FEED` | `1` | Set to `0` to switch off weather (Open-Meteo, no key needed, cached for 30 minutes) |
| `DATABASE_URL` | `sqlite:///./data/app.db` | PostgreSQL in production; migrations run on startup |

## Limits

- Calls run on the built-in simulator; telephony through a carrier is not connected yet.
- The demo uses SQLite; production uses PostgreSQL ([docs/architecture-and-scale.md](docs/architecture-and-scale.md)).
- Recordings are capped at 25 seconds per turn.
