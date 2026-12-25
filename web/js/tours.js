const s = (target, title, text) => ({ target, title, text });

export const ELDER_TOUR = [
  s(null,
    { "en-IN": "Welcome", "ta-IN": "வணக்கம்", "hi-IN": "नमस्ते", "ml-IN": "നമസ്കാരം" },
    { "en-IN": "This is your page. Everything here is one tap away.", "ta-IN": "இது உங்கள் பக்கம். எல்லாமே ஒரு தொடுதலில்.", "hi-IN": "यह आपका पन्ना है। सब कुछ एक छूने पर।", "ml-IN": "ഇത് നിങ്ങളുടെ പേജാണ്. എല്ലാം ഒരു തൊടലിൽ." }),
  s("#contacts",
    { "en-IN": "Call family", "ta-IN": "குடும்பத்தை அழைக்க", "hi-IN": "परिवार को फ़ोन", "ml-IN": "കുടുംബത്തെ വിളിക്കാൻ" },
    { "en-IN": "Tap a name. The call starts right away.", "ta-IN": "பெயரைத் தொடுங்கள். அழைப்பு உடனே போகும்.", "hi-IN": "नाम छुएँ। फ़ोन तुरंत लगेगा।", "ml-IN": "പേര് തൊടുക. വിളി ഉടൻ പോകും." }),
  s("#messages",
    { "en-IN": "Messages", "ta-IN": "செய்திகள்", "hi-IN": "संदेश", "ml-IN": "സന്ദേശങ്ങൾ" },
    { "en-IN": "Letters from family. Tap Listen to hear them.", "ta-IN": "குடும்பத்தின் கடிதங்கள். கேட்க 'கேளுங்கள்' தொடுங்கள்.", "hi-IN": "परिवार के संदेश। सुनने के लिए 'सुनें' छुएँ।", "ml-IN": "കുടുംബത്തിന്റെ കത്തുകൾ. കേൾക്കാൻ 'കേൾക്കുക' തൊടുക." }),
  s("#voice-notes",
    { "en-IN": "Send your voice", "ta-IN": "உங்கள் குரலை அனுப்ப", "hi-IN": "अपनी आवाज़ भेजें", "ml-IN": "ശബ്ദം അയയ്ക്കാൻ" },
    { "en-IN": "Tap a name, speak, then tap Send.", "ta-IN": "பெயரைத் தொட்டு, பேசி, அனுப்பு தொடுங்கள்.", "hi-IN": "नाम छुएँ, बोलें, फिर भेजें छुएँ।", "ml-IN": "പേര് തൊട്ട്, സംസാരിച്ച്, അയയ്ക്കുക തൊടുക." }),
  s("#assistant-card",
    { "en-IN": "Talk to Sneham", "ta-IN": "ஸ்நேகத்திடம் பேசுங்கள்", "hi-IN": "स्नेहम से बात करें", "ml-IN": "സ്നേഹത്തോട് സംസാരിക്കൂ" },
    { "en-IN": "Press the mic and say who to call. You can also ask for a song, a riddle or a recipe.", "ta-IN": "மைக்கை அழுத்தி யாரை அழைக்க வேண்டும் என்று சொல்லுங்கள். பாட்டு, விடுகதை, சமையல் குறிப்பும் கேட்கலாம்.", "hi-IN": "माइक दबाकर बोलें किसे फ़ोन करना है। गाना, पहेली या नुस्खा भी पूछ सकती हैं।", "ml-IN": "മൈക്ക് അമർത്തി ആരെ വിളിക്കണമെന്ന് പറയൂ. പാട്ട്, കടങ്കഥ, പാചകക്കുറിപ്പും ചോദിക്കാം." }),
  s("#games-link",
    { "en-IN": "Games", "ta-IN": "விளையாட்டு", "hi-IN": "खेल", "ml-IN": "കളികൾ" },
    { "en-IN": "Tap here to play puzzles whenever you like.", "ta-IN": "விரும்பும்போது புதிர் விளையாட இங்கே தொடுங்கள்.", "hi-IN": "जब मन करे, पहेलियाँ खेलने के लिए यहाँ छुएँ।", "ml-IN": "ഇഷ്ടമുള്ളപ്പോൾ കളിക്കാൻ ഇവിടെ തൊടുക." }),
  s(".elder-top-bar .lang-pick",
    { "en-IN": "Language", "ta-IN": "மொழி", "hi-IN": "भाषा", "ml-IN": "ഭാഷ" },
    { "en-IN": "Change the language here. Tap ? to see this again.", "ta-IN": "மொழியை இங்கே மாற்றலாம். மீண்டும் பார்க்க ? தொடுங்கள்.", "hi-IN": "भाषा यहाँ बदलें। फिर देखने के लिए ? छुएँ।", "ml-IN": "ഭാഷ ഇവിടെ മാറ്റാം. വീണ്ടും കാണാൻ ? തൊടുക." }),
];

