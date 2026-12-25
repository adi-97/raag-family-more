import { $, html } from "./lib.js";

const STRINGS = {
  "ta-IN": {
    arrows: "அம்புக்குறிகள்",
    up: "மேலே",
    down: "கீழே",
    left: "இடது",
    right: "வலது",
    tab: "மல்லிகைத் தோட்டம்",
    title: "மல்லிகைத் தோட்டம்",
    gentle: "🐢 நிதான வேகம்",
    steady: "🚶 சாதாரண வேகம்",
    ready: "தொடங்க கீழே உள்ள அம்புக்குறியை (▲ ▼ ◀ ▶) அழுத்தவும்.",
    playing: "கூடையில் மல்லிகை மொட்டுகளைச் சேருங்கள். ஆடுகளிடம் கவனம்!",
    calm: "🌼 சாமந்திப் பூ! ஆடுகள் தூங்குகின்றன. தொட்டால் தொழுவத்துக்குப் போகும்.",
    paused: "⏸ இடைநிறுத்தம். தொடர அம்புக்குறியை அழுத்தவும்.",
    bumped: "🐐 ஆடு மோதியது! கவலை வேண்டாம், அம்புக்குறியை அழுத்தி தொடருங்கள்.",
    won: "🎉 அருமை! தோட்டத்தின் எல்லா மல்லிகையையும் பறித்துவிட்டீர்கள்!",
    over: "😊 நல்ல முயற்சி! இன்னொரு கூடை பறிப்போமா?",
    score: "பூக்கள்",
    lives: "வாய்ப்புகள்",
    best: "சிறந்தது",
    pause: "⏸ நிறுத்து",
    resume: "▶ தொடர்",
    restart: "🔄 புதிய ஆட்டம்",
  },
  "en-IN": {
    arrows: "Arrows",
    up: "Up",
    down: "Down",
    left: "Left",
    right: "Right",
    tab: "Jasmine Garden",
    title: "Jasmine Garden",
    gentle: "🐢 Gentle pace",
    steady: "🚶 Steady pace",
    ready: "Tap an arrow below (or use the keyboard arrows) to start.",
    playing: "Gather the jasmine buds in your basket. Watch out for the goats!",
    calm: "🌼 Marigold! The goats are dozing. Touch one to send it back to its pen.",
    paused: "⏸ Paused. Tap an arrow or Resume to carry on.",
    bumped: "🐐 A goat bumped you! No worry, tap an arrow to carry on.",
    won: "🎉 Lovely! You picked every jasmine bud in the garden!",
    over: "😊 Good game! Shall we fill another basket?",
    score: "Flowers",
    lives: "Hearts",
    best: "Best",
    pause: "⏸ Pause",
    resume: "▶ Resume",
    restart: "🔄 New game",
  },
  "hi-IN": {
    arrows: "तीर",
    up: "ऊपर",
    down: "नीचे",
    left: "बाएँ",
    right: "दाएँ",
    tab: "चमेली बाग़",
    title: "चमेली बाग़",
    gentle: "🐢 आराम से",
    steady: "🚶 सामान्य गति",
    ready: "शुरू करने के लिए नीचे कोई तीर (▲ ▼ ◀ ▶) दबाएँ।",
    playing: "टोकरी में चमेली की कलियाँ चुनें। बकरियों से बचें!",
    calm: "🌼 गेंदा! बकरियाँ ऊँघ रही हैं। छूने पर वे बाड़े में लौट जाएँगी।",
    paused: "⏸ रुका हुआ है। आगे खेलने के लिए तीर दबाएँ।",
    bumped: "🐐 बकरी ने टक्कर मारी! कोई बात नहीं, तीर दबाकर आगे खेलें।",
    won: "🎉 बहुत सुंदर! आपने बाग़ की सारी चमेली चुन ली!",
    over: "😊 बढ़िया खेला! एक टोकरी और भरें?",
    score: "फूल",
    lives: "मौके",
    best: "सर्वश्रेष्ठ",
    pause: "⏸ रोकें",
    resume: "▶ आगे खेलें",
    restart: "🔄 नया खेल",
  },
  "ml-IN": {
    arrows: "അമ്പടയാളങ്ങൾ",
    up: "മുകളിലേക്ക്",
    down: "താഴേക്ക്",
    left: "ഇടത്",
    right: "വലത്",
    tab: "മുല്ലത്തോട്ടം",
    title: "മുല്ലത്തോട്ടം",
    gentle: "🐢 സാവധാനം",
    steady: "🚶 സാധാരണ വേഗം",
    ready: "തുടങ്ങാൻ താഴെയുള്ള അമ്പടയാളം (▲ ▼ ◀ ▶) അമർത്തുക.",
    playing: "കൊട്ടയിൽ മുല്ലമൊട്ടുകൾ ശേഖരിക്കൂ. ആടുകളെ ശ്രദ്ധിക്കൂ!",
    calm: "🌼 ചെണ്ടുമല്ലി! ആടുകൾ ഉറങ്ങുന്നു. തൊട്ടാൽ അവ കൂട്ടിലേക്ക് മടങ്ങും.",
    paused: "⏸ നിർത്തി. തുടരാൻ അമ്പടയാളം തൊടുക.",
    bumped: "🐐 ആട് ഇടിച്ചു! സാരമില്ല, അമ്പടയാളം തൊട്ട് തുടരൂ.",
    won: "🎉 മനോഹരം! തോട്ടത്തിലെ എല്ലാ മുല്ലയും നിങ്ങൾ പറിച്ചു!",
    over: "😊 നന്നായി കളിച്ചു! ഒരു കൊട്ട കൂടി നിറയ്ക്കാം?",
    score: "പൂക്കൾ",
    lives: "അവസരങ്ങൾ",
    best: "മികച്ചത്",
    pause: "⏸ നിർത്തുക",
    resume: "▶ തുടരുക",
    restart: "🔄 പുതിയ കളി",
  },
  "bn-IN": {
    arrows: "তীর",
    up: "উপরে",
    down: "নিচে",
    left: "বাম",
    right: "ডানে",
    tab: "জুঁই বাগান",
    title: "জুঁই বাগান",
    gentle: "🐢 ধীর গতি",
    steady: "🚶 ধীর গতিতে চলুন।",
    ready: "শুরু করতে নীচের একটি তীরচিহ্ন (অথবা কীবোর্ডের তীরচিহ্নগুলি) ব্যবহার করুন।",
    playing: "তোমার ঝুড়িতে জুঁই ফুল কুড়ো। ছাগলগুলোর দিকে খেয়াল রেখো!",
    calm: "🌼 গাঁদা! ছাগলগুলো ঝিমাচ্ছে। একটিকে স্পর্শ করলে সে তার ঘরে ফিরে যাবে।",
    paused: "⏸ থামানো হয়েছে। চালিয়ে যেতে একটি তীর স্পর্শ করুন অথবা পুনরায় শুরু করুন।",
    bumped: "🐐 একটা ছাগল তোমাকে ধাক্কা দিয়েছে! চিন্তা নেই, চালিয়ে যেতে একটা তীর-এ ট্যাপ করো।",
    won: "🎉 চমৎকার! তুমি বাগানের প্রতিটি জুঁই কুঁড়ি তুলেছ!",
    over: "😊 ভালো খেলেছো! আমরা কি আরেকটা ঝুড়ি ভরবো?",
    score: "ফুল",
    lives: "সুযোগ",
    best: "সেরা",
    pause: "⏸ বিরতি",
    resume: "▶ জীবনবৃত্তান্ত",
    restart: "🔄 নতুন গেম",
  },
  "gu-IN": {
    arrows: "તીર",
    up: "ઉપર",
    down: "નીચે",
    left: "ડાબે",
    right: "જમણે",
    tab: "ચમેલી બાગ",
    title: "ચમેલી બાગ",
    gentle: "🐢 ધીમી ગતિ",
    steady: "🚶 સ્થિર ગતિ",
    ready: "શરૂ કરવા માટે નીચેના તીર પર ટેપ કરો (અથવા કીબોર્ડના તીરનો ઉપયોગ કરો).",
    playing: "તમારી ટોપલીમાં ચમેલીની કળીઓ ભેગી કરો. બકરાંથી સાવધાન રહો!",
    calm: "🌼 ગલગોટા! બકરાં ઊંઘી રહ્યા છે. એકને સ્પર્શ કરો અને તેને પાછું તેના વાડામાં મોકલો.",
    paused: "⏸ થોભ્યા. ચાલુ રાખવા માટે તીર પર ટેપ કરો અથવા ફરી શરૂ કરો.",
    bumped: "🐐 એક બકરી તમને અથડાઈ! ચિંતા કરશો નહીં, આગળ વધવા માટે તીર દબાવો.",
    won: "🎉 સુંદર! તે બગીચામાં જાસ્મિનની દરેક કળી તેણે ચૂંટી!",
    over: "😊 સરસ રમત! શું આપણે બીજી ટોપલી ભરીએ?",
    score: "ફૂલો",
    lives: "તકો",
    best: "શ્રેષ્ઠ",
    pause: "⏸ થોભો",
    resume: "▶ રેઝ્યૂમે",
    restart: "🔄 નવી રમત",
  },
  "kn-IN": {
    arrows: "ಬಾಣಗಳು",
    up: "ಮೇಲೆ",
    down: "ಕೆಳಗೆ",
    left: "ಎಡ",
    right: "ಬಲ",
    tab: "ಮಲ್ಲಿಗೆ ತೋಟ",
    title: "ಮಲ್ಲಿಗೆ ತೋಟ",
    gentle: "🐢 ನಿಧಾನ ಗತಿ",
    steady: "🚶 ಸ್ಥಿರವಾದ ವೇಗ",
    ready: "ಪ್ರಾರಂಭಿಸಲು ಕೆಳಗಿನ ಬಾಣದ ಗುರುತನ್ನು ಒತ್ತಿರಿ (ಅಥವಾ ಕೀಬೋರ್ಡ್ ಬಾಣಗಳನ್ನು ಬಳಸಿ).",
    playing: "ನಿಮ್ಮ ಬುಟ್ಟಿಯಲ್ಲಿ ಮಲ್ಲಿಗೆ ಮೊಗ್ಗುಗಳನ್ನು ಸಂಗ್ರಹಿಸಿ. ಮೇಕೆಗಳ ಬಗ್ಗೆ ಎಚ್ಚರದಿಂದಿರಿ!",
    calm: "🌼 ಚೆಂಡು ಹೂ! ಆಡುಗಳು ನಿದ್ರಿಸುತ್ತಿವೆ. ಒಂದನ್ನು ಮುಟ್ಟಿದರೆ ಅದು ತನ್ನ ಕೊಟ್ಟಿಗೆಗೆ ಹಿಂತಿರುಗುತ್ತದೆ.",
    paused: "⏸ ವಿರಾಮಗೊಳಿಸಲಾಗಿದೆ. ಮುಂದುವರಿಸಲು ಬಾಣದ ಗುರುತನ್ನು ಟ್ಯಾಪ್ ಮಾಡಿ ಅಥವಾ ಪುನರಾರಂಭಿಸಿ.",
    bumped: "🐐 ಒಂದು ಮೇಕೆ ನಿಮಗೆ ಡಿಕ್ಕಿ ಹೊಡೆಯಿತು! ಚಿಂತಿಸಬೇಡಿ, ಮುಂದುವರಿಯಲು ಬಾಣದ ಗುರುತನ್ನು ಟ್ಯಾಪ್ ಮಾಡಿ.",
    won: "🎉 ಮನೋಹರ! ತೋಟದಲ್ಲಿನ ಪ್ರತಿಯೊಂದು ಮಲ್ಲಿಗೆ ಮೊಗ್ಗನ್ನು ಆರಿಸಿದ್ದೀಯಾ!",
    over: "😊 ಚೆನ್ನಾಗಿ ಆಡಿದೆ! ಇನ್ನೊಂದು ಬುಟ್ಟಿ ತುಂಬೋಣವೇ?",
    score: "ಹೂವುಗಳು",
    lives: "ಅವಕಾಶಗಳು",
    best: "ಉತ್ತಮ",
    pause: "⏸ ವಿರಾಮ",
    resume: "▶ ಪುನರಾರಂಭ",
    restart: "🔄 ಹೊಸ ಆಟ",
  },
  "mr-IN": {
    arrows: "बाण",
    up: "वर",
    down: "खालीकडे",
    left: "डावीकडे",
    right: "उजवीकडे",
    tab: "चमेली बाग",
    title: "चमेली बाग",
    gentle: "🐢 हळू चाल",
    steady: "🚶 स्थिर गती",
    ready: "सुरू करण्यासाठी खालील बाणावर टॅप करा (किंवा कीबोर्ड बाणांचा वापर करा).",
    playing: "तुमच्या टोपलीत चमेलीची कळी गोळा करा. बकऱ्यांपासून सावध राहा!",
    calm: "🌼 झेंडू! बकऱ्या डुलक्या घेत आहेत. एकाला स्पर्श करा आणि त्याला परत त्याच्या कुंपणात पाठवा.",
    paused: "⏸ थांबला. पुढे चालू ठेवण्यासाठी बाणावर टॅप करा किंवा पुन्हा सुरू करा.",
    bumped: "🐐 एका बोकडीने तुम्हाला धडक दिली! काळजी करू नका, पुढे जाण्यासाठी बाणावर टॅप करा.",
    won: "🎉 वाह! तू बागेतील प्रत्येक चमेलीची कळी निवडलीस!",
    over: "😊 छान खेळलास! आणखी एक टोपली भरूया का?",
    score: "फुले",
    lives: "संधी",
    best: "उत्कृष्ट",
    pause: "⏸ थांबा",
    resume: "▶ >> resume",
    restart: "🔄 नवीन खेळ",
  },
  "od-IN": {
    arrows: "ତୀର",
    up: "ଉପରକୁ",
    down: "ତଳକୁ",
    left: "ବାମ",
    right: "ଡାହାଣ",
    tab: "ମଲ୍ଲୀ ବଗିଚା",
    title: "ମଲ୍ଲୀ ବଗିଚା",
    gentle: "🐢 ଧୀର ଗତି",
    steady: "🚶 ଧୀର ଗତିରେ ଚାଲ |",
    ready: "ଆରମ୍ଭ କରିବା ପାଇଁ ତଳେ ଥିବା ଏକ ତୀରକୁ ଟ୍ୟାପ୍ କରନ୍ତୁ (କିମ୍ବା କୀବୋର୍ଡ ତୀର ବ୍ୟବହାର କରନ୍ତୁ)।",
    playing: "ତୁମର ଟୋକେଇରେ ମଲ୍ଲୀ କଢ଼ିଗୁଡ଼ିକୁ ସଂଗ୍ରହ କର। ଛେଳିମାନଙ୍କୁ ଦେଖ!",
    calm: "🌼 ଗେଣ୍ଡୁ ଫୁଲ! ଛେଳିମାନେ ଶୋଇଛନ୍ତି। ଗୋଟିଏକୁ ଛୁଇଁଦିଅ, ସେ ଫେରିଯିବ।",
    paused: "⏸ ବିରତି। ଆଗକୁ ବଢ଼ିବା ପାଇଁ ଏକ ତୀର ଚିହ୍ନ ଛୁଇଁ ଦିଅନ୍ତୁ କିମ୍ବା ପୁଣି ଆରମ୍ଭ କରନ୍ତୁ।",
    bumped: "🐐 ଗୋଟିଏ ଛେଳି ତୁମକୁ ଧକ୍କା ଦେଲା! ଚିନ୍ତା କରନାହିଁ, ଆଗକୁ ବଢିବା ପାଇଁ ଏକ ତୀର ଟାପ୍ କର।",
    won: "🎉 ପ୍ରିୟ! ତୁମେ ବଗିଚାରେ ଥିବା ସମସ୍ତ ମଲ୍ଲୀ କଢ଼ି ତୋଳି ଆଣିଛ!",
    over: "😊 ବଢ଼ିଆ ଖେଳ! ଆଉ ଗୋଟିଏ ଟୋକେଇ ଭରିବା କି?",
    score: "ଫୁଲଗୁଡ଼ିକ",
    lives: "ସୁଯୋଗ",
    best: "ସର୍ବୋତ୍ତମ",
    pause: "⏸ paused",
    resume: "▶ ନିଜର ବୃତ୍ତିଗତ ଜୀବନର ସାରାଂଶ ଦିଅନ୍ତୁ",
    restart: "🔄 ନୂଆ ଖେଳ",
  },
  "pa-IN": {
    arrows: "ਤੀਰ",
    up: "ਉੱਪਰ",
    down: "ਹੇਠਾਂ",
    left: "ਖੱਬਾ",
    right: "ਸੱਜਾ",
    tab: "ਚਮੇਲੀ ਬਾਗ",
    title: "ਚਮੇਲੀ ਬਾਗ",
    gentle: "🐢 ਹੌਲੀ ਰਫ਼ਤਾਰ",
    steady: "🚶 ਸਥਿਰ ਰਫ਼ਤਾਰ ਨਾਲ ਚੱਲੋ।",
    ready: "ਸ਼ੁਰੂ ਕਰਨ ਲਈ ਹੇਠਾਂ ਇੱਕ ਤੀਰ 'ਤੇ ਟੈਪ ਕਰੋ (ਜਾਂ ਕੀਬੋਰਡ ਤੀਰਾਂ ਦੀ ਵਰਤੋਂ ਕਰੋ)।",
    playing: "ਆਪਣੀ ਟੋਕਰੀ ਵਿੱਚ ਚਮੇਲੀ ਦੇ ਫੁੱਲ ਇਕੱਠੇ ਕਰੋ। ਬੱਕਰੀਆਂ ਤੋਂ ਬਚੋ!",
    calm: "🌼 ਗੇਂਦਾ! ਬੱਕਰੀਆਂ ਝਪਕ ਰਹੀਆਂ ਹਨ। ਇੱਕ ਨੂੰ ਛੂਹੋ ਤਾਂ ਕਿ ਉਹ ਵਾਪਸ ਆਪਣੇ ਵਾੜੇ ਵਿੱਚ ਚਲੀ ਜਾਵੇ।",
    paused: "⏸ paused. ਜਾਰੀ ਰੱਖਣ ਲਈ ਇੱਕ ਤੀਰ 'ਤੇ ਟੈਪ ਕਰੋ ਜਾਂ ਮੁੜ ਸ਼ੁਰੂ ਕਰੋ।",
    bumped: "🐐 ਇੱਕ ਬੱਕਰੀ ਨੇ ਤੁਹਾਨੂੰ ਟੱਕਰ ਮਾਰੀ! ਕੋਈ ਗੱਲ ਨਹੀਂ, ਅੱਗੇ ਵਧਣ ਲਈ ਇੱਕ ਤੀਰ 'ਤੇ ਟੈਪ ਕਰੋ।",
    won: "🎉 वाह! ਤੁਸੀਂ ਬਾਗ ਵਿੱਚੋਂ ਹਰ ਚਮੇਲੀ ਦਾ ਫੁੱਲ ਚੁੱਕ ਲਿਆ!",
    over: "😊 ਵਧੀਆ ਖੇਡ! ਕੀ ਸਾਨੂੰ ਇੱਕ ਹੋਰ ਟੋਕਰੀ ਭਰਨੀ ਚਾਹੀਦੀ ਹੈ?",
    score: "ਫੁੱਲ",
    lives: "ਮੌਕੇ",
    best: "ਸਭ ਤੋਂ ਵਧੀਆ",
    pause: "⏸ paused",
    resume: "▶ ਰੈਜ਼ਿਊਮੇ",
    restart: "🔄 ਨਵੀਂ ਗੇਮ",
  },
  "te-IN": {
    arrows: "బాణాలు",
    up: "పైకి",
    down: "కిందకు",
    left: "ఎడమ",
    right: "కుడి",
    tab: "మల్లె తోట",
    title: "మల్లె తోట",
    gentle: "🐢 నెమ్మదిగా నడవడం",
    steady: "🚶 స్థిరమైన వేగం",
    ready: "ప్రారంభించడానికి క్రింద ఉన్న బాణం గుర్తును నొక్కండి (లేదా కీబోర్డ్ బాణాలను ఉపయోగించండి).",
    playing: "నీ బుట్టలో మల్లె మొగ్గలను సేకరించు. మేకల కోసం చూడు!",
    calm: "🌼 బంతిపూ! మేకలు కునుకు తీస్తున్నాయి. ఒకదాన్ని తాకితే అది తిరిగి తన పెన్నుకు వెళ్తుంది.",
    paused: "⏸ విరామం ఇవ్వబడింది. కొనసాగించడానికి ఒక బాణం గుర్తును నొక్కండి లేదా తిరిగి ప్రారంభించండి.",
    bumped: "🐐 ఒక మేక మిమ్మల్ని ఢీకొట్టింది! చింతించకండి, కొనసాగించడానికి ఒక బాణం గుర్తును నొక్కండి.",
    won: "🎉 చక్కగా ఉంది! తోటలోని మల్లె మొగ్గలన్నీ నువ్వు ఏరివేశావు!",
    over: "😊 బాగా ఆడావు! ఇంకో బుట్ట నింపుదామా?",
    score: "పువ్వులు",
    lives: "అవకాశాలు",
    best: "ఉత్తమమైనది",
    pause: "⏸ విరామం",
    resume: "▶ సారాంశం",
    restart: "🔄 కొత్త ఆట",
  },
};

