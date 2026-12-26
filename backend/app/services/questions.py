from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.registry import CallResult, register_answer_hook, register_script_hook
from app.calls.service import address_of
from app.languages import ROW_ORDER
from app.models import Call, CallStatus, KidQuestion, Member, ReminderKind, Role
from app.reminders.engine import REMINDER_CALL
from app.services import activity, closeness
from app.services.dashboard import register_section
from app.services.demo import DemoFamily, register_seeder
from app.services.kids_corner import Kid, KidError, elder_of
from app.services.safety import mask_secrets
from app.services.translation import translate
from app.timeutil import ist_iso

MAX_WAITING = 3
MAX_TRIES = 2
MAX_CHARS = 200
KEY_BASE = 1_000_000_000
DEAD_CALLS = (CallStatus.NO_ANSWER, CallStatus.FAILED, CallStatus.CANCELLED)
WAITING, ASKED, ANSWERED, SKIPPED = "waiting", "asked", "answered", "skipped"
STARTERS = [
    [
        "What games did you play as a child?",
        "நீங்கள் சிறுவயதில் என்ன விளையாட்டுகள் விளையாடினீர்கள்?",
        "आप बचपन में कौन-कौन से खेल खेलते थे?",
        "കുട്ടിക്കാലത്ത് നിങ്ങൾ എന്തൊക്കെ കളികൾ കളിച്ചിരുന്നു?",
        "ছোটবেলায় আপনি কী কী খেলা খেলতেন?",
        "તમે નાનપણમાં કઈ કઈ રમતો રમતા હતા?",
        "ನೀವು ಚಿಕ್ಕವರಾಗಿದ್ದಾಗ ಯಾವ ಆಟಗಳನ್ನು ಆಡುತ್ತಿದ್ದಿರಿ?",
        "तुम्ही लहानपणी कोणते खेळ खेळायचात?",
        "ଆପଣ ପିଲାଦିନେ କେଉଁ ଖେଳ ଖେଳୁଥିଲେ?",
        "ਤੁਸੀਂ ਬਚਪਨ ਵਿੱਚ ਕਿਹੜੀਆਂ ਖੇਡਾਂ ਖੇਡਦੇ ਸੀ?",
        "మీరు చిన్నప్పుడు ఏ ఆటలు ఆడేవారు?",
    ],
    [
        "What was your favourite food when you were little?",
        "சிறுவயதில் உங்களுக்குப் பிடித்த உணவு எது?",
        "बचपन में आपका पसंदीदा खाना क्या था?",
        "കുട്ടിക്കാലത്ത് നിങ്ങളുടെ ഇഷ്ടഭക്ഷണം എന്തായിരുന്നു?",
        "ছোটবেলায় আপনার প্রিয় খাবার কী ছিল?",
        "નાનપણમાં તમારું મનપસંદ ખાવાનું શું હતું?",
        "ನೀವು ಚಿಕ್ಕವರಾಗಿದ್ದಾಗ ನಿಮ್ಮ ನೆಚ್ಚಿನ ಆಹಾರ ಯಾವುದು?",
        "लहानपणी तुमचा आवडता पदार्थ कोणता होता?",
        "ପିଲାଦିନେ ଆପଣଙ୍କର ପ୍ରିୟ ଖାଦ୍ୟ କଣ ଥିଲା?",
        "ਬਚਪਨ ਵਿੱਚ ਤੁਹਾਡਾ ਮਨਪਸੰਦ ਖਾਣਾ ਕੀ ਸੀ?",
        "మీరు చిన్నప్పుడు మీకు ఇష్టమైన తిండి ఏమిటి?",
    ],
    [
        "What was your school like?",
        "உங்கள் பள்ளி எப்படி இருந்தது?",
        "आपका स्कूल कैसा था?",
        "നിങ്ങളുടെ സ്കൂൾ എങ്ങനെയായിരുന്നു?",
        "আপনার স্কুল কেমন ছিল?",
        "તમારી શાળા કેવી હતી?",
        "ನಿಮ್ಮ ಶಾಲೆ ಹೇಗಿತ್ತು?",
        "तुमची शाळा कशी होती?",
        "ଆପଣଙ୍କ ସ୍କୁଲ୍ କିପରି ଥିଲା?",
        "ਤੁਹਾਡਾ ਸਕੂਲ ਕਿਹੋ ਜਿਹਾ ਸੀ?",
        "మీ బడి ఎలా ఉండేది?",
    ],
    [
        "Tell me about the funniest thing that ever happened to you.",
        "உங்களுக்கு நடந்த மிகவும் வேடிக்கையான சம்பவத்தைச் சொல்லுங்கள்.",
        "आपके साथ हुई सबसे मज़ेदार बात बताइए।",
        "നിങ്ങൾക്കുണ്ടായ ഏറ്റവും രസകരമായ സംഭവം പറയൂ.",
        "আপনার জীবনের সবচেয়ে মজার ঘটনাটা বলুন।",
        "તમારી સાથે બનેલી સૌથી મજેદાર વાત કહો.",
        "ನಿಮಗೆ ಆದ ಅತ್ಯಂತ ಮಜವಾದ ಘಟನೆಯನ್ನು ಹೇಳಿ.",
        "तुमच्या बाबतीत घडलेली सर्वात गमतीशीर गोष्ट सांगा.",
        "ଆପଣଙ୍କ ସହ ଘଟିଥିବା ସବୁଠୁ ମଜାଦାର ଘଟଣା କୁହନ୍ତୁ।",
        "ਤੁਹਾਡੇ ਨਾਲ ਹੋਈ ਸਭ ਤੋਂ ਮਜ਼ੇਦਾਰ ਗੱਲ ਦੱਸੋ।",
        "మీకు జరిగిన అత్యంత సరదా సంఘటన చెప్పండి.",
    ],
    [
        "What did you do on festival days when you were small?",
        "சிறுவயதில் பண்டிகை நாட்களில் என்ன செய்வீர்கள்?",
        "बचपन में त्योहारों के दिन आप क्या करते थे?",
        "കുട്ടിക്കാലത്ത് ഉത്സവദിവസങ്ങളിൽ നിങ്ങൾ എന്താണ് ചെയ്തിരുന്നത്?",
        "ছোটবেলায় উৎসবের দিনে আপনি কী করতেন?",
        "નાનપણમાં તહેવારના દિવસોમાં તમે શું કરતા?",
        "ಚಿಕ್ಕವರಾಗಿದ್ದಾಗ ಹಬ್ಬದ ದಿನಗಳಲ್ಲಿ ನೀವು ಏನು ಮಾಡುತ್ತಿದ್ದಿರಿ?",
        "लहानपणी सणाच्या दिवशी तुम्ही काय करायचात?",
        "ପିଲାଦିନେ ପର୍ବପର୍ବାଣିରେ ଆପଣ କଣ କରୁଥିଲେ?",
        "ਬਚਪਨ ਵਿੱਚ ਤਿਉਹਾਰਾਂ ਦੇ ਦਿਨ ਤੁਸੀਂ ਕੀ ਕਰਦੇ ਸੀ?",
        "చిన్నప్పుడు పండుగ రోజుల్లో మీరు ఏం చేసేవారు?",
    ],
    [
        "Who was your best friend when you were a child?",
        "சிறுவயதில் உங்கள் நெருங்கிய நண்பர் யார்?",
        "बचपन में आपका सबसे अच्छा दोस्त कौन था?",
        "കുട്ടിക്കാലത്ത് നിങ്ങളുടെ ഉറ്റ സുഹൃത്ത് ആരായിരുന്നു?",
        "ছোটবেলায় আপনার সবচেয়ে ভালো বন্ধু কে ছিল?",
        "નાનપણમાં તમારો સૌથી સારો મિત્ર કોણ હતો?",
        "ಚಿಕ್ಕವರಾಗಿದ್ದಾಗ ನಿಮ್ಮ ಆಪ್ತ ಗೆಳೆಯ ಯಾರು?",
        "लहानपणी तुमचा जिवलग मित्र कोण होता?",
        "ପିଲାଦିନେ ଆପଣଙ୍କର ସବୁଠୁ ଭଲ ବନ୍ଧୁ କିଏ ଥିଲେ?",
        "ਬਚਪਨ ਵਿੱਚ ਤੁਹਾਡਾ ਸਭ ਤੋਂ ਚੰਗਾ ਦੋਸਤ ਕੌਣ ਸੀ?",
        "చిన్నప్పుడు మీ ప్రాణ స్నేహితుడు ఎవరు?",
    ],
    [
        "What is your favourite song, and why?",
        "உங்களுக்குப் பிடித்த பாடல் எது, ஏன்?",
        "आपका पसंदीदा गाना कौन सा है, और क्यों?",
        "നിങ്ങളുടെ ഇഷ്ടഗാനം ഏതാണ്, എന്തുകൊണ്ട്?",
        "আপনার প্রিয় গান কোনটি, আর কেন?",
        "તમારું મનપસંદ ગીત કયું છે, અને કેમ?",
        "ನಿಮ್ಮ ನೆಚ್ಚಿನ ಹಾಡು ಯಾವುದು, ಮತ್ತು ಏಕೆ?",
        "तुमचे आवडते गाणे कोणते आहे, आणि का?",
        "ଆପଣଙ୍କ ପ୍ରିୟ ଗୀତ କେଉଁଟି, ଆଉ କାହିଁକି?",
        "ਤੁਹਾਡਾ ਮਨਪਸੰਦ ਗੀਤ ਕਿਹੜਾ ਹੈ, ਅਤੇ ਕਿਉਂ?",
        "మీకు ఇష్టమైన పాట ఏది, ఎందుకు?",
    ],
    [
        "What did you want to be when you grew up?",
        "பெரியவராகி என்ன ஆக வேண்டும் என்று நினைத்தீர்கள்?",
        "बड़े होकर आप क्या बनना चाहते थे?",
        "വലുതാകുമ്പോൾ നിങ്ങൾക്ക് എന്താകാനായിരുന്നു ആഗ്രഹം?",
        "বড় হয়ে আপনি কী হতে চেয়েছিলেন?",
        "મોટા થઈને તમે શું બનવા માગતા હતા?",
        "ದೊಡ್ಡವರಾದ ಮೇಲೆ ನೀವು ಏನಾಗಬೇಕೆಂದು ಬಯಸಿದ್ದಿರಿ?",
        "मोठे झाल्यावर तुम्हाला काय व्हायचे होते?",
        "ବଡ଼ ହେଲେ ଆପଣ କଣ ହେବାକୁ ଚାହୁଁଥିଲେ?",
        "ਵੱਡੇ ਹੋ ਕੇ ਤੁਸੀਂ ਕੀ ਬਣਨਾ ਚਾਹੁੰਦੇ ਸੀ?",
        "పెద్దయ్యాక మీరు ఏమి కావాలనుకున్నారు?",
    ],
]


