const MAX_WORDS = 6;

const WORDS = {
  sleep: [
    "stop listening", "go to sleep", "sleep now", "goodbye sneham", "bye sneham",
    "கேட்பதை நிறுத்து", "தூங்கு", "போய் தூங்கு", "சுனோ மத்",
    "सुनना बंद करो", "सो जाओ", "അടങ്ങ്", "ഉറങ്ങിക്കോ", "শোনা বন্ধ করো", "ঘুমিয়ে পড়ো", "સાંભળવાનું બંધ કરો", "સૂઈ જા",
    "ಕೇಳುವುದನ್ನು ನಿಲ್ಲಿಸು", "ಮಲಗು", "ऐकणे थांबव", "झोप", "ଶୁଣିବା ବନ୍ଦ କର", "ଶୋଇପଡ଼", "ਸੁਣਨਾ ਬੰਦ ਕਰੋ", "ਸੌਂ ਜਾ", "వినడం ఆపు", "పడుకో",
  ],
  next: [
    "next", "skip", "another song", "change the song", "different song",
    "அடுத்த", "அடுத்தது", "வேற பாட்டு", "வேறு பாட்டு", "வேற பாடல்", "மாத்து", "மாற்று",
    "अगला", "अगली", "दूसरा गाना", "बदलो", "അടുത്ത", "വേറെ പാട്ട്", "മാറ്റ്", "পরের", "পরেরটা", "অন্য গান",
    "આગળનું", "બીજું ગીત", "ಮುಂದಿನ", "ಬೇರೆ ಹಾಡು", "पुढचे", "पुढचं", "दुसरे गाणे", "ପରବର୍ତ୍ତୀ", "ଆଉ ଗୋଟେ ଗୀତ",
    "ਅਗਲਾ", "ਹੋਰ ਗੀਤ", "తదుపరి", "వేరే పాట", "ఇంకో పాట",
  ],
  previous: [
    "previous", "go back", "last song", "play that again",
    "முந்தைய", "முன்னாடி பாட்டு", "பழைய பாட்டு", "पिछला", "पिछली", "മുമ്പത്തെ", "আগের", "પાછલું", "ಹಿಂದಿನ",
    "मागील", "मागचे", "ପୂର୍ବ", "ਪਿਛਲਾ", "మునుపటి",
  ],
  pause: [
    "pause", "wait", "hold on", "one minute", "one second", "just a minute",
    "ஒரு நிமிஷம்", "ஒரு நிமிடம்", "கொஞ்சம் இரு", "கொஞ்சம் இருங்க", "காத்திரு", "இருங்க",
    "एक मिनट", "ज़रा रुको", "जरा रुको", "ठहरो", "रुकिए", "ഒരു മിനിറ്റ്", "നിൽക്ക്", "এক মিনিট", "একটু দাঁড়াও",
    "એક મિનિટ", "થોભો", "ಒಂದು ನಿಮಿಷ", "ತಡಿ", "एक मिनिट", "थांब जरा", "ଗୋଟେ ମିନିଟ୍", "ଟିକେ ରୁହ",
    "ਇੱਕ ਮਿੰਟ", "ਠਹਿਰੋ", "ఒక్క నిమిషం", "ఆగండి",
  ],
  resume: [
    "continue", "go on", "resume", "carry on", "keep going", "play again", "start again",
    "தொடரு", "தொடருங்க", "தொடர்ந்து சொல்லு", "மேலே சொல்லு", 
    "आगे बोलो", "जारी रखो", "चालू करो", "फिर से चलाओ", "बोलते रहो", "തുടരൂ", "തുടര്",
    "চালিয়ে যাও", "আবার চালাও", "ચાલુ રાખો", "આગળ બોલો", "ಮುಂದುವರಿಸು", "ಮುಂದೆ ಹೇಳು", "पुढे बोला", "चालू ठेवा",
    "ଜାରି ରଖ", "ଆଗକୁ କୁହ", "ਜਾਰੀ ਰੱਖੋ", "ਅੱਗੇ ਬੋਲੋ", "కొనసాగించు", "కొనసాగండి",
  ],
  repeat: [
    "repeat", "say again", "say that again", "once more", "pardon",
    "மறுபடி", "திரும்ப சொல்லு", "திரும்பச் சொல்லுங்க", "மீண்டும் சொல்", "फिर से बोलो", "दोबारा बोलो", "दोबारा",
    "വീണ്ടും പറയൂ", "আবার বলো", "ફરી બોલો", "ಮತ್ತೆ ಹೇಳು", "पुन्हा सांगा", "ପୁଣି କୁହ", "ਫਿਰ ਬੋਲੋ", "మళ్ళీ చెప్పు",
  ],
  stop: [
    "stop", "quiet", "enough", "be quiet", "cancel", "shut up",
    "நிறுத்து", "நிறுத்துங்க", "நிறுத்தவும்", "நிப்பாட்டு", "போதும்", "சும்மா இரு",
    "रुको", "रुक जाओ", "बंद करो", "बंद कर दो", "बस", "चुप", "रोको", "നിർത്ത്", "നിർത്തൂ", "നിർത്തുക", "മതി",
    "থামো", "থামুন", "বন্ধ করো", "চুপ", "বাস", "બંધ કરો", "રોકો", "બસ", "ચૂપ", "ನಿಲ್ಲಿಸು", "ನಿಲ್ಲಿಸಿ", "ಸಾಕು", "ಬಂದ್ ಮಾಡು",
    "थांबा", "थांब", "बंद कर", "पुरे", "ବନ୍ଦ କର", "ରୁହ", "ଥାଅ", "ਰੁਕੋ", "ਬੰਦ ਕਰੋ", "ਬੱਸ", "ਚੁੱਪ", "ఆపు", "ఆపండి", "చాలు", "ఆగు",
  ],
};