export const gardenStrings = (lang) => STRINGS[lang] ?? STRINGS["en-IN"];

const LAYOUT = [
  "###############",
  "#m...........m#",
  "#.##.##.##.##.#",
  "#.............#",
  "#.#.###.###.#.#",
  "#.#.........#.#",
  "#.##.#   #.##.#",
  "#....# G #....#",
  "#.##.##.##.##.#",
  "#......B......#",
  "#.###.#.#.###.#",
  "#...#.#.#.#...#",
  "#.............#",
  "#m...#.#.#...m#",
  "###############",
];

const SIZE = 15;
const CELL = 32;
const START = { r: 9, c: 7 };
const PEN = { r: 7, c: 7 };
const DIRS = { up: [-1, 0], down: [1, 0], left: [0, -1], right: [0, 1] };
const OPPOSITE = { up: "down", down: "up", left: "right", right: "left" };
const COATS = [
  { coat: "#f7f1e3", patch: "#8a5a2b" },
  { coat: "#5a4632", patch: "#2b2118" },
  { coat: "#d9b98a", patch: "#7a4f22" },
];
const BEST_KEY = "raagGardenBest";

const game = {
  pace: "gentle",
  grid: [],
  left: 0,
  score: 0,
  best: Number(localStorage.getItem(BEST_KEY)) || 0,
  lives: 3,
  status: "ready",
  calm: 0,
  basket: { ...START, dir: "left", next: "left" },
  goats: [],
  timer: null,
  onWin: null,
  lang: "ta-IN",
};