def starters_for(language: str) -> list[str]:
    index = ROW_ORDER.index(language) if language in ROW_ORDER else 0
    return [row[index] for row in STARTERS]


def key_of(question: KidQuestion) -> int:
    return KEY_BASE + question.id


def release_stale(session: Session, elder_id: int) -> None:
    rows = session.scalars(select(KidQuestion).where(KidQuestion.elder_id == elder_id, KidQuestion.status == ASKED))
    for question in rows:
        call = session.get(Call, question.asked_call_id) if question.asked_call_id else None
        if call is None or call.status in DEAD_CALLS:
            question.status = WAITING
    session.flush()


def questions_of(session: Session, child_id: int) -> list[KidQuestion]:
    return list(session.scalars(select(KidQuestion).where(KidQuestion.child_id == child_id).order_by(KidQuestion.created_at.desc(), KidQuestion.id.desc())))


def ask(session: Session, child: Member, text: str, now: datetime) -> KidQuestion:
    clean = mask_secrets((text or "").strip())
    if not 1 <= len(clean) <= MAX_CHARS:
        raise KidError(422, "write a question of 1 to 200 characters")
    elder = elder_of(session, child.family_id)
    if elder is None:
        raise KidError(404, "no grandparent in this family")
    release_stale(session, elder.id)
    waiting = session.scalars(select(KidQuestion.id).where(KidQuestion.child_id == child.id, KidQuestion.status == WAITING)).all()
    if len(waiting) >= MAX_WAITING:
        raise KidError(409, "three questions are already waiting for an answer")
    question = KidQuestion(family_id=child.family_id, child_id=child.id, elder_id=elder.id, text=clean, language=child.language, created_at=now)
    session.add(question)
    session.flush()
    return question


