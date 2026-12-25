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

### How it differs from a reminder app

- **It calls, it doesn't push.** A spoken *"aama, eduthutten"* ("yes, I took it") marks a medicine done—no typing or app navigation required.
- **It tracks real outcomes.** Every check-in resolves as *done*, *later*, *said no*, or *missed*, alerting the family only when attention is genuinely needed.
- **It respects the parent's peace and autonomy.**
  - Quiet hours between 20:00 and 09:00 (except scheduled medicines).
  - Items due within 30 minutes merge into a single call, capped at 4 calls per day.
  - Every call discloses upfront that it is an AI helper and stops whenever asked.
- **It looks out for her safety.** Listens for emergency phrases (*"I fell"*, chest pain) and common scam patterns (OTP requests, *"digital arrest"*), while keeping a human in the loop for every payment and booking.
- **It speaks 11 Indian languages.** Supports Tamil, Hindi, Malayalam, English, Bengali, Gujarati, Kannada, Marathi, Odia, Punjabi, and Telugu across native script and romanised replies.

---

## Sarvam products it uses

| Sarvam product | Where Raag uses it |
|---|---|
| **Saaras v4** (speech-to-text, `codemix`) | Understanding Amma when she speaks to her page, and transcribing voice postcards and voice messages |
| **Language ID** | Detecting the language of each turn, so anyone who picks up the phone is understood |
| **sarvam-prism** | Working out what she wants (call, riddle, song, memory, recipe, news) when the keyword rules find no match |
| **sarvam-105b** | Writing new riddles and memory questions, tidying recipes into steps, and summarising the news |
| **Mayura** (translation) | Translating her memories, recipes and messages for the family, and family postcards for her |
| **Bulbul v4** (text-to-speech) | Reading replies, postcards and the news aloud in her language |
| **Raag's own agent on sarvam-105b** (tool calling) | Decides what Amma wants when the rules can't (call a family member, start an activity, or reply) and, on phone calls, logs doses and moods. Code checks every tool call before anything happens |