const open = (r, c) => r >= 0 && r < SIZE && c >= 0 && c < SIZE && game.grid[r][c] !== "#";
const distance = (r, c) => Math.abs(r - game.basket.r) + Math.abs(c - game.basket.c);

function place() {
  game.basket = { ...START, dir: "left", next: "left" };
  const count = game.pace === "gentle" ? 2 : 3;
  const spots = [{ r: 7, c: 7, dir: "up" }, { r: 7, c: 6, dir: "up" }, { r: 7, c: 8, dir: "up" }];
  game.goats = spots.slice(0, count).map((g, i) => ({ ...g, ...COATS[i] }));
}

export function initGarden(pace = game.pace) {
  stopGardenLoop();
  game.pace = pace;
  game.left = 0;
  game.grid = LAYOUT.map((row) =>
    Array.from(row, (ch) => {
      if (ch === "." || ch === "m") game.left += 1;
      return ch === "." || ch === "m" || ch === "#" ? ch : " ";
    }),
  );
  game.score = 0;
  game.lives = 3;
  game.calm = 0;
  game.status = "ready";
  place();
}

export function stopGardenLoop() {
  clearInterval(game.timer);
  game.timer = null;
}

function startLoop() {
  stopGardenLoop();
  game.timer = setInterval(tick, game.pace === "gentle" ? 320 : 230);
}

