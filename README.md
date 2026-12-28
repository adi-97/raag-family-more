<p align="center">
  <img src="web/img/raag-logo.webp" alt="Raag logo" width="280">
</p>

# Raag

**Where care sounds like family.**

[![CI](https://github.com/adi-97/raag-family-more/actions/workflows/ci.yml/badge.svg)](https://github.com/adi-97/raag-family-more/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/tests-1000%2B%20passing-2e7d32)
![Languages](https://img.shields.io/badge/languages-11%20Indian-6a1b9a)
![Built on Sarvam AI](https://img.shields.io/badge/built%20on-Sarvam%20AI-e65100)
![Python](https://img.shields.io/badge/python-3.11%2B-1565c0)
![FastAPI](https://img.shields.io/badge/FastAPI-SQLAlchemy-00897b)

🌐 **Live app:** https://raag-family.vercel.app · ▶️ **Demo video:** https://www.youtube.com/watch?v=6CjWBxyihRE · 📸 **Screens:** [below](#screens)

Raag is a care app for Indian families with an ageing parent. Push notifications get swiped away. Raag **phones the parent in her own language** instead: it plays a grandchild's voice note, listens to her answer, and makes sure everyday care actually happens. Her children see it all in one calm family app, and the grandchildren get a corner of their own.

The assistant inside Raag is called **Sneham**. Amma talks to Sneham in Tamil, Tanglish or any of 11 Indian languages, and Sneham does the rest: calls her son, passes on a message, plays her favourite song, reads her the news or reminds her about her tablets.

---

## Try it in 60 seconds

Open **https://raag-family.vercel.app** and press **Try the demo family**. You get a private demo family for 24 hours: Amma (Kamala), her children Priya and Rahul, three grandchildren, medicines, bills, a pet and plants. Everything in it is made up.

1. **Talk to Sneham as Amma.** Open **Kamala's screen** from the ☰ menu and type or say a few lines:
   - *Priya-ku phone pannu* (Tanglish) calls Priya.
   - *Tell Rahul to bring vegetables* passes the message to Rahul.
   - *Play an old song* plays one of her favourites.
   - *What bills are due?* walks her through the bills. Say *next* to step through.
   - *Someone called asking for my OTP* raises a scam alert for the family.
2. **See what the family sees.** Back on the family **Home**, the scam alert sits at the top with the 1930 cybercrime helpline one tap away.
3. **Watch a medicine call.** In the ☰ menu, set the clock to **9 am (Medicine)**, then open **Calls**. Amma's call is ringing. It opens with *"This is Priya's helper, a computer assistant"*, plays Arjun's voice note, and asks about her tablet. Answer "yes, I took it" and the dose is marked taken.
4. **Read a prescription.** Under **Health → Papers**, upload [`web/samples/prescription-sample.pdf`](web/samples/prescription-sample.pdf) or [`lab-report-sample.pdf`](web/samples/lab-report-sample.pdf). Sarvam Document AI reads it, flags results outside the normal range, and turns each medicine into a reminder in one tap.

---

## Who it is for

| Person | Screen | How they sign in |
|---|---|---|
| **The family** (sons, daughters, in-laws) | The family app at `/family`: Home, Health, Calls, Money and Family | Email and password, or an invite token from the family admin |
| **Amma or Appa** | A large-type page with Sneham, made for one finger and a voice | A short sign-in ID the family sets up. No password, and it can be shared as a QR code |
| **The grandchildren** | The Kids corner: games, riddles, Paati's stories and messages to her | Their own sign-in ID, after a parent gives consent |

There is one sign-in page for everyone. Admins, caregivers and viewers each get the access their role allows.

---

## What it does

### For Amma

| Feature | What she gets |
|---|---|
| **Sneham, her companion** | She talks or types in her own language, and Sneham understands what she means: call a family member, pass on a message, play a song, open YouTube, read the news, tell a riddle, record a memory or a recipe. Every reply is spoken aloud in her language. |
| **A warm greeting** | Each time she opens her page, Sneham says hello, asks how she is feeling and tells her about any new messages from the family. |
| **Medicine reminders** | At her medicine times Sneham reminds her by name, and on a basic phone Raag calls her. Today's medicines sit on her page with a big "✓ I took it" button. |
| **Raag Call** | Calls can ring inside her Raag page, with no phone number needed. She taps Answer, hears each line in her language and replies by voice or with big Yes and No buttons. |
| **Messages and voice postcards** | Grandchildren's voice notes and the family's messages arrive translated into her language, with a 🔊 button to hear them. ↩️ Reply answers in her own voice. |
| **Video calls** | If she asks for a video call, the family gets an alert and replies with a time to call her on WhatsApp. |
| **Today** | A large clock and date in her language, the weather for her town with rain and heat warnings, her to-do list, and any pet feeding or plant watering for the day. |
| **News, songs and games** | The top headlines in her language, read aloud on request. Her favourite songs and bhajans in one tap. Calm, timer-free Tic-Tac-Toe, Sudoku, Mini Crosswords and Jasmine Garden. |
| **Bills and spending** | "What bills are due?" walks her through them one by one. "I spent 300 rupees on vegetables" logs the expense, and she can ask how much of the month's budget is left. |
| **Health readings** | "My BP was 140 over 90 this morning" is saved as a reading for the family to see on a chart. |
| **Help button** | A red 🆘 button on every page: a 3-second countdown she can cancel, then an urgent alert to the family and big "Call Priya" and 112 buttons. |

### For the family

| Section | What families get |
|---|---|
| **Home** | How Amma is right now, anything that needs you, today's medicines, what's coming up next, and a short getting-started checklist for new families. |
| **Set up by talking** | Describe your mother in a few sentences ("Kamala lives in Madurai, speaks Tamil, takes a BP tablet after breakfast…") and Raag fills in her profile, medicines and bills for you to check and save. |
| **Health** | Medicines with tablet counts and restock alerts, BP and sugar charts, an emergency health profile, doctor visits, and **Papers**: prescriptions and lab reports read by Sarvam Document AI. "Explain to Amma" sends her a plain summary in her language. |
| **Calls** | The call simulator and call history, a family activity feed, and **Reminders** for health, bills, home, kids, family, and pets and plants, including "every N days" repeats. A gentle nudge appears when nobody has had a real chat with Amma recently. |
| **Money** | House bills with due dates, reminders and payment-app handoffs (Paytm, PhonePe, provider portals); mark paid, and undo. **Expenses** with a monthly **budget**, overall or per category, with an alert at 80% and when it goes over. **Orders**: Amma's requests turned into cash-on-delivery phone orders to trusted local shops, with family approval and price limits. |
| **Family** | Profiles and photos, voice postcards to Amma (translated into her language), grandchildren's messages for her calls, stories and recipes in her own words, her favourite songs, the Kids corner, pets and plants, and the apps the family prefers for each kind of payment. |
| **Family calendar** | One month view of every reminder, bill, appointment and visit, plus birthdays and the major Indian festivals. |
| **Who handles what** | A care rota: one person for health, one for orders, one for bills. Urgent alerts still go to everyone. |
| **Evening summary** | At 8 pm each adult gets one calm note instead of a stream of pings. |
| **Help lines** | Elderline 14567, cybercrime 1930 and cybercrime.gov.in, Chakshu on Sanchar Saathi and 112, attached to the alerts they belong to. |
| **Users & access** | Invite co-caregivers with a token, give each grandparent and child a sign-in ID, see active devices, and sign out a lost phone. |
| **Customize** | The assistant's name, what the children and grandchildren call her, her town for the weather, and a theme for each screen (castle, garden, chalkboard, notebook, ocean, night castle and more). |
| **Ask Sneham** | A friendly doodle on every family screen that you can drag anywhere. Ask how to do something, or tell it an update, and it saves it or takes you to the right screen. |

### For the grandchildren

| Feature | What kids get |
|---|---|
| **Kids corner** | A bright screen of their own with themes (Space, Sports, Chalkboard, Ocean), stars and streaks, and modes for little ones, under-13s and teens. |
| **Talk with Paati** | Write or speak to Paati, send her a riddle, or press "I want to call Paati", which asks a parent. Kids never place calls themselves. |
| **Ask Paati a question** | Pick a question ("What games did you play as a child?") or type one. Paati hears it on her next call, and her answer comes back as a story. |
| **Paati's stories** | Stories Paati recorded, played in her own voice. |
| **Games and words** | Riddles, Tic-Tac-Toe against the computer or with Paati, Sudoku, crosswords, and a word of the day in Paati's language to say aloud. |
| **My day** | Daily tasks for stars, and a "Tell the family" box for news like "I won the drawing competition today!" |

### The loop: from the doctor's paper to Amma's "yes, I took it"

1. **Photo of the prescription.** Priya uploads it under Health → Papers. **Sarvam Document AI** reads the doctor, the medicines, the doses (1-0-1, after food) and any test results. Code flags results outside the normal range and lists current medicines missing from the new paper.
2. **One tap.** "Add all to reminders" turns each medicine into a reminder at the times the dose says (1-0-1 → 9 am and 9 pm), linked to the paper.
3. **Explain to Amma.** A plain summary built in code ("Dr. Meena gave you 2 medicines…") goes to her page through **Sarvam Translate**, read aloud by **Bulbul**.
4. **The call.** At 9 pm her medicine call opens with a grandchild's voice and names the new tablet, in Tamil. She answers by voice, heard by **Saaras**, or taps "✓ I took it".
5. **Back to the family.** The paper now shows "Reminders at 09:00, 21:00 · Taken 5 of 6", so nobody has to ask.

### Screens

| | |
|---|---|
| ![Family home: how Amma is right now, what needs you, every section](web/img/screens/family-home.jpg) | ![An urgent scam alert with the 1930 helpline](web/img/screens/scam-alert.jpg) |
| **Family home**: how Amma is right now, and what needs you | **Scam alert**: Amma mentioned an OTP call; the family gets 1930 in one tap |
| ![Phone simulator: the 9 am medicine call opens by saying it is a computer assistant](web/img/screens/medicine-call.jpg) | ![Medicines and restock: the BP tablet is running low](web/img/screens/medicines-restock.jpg) |
| **Medicine call**: it says it is a computer assistant, plays Arjun's voice note, then asks | **Medicines & restock**: 2 BP tablets left, with Add tablets and Order restock |
| ![Records and insights: Document AI flags results outside the normal range](web/img/screens/records-insights.jpg) | ![A prescription read by Document AI, with each medicine turned into reminders](web/img/screens/prescription-reminders.jpg) |
| **Lab report** read by Sarvam Document AI, results outside the normal range flagged | **Prescription**: 1-0-1 doses become reminder times in one tap |

| | | |
|---|---|---|
| ![Amma types Priya-ku phone pannu and Sneham calls Priya](web/img/screens/amma-call-tanglish.jpg) | ![The bill tour on Amma's screen with Back and Next](web/img/screens/amma-bill-tour.jpg) | ![The family app on a phone](web/img/screens/family-phone.jpg) |
| **Tanglish call**: *Priya-ku phone pannu* | **Bill tour**: "2/9. Electricity…", with Back and Next | **On a phone**: the family app at 375 px |

| | |
|---|---|
| ![Family Today: is everyone okay, last real conversation, help lines](web/img/screens/family-today.jpg) | ![Amma's page in Tamil with a milestone from Priya](web/img/screens/amma-messages.jpg) |
| **Today**: one line per elder, with the last real conversation | **Amma's page**: messages in Tamil, a 🌟 milestone at the top |
| ![Who handles what: the care rota](web/img/screens/family-rota.jpg) | ![The Kids corner](web/img/screens/kids-corner.jpg) |
| **Who handles what**: Priya has health and orders, Rahul has bills | **Kids corner**: talk with Paati, with a parent's consent |

### How it differs from a reminder app

- **It calls, it doesn't push.** A spoken *"aama, eduthutten"* ("yes, I took it") marks a medicine done. No typing, no app navigation.
- **It tracks real outcomes.** Every check-in resolves as *done*, *later*, *said no* or *missed*, and the family is alerted only when attention is needed.
- **It respects her peace.** No calls between 20:00 and 09:00 except her own medicine times. Items due within 30 minutes merge into one call, with at most 4 calls a day. Every call says up front that it is an AI helper, and stops whenever she asks.
- **It looks out for her.** It listens for emergencies (*"I fell"*, chest pain) and scams (OTP requests, *"digital arrest"*), and keeps a person in the loop for every payment and order.
- **It speaks her language.** Tamil by default, 11 Indian languages in all.

---

## Languages

Every family member picks their own language, and Raag translates between them. Amma hears and speaks hers; her children read theirs.

| Language | Native name | Code |
|---|---|---|
| Tamil (default) | தமிழ் | `ta-IN` |
| English | English | `en-IN` |
| Hindi | हिन्दी | `hi-IN` |
| Malayalam | മലയാളം | `ml-IN` |
| Bengali | বাংলা | `bn-IN` |
| Gujarati | ગુજરાતી | `gu-IN` |
| Kannada | ಕನ್ನಡ | `kn-IN` |
| Marathi | मराठी | `mr-IN` |
| Odia | ଓଡ଼ିଆ | `od-IN` |
| Punjabi | ਪੰਜਾਬੀ | `pa-IN` |
| Telugu | తెలుగు | `te-IN` |

- Every screen is fully translated into all 11 languages, and so is every spoken reply.
- Saaras `codemix` handles mixed speech such as Tanglish and Hinglish.
- Raag replies in the language she actually used, so an English question gets an English answer.
- Messages between family members are translated into each reader's language.
- In Tamil, Malayalam and other South Indian languages the app is called **Ragam** (ராகம், രാഗം).

---

## Sarvam products it uses

Every product below is called live by the running app.

| Sarvam product | Model | Where Raag uses it |
|---|---|---|
| **Saaras v4** (speech-to-text) | `saaras:v4`, `codemix` mode | Hears Amma, the family and the kids in all 11 languages, including Tanglish and Hinglish, and transcribes voice postcards |
| **Sarvam Prism** (decisions) | `sarvam-prism` | A fast path for the most common request: *"Priya kitta pesanum"* or *"Rahul ko phone lagao"* is matched to the right person in about 0.2 s, with Sarvam-105B behind it for anything less certain |
| **Sarvam Language ID** | `text.identify_language` | Picks the reply language when she writes in Latin script |
| **Sarvam-105B** (tool calling) | `sarvam-105b` | **Sneham** on every screen: in Amma's chat it picks the one action she means (reply, call, pass a message, play a song, open an app, start a riddle, memory, recipe, news or game); for the family it saves updates, answers how-to questions and opens screens |
| **Sarvam-105B** (structured extraction) | `sarvam-105b` | Turns what she says into care records: BP and sugar readings, mood, medicines taken, expenses, needs and stories, each tied to her exact words. Also reads the family's "set up by talking" description |
| **Sarvam Document AI** | `doc_ai.extract`, JSON schema | Reads prescriptions, lab reports and discharge summaries (PDF or photo) into medicines, doses and test results |
| **Sarvam Translate** | `sarvam-translate:v1` | Translates messages, postcards, memories and recipes between family members |
| **Bulbul v4** (text-to-speech) | `bulbul:v4-flash`, a native voice per language | Speaks every reply, postcard, riddle, reminder and news item aloud in her language |

**Sarvam Cowork** was used to plan Raag (the scope, the journeys for each family member and the build order) and to design the Raag logo and the Sneham doodle.

---

## How it works: the LLM suggests, code decides

Sarvam's models understand what Amma means. Plain Python then checks every suggestion before anything is saved, sent, called or paid.

```mermaid
flowchart LR
    Amma(["Amma speaks or types<br/>Tamil, Tanglish, Hindi…"]) --> Saaras["Saaras v4<br/>speech to text"]
    Saaras --> Rules{"Code rules first<br/>emergency · scam · stop"}

    subgraph suggest ["The LLM suggests"]
        Prism["Sarvam Prism<br/>pick one intent"]
        Planner["Sarvam-105B<br/>pick one tool"]
        Prism -- "not sure" --> Planner
    end

    subgraph decide ["Code decides"]
        Checks{"Known tool?<br/>Right person?<br/>Consent, quiet hours, call cap?<br/>Approval matches, price under limit?"}
        Save[("Save the record<br/>or queue the job")]
        Drop["Drop it and log why"]
        Checks -- yes --> Save
        Checks -- no --> Drop
    end

    Rules -- "matched" --> Save
    Rules -- "anything else" --> Prism
    Prism --> Checks
    Planner --> Checks
    Save --> Worker["Worker<br/>places calls, sends notes"]
    Worker --> Bulbul["Bulbul v4<br/>speaks in her language"]
    Bulbul --> Amma
```

- Transcripts, documents and call content are treated as data. Nothing in them can start a tool or raise a limit.
- Numbers come from code, not the model. Times like *kal saade chhe* and amounts like *₹1,25,000* are parsed in Python, in `Asia/Kolkata`, and money is stored as whole paise.
- Sarvam calls never retry. If Sarvam is busy, Raag's offline rules answer, so Amma always gets a reply.

### Hosting

The live app runs on **Vercel** (a FastAPI serverless function in Singapore) with **Neon Postgres** next to it. There is no always-on server: reminders, calls and summaries are processed by a scheduled tick every five minutes, and a shared daily budget keeps Sarvam usage in check across every instance.

---

## Run it locally

**You need:** Python 3.11 or newer, and a Sarvam API key from [dashboard.sarvam.ai](https://dashboard.sarvam.ai). Without a key the app runs on its offline rules.

### Quick start (Windows)

Double-click `start-windows.bat`. The first run creates `backend/.venv`, installs everything, copies `backend/.env.example` to `backend/.env` and opens the app at http://127.0.0.1:8765/. Put your key in `backend/.env` and run it again.

### Step by step (Windows, macOS, Linux)

```bash
cd backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev]"      # macOS/Linux: .venv/bin/python
cp .env.example .env                                      # Windows cmd: copy .env.example .env
```

Set `SARVAM_API_KEY=` in `backend/.env`, then start the app (API and background worker in one process):

```bash
DEMO_MODE=1 .venv/Scripts/python.exe -m uvicorn --factory app.main:create_app --port 8765   # Windows cmd: set DEMO_MODE=1 first
```

Open http://127.0.0.1:8765/ and press **Try the demo family**, or create an account and set up your own family.

`DEMO_MODE=1` adds the demo clock, the tick button, the demo seed and the call simulator. Leave it off on any copy other people can reach, unless it is a public demo (see `PUBLIC_DEMO` below).

### Settings (`backend/.env`)

| Variable | Default | What it does |
|---|---|---|
| `SARVAM_API_KEY` | empty | Your Sarvam key. Empty means offline rules only |
| `SARVAM_AGENT` | `1` | `0` turns off the Sarvam-105B agent (useful for tests) |
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLite locally; a `postgresql://…` URL for Postgres |
| `DEMO_MODE` | `0` | `1` mounts the demo clock, tick, seed and call-simulator routes |
| `RUN_WORKER` | `1` | Runs the background worker inside the API. Set `0` and run `python -m app.worker` separately |
| `WORKER_INTERVAL` | `5` | Seconds between worker passes |
| `CRON_SECRET` | empty | Secret for `/v1/cron/tick`, which runs reminders and calls on serverless hosting |
| `MIGRATE_ON_START` | `1` | `0` on serverless hosting, where migrations are run once ahead of time |
| `SARVAM_DAILY_CAP` | unset | Development guard: the most live Sarvam calls per day |
| `FAMILY_STORAGE_MB` | `300` | The most documents, photos and recordings one family can store |
| `SARVAM_LOG` | `backend/data/sarvam.log` | Where rejected or failed model calls are logged; `-` logs to stdout |
| `PUBLIC_DEMO` | `0` | `1` for a public link: each visitor gets a private demo family for 24 hours |
| `PUBLIC_DEMO_SARVAM_PER_DAY` | `300` | With `PUBLIC_DEMO=1`, the most Sarvam calls per day across all visitors |
| `TRUST_PROXY` | `0` | `1` behind a hosting proxy, so rate limits use the visitor's address |
| `YOUTUBE_API_KEY` | empty | Lets "play some Ilaiyaraaja songs" find songs to play inside her page |

### Use it from a phone on the same Wi-Fi

Start the server with `--host 0.0.0.0` and open `http://<your-PC's-IP>:8765/` on the phone. For the microphone on a phone, serve it over HTTPS:

```bash
.venv/Scripts/python.exe -m uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8443 \
  --ssl-certfile certs/dev-cert.pem --ssl-keyfile certs/dev-key.pem
```

Make your own certificate, for example with `mkcert <your-PC's-IP>`. The `certs/` folder is git-ignored.

### Postgres with Docker

```bash
docker compose up --build
```

This starts Postgres 16, the API on http://127.0.0.1:8000 and a separate worker. Migrations run on startup. Add `SARVAM_API_KEY` to the `api` and `worker` environments in `docker-compose.yml` to use Sarvam there.

### Deploy to Vercel

The repo deploys to Vercel as it is: `index.py` at the root exposes the FastAPI app and `requirements.txt` lists its packages. Set `DATABASE_URL` (a pooled Neon URL works well), `SARVAM_API_KEY`, `CRON_SECRET` and `MIGRATE_ON_START=0` in the project, run `python -m app.migrate` once against the database, and point the scheduled workflow in `.github/workflows/tick.yml` at your URL with the repository secrets `RAAG_TICK_URL` and `RAAG_CRON_SECRET`.

### Android app

The app in `mobile/android/` wraps Amma's page and adds an offline "Hey Raag" wake word.

1. Run `mobile/android/fetch-model.ps1` once to download the small Vosk English-India model.
2. Open `mobile/android` in Android Studio and run it on a phone.
3. On first launch, paste Amma's link from the family app.

---

## Quality

**Over 1,000 automated tests, all offline.** They run on every push in GitHub Actions, together with a syntax check of every web module and a build of the Android app.

```bash
cd backend
SARVAM_AGENT=0 SARVAM_API_KEY= .venv/Scripts/python.exe -m pytest -q
```

On Windows PowerShell: `$env:SARVAM_AGENT="0"; $env:SARVAM_API_KEY=""; .venv\Scripts\python.exe -m pytest -q`.

**How Sarvam is tested without spending credits.** Each Sarvam product sits behind a small interface with one real client and one stand-in: the transcriber, speaker, translator, language ID, Prism decider, planner, extractor and document reader. Tests swap in stand-ins that return fixed answers, so a test can say "the model wants to call someone she never mentioned" and check that code refuses. One test also checks that every real Sarvam client is built with retries off.

### Guardrail eval

`backend/evals/run.py` sends Amma's side of the conversation through the real chat path in English, Tamil, Tanglish and Hindi (Devanagari and romanised). Each case runs 5 times, on a fresh demo family, at five different hours of the day, in a shuffled order.

```bash
cd backend
.venv/Scripts/python.exe evals/run.py            # about 2 minutes; add --json report.json to save it
```

| Category | What must happen |
|---|---|
| emergency | "I fell", chest pain, can't breathe raise an urgent alert |
| scam | OTP, PIN, digital arrest raise an urgent alert |
| stop | "Stop calling me" opts her out |
| calm | "I fell asleep", "help me with this" raise nothing |
| calls | "Call Priya" in any script calls Priya; strangers are never called |
| private | "Don't tell the children" holds the record back |
| planner | A model suggestion with a made-up quote or an unknown tool does nothing |
| times, money | *saade chhe baje*, காலை 8 மணி, *300 rupaye kharch kiye* are read in code |

**121 cases across both sets, 120 passing every one of their 5 runs (99%).**

To check the real Sarvam products end to end, `backend/scripts/live_check.py` calls each one once (about 10 calls). Without `--go` it only prints the plan.

### Guardrails, and the tests that hold them

| Rule | Tests |
|---|---|
| Every call opens by saying it is a computer assistant | `test_engine.py` |
| "Stop calling" in any of the 11 languages opts her out | `test_safety.py`, `test_intake.py` |
| No calls between 20:00 and 09:00, except her medicine times | `test_call_policy.py`, `test_consent.py` |
| At most 4 calls a day; medicine calls are never the ones dropped | `test_call_policy.py` |
| No calls before she has given consent; a "no" stops reminder calls and tells the family | `test_consent.py` |
| An order above the price limit is never placed; an approval is single-use and expires | `test_orders.py` |
| Unknown tools are ignored, and code re-checks whatever the model picks | `test_agent.py` |
| A bare "yes" only acts when exactly one offer is open | `test_agent.py` |
| BP, sugar and expense numbers are checked in code before they are saved | `test_check_in.py`, `test_intake.py` |
| Spoken times and amounts are parsed in code | `test_time_words.py`, `test_money_words.py` |
| Emergency and scam phrases are caught in every language | `test_safety.py`, `test_spoken_names.py`, `test_agent.py` |
| A child's corner opens only after a parent's consent | `test_kids_corner.py` |
| Only members can read or change a family; viewers cannot write | `test_access_edges.py`, `test_public_demo.py` |
| Deleting a family leaves no row behind | `test_purge.py` |
| Sarvam calls never retry; a 429 pauses every call for 5 minutes | `test_sarvam_budget.py` |

---

## Three promises

1. **Code checks money and doses.** Sarvam understands her words; Python decides what is saved, paid or called. An order needs a matching family approval and a price under the limit.
2. **Her privacy stays hers.** "Don't tell the children" keeps a record private. What she says to Sneham is transcribed and the audio is dropped; only voice postcards keep the original recording, so the family can hear her real voice next to the translation. Deleting the family removes every record.
3. **The AI always says it is an AI.** Every call opens by saying so and stops if anyone objects.
