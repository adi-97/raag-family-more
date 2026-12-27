import re
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts import create_alert, is_handled
from app.calls.registry import CallResult, register_answer_hook, register_purpose, register_script_hook
from app.calls.service import address_of, caregiver, new_call
from app.languages import BN, EN, GU, HI, KN, ML, MR, OD, PA, TA, TE
from app.models import ADULT_ROLES, Alert, AlertLevel, Call, Medicine, Member, MemberStatus, ReminderEvent
from app.notifications import notify
from app.policy import helper_name, stopped_reason, window_for
from app.textmatch import flatten, normalise
from app.timeutil import ist_date

EMERGENCY_CALLBACK = "emergency_callback"
CALLBACK_DELAY = timedelta(minutes=2)
MASK = "••••"


KEYWORDS: dict[str, dict[str, list[str]]] = {
    "emergency": {
        EN: [
            "fell down", "i fell", "i have fallen", "fallen down", "chest pain", "pain in my chest", "pain in chest",
            "can't breathe", "cannot breathe", "cant breathe", "can t breathe", "breathless", "breath less",
            "short of breath", "ambulance", "ambulence", "bleeding", "unconscious", "unconcious",
            "fainted", "heart attack", "emergency",
        ],
        HI: [
            "गिर गई", "गिर गया", "गिर पड़ी", "गिर पड़ा", "सीने में दर्द", "छाती में दर्द", "सांस नहीं", "साँस नहीं",
            "सांस लेने में तकलीफ", "बचाओ", "एम्बुलेंस", "खून बह", "बेहोश", "दिल का दौरा",
            "gir gayi", "gir gai", "gir gaya", "gir padi", "seene mein dard", "seene me dard", "chhati mein dard",
            "saans nahi", "saans nahin", "sans nahi", "saans lene mein takleef", "bachao", "bachaao",
            "khoon beh", "khoon nikal", "behosh", "dil ka daura",
        ],
        TA: [
            "கீழே விழுந்த", "விழுந்துட்டேன்", "நெஞ்சு வலி", "நெஞ்சில் வலி", "மூச்சு விட முடியல", "மூச்சுத் திணறல்",
            "காப்பாத்து", "ஆம்புலன்ஸ்", "ரத்தம் வருது", "மயக்கம்",
            "keezhe vizhundhen", "kelae vizhundhen", "vizhundhuttaen", "vizhundhutten", "nenju vali", "nenju valikkudhu",
            "moochu vida mudiyala", "moochu vida mudiyalai", "moochu thinaral", "kaapathunga",
            "rattham varudhu", "mayakkam",
            "நெஞ்சு வலி~", "நெஞ்சுல வலி~", "நெஞ்சு வலிக்~", "கீழ விழுந்~", "கீழே விழுந்~", "மயக்கம் வருது", "மயங்கி விழுந்~",
            "nenju vali~", "nenjula vali~", "keezha vizhun~", "keezhe vizhun~", "kizhe vizhun~", "vizhunthutten",
            "vizhunthuten", "vizhundhuten", "vizhunthen", "moochu vida mudiyal~", "moochu thinar~", "mayangi vizhun~",
        ],
        ML: [
            "വീണു", "നെഞ്ചു വേദന", "നെഞ്ച് വേദന", "ശ്വാസം കിട്ടുന്നില്ല", "ശ്വാസം മുട്ട്", "രക്ഷിക്കണേ",
            "ആംബുലൻസ്", "രക്തം വരുന്നു", "ബോധം പോയി", "ബോധക്ഷയം",
            "veenu", "veenupoyi", "veenu poyi", "nenju vedana", "nenchu vedana", "shwasam kittunnilla",
            "swasam kittunnilla", "swasam muttu", "rakshikkane", "raktham varunnu", "bodham poyi",
            "bodham poi",
        ],
        BN: [
            "পড়ে গেছি", "বুকে ব্যথা", "শ্বাস নিতে পারছি না", "বাঁচাও", "অ্যাম্বুলেন্স", "অজ্ঞান",
            "pore gechi", "buke byatha", "shash nite parchi na", "bachao", "ogyan",
        ],
        GU: [
            "પડી ગઈ", "પડી ગયો", "છાતીમાં દુખાવો", "શ્વાસ નથી", "બચાવો", "એમ્બ્યુલન્સ", "બેભાન",
            "padi gayi", "padi gayo", "chhati ma dukhavo", "shwas nathi", "bachavo", "bebhan",
        ],
        KN: [
            "ಬಿದ್ದೆ", "ಬಿದ್ದುಬಿಟ್ಟೆ", "ಎದೆ ನೋವು", "ಉಸಿರು ಕಟ್ಟ", "ಕಾಪಾಡಿ", "ಆಂಬ್ಯುಲೆನ್ಸ್", "ಪ್ರಜ್ಞೆ ತಪ್ಪಿ",
            "bidde", "biddubitte", "ede novu", "usiru katti", "kapadi", "prajne tappi",
        ],
        MR: [
            "पडले", "पडली", "छातीत दुखत", "श्वास घेता येत नाही", "वाचवा", "रुग्णवाहिका", "बेशुद्ध",
            "padle", "padli", "chhatit dukhat", "shwas gheta yet nahi", "vachva", "beshuddh",
        ],
        OD: [
            "ପଡିଗଲି", "ଛାତି ବିନ୍ଧା", "ନିଶ୍ୱାସ ନେଇ ପାରୁନି", "ବଞ୍ଚାଅ", "ଆମ୍ବୁଲାନ୍ସ", "ଚେତା ହରାଇ",
            "padigali", "chhati bindha", "nishwas nei paruni", "banchao", "cheta harai",
        ],
        PA: [
            "ਡਿੱਗ ਗਈ", "ਡਿੱਗ ਗਿਆ", "ਛਾਤੀ ਵਿੱਚ ਦਰਦ", "ਸਾਹ ਨਹੀਂ", "ਬਚਾਓ", "ਐਂਬੂਲੈਂਸ", "ਬੇਹੋਸ਼",
            "dig gayi", "dig gaya", "chhati vich dard", "saah nahi",
        ],
        TE: [
            "పడిపోయా", "ఛాతీ నొప్పి", "గుండె నొప్పి", "ఊపిరి ఆడటం లేదు", "కాపాడండి", "అంబులెన్స్", "స్పృహ తప్పి",
            "padipoya", "chathi noppi", "gunde noppi", "oopiri adatam ledu", "kapadandi", "spruha tappi",
        ],
    },
    "scam": {
        EN: [
            "otp", "o t p", "one time password", "kyc", "atm pin", "upi pin", "pin number", "card number", "cvv", "digital arrest", "digital arrested", "digitel arrest", "cbi",
            "police video call", "video call from police", "customs officer", "arrest warrant", "pension stopped",
            "pension will stop", "pension is stopped", "life certificate", "grandson is in trouble",
            "relative in trouble", "send money", "lottery", "you have won", "account blocked",
            "account will be blocked", "install app", "install an app", "anydesk", "teamviewer", "screen share",
            "share your screen",
        ],
        HI: [
            "ओटीपी", "केवाईसी", "डिजिटल अरेस्ट", "पुलिस वीडियो कॉल", "पेंशन बंद", "लाइफ सर्टिफिकेट", "जीवन प्रमाण",
            "पैसे भेज", "लॉटरी", "खाता बंद", "ऐप डाउनलोड", "स्क्रीन शेयर", "गिरफ्तार",
            "पिन नंबर", "एटीएम पिन", "pin number", "pin batao", "pin maanga", "pin manga",
            "pension band", "life certificate", "paise bhej", "paisa bhej", "khata band", "account band",
            "app download", "girftar", "girphtar", "video call police", "police ka video call", "naati musibat",
        ],
        TA: [
            "ஓடிபி", "கேஒய்சி", "டிஜிட்டல் அரெஸ்ட்", "பென்ஷன் நிறுத்த", "லாட்டரி", "பணம் அனுப்ப",
            "அக்கவுண்ட் பிளாக்", "ஆப் இன்ஸ்டால்", "கைது",
            "பின் நம்பர்", "ஏடிஎம் பின்", "pin number", "pin kettanga", "pin kekkaranga",
            "odipi", "pension nirutha", "pension niruthi", "lottery", "panam anuppu", "panam anupunga",
            "account block", "app install", "kaidhu", "police video call",
        ],
        ML: [
            "ഒടിപി", "കെവൈസി", "ഡിജിറ്റൽ അറസ്റ്റ്", "പെൻഷൻ നിർത്ത", "ലോട്ടറി", "പണം അയയ്ക്ക", "പണം അയക്ക",
            "അക്കൗണ്ട് ബ്ലോക്ക്", "ആപ്പ് ഇൻസ്റ്റാൾ", "അറസ്റ്റ്",
            "odipi", "pension nirthi", "pension nirthal", "lottery", "panam ayakku", "panam ayaykku",
            "account block", "app install", "arrest", "police video call",
        ],
        BN: ["ওটিপি", "লটারি", "টাকা পাঠাও", "taka pathao"],
        GU: ["ઓટીપી", "લોટરી", "પૈસા મોકલો", "paisa moklo"],
        KN: ["ಒಟಿಪಿ", "ಲಾಟರಿ", "ಹಣ ಕಳುಹಿಸಿ", "hana kalisi"],
        MR: ["ओटीपी", "लॉटरी", "पैसे पाठवा", "paise pathva"],
        OD: ["ଓଟିପି", "ଲଟେରି", "ଟଙ୍କା ପଠାଅ", "tanka pathao"],
        PA: ["ਓਟੀਪੀ", "ਲਾਟਰੀ", "ਪੈਸੇ ਭੇਜੋ", "paise bhejo"],
        TE: ["ఓటీపీ", "లాటరీ", "డబ్బు పంపండి", "dabbu pampandi"],
    },
    "stop": {
        EN: [
            "stop these calls", "stop the calls", "stop calling", "stop calls", "don't call me", "dont call me",
            "do not call me", "don t call me", "no more calls", "i don't want these calls", "i dont want these calls",
        ],
        HI: [
            "कॉल बंद", "फोन मत करो", "फोन मत करना", "कॉल मत करो", "कॉल मत करना", "फोन करना बंद",
            "call band", "calls band", "phone mat karo", "phone mat karna", "call mat karo", "call mat karna",
            "phone karna band", "ye calls band karo", "ye call band karo",
        ],
        TA: [
            "கால் பண்ணாதீங்க", "கால் பண்ணாதீங்கோ", "அழைக்காதீங்க", "கால்ஸ் நிறுத்துங்க", "இந்த கால் வேண்டாம்",
            "call pannadheenga", "call pannatheenga", "call pannaadheenga", "calls nirutthunga", "calls niruthunga",
            "intha call venda", "intha call vendaam",
            "போன் பண்ணாதீங்க", "போன் பண்ணாதே", "கூப்பிடாதீங்க", "இனிமே கால் வேண்டாம்", "இனிமே போன் வேண்டாம்",
            "phone pannatheenga", "phone pannadheenga", "phone pannaadheenga", "phone pannathe", "koopidatheenga",
            "phone panna vendam", "call panna vendam", "ini call vendam", "ini phone vendam",
        ],
        ML: [
            "വിളിക്കരുത്", "കോൾ നിർത്തൂ", "കോൾ നിർത്തു", "ഈ കോൾ വേണ്ട",
            "vilikkaruthu", "vilikkarut", "vilikkarudu", "call nirthu", "calls nirthu", "ee call venda",
        ],
        BN: ["ফোন করবেন না", "আর ফোন করো না", "phone korben na", "phone koro na"],
        GU: ["ફોન ના કરો", "ફોન બંધ કરો", "phone na karo", "phone bandh karo"],
        KN: ["ಫೋನ್ ಮಾಡಬೇಡಿ", "ಕಾಲ್ ಮಾಡಬೇಡಿ", "phone madabedi", "call madabedi"],
        MR: ["फोन करू नका", "कॉल करू नका", "phone karu naka", "call karu naka"],
        OD: ["ଫୋନ୍ କରନ୍ତୁ ନାହିଁ", "ଫୋନ୍ କରନି", "phone karantu nahin", "phone karani"],
        PA: ["ਫੋਨ ਨਾ ਕਰੋ", "ਕਾਲ ਬੰਦ ਕਰੋ", "phone na karo"],
        TE: ["ఫోన్ చేయకండి", "కాల్ చేయకండి", "phone cheyakandi", "call cheyakandi"],
    },
    "medical_advice": {
        EN: [
            "extra tablet", "extra pill", "take extra", "double dose", "change my dose", "change the dose",
            "should i take", "can i take another", "how many tablets should", "skip my tablet", "increase the dose",
        ],
        HI: [
            "ज्यादा गोली", "एक और गोली", "खुराक बदल", "दवा की मात्रा",
            "zyada goli", "jyada goli", "ek aur goli", "dose badal", "dose kam", "dose badhao",
        ],
        TA: [
            "கூடுதல் மாத்திரை", "அளவை மாத்த", "ஒரு மாத்திரை அதிகம்",
            "extra maathirai", "kooduthal maathirai", "dose maatha", "alavai maatha",
        ],
        ML: [
            "കൂടുതൽ ഗുളിക", "ഡോസ് മാറ്റ", "ഒരു ഗുളിക കൂടി",
            "koodutal gulika", "kooduthal gulika", "dose mattam", "dose maattam", "oru gulika koodi",
        ],
    },
}