function step(ent, dir) {
  const [dr, dc] = DIRS[dir];
  if (!open(ent.r + dr, ent.c + dc)) return false;
  ent.r += dr;
  ent.c += dc;
  ent.dir = dir;
  return true;
}

function wander(goat) {
  const ways = Object.keys(DIRS).filter((d) => open(goat.r + DIRS[d][0], goat.c + DIRS[d][1]));
  const forward = ways.filter((d) => d !== OPPOSITE[goat.dir]);
  const pool = forward.length ? forward : ways;
  if (!pool.length) return;
  const near = (d) => distance(goat.r + DIRS[d][0], goat.c + DIRS[d][1]);
  let choice = pool[Math.floor(Math.random() * pool.length)];
  if (game.calm > 0) {
    if (Math.random() < 0.7) choice = [...pool].sort((a, b) => near(b) - near(a))[0];
  } else if (Math.random() < (game.pace === "gentle" ? 0.4 : 0.6)) {
    choice = [...pool].sort((a, b) => near(a) - near(b))[0];
  }
  step(goat, choice);
}

function meet() {
  for (const goat of game.goats) {
    if (goat.r !== game.basket.r || goat.c !== game.basket.c) continue;
    if (game.calm > 0) {
      game.score += 100;
      Object.assign(goat, PEN, { dir: "up" });
      continue;
    }
    game.lives -= 1;
    stopGardenLoop();
    game.status = game.lives <= 0 ? "over" : "bumped";
    if (game.status === "bumped") place();
    paint();
    return true;
  }
  return false;
}