def remove(session: Session, kid: Kid, question_id: int) -> None:
    question = session.get(KidQuestion, question_id)
    if question is None or question.child_id != kid.child.id:
        raise KidError(404, "question not found")
    if question.status != WAITING:
        raise KidError(409, "this question was already asked")
    session.delete(question)
    session.flush()


def add_question_item(session: Session, call: Call, script: dict) -> None:
    items = script.get("items") or []
    if call.purpose != REMINDER_CALL or not any(i.get("kind") == ReminderKind.CHECK_IN for i in items if isinstance(i, dict)):
        return
    member = session.get(Member, call.member_id)
    if member is None or member.role != Role.ELDER:
        return
    release_stale(session, member.id)
    question = session.scalar(
        select(KidQuestion).where(KidQuestion.elder_id == member.id, KidQuestion.status == WAITING).order_by(KidQuestion.created_at, KidQuestion.id).limit(1)
    )
    child = session.get(Member, question.child_id) if question else None
    if question is None or child is None:
        return
    spoken = question.text if question.language == member.language else translate(question.text, question.language, member.language).text or question.text
    items.append({"key": key_of(question), "kind": "kid_question", "expects_answer": True, "prompt": f"{child.name} wants to know: {spoken}"})
    script["items"] = items
    question.status = ASKED
    question.asked_call_id = call.id