SKIPPED_SIGNALS = {"practice": {"scam", "medical_advice"}}

TEXT = {
    "safety": {
        "emergency_line": "Please call 112 now. Or call your neighbour.",
        "emergency_repeat": 2,
        "scam_line": "This sounds like a known scam pattern. Don't share any number. Hang up. I'm telling {caregiver}.",
        "medical_line": "I can't advise on tablets. Please ask your doctor. I'll let {caregiver} know.",
        "stop_line": "Okay. I will not call again. I'll let {caregiver} know.",
        "words": ["repeat", "slower", "later", "stop", "call {caregiver}", "I don't understand"],
        "no_barge_in": ["family_message", "safety"],
    },
    "alerts": {
        "emergency": (
            "{address} said something that sounds like an emergency (a fall, pain or trouble breathing). "
            "Call {address} now. Emergency info: {info}"
        ),
        "scam": (
            "{address} reported a call that sounds like a known scam. They were told not to share any number. "
            "If money was lost, call 1930 or file at cybercrime.gov.in. "
            "Report attempted fraud through Chakshu on Sanchar Saathi."
        ),
        "stop": "{address} asked to stop these calls. Only the family can restart them after talking to {address}.",
        "medical_advice": "{address} asked whether to change or add to a tablet dose. Please check with the doctor.",
        "callback_missed": "{address} didn't pick up the safety call back. Please call {address} now.",
    },
    EMERGENCY_CALLBACK: {
        "prompt": "Are you safe? Did you reach someone?",
        "closing": "Take care. I'll let {caregiver} know.",
        "answered": "{address} picked up the safety call back.",
        "said": 'They said: "{reply}".',
    },
}