function pick() {
  const { r, c } = game.basket;
  const ch = game.grid[r][c];
  if (ch !== "." && ch !== "m") return;
  game.grid[r][c] = " ";
  game.left -= 1;
  game.score += ch === "m" ? 50 : 10;
  if (ch === "m") game.calm = game.pace === "gentle" ? 30 : 22;
  if (game.score > game.best) {
    game.best = game.score;
    localStorage.setItem(BEST_KEY, String(game.best));
  }
}

function tick() {
  if (game.status !== "playing") return;
  const b = game.basket;
  if (open(b.r + DIRS[b.next][0], b.c + DIRS[b.next][1])) b.dir = b.next;
  step(b, b.dir);
  pick();
  if (game.left <= 0) {
    game.status = "won";
    stopGardenLoop();
    game.onWin?.();
    return paint();
  }
  if (meet()) return;
  if (!(game.calm > 0 && game.calm % 2 === 1)) game.goats.forEach(wander);
  if (game.calm > 0) game.calm -= 1;
  if (meet()) return;
  paint();
}

export function steerGarden(dir) {
  if (!DIRS[dir] || game.status === "won" || game.status === "over") return;
  const b = game.basket;
  b.next = dir;
  if (open(b.r + DIRS[dir][0], b.c + DIRS[dir][1])) b.dir = dir;
  if (game.status !== "playing") {
    game.status = "playing";
    startLoop();
  }
  paint();
}