def save_answers(session: Session, call: Call, result: CallResult, now: datetime) -> None:
    asked = session.scalars(select(KidQuestion).where(KidQuestion.asked_call_id == call.id, KidQuestion.status == ASKED)).all()
    for question in asked:
        elder = session.get(Member, question.elder_id)
        answer = (result.replies.get(key_of(question)) or "").strip()
        if answer and elder is not None:
            story = closeness.save_story(session, elder, answer, "story", now, child_id=question.child_id, question=question.text, call_id=call.id)
            question.story_id, question.status, question.answered_at = story.id, ANSWERED, now
            continue
        question.tries += 1
        question.status = WAITING if question.tries < MAX_TRIES else SKIPPED


def _names(session: Session, rows: list[KidQuestion]) -> dict[int, str]:
    ids = {q.child_id for q in rows} | {q.elder_id for q in rows}
    return {m.id: address_of(m) if m.role == Role.ELDER else m.name for m in session.scalars(select(Member).where(Member.id.in_(ids)))} if ids else {}


def _recent(session: Session, family_id: int, limit: int) -> tuple[list[KidQuestion], dict[int, str]]:
    rows = list(session.scalars(select(KidQuestion).where(KidQuestion.family_id == family_id).order_by(KidQuestion.created_at.desc(), KidQuestion.id.desc()).limit(limit)))
    return rows, _names(session, rows)


def _feed(session: Session, family_id: int, names: dict, limit: int) -> list[dict]:
    rows, who = _recent(session, family_id, limit)
    items = []
    for q in rows:
        items.append(activity.entry(q.created_at, "question", q.id, who.get(q.child_id), f"{who.get(q.child_id)} asked {who.get(q.elder_id)}: {q.text}"))
        if q.answered_at:
            items.append(activity.entry(q.answered_at, "answer", q.id, who.get(q.elder_id), f"{who.get(q.elder_id)} answered {who.get(q.child_id)}"))
    return items


def _section(session: Session, family_id: int, now: datetime) -> list[dict]:
    rows, who = _recent(session, family_id, 10)
    return [
        {"id": q.id, "child": who.get(q.child_id), "elder": who.get(q.elder_id), "text": q.text, "status": q.status, "at": ist_iso(q.answered_at or q.created_at)}
        for q in rows
    ]


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    amma, arjun = demo.members["amma"], demo.members["arjun"]
    asked_at = now - timedelta(days=1)
    story = closeness.save_story(
        session,
        amma,
        "நான் சின்ன வயசுல கோலி குண்டு, கல்லா மண்ணா விளையாடுவேன். மழை பெய்தா காகிதக் கப்பல் விட்டு விளையாடுவோம்.",
        "story",
        asked_at,
        child_id=arjun.id,
        question="What games did you play as a child?",
    )
    story.translated_text = "As a child I played marbles and hopscotch. When it rained we floated paper boats."
    session.add(
        KidQuestion(
            family_id=demo.family.id,
            child_id=arjun.id,
            elder_id=amma.id,
            text="What games did you play as a child?",
            language=arjun.language,
            status=ANSWERED,
            story_id=story.id,
            created_at=asked_at - timedelta(hours=2),
            answered_at=asked_at,
        )
    )
    session.add(
        KidQuestion(
            family_id=demo.family.id,
            child_id=arjun.id,
            elder_id=amma.id,
            text="What was your favourite food when you were little?",
            language=arjun.language,
            created_at=now - timedelta(hours=3),
        )
    )


def register() -> None:
    register_script_hook(add_question_item)
    register_answer_hook(save_answers)
    register_section("kid_questions", _section)
    register_seeder(seed_demo)
    activity.register_source(_feed)