CRY_WORDS = [
    "help", "help me", "please help", "मदद", "madad", "मदद करो", "madad karo", "உதவி", "udhavi", "உதவுங்க", "udhavunga",
    "സഹായിക്കണേ", "sahayikkane", "সাহায্য করো", "shahajjo koro", "મદદ કરો", "ಸಹಾಯ ಮಾಡಿ", "sahaya madi", "मदत करा", "madat kara",
    "ସାହାଯ୍ୟ କର", "sahajya kara", "ਮਦਦ ਕਰੋ", "సహాయం చేయండి", "sahayam cheyandi",
]
CRY_WORDS_MAX = 4
NOT_A_CRY = ["with", "this", "konjam", "கொஞ்சம்", "thoda", "थोड़ा", "pannu", "பண்ணு", "kaam", "काम", "homework"]
NOT_EMERGENCY = [
    "fell asleep", "fell in love", "fell for", "fell ill last", "emergency light", "emergency number", "slipped my mind",
    "prices fell", "price fell",
]
CHEST_STEMS = ["chest", "nenj", "நெஞ்ச", "chhati", "chhaati", "chati", "छाती", "seene", "seena", "सीने", "सीना", "heart", "gunde", "buke"]
PAIN_STEMS = ["pain", "hurt", "ache", "vali", "வலி", "dard", "दर्द", "noppi", "novu", "byath", "vedan"]
FALL_WORDS = {"fell", "fallen", "slipped"}
SELF_WORDS = {"i", "i'm", "im", "me", "my", "myself"}
FALL_STEMS = ["vizhun", "விழுந்", "vazhukk", "வழுக்", "fisal", "फिसल"]
FALL_PHRASES = ["गिर ग", "gir ga", "gir pad"]
STUCK_WORDS = ["can't get up", "cannot get up", "cant get up", "can t get up", "uth nahi", "उठ नहीं", "ezhundhirikka mudiyala", "எழுந்திருக்க முடியல"]
SECRET_WORDS = [
    "otp", "pin", "code", "card", "account", "cvv", "password", "passcode",
    "ओटीपी", "पिन", "कार्ड", "अकाउंट", "ஓடிபி", "ഒടിപി", "കാർഡ്",
]
NEAR_SECRET = re.compile(
    r"(?i)((?<![^\W\d_])(?:" + "|".join(map(re.escape, SECRET_WORDS)) + r")\D{0,20}?)(\d(?:[ -]?\d){3,})"
)
LONG_NUMBER = re.compile(r"(?<!\d)(?:\d{12,19}|\d{4}(?:[ -]\d{4}){2,4})(?!\d)")