export function togglePauseGarden() {
  if (game.status === "playing") {
    game.status = "paused";
    stopGardenLoop();
  } else if (game.status !== "won" && game.status !== "over") {
    game.status = "playing";
    startLoop();
  }
  paint();
}

function banner(t) {
  if (game.status === "won") return [t.won, "win"];
  if (game.status === "over") return [t.over, "gentle"];
  if (game.status === "bumped") return [t.bumped, "gentle"];
  if (game.status === "paused") return [t.paused, "gentle"];
  if (game.calm > 0) return [t.calm, "win"];
  return [game.status === "playing" ? t.playing : t.ready, ""];
}

function syncHud() {
  const t = gardenStrings(game.lang);
  const set = (id, text) => {
    const node = $(id);
    if (node) node.textContent = text;
  };
  set("#garden-score", String(game.score));
  set("#garden-best", String(game.best));
  set("#garden-lives", "❤️".repeat(Math.max(0, game.lives)) || "—");
  const pause = $("#garden-pause");
  if (pause) {
    pause.textContent = game.status === "playing" ? t.pause : t.resume;
    pause.disabled = game.status === "won" || game.status === "over";
  }
  const note = $("#garden-banner");
  if (note) {
    const [text, tone] = banner(t);
    note.className = `status-banner ${tone}`.trim();
    note.textContent = text;
  }
}