export const GAMES_TOUR = [
  s(".game-tabs",
    { "en-IN": "Pick a game", "ta-IN": "விளையாட்டைத் தேர்ந்தெடுங்கள்", "hi-IN": "खेल चुनें", "ml-IN": "കളി തിരഞ്ഞെടുക്കൂ" },
    { "en-IN": "Tic-tac-toe, sudoku, crossword or Jasmine Garden. Tap one to start.", "ta-IN": "கட்டம், சுடோகு, குறுக்கெழுத்து அல்லது மல்லிகைத் தோட்டம். ஒன்றைத் தொடுங்கள்.", "hi-IN": "टिक-टैक-टो, सुडोकू, क्रॉसवर्ड या चमेली बाग़। एक छुएँ।", "ml-IN": "ടിക്-ടാക്-ടോ, സുഡോകു, ക്രോസ്‌വേഡ്, മുല്ലത്തോട്ടം. ഒന്ന് തൊടുക." }),
  s("#stage",
    { "en-IN": "No hurry", "ta-IN": "அவசரம் இல்லை", "hi-IN": "कोई जल्दी नहीं", "ml-IN": "തിരക്കില്ല" },
    { "en-IN": "There is no timer. Use Hint whenever you are stuck.", "ta-IN": "நேரக் கணக்கு இல்லை. தேவைப்பட்டால் உதவி தொடுங்கள்.", "hi-IN": "कोई टाइमर नहीं। अटकें तो संकेत छुएँ।", "ml-IN": "സമയപരിധിയില്ല. സഹായം വേണമെങ്കിൽ സൂചന തൊടുക." }),
  s("#more-games",
    { "en-IN": "More puzzles", "ta-IN": "மேலும் புதிர்கள்", "hi-IN": "और पहेलियाँ", "ml-IN": "കൂടുതൽ കളികൾ" },
    { "en-IN": "Wordle and daily crosswords open on their own websites.", "ta-IN": "வேர்டில், தினசரி குறுக்கெழுத்து அவற்றின் இணையதளத்தில் திறக்கும்.", "hi-IN": "वर्डल और रोज़ के क्रॉसवर्ड अपनी वेबसाइट पर खुलेंगे।", "ml-IN": "വേർഡിലും ദിവസേനയുള്ള ക്രോസ്‌വേഡും അവയുടെ സൈറ്റിൽ തുറക്കും." }),
];

const en = (text) => ({ "en-IN": text });
const a = (target, title, text) => s(target, en(title), en(text));

export const HOME_TOUR = [
  a(".home-logo", "Welcome to Raag", "You look after Amma from here. This takes a minute."),
  a("#start-demo", "Start", "Start the demo family to try everything, or add your own people under Family."),
  a("#features", "Every section", "Calls, reminders, medical records, bills, orders and apps. Tap a tile to open it."),
  a("#elder-link", "Amma's screen", "Opens exactly what Amma sees on her phone."),
  a("#switch-role", "Hand over the phone", "Choose Amma here and this phone opens her screen from then on."),
];

export const FAMILY_TOUR = [
  a(".brand-head", "Family Hub", "Everything about Amma's care lives here."),
  a("#page", "Sections", "Open a section: calls, reminders, medical, money or family."),
  a("#subnav", "Tabs", "Each section has tabs. Bills, expenses, orders and app choices sit together."),
  a(null, "Add your people", "Under Family, use Add member for each child, relative and Amma. Add a photo so Amma knows the face."),
  a("#clock-toggle", "Demo clock", "Jump the time to watch reminders and check-in calls happen."),
  a("#lang", "Language", "Switch the hub language. Tap ? any time to see this again."),
];