const MUSIC = ["song", "songs", "music", "பாட்டு", "பாடல்", "பாட்ட", "गाना", "गाने", "संगीत", "പാട്ട്", "গান", "ગીત", "ಹಾಡು", "गाणे", "गाणं", "ଗୀତ", "ਗੀਤ", "పాట"];
const WAKE = ["sneh", "sneg", "snek", "sneyam", "ஸ்நே", "சினே", "சிநே", "ஸ்னே", "स्नेह", "സ്നേഹ", "స్నేహ", "ಸ್ನೇಹ", "স্নেহ", "સ્નેહ", "ସ୍ନେହ", "ਸਨੇਹ", "ਸਨੇਹਾ"];

const FILLER = ["please", "pls", "now", "the", "it", "ok", "okay", "ji", "जी", "अभी", "ப்ளீஸ்", "இப்போ", "ഇപ്പോൾ", "এখন", "હવે", "ಈಗ", "आता", "ଏବେ", "ਹੁਣ", "ఇప్పుడు"];
const URGENT = [
  "help", "pain", "hurt", "bleed", "blood", "fell", "fall", "breath", "chest", "dizzy", "faint", "ambulance", "doctor", "hospital", "112", "108",
  "bachao", "बचाओ", "मदद", "दर्द", "खून", "गिर", "सांस", "साँस", "காப்பாத்", "காப்பாற்", "உதவி", "வலி", "ரத்த", "விழுந்", "மூச்சு",
  "സഹായ", "വേദന", "বাঁচাও", "সাহায্য", "ব্যথা", "બચાવો", "મદદ", "દુખાવ", "ಸಹಾಯ", "ನೋವ", "मदत", "वेदना", "ବଞ୍ଚାଅ", "ସାହାଯ୍ୟ", "ଯନ୍ତ୍ରଣା", "ਬਚਾਓ", "ਮਦਦ", "ਦਰਦ", "సహాయ", "నొప్పి", "కాపాడ",
];

const clean = (text) => ` ${String(text ?? "").toLowerCase().replace(/[.,!?।॥"“”'’()\-]+/g, " ").replace(/\s+/g, " ").trim()} `;
const tokens = (text) => clean(text).trim().split(" ").filter(Boolean);
const latin = (word) => /^[\x00-\x7f]+$/.test(word);
const same = (token, word) => (latin(word) || word.length < 4 ? token === word : token.startsWith(word));
const isMusic = (token) => MUSIC.some((m) => same(token, m));
const isWake = (token) => WAKE.some((w) => token.startsWith(w));
const core = (words) => words.filter((t) => !FILLER.includes(t) && !isMusic(t) && !isWake(t));
const urgent = (words) => words.some((t) => URGENT.some((u) => (latin(u) ? t.startsWith(u) : t.includes(u))));

function whole(words, phrase) {
  const want = core(tokens(phrase));
  return want.length > 0 && want.length === words.length && want.every((w, i) => same(words[i], w));
}

export function wakeName(text, extra = []) {
  const names = [...WAKE, ...extra.map((n) => n.toLowerCase().slice(0, 4)).filter((n) => n.length >= 3)];
  return tokens(text).some((t) => names.some((n) => t.startsWith(n)));
}

export function withoutWake(text, extra = []) {
  const names = [...WAKE, ...extra.map((n) => n.toLowerCase().slice(0, 4)).filter((n) => n.length >= 3)];
  return String(text ?? "").split(/\s+/).filter((w) => !names.some((n) => w.toLowerCase().replace(/[.,!?]+$/, "").startsWith(n))).join(" ").replace(/^[\s,.!?]+/, "").trim();
}

export function commandOf(text) {
  const words = tokens(text);
  if (!words.length || words.length > MAX_WORDS || urgent(words)) return null;
  const rest = core(words);
  const name = Object.keys(WORDS).find((k) => WORDS[k].some((w) => whole(rest, w)));
  if (!name) return null;
  return { name, music: words.some(isMusic) };
}