function hedge(ctx, x, y) {
  ctx.fillStyle = "#3f6b34";
  ctx.beginPath();
  ctx.roundRect(x + 1.5, y + 1.5, CELL - 3, CELL - 3, 7);
  ctx.fill();
  ctx.fillStyle = "#5c8f45";
  for (const [ox, oy] of [[9, 10], [21, 9], [15, 20], [8, 23], [24, 22]]) {
    ctx.beginPath();
    ctx.arc(x + ox, y + oy, 3.4, 0, Math.PI * 2);
    ctx.fill();
  }
}

function jasmine(ctx, x, y) {
  ctx.fillStyle = "#ffffff";
  for (let i = 0; i < 5; i++) {
    const a = (i / 5) * Math.PI * 2 - Math.PI / 2;
    ctx.beginPath();
    ctx.ellipse(x + Math.cos(a) * 3.4, y + Math.sin(a) * 3.4, 2.6, 1.8, a, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.fillStyle = "#f0ab2a";
  ctx.beginPath();
  ctx.arc(x, y, 1.6, 0, Math.PI * 2);
  ctx.fill();
}

function marigold(ctx, x, y) {
  for (const [rad, color] of [[9, "#d9731c"], [6.5, "#f08a1c"], [4, "#f7b42c"]]) {
    ctx.fillStyle = color;
    ctx.beginPath();
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * Math.PI * 2;
      const rr = i % 2 ? rad * 0.78 : rad;
      ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr);
    }
    ctx.closePath();
    ctx.fill();
  }
}

function basket(ctx, x, y) {
  ctx.strokeStyle = "#7a4f22";
  ctx.lineWidth = 2.4;
  ctx.beginPath();
  ctx.arc(x, y - 1, 8.5, Math.PI, 0);
  ctx.stroke();
  ctx.fillStyle = "#c68a3e";
  ctx.beginPath();
  ctx.moveTo(x - 12, y - 1);
  ctx.lineTo(x + 12, y - 1);
  ctx.lineTo(x + 8, y + 12);
  ctx.lineTo(x - 8, y + 12);
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle = "#8a5a2b";
  ctx.lineWidth = 1.2;
  for (const yy of [3, 7]) {
    ctx.beginPath();
    ctx.moveTo(x - 11 + yy / 3, y + yy);
    ctx.lineTo(x + 11 - yy / 3, y + yy);
    ctx.stroke();
  }
  jasmine(ctx, x - 5, y - 3);
  jasmine(ctx, x + 4, y - 4);
}

