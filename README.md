<p align="center">
  <img src="web/img/raag-logo.webp" alt="Raag logo" width="280">
</p>

# Raag

**Where care sounds like family.**

▶️ **Demo video (tentative):** https://www.youtube.com/watch?v=6CjWBxyihRE

Raag is a care app for Indian families with an ageing parent. Instead of sending silent push notifications that get swiped away or ignored, Raag **phones the parent in her own language**, plays a loved one's voice note, listens to her answer, and makes sure everyday care actually happens.

---

## What it does

| Section | What families get |
|---|---|
| **Raag Homepage** (`/`) | A clear visual hub with role selection (*Family Admin* vs *Amma*) and direct entry into every part of the app. The ☰ menu is grouped into Screens, Look, Account and Help. |
| **Family Hub** (`/family`) | A calm overview grouping daily caregiving into **Care & Calls**, **Health**, **Home & Money**, and **Family**, with live elder wellbeing status at a glance. |
| **Elder's Companion Screen** (`/elder`) | A large-type, notebook-styled page for the parent. She can tap a family member's card or speak in her language (*"Priya-ku phone pannu"*) to place a call, listen to grandchildren's voice postcards (with a 🔊 "hear it in my language" button), ask for riddles or old songs, and record memories or family recipes. Tabs: Talk, Today, Family, Messages, News, Favourites and Voice. The page refreshes itself every 30 seconds, so new postcards appear without a reload. |
| **Amma's Today** (`/elder`, ☀️ tab) | A large clock and date in her language, today's weather for her town (rain and heat warnings, read aloud with 🔊), and her own to-do list. She can add, tick, hear and remove items, and family members can add items for her, translated into her language. If she looks after a pet or plants, her feeding and watering for the day sit here too, each with a big "Done" button. |
| **News** (`/elder`, 📰 tab) | The top five headlines in her language, read aloud on request, with a link to the full paper (for example The Hindu in English). |
| **Gentle Mind Games** (`/games`) | Calm, timer-free **Tic-Tac-Toe**, **Sudoku** (4×4 & 9×9), **Mini Crosswords**, and **Jasmine Garden** (a gentle maze where she gathers jasmine buds) with large tactile controls in her language. |
| **Today** | One look at whether everyone is okay, unhandled alerts, pending order approvals, a shared family calendar, and Amma's to-do list. Urgent alerts play a chime and show a browser notification. |
| **Family calendar** | One month view of every reminder, bill, appointment and visit, with filters for Health, Bills & home, Kids, Family, Pets & plants, and Birthdays & festivals. Family birthdays ("Arjun's birthday (turns 10)") and the major Indian festivals (Pongal, Ugadi, Onam, Diwali, Eid, Christmas and more) show as all-day entries. Daily medicines, feeding and watering are hidden unless you ask to see them. A **Coming up** card lists the next 60 days: birthdays, festivals, bills on their due dates, vaccinations and visits. |
| **Pets & plants** (`/family/pets`) | Feeding times, walks, the vet's number and the next vaccination for each pet, and the watering cycle for each plant ("Money plant, every 3 days"). Whoever looks after it gets the reminder: Amma on a call within her call hours ("Have you fed Tommy?"), adults as a notification. The vaccination reminder goes to an adult 3 days ahead. Today's feeding and watering can be ticked off in the family app or on Amma's page, with a waving dog ("Bow bow!"), cat ("Meow!") and a little plant to cheer it along. |
| **Raag Call** | Calls can ring on Amma's own phone, inside her Raag page, with no phone number needed. She sees "Your family's helper is calling" in her language, taps Answer, hears each line in her language, and answers with big Yes and No buttons, by voice, or by typing. Her answers update the same dose log and check-ins as a phone call. If she doesn't pick up within three minutes, Raag tries again later. Turn it on per parent under Customize. |
| **Getting started** | A short checklist on the family home for new families: add your parent, a medicine, the consent call, a grandchild's message, and Raag Call on her phone. It hides itself when everything is done. |
| **Calls to Parents** | Voice call check-ins, full call outcome history, consent controls, and a gentle nudge when nobody has had a real chat with Amma recently. |
| **Reminders** | Schedules across Health, Bills & Home, Kids, Family, and Pets & plants (including "every N days" repeats), delivered as phone calls for elders and notifications for adults. |
| **Medical Records** | Emergency health profile (blood group, allergies, doctor), medicine schedules, BP and sugar trend charts, visit history, and consultation booking handoffs (Practo, Apollo 24\|7, or clinic links). Saying *"bought 10 Amlodipine tablets for ₹240"* tops up the tablet count and logs the expense, both worked out in code. |
| **Records & insights** | Upload a prescription, lab report or discharge summary; Sarvam Document AI reads it, results outside the normal range are flagged, medicines become reminders in one tap, and "Explain to Amma" sends her a plain summary in her language. See [The loop](#the-loop-from-the-doctors-paper-to-ammas-yes-i-took-it). |
| **Help button and pillbox** | A red 🆘 Help button on every page of Amma's screen: a 3-second countdown she can cancel, then an urgent alert to the family and big "Call Priya" and 112 buttons. Today's medicines sit on her ☀️ tab with a large "✓ I took it" button, family photos show on her call buttons, and ↩️ Reply answers a voice message with her own voice. |
| **House Bills & Expenses** | Electricity, water, gas, internet, and insurance due dates with payment app handoffs (Paytm, PhonePe, provider portals) and automatic monthly expense tracking—including cash expenses mentioned on evening calls. |
| **Needs & Orders** | Requests from a parent (such as groceries or dosa batter) turned into cash-on-delivery phone orders to trusted local shops, with automatic budget limits and family approval guardrails. |
| **Family, Postcards & Stories** | Family member profiles, voice postcards from grandchildren, and recorded stories preserved in the elder's own words. Each postcard can be heard aloud in the reader's own language. |
| **Milestones** | "Kavya just said 'Paati'!" A parent shares a moment about a child; Amma gets it in her language on her page (🌟) and on her next call, and her reply comes back as a postcard. |
| **Greetings** | Her birthday, anniversary and the festivals the family picks. The day before, every adult is reminded to record a greeting; on the day her call speaks each one and her page shows them in a row. |
| **Who handles what** | A care rota: one person for medicines and health, one for needs and orders, one for bills. New alerts and requests show "For Rahul"; urgent ones still go to everyone, and anyone can say "I'll handle it". |
| **Evening summary** | At 8 pm each adult gets one calm note (medicines confirmed today, new stories, gentle nudges) instead of a stream of pings. |
| **Help lines** | Elderline 14567, the cybercrime helpline 1930 and cybercrime.gov.in, Chakshu on Sanchar Saathi, and 112, with tap-to-call on the alerts they belong to (scam → 1930, low mood → Elderline). |
| **Customize** (`/family/settings`) | Everything is configurable from JSON-backed settings: the assistant's name, Amma's nickname (Amma, Paati, Meemaw…), what the grandchildren call her, her town for the weather, and a theme for each person (castle, garden, chalkboard, notebook, night and more). |
| **Sneham, the assistant** | A waving doodle on every screen (start page, family app, Amma's page, games). It pops out and says hello in your language each time a page opens, waves now and then while resting, and opens the Sneham chat when tapped. |
| **For kids** (`/family/kids`) | A Kids corner for ages 6–17 inside the family app, with a simple mode and a teen mode, and a listen-only mode for little ones. Kids write or speak to Paati, get her stories as short kid cards, swap riddles, tick off daily tasks for stars and streaks, and learn a Tamil, Hindi or Malayalam word a day by saying it aloud. Kids never place calls: "I want to call Paati" just asks a parent. It needs a parent's consent and stores no audio of the children. |
| **Ask Paati a question** | A grandchild picks a question ("What games did you play as a child?") or types one; Paati hears it on her next evening call ("Arjun wants to know…"), and her answer is saved as a story the child can read and hear in the Kids corner. |
| **Paati's stories** | On her 📖 Stories tab Paati records a story of up to 3 minutes for one grandchild or all of them. The kids play it in her own voice; like voice postcards, the original recording is kept. |

### The loop: from the doctor's paper to Amma's "yes, I took it"

1. **Photo of the prescription.** Priya uploads it under Records & insights. **Sarvam Document AI** reads the doctor, the medicines, the doses (1-0-1, after food) and any test results; code flags results outside the normal range and lists her current medicines that are missing from the new paper.
2. **One tap.** "Add all to reminders" turns each medicine into a reminder at the times the dose says (1-0-1 → 9 am and 9 pm), linked to the paper.
3. **Explain to Amma.** A plain summary built in code ("Dr. Meena gave you 2 medicines…, next visit in 2 weeks") goes to her page through **Sarvam Translate**, in her language, read aloud by **Bulbul** (🩺).
4. **The call.** At 9 pm her medicine call opens with a grandchild's voice and says "This is the new tablet Dr. Meena gave you", in Tamil. She answers by voice, heard by **Saaras**, or taps "✓ I took it" on her page.
5. **Back to the family.** The paper now shows "Reminders at 09:00, 21:00 · Taken 5 of 6", so nobody has to ask.

### Screens

| | |
|---|---|
| ![Family Today: is everyone okay, last real conversation, help lines](web/img/screens/family-today.jpg) | ![Amma's page in Tamil with a milestone from Priya](web/img/screens/amma-messages.jpg) |
| **Today**: one line per elder, with the last real conversation | **Amma's page**: messages in Tamil, a 🌟 milestone at the top |
| ![Who handles what: the care rota](web/img/screens/family-rota.jpg) | ![The Kids corner](web/img/screens/kids-corner.jpg) |
| **Who handles what**: Priya has health and orders, Rahul has bills | **Kids corner**: talk with Paati, with a parent's consent |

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
| **Sarvam Document AI** | `doc_ai.extract`, JSON schema | Reads prescriptions, lab reports and discharge summaries (PDF or photo) into medicines, doses and test results with a confidence for each field; low-confidence fields are marked "check against the paper" |
| **Sarvam Translate** | `sarvam-translate:v1` | Translates her memories, recipes and messages for family members who read another language, and their postcards back for her |
| **Bulbul v4** (text-to-speech) | `bulbul:v4-flash`, a native voice per language | Speaks every reply, postcard, riddle and news item aloud in her language. Each language uses a native conversational speaker where Bulbul has one (Hindi, Bengali, Gujarati, Kannada, Marathi, Punjabi, Telugu, English); Tamil, Malayalam and Odia use the warm `chaitra` voice |

**Sarvam Cowork** was also used to plan Raag (working out the scope, the user journeys for each family member and the order the features were built in) and to design the Raag logo and the Sneham doodle.

---

## Run it locally

**You need:** Python 3.11 or newer, and a Sarvam API key from [dashboard.sarvam.ai](https://dashboard.sarvam.ai). Without a key the app still runs, using offline rules instead of Sarvam.

### Quick start (Windows)

Double-click `start-windows.bat`. The first run creates `backend/.venv`, installs everything, copies `backend/.env.example` to `backend/.env` and opens the app at http://127.0.0.1:8765/. Then put your key in `backend/.env` (see below) and run it again.

### Step by step (Windows, macOS, Linux)

```bash
cd backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev]"      # macOS/Linux: .venv/bin/python
cp .env.example .env                                      # Windows cmd: copy .env.example .env
```

Open `backend/.env` and set `SARVAM_API_KEY=` to your key. Then start the app (API and background worker in one process):

```bash
.venv/Scripts/python.exe -m uvicorn --factory app.main:create_app --port 8765
```

### Try the demo

1. Open http://127.0.0.1:8765/family and press **Start demo family**. This creates Kamala ("Amma"), her children Priya and Rahul, three grandchildren, medicines, pets and plants.
2. Open **Amma's screen** from the family home. Tap the 🎤 mic or type, in Tamil, Tanglish or any of the 11 languages.
3. To see Document AI, go to **Health → Records & insights** and upload a prescription photo or PDF.

The demo clock, the "tick" button and the call simulator are only there while `DEMO_MODE=1`.

### Settings (`backend/.env`)

| Variable | Default | What it does |
|---|---|---|
| `SARVAM_API_KEY` | empty | Your Sarvam key. Empty means offline rules only |
| `SARVAM_AGENT` | `1` | `0` turns off the Sarvam-105B agent (useful for tests) |
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLite for the demo; a `postgresql+psycopg://…` URL for Postgres |
| `DEMO_MODE` | `1` | Mounts the demo clock, tick, seed and call-simulator routes |
| `RUN_WORKER` | `1` | Runs the background worker inside the API. Set `0` and run `python -m app.worker` separately |
| `WORKER_INTERVAL` | `5` | Seconds between worker passes |
| `SARVAM_DAILY_CAP` | unset | Development guard: the most live Sarvam calls per day. Leave unset in the app |
| `SARVAM_LOG` | `backend/data/sarvam.log` | Where rejected or failed model calls are logged |

### Use it from a phone on the same Wi-Fi

Start the server with `--host 0.0.0.0` and open `http://<your-PC's-IP>:8765/` on the phone. Browsers only allow the microphone over HTTPS (or on localhost), so for voice on a phone run it with a certificate:

```bash
.venv/Scripts/python.exe -m uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8443 \
  --ssl-certfile certs/dev-cert.pem --ssl-keyfile certs/dev-key.pem
```

Make your own `certs/dev-cert.pem` and `certs/dev-key.pem`, for example with `mkcert <your-PC's-IP>`. They are git-ignored.

### Tests

```bash
cd backend
SARVAM_AGENT=0 SARVAM_API_KEY= .venv/Scripts/python.exe -m pytest -q
```

Clearing the key keeps the tests offline, so they never spend Sarvam credits. On Windows PowerShell: `$env:SARVAM_AGENT="0"; $env:SARVAM_API_KEY=""; .venv\Scripts\python.exe -m pytest -q`.

### Postgres with Docker

```bash
docker compose up --build
```

This starts Postgres 16, the API on http://127.0.0.1:8000 and a separate worker. Migrations run on startup. Add `SARVAM_API_KEY` to the `api` and `worker` environments in `docker-compose.yml` to use Sarvam there.

### Android app

The app in `mobile/android/` is a thin WebView around Amma's page, with an offline "Hey Raag" wake word.

1. Run `mobile/android/fetch-model.ps1` once. It downloads the small Vosk English-India model into the app's assets.
2. Open `mobile/android` in Android Studio and run it on a phone.
3. On first launch, paste Amma's link from the family app (for example `http://192.168.1.10:8765/link/…`).

---

## Three promises

1. **Code checks money and doses.** Sarvam understands her words; Python decides what is saved, paid or called. A booking needs a matching family approval and a price under the limit.
2. **Her privacy stays hers.** "Don't tell the children" keeps a record private. What she says to Sneham is transcribed and the audio is dropped; only voice postcards keep the original recording, so the family can hear her real voice next to the translation. Deleting the family removes every record.
3. **The AI always says it is an AI.** Every call opens by saying so and stops if anyone objects. No calls between 20:00 and 09:00, except scheduled medicines.