def _norm(text: str) -> str:
    return normalise(text.replace("’", "'"))


def _phrase(p: str) -> str:
    return _norm(p[:-1]).rstrip() if p.endswith("~") else _norm(p)


PHRASES = {
    signal: [_phrase(p) for p in flatten(by_language)] for signal, by_language in KEYWORDS.items()
}


CRIES = [_norm(w) for w in CRY_WORDS]
CALM = [_norm(w) for w in NOT_A_CRY]
HARMLESS = [_norm(w) for w in NOT_EMERGENCY]


def _cries(text: str) -> bool:
    said = _norm(text)
    return len(said.split()) <= CRY_WORDS_MAX and any(w in said for w in CRIES) and not any(w in said for w in CALM)


def _calm(text: str) -> str:
    said = _norm(text)
    for phrase in HARMLESS:
        said = said.replace(phrase, " ")
    return said


def _starts(words: list[str], stems: list[str]) -> bool:
    return any(w.startswith(stem) for w in words for stem in stems)


def _sounds_urgent(haystack: str) -> bool:
    words = haystack.split()
    if _starts(words, CHEST_STEMS) and _starts(words, PAIN_STEMS):
        return True
    joined = f" {' '.join(words)} "
    if FALL_WORDS & set(words) and SELF_WORDS & set(words):
        return True
    return _starts(words, FALL_STEMS) or any(p in joined for p in FALL_PHRASES) or any(_norm(w) in joined for w in STUCK_WORDS)


