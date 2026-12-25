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
| **Raag Homepage** (`/`) | A clear visual hub with role selection (*Family Admin* vs *Amma*) and direct entry into every part of the app. |
| **Family Hub** (`/family`) | A calm overview grouping daily caregiving into **Care & Calls**, **Health**, **Home & Money**, and **Family**, with live elder wellbeing status at a glance. |
| **Elder's Companion Screen** (`/elder`) | A large-type, vintage-styled page for the parent. She can tap a family member's card or speak in her language (*"Priya-ku phone pannu"*) to place a call, listen to grandchildren's voice postcards, ask for riddles or old songs, and record memories or family recipes. |
| **Gentle Mind Games** (`/games`) | Calm, timer-free **Tic-Tac-Toe**, **Sudoku** (4×4 & 9×9), **Mini Crosswords**, and **Jasmine Garden** (a gentle maze where she gathers jasmine buds) with large tactile controls in her language. |
| **Today** | One look at whether everyone is okay, unhandled alerts, pending order approvals, and a shared family calendar. |
| **Calls to Parents** | Voice call check-ins, full call outcome history, consent controls, and a gentle nudge when nobody has had a real chat with Amma recently. |
| **Reminders** | Schedules across Health, Bills & Home, Kids, and Family—delivered as phone calls for elders and notifications for adults. |
| **Medical Records** | Emergency health profile (blood group, allergies, doctor), medicine schedules, BP and sugar trend charts, visit history, and consultation booking handoffs (Practo, Apollo 24\|7, or clinic links). |
| **House Bills & Expenses** | Electricity, water, gas, internet, and insurance due dates with payment app handoffs (Paytm, PhonePe, provider portals) and automatic monthly expense tracking—including cash expenses mentioned on evening calls. |
| **Needs & Orders** | Requests from a parent (such as groceries or dosa batter) turned into cash-on-delivery phone orders to trusted local shops, with automatic budget limits and family approval guardrails. |
| **Family, Postcards & Stories** | Family member profiles, voice postcards from grandchildren, and recorded stories preserved in the elder's own words. |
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
| Bengali | বাংলা | `bn-IN` | Voice and chat; screens partly in English |
| Gujarati | ગુજરાતી | `gu-IN` | Voice and chat; screens partly in English |
| Kannada | ಕನ್ನಡ | `kn-IN` | Voice and chat; screens partly in English |
| Marathi | मराठी | `mr-IN` | Voice and chat; screens partly in English |
| Odia | ଓଡ଼ିଆ | `od-IN` | Voice and chat; screens partly in English |
| Punjabi | ਪੰਜਾਬੀ | `pa-IN` | Voice and chat; screens partly in English |
| Telugu | తెలుగు | `te-IN` | Voice and chat; screens partly in English |

- In all 11 languages, Saaras listens, Sarvam-105B understands and replies, Sarvam Translate translates and Bulbul speaks.
- Saaras `codemix` handles mixed speech such as Tanglish and Hinglish.
- In Tamil, Malayalam and other South Indian languages the app is called **Ragam** (ராகம், രാഗം).

---

## Sarvam products it uses

Every product below is called live by the running app. Nothing on this list is planned or mocked.

| Sarvam product | Model | Where Raag uses it |
|---|---|---|
| **Saaras v4** (speech-to-text) | `saaras:v4`, `codemix` mode | Hears Amma on her page and in the Android app (after "Hey Raag"), in Tamil, Hindi, Malayalam or English, including mixed Tanglish and Hinglish |
| **Sarvam-105B** (tool calling) | `sarvam-105b` | **Sneham**, Raag's assistant on every screen: in Amma's chat it understands what she means and picks exactly one tool (reply, call a family member, pass a message, start a riddle, memory, recipe, song, news or game, or continue the current one); for the family it saves updates, answers how-to questions and opens screens |
| **Sarvam-105B** (structured extraction) | `sarvam-105b` | Turns what she says into care records (BP and sugar readings, mood, medicines taken, expenses, needs, stories). Every item must quote her exact words, or code drops it |
| **Sarvam Translate** | `sarvam-translate:v1` | Translates her memories, recipes and messages for family members who read another language, and their postcards back for her |
| **Bulbul v4** (text-to-speech) | `bulbul:v4-flash`, voice `chaitra` | Speaks every reply, postcard, riddle and news item aloud in her language, in one warm voice across all languages |

### Live Work Slip

Every Sarvam call is timed. `/chat` and `/hear` return a `work_slip` (for example `sarvam-105b · plan · 420 ms`), `/speak` sends it in the `X-Work-Slip` header, and `GET /v1/sarvam/recent` lists the last 50 calls for the family activity view. Failures, empty answers and model suggestions that code rejected are written to `backend/data/sarvam.log`, one JSON line each.

### Check it yourself

```
cd backend
.venv/Scripts/python.exe sarvam_check.py
```

The script runs each product once (Bulbul speaks a Tamil sentence, Saaras hears it back, Sarvam-105B picks a tool, Sarvam Translate translates a memory) and prints a pass/fail and latency table:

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

Tests: `.venv/Scripts/python.exe -m pytest -q`

## Limits

- Calls run on the built-in simulator; telephony through a carrier is not connected yet.
- The demo uses SQLite; production uses PostgreSQL ([docs/architecture-and-scale.md](docs/architecture-and-scale.md)).
- Recordings are capped at 25 seconds per turn.