function goat(ctx, x, y, g, dozing) {
  ctx.strokeStyle = "#6b5a44";
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  ctx.moveTo(x - 4, y - 7);
  ctx.quadraticCurveTo(x - 9, y - 15, x - 3, y - 15);
  ctx.moveTo(x + 4, y - 7);
  ctx.quadraticCurveTo(x + 9, y - 15, x + 3, y - 15);
  ctx.stroke();
  ctx.fillStyle = dozing ? "#c9c3b6" : g.coat;
  ctx.beginPath();
  ctx.ellipse(x - 10, y - 3, 5, 2.6, -0.5, 0, Math.PI * 2);
  ctx.ellipse(x + 10, y - 3, 5, 2.6, 0.5, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.ellipse(x, y, 8, 10.5, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = g.patch;
  ctx.beginPath();
  ctx.ellipse(x, y + 7, 5, 3.6, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#2b2118";
  ctx.strokeStyle = "#2b2118";
  ctx.lineWidth = 1.6;
  if (dozing) {
    ctx.beginPath();
    ctx.moveTo(x - 5, y - 1);
    ctx.lineTo(x - 1.5, y - 1);
    ctx.moveTo(x + 1.5, y - 1);
    ctx.lineTo(x + 5, y - 1);
    ctx.stroke();
    ctx.fillStyle = "#1b3366";
    ctx.font = "bold 10px sans-serif";
    ctx.fillText("z", x + 9, y - 10);
  } else {
    ctx.beginPath();
    ctx.arc(x - 3.2, y - 1, 1.6, 0, Math.PI * 2);
    ctx.arc(x + 3.2, y - 1, 1.6, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawBoard() {
  const canvas = $("#garden-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#efe2bf";
  ctx.fillRect(0, 0, SIZE * CELL, SIZE * CELL);
  for (let r = 0; r < SIZE; r++) {
    for (let c = 0; c < SIZE; c++) {
      const x = c * CELL;
      const y = r * CELL;
      const ch = game.grid[r]?.[c];
      if (ch === "#") hedge(ctx, x, y);
      else if (ch === ".") jasmine(ctx, x + CELL / 2, y + CELL / 2);
      else if (ch === "m") marigold(ctx, x + CELL / 2, y + CELL / 2);
    }
  }
  ctx.strokeStyle = "#a8773a";
  ctx.setLineDash([4, 4]);
  ctx.lineWidth = 2;
  ctx.strokeRect(6 * CELL + 2, 6 * CELL + 2, 3 * CELL - 4, 2 * CELL - 4);
  ctx.setLineDash([]);
  basket(ctx, game.basket.c * CELL + CELL / 2, game.basket.r * CELL + CELL / 2);
  for (const g of game.goats) goat(ctx, g.c * CELL + CELL / 2, g.r * CELL + CELL / 2 + 2, g, game.calm > 0);
}

function paint() {
  syncHud();
  drawBoard();
}

export function renderGarden(lang, onWin) {
  game.lang = lang;
  game.onWin = onWin;
  if (!game.grid.length) initGarden("gentle");
  const t = gardenStrings(lang);
  const px = SIZE * CELL;
  return html`
    <div class="game-bar">
      <h2>🌼 ${t.title}</h2>
      <div class="mode-pills">
        <button type="button" class="mode-pill" data-garden-pace="gentle" aria-pressed="${game.pace === "gentle"}">${t.gentle}</button>
        <button type="button" class="mode-pill" data-garden-pace="steady" aria-pressed="${game.pace === "steady"}">${t.steady}</button>
      </div>
    </div>
    <div class="status-banner" id="garden-banner">${t.ready}</div>
    <div class="garden-wrap">
      <div class="garden-hud">
        <span class="score-chip">${t.score}: <strong id="garden-score">${game.score}</strong></span>
        <span class="score-chip">${t.lives}: <strong id="garden-lives">${"❤️".repeat(Math.max(0, game.lives))}</strong></span>
        <span class="score-chip">${t.best}: <strong id="garden-best">${game.best}</strong></span>
      </div>
      <div class="garden-frame" id="garden-swipe">
        <canvas class="garden-canvas" id="garden-canvas" width="${px}" height="${px}" aria-label="${t.title}"></canvas>
      </div>
      <div class="garden-dpad" role="group" aria-label="${t.arrows}">
        <button type="button" class="dpad-btn dpad-up" data-garden-dir="up" aria-label="${t.up}">▲</button>
        <button type="button" class="dpad-btn dpad-left" data-garden-dir="left" aria-label="${t.left}">◀</button>
        <button type="button" class="dpad-btn dpad-down" data-garden-dir="down" aria-label="${t.down}">▼</button>
        <button type="button" class="dpad-btn dpad-right" data-garden-dir="right" aria-label="${t.right}">▶</button>
      </div>
    </div>
    <div class="game-controls">
      <button type="button" class="btn" id="garden-pause" data-action="garden-pause">${game.status === "playing" ? t.pause : t.resume}</button>
      <button type="button" class="btn primary" data-action="garden-reset">${t.restart}</button>
    </div>`;
}

export function mountGarden() {
  paint();
  const frame = $("#garden-swipe");
  if (!frame || frame.dataset.bound) return;
  frame.dataset.bound = "1";
  let sx = 0;
  let sy = 0;
  frame.addEventListener("pointerdown", (e) => {
    sx = e.clientX;
    sy = e.clientY;
  });
  frame.addEventListener("pointerup", (e) => {
    const dx = e.clientX - sx;
    const dy = e.clientY - sy;
    if (Math.max(Math.abs(dx), Math.abs(dy)) < 22) return;
    if (Math.abs(dx) > Math.abs(dy)) steerGarden(dx > 0 ? "right" : "left");
    else steerGarden(dy > 0 ? "down" : "up");
  });
}