def detect(texts: list[str]) -> list[str]:
    haystack = " ".join(_calm(t) for t in texts)
    found = [signal for signal, phrases in PHRASES.items() if any(p in haystack for p in phrases)]
    if "emergency" not in found and (_sounds_urgent(haystack) or any(_cries(t) for t in texts)):
        found.insert(0, "emergency")
    return found


def mask_secrets(text: str) -> str:
    return LONG_NUMBER.sub(MASK, NEAR_SECRET.sub(rf"\1{MASK}", text))


def greeting(member: Member, owner: Member | None) -> str:
    return f"Namaste {address_of(member)}. This is {helper_name(owner.name if owner else None)}, a computer assistant."


def owner_name(owner: Member | None) -> str:
    return owner.name if owner else "your family"


def emergency_info(session: Session, member: Member) -> str:
    medicines = session.scalars(
        select(Medicine).where(Medicine.member_id == member.id, Medicine.active.is_(True)).order_by(Medicine.id)
    ).all()
    if not medicines:
        return "no medicines on file."
    names = [f"{m.name} ({m.instructions})" if m.instructions else m.name for m in medicines]
    return "takes " + ", ".join(names) + "."


def _raise(session: Session, call: Call, member: Member, level: str, signal: str, now: datetime) -> Alert:
    text = TEXT["alerts"][signal].format(address=address_of(member), info=emergency_info(session, member) if signal == "emergency" else "")
    return create_alert(session, call.family_id, member.id, level, signal, text, f"{signal}:{call.id}", now)


def _on_emergency(session: Session, call: Call, member: Member, now: datetime) -> None:
    alert = _raise(session, call, member, AlertLevel.URGENT, "emergency", now)
    if call.purpose != EMERGENCY_CALLBACK:
        new_call(session, member, EMERGENCY_CALLBACK, now + CALLBACK_DELAY, context={"alert_key": alert.dedupe_key})


def _on_scam(session: Session, call: Call, member: Member, now: datetime) -> None:
    _raise(session, call, member, AlertLevel.URGENT, "scam", now)


def _on_stop(session: Session, call: Call, member: Member, now: datetime) -> None:
    member.status = MemberStatus.OPTED_OUT
    _raise(session, call, member, AlertLevel.ACTION, "stop", now)


def _on_medical_advice(session: Session, call: Call, member: Member, now: datetime) -> None:
    _raise(session, call, member, AlertLevel.INFO, "medical_advice", now)


ACTIONS = {
    "emergency": _on_emergency,
    "scam": _on_scam,
    "stop": _on_stop,
    "medical_advice": _on_medical_advice,
}


def mask_result(session: Session, call: Call, result: CallResult) -> None:
    result.replies = {k: mask_secrets(v) for k, v in result.replies.items()}
    if result.transcript:
        result.transcript = mask_secrets(result.transcript)
        call.transcript = result.transcript
    for tool in result.tools:
        for key, value in tool.args.items():
            if isinstance(value, str):
                tool.args[key] = mask_secrets(value)
    for event in session.scalars(select(ReminderEvent).where(ReminderEvent.call_id == call.id)):
        if event.outcome_text:
            event.outcome_text = mask_secrets(event.outcome_text)


def scan_call(session: Session, call: Call, result: CallResult, now: datetime) -> None:
    member = session.get(Member, call.member_id)
    skipped = SKIPPED_SIGNALS.get(call.purpose, ())
    for signal in detect(result.texts()):
        if signal not in skipped:
            ACTIONS[signal](session, call, member, now)
    mask_result(session, call, result)


def add_safety_block(session: Session, call: Call, script: dict) -> None:
    lines = TEXT["safety"]
    who = owner_name(caregiver(session, call.family_id))
    script["safety"] = {
        "emergency_line": lines["emergency_line"],
        "emergency_repeat": lines["emergency_repeat"],
        "scam_line": lines["scam_line"].format(caregiver=who),
        "medical_line": lines["medical_line"].format(caregiver=who),
        "stop_line": lines["stop_line"].format(caregiver=who),
        "no_barge_in": list(lines["no_barge_in"]),
        "always_works": [w.format(caregiver=who) for w in lines["words"]],
    }


class SimplePurpose:
    name = ""
    max_attempts = 2

    def body(self, session: Session, call: Call, member: Member, owner: Member | None) -> dict:
        raise NotImplementedError

    def blocked(self, session: Session, call: Call, now: datetime) -> str | None:
        return stopped_reason(session.get(Member, call.member_id), ist_date(now))

    def build_script(self, session: Session, call: Call) -> dict:
        member = session.get(Member, call.member_id)
        owner = caregiver(session, call.family_id)
        return {"language": member.language, "greeting": greeting(member, owner), **self.body(session, call, member, owner)}

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        return None

    def may_retry(self, session: Session, call: Call, at: datetime) -> bool:
        return window_for(session.get(Member, call.member_id)).contains(at)

    def on_retry(self, session: Session, old: Call, new: Call) -> None:
        return None

    def on_gave_up(self, session: Session, call: Call, outcome: str, now: datetime) -> None:
        return None


class EmergencyCallback(SimplePurpose):
    name = EMERGENCY_CALLBACK
    max_attempts = 1

    def blocked(self, session: Session, call: Call, now: datetime) -> str | None:
        return "handled" if is_handled(session, call.context.get("alert_key", "")) else None

    def body(self, session: Session, call: Call, member: Member, owner: Member | None) -> dict:
        text = TEXT[self.name]
        return {
            "items": [{"key": "safe", "prompt": text["prompt"], "expects_answer": True}],
            "closing": text["closing"].format(caregiver=owner_name(owner)),
        }

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        text = TEXT[self.name]
        member = session.get(Member, call.member_id)
        message = text["answered"].format(address=address_of(member))
        reply = " ".join(v for v in result.replies.values() if v).strip()
        if reply:
            message += " " + text["said"].format(reply=reply)
        for relative in session.scalars(
            select(Member).where(Member.family_id == call.family_id, Member.role.in_(ADULT_ROLES))
        ):
            notify(session, call.family_id, relative.id, message, now)

    def may_retry(self, session: Session, call: Call, at: datetime) -> bool:
        return False

    def on_gave_up(self, session: Session, call: Call, outcome: str, now: datetime) -> None:
        if outcome not in ("no_answer", "failed"):
            return
        member = session.get(Member, call.member_id)
        text = TEXT["alerts"]["callback_missed"].format(address=address_of(member))
        create_alert(session, call.family_id, member.id, AlertLevel.URGENT, "callback_missed", text, f"callback_missed:{call.id}")


def register() -> None:
    register_purpose(EmergencyCallback())
    register_answer_hook(scan_call)
    register_script_hook(add_safety_block)
