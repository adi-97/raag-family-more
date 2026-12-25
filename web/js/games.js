import { $, $$, api, html, join } from "./lib.js";
import { pickerOptions, storedLanguage } from "./languages.js";
import { gardenStrings, initGarden, mountGarden, renderGarden, steerGarden, stopGardenLoop, togglePauseGarden } from "./garden.js";

const LANG_KEY = "elderLang";

const UI = {
  "ta-IN": {
    back: "← அம்மா பக்கம்",
    kicker: "தினசரி புதிர் பக்கம் · நிதானமான பயிற்சி",
    title: "மூளைக்கு இனிய விளையாட்டுகள்",
    sub: "அவசரம் இல்லை, நேரக் கணக்கு இல்லை — நிதானமாக விளையாடுங்கள்.",
    ttt: "கட்டம் (X · O)",
    sudoku: "சுடோகு (Sudoku)",
    cross: "குறுக்கெழுத்து",
    vsAi: "🤖 ராகத்துடன்",
    vsFam: "👧 பேரப்பிள்ளையுடன் (2 பேர்)",
    yourTurn: "உங்கள் முறை (X) — ஒரு கட்டத்தைத் தொடவும்",
    aiTurn: "ராகம் யோசிக்கிறது (O)…",
    p1Turn: "முதல் ஆள் முறை (X)",
    p2Turn: "இரண்டாம் ஆள் முறை (O)",
    youWon: "🎉 அருமை! நீங்கள் வென்றீர்கள்!",
    aiWon: "😊 ராகம் வென்றது! இன்னொரு முறை ஆடுவோமா?",
    p1Won: "🎉 X வென்றது!",
    p2Won: "🎉 O வென்றது!",
    draw: "🤝 சமநிலை! நன்றாக விளையாடினீர்கள்.",
    newGame: "🔄 புதிய ஆட்டம்",
    you: "நீங்கள் (X)",
    opp: "எதிர் (O)",
    ties: "சமம்",
    s4: "எளிய 4×4",
    s9: "வழக்கமான 9×9",
    sPrompt: "ஒரு கட்டத்தைத் தொட்டு, கீழே உள்ள எண்ணை அழுத்தவும்.",
    sHint: "💡 உதவி (1 எண்)",
    sCheck: "✓ சரிபார்",
    sNew: "🔄 வேறு புதிர்",
    sErase: "⌫ அழி",
    sGood: "✨ இதுவரை எல்லாம் சரியாக உள்ளது! தொடருங்கள்.",
    sConflict: "⚠️ சிவப்பு கட்டத்தில் ஒரே எண் மீண்டும் வந்துள்ளது.",
    sWon: "🎉 வாழ்த்துகள்! சுடோகு புதிரை முழுமையாக முடித்துவிட்டீர்கள்!",
    cwPuzzle: "புதிர்",
    cwPrompt: "குறிப்பைத் தொட்டு ஆங்கில எழுத்துக்களை நிரப்பவும் (உதவி பொத்தானும் உண்டு).",
    cwAcross: "இடமிருந்து வலம் (Across)",
    cwDown: "மேலிருந்து கீழ் (Down)",
    cwFlip: "↔ திசை மாற்று",
    cwHint: "💡 1 எழுத்து உதவி",
    cwCheck: "✓ சரிபார்",
    cwNext: "🔄 அடுத்த புதிர்",
    cwErase: "⌫ அழி",
    cwWon: "🎉 அருமை! குறுக்கெழுத்துப் புதிரை முடித்துவிட்டீர்கள்!",
    cwGood: "✨ சிவப்பு கட்டம் எதுவும் இல்லை — நன்றாகப் போகிறது!",
    footElder: "👵 அம்மா பக்கம்",
    footFamily: "🏡 குடும்ப பக்கம்",
  },
  "en-IN": {
    back: "← Back to Amma's screen",
    kicker: "Daily Puzzle Corner · Calm & Unhurried",
    title: "Gentle Mind Games",
    sub: "No timers, no rush, no scores to lose — just a pleasant workout for the mind.",
    ttt: "Tic-Tac-Toe",
    sudoku: "Sudoku",
    cross: "Crossword",
    vsAi: "🤖 Play with Raag",
    vsFam: "👧 Two Players (with family)",
    yourTurn: "Your turn (X) — tap any open square",
    aiTurn: "Raag is thinking (O)…",
    p1Turn: "Player X's turn",
    p2Turn: "Player O's turn",
    youWon: "🎉 Wonderful! You won the round!",
    aiWon: "😊 Raag won this one! Shall we play another?",
    p1Won: "🎉 Player X wins!",
    p2Won: "🎉 Player O wins!",
    draw: "🤝 It's a friendly draw! Well played.",
    newGame: "🔄 Play again",
    you: "You (X)",
    opp: "Opponent (O)",
    ties: "Draws",
    s4: "Gentle 4×4",
    s9: "Classic 9×9",
    sPrompt: "Tap an empty box on the board, then tap a number below.",
    sHint: "💡 Fill 1 hint",
    sCheck: "✓ Check board",
    sNew: "🔄 New puzzle",
    sErase: "⌫ Clear",
    sGood: "✨ Looking good so far — no mistakes!",
    sConflict: "⚠️ Highlighted boxes have a repeated number in the same row, column, or box.",
    sWon: "🎉 Bravo! You solved the entire Sudoku!",
    cwPuzzle: "Puzzle",
    cwPrompt: "Tap any clue or square, then tap letters below to fill the word.",
    cwAcross: "Across →",
    cwDown: "Down ↓",
    cwFlip: "↔ Switch Across/Down",
    cwHint: "💡 Reveal 1 letter",
    cwCheck: "✓ Check letters",
    cwNext: "🔄 Next crossword",
    cwErase: "⌫ Erase",
    cwWon: "🎉 Splendid! You completed the crossword!",
    cwGood: "✨ Every filled letter looks right so far!",
    footElder: "👵 Amma's screen",
    footFamily: "🏡 Family Hub",
  },
  "hi-IN": {
    back: "← अम्मा की स्क्रीन",
    kicker: "दैनिक पहेली कोना · शांत और सुकून भरा",
    title: "मन और दिमाग़ के सरल खेल",
    sub: "न कोई घड़ी, न कोई जल्दबाज़ी — आराम से खेलिए।",
    ttt: "जीरो-कांटा (X · O)",
    sudoku: "सुडोकू (Sudoku)",
    cross: "वर्ग पहेली (Crossword)",
    vsAi: "🤖 राग के साथ खेलें",
    vsFam: "👧 दो खिलाड़ी (बच्चों के साथ)",
    yourTurn: "आपकी बारी (X) — किसी खाली खाने को दबाएँ",
    aiTurn: "राग सोच रहा है (O)…",
    p1Turn: "खिलाड़ी X की बारी",
    p2Turn: "खिलाड़ी O की बारी",
    youWon: "🎉 बहुत बढ़िया! आप जीत गए!",
    aiWon: "😊 इस बार राग जीता! एक बार और खेलें?",
    p1Won: "🎉 खिलाड़ी X जीत गया!",
    p2Won: "🎉 खिलाड़ी O जीत गया!",
    draw: "🤝 बराबरी का मुकाबला! बहुत अच्छा खेले।",
    newGame: "🔄 नया खेल",
    you: "आप (X)",
    opp: "साथी (O)",
    ties: "बराबर",
    s4: "आसान 4×4",
    s9: "क्लासिक 9×9",
    sPrompt: "ऊपर किसी खाने को चुनें, फिर नीचे से नंबर दबाएँ।",
    sHint: "💡 1 संकेत लें",
    sCheck: "✓ जाँचें",
    sNew: "🔄 नई पहेली",
    sErase: "⌫ मिटाएँ",
    sGood: "✨ अब तक सब बिल्कुल सही है!",
    sConflict: "⚠️ लाल खाने में वही नंबर दोबारा आया है।",
    sWon: "🎉 शाबाश! आपने पूरा सुडोकू हल कर लिया!",
    cwPuzzle: "पहेली",
    cwPrompt: "संकेत या खाने को छूकर नीचे दिए अक्षरों से शब्द भरें।",
    cwAcross: "बाएँ से दाएँ (Across)",
    cwDown: "ऊपर से नीचे (Down)",
    cwFlip: "↔ दिशा बदलें",
    cwHint: "💡 1 अक्षर दिखाएँ",
    cwCheck: "✓ अक्षर जाँचें",
    cwNext: "🔄 अगली पहेली",
    cwErase: "⌫ मिटाएँ",
    cwWon: "🎉 वाह! आपने वर्ग पहेली पूरी कर ली!",
    cwGood: "✨ भरे हुए सभी अक्षर सही हैं!",
    footElder: "👵 अम्मा की स्क्रीन",
    footFamily: "🏡 परिवार हब",
  },
  "ml-IN": {
    back: "← അമ്മയുടെ പേജ്",
    kicker: "ദിവസേനയുള്ള പസിൽ കോർണർ",
    title: "മനസ്സിന് ഉണർവേകും കളികൾ",
    sub: "സമയപരിധിയില്ല, തിരക്കില്ല — സാവധാനം കളിക്കാം.",
    ttt: "ടിക്-ടാക്-ടോ (X · O)",
    sudoku: "സുഡോകു (Sudoku)",
    cross: "പദപ്രശ്നം (Crossword)",
    vsAi: "🤖 രാഗത്തിനൊപ്പം",
    vsFam: "👧 രണ്ടു പേർ (കുട്ടികൾക്കൊപ്പം)",
    yourTurn: "നിങ്ങളുടെ ഊഴം (X) — ഒരു കളത്തിൽ തൊടുക",
    aiTurn: "രാഗം ആലോചിക്കുന്നു (O)…",
    p1Turn: "X-ന്റെ ഊഴം",
    p2Turn: "O-യുടെ ഊഴം",
    youWon: "🎉 ഗംഭീരം! നിങ്ങൾ ജയിച്ചു!",
    aiWon: "😊 രാഗം ജയിച്ചു! ഒരിക്കൽ കൂടി കളിച്ചാലോ?",
    p1Won: "🎉 X ജയിച്ചു!",
    p2Won: "🎉 O ജയിച്ചു!",
    draw: "🤝 സമനില! നന്നായി കളിച്ചു.",
    newGame: "🔄 വീണ്ടും കളിക്കാം",
    you: "നിങ്ങൾ (X)",
    opp: "എതിരാളി (O)",
    ties: "സമനില",
    s4: "ലളിതം 4×4",
    s9: "ക്ലാസിക് 9×9",
    sPrompt: "ഒരു കളം തിരഞ്ഞെടുത്ത് താഴെയുള്ള അക്കം അമർത്തുക.",
    sHint: "💡 1 സൂചന",
    sCheck: "✓ പരിശോധിക്കുക",
    sNew: "🔄 പുതിയ പസിൽ",
    sErase: "⌫ മായ്ക്കുക",
    sGood: "✨ ഇതുവരെ എല്ലാം ശരിയാണ്!",
    sConflict: "⚠️ ചുവന്ന കളത്തിൽ ഒരേ അക്കം ആവർത്തിക്കുന്നുണ്ട്.",
    sWon: "🎉 അഭിനന്ദനങ്ങൾ! സുഡോകു പൂർത്തിയാക്കി!",
    cwPuzzle: "പസിൽ",
    cwPrompt: "സൂചന തൊട്ട് താഴെയുള്ള ഇംഗ്ലീഷ് അക്ഷരങ്ങൾ അമർത്തുക.",
    cwAcross: "വിലങ്ങനെ (Across)",
    cwDown: "കുത്തനെ (Down)",
    cwFlip: "↔ ദിശ മാറ്റുക",
    cwHint: "💡 1 അക്ഷരം കാണിക്കുക",
    cwCheck: "✓ പരിശോധിക്കുക",
    cwNext: "🔄 അടുത്ത പസിൽ",
    cwErase: "⌫ മായ്ക്കുക",
    cwWon: "🎉 കൊള്ളാം! പദപ്രശ്നം പൂർത്തിയാക്കി!",
    cwGood: "✨ ഇതുവരെയുള്ള അക്ഷരങ്ങൾ ശരിയാണ്!",
    footElder: "👵 അമ്മയുടെ പേജ്",
    footFamily: "🏡 കുടുംബ ഹബ്",
  },
};

const tOf = (lang) => UI[lang] ?? UI["en-IN"];

const SUDOKU_4 = [
  {
    title: "1",
    given: ["1004", "0410", "0140", "4001"],
    sol: ["1234", "3412", "2143", "4321"],
  },
  {
    title: "2",
    given: ["0240", "4002", "2004", "0420"],
    sol: ["1243", "4312", "2134", "3421"],
  },
  {
    title: "3",
    given: ["3002", "0230", "0320", "2003"],
    sol: ["3412", "1234", "4321", "2143"],
  },
];

const SUDOKU_9 = [
  {
    title: "1",
    given: [
      "530070000",
      "600195000",
      "098000060",
      "800060003",
      "400803001",
      "700020006",
      "060000280",
      "000419005",
      "000080079",
    ],
    sol: [
      "534678912",
      "672195348",
      "198342567",
      "859761423",
      "426853791",
      "713924856",
      "961537284",
      "287419635",
      "345286179",
    ],
  },
  {
    title: "2",
    given: [
      "009748000",
      "700602000",
      "020109000",
      "007986241",
      "264317598",
      "198524360",
      "000863020",
      "000491006",
      "000275900",
    ],
    sol: [
      "519748632",
      "783652419",
      "426139875",
      "357986241",
      "264317598",
      "198524367",
      "975863124",
      "832491756",
      "641275983",
    ],
  },
];

const PUZZLES_CW = [
  {
    title: {
      "en-IN": "1 · Tea & Peaceful Rest",
      "ta-IN": "1 · அம்மா & ஓய்வு",
      "hi-IN": "1 · अम्मा और आराम",
      "ml-IN": "1 · അമ്മയും വിശ്രമവും",
    },
    grid: ["CITY#", "H#I##", "AMMA#", "I#E##", "REST#"],
    across: [
      {
        num: 1, r: 0, c: 0, len: 4,
        clue: {
          "en-IN": "A big town such as Chennai or Mumbai (4)",
          "ta-IN": "சென்னை போன்ற பெரிய நகரம் — ஆங்கிலத்தில் (4)",
          "hi-IN": "चेन्नई या मुंबई जैसा बड़ा शहर — अंग्रेज़ी में (4)",
          "ml-IN": "ചെന്നൈ പോലെയുള്ള വലിയ നഗരം — ഇംഗ്ലീഷിൽ (4)",
        },
      },
      {
        num: 3, r: 2, c: 0, len: 4,
        clue: {
          "en-IN": "Beloved word for Mother (4)",
          "ta-IN": "தாயை அன்போடு அழைக்கும் சொல் — AMMA (4)",
          "hi-IN": "माँ के लिए प्यारा शब्द — AMMA (4)",
          "ml-IN": "അമ്മയെ വിളിക്കുന്ന വാക്ക് — AMMA (4)",
        },
      },
      {
        num: 4, r: 4, c: 0, len: 4,
        clue: {
          "en-IN": "Quiet afternoon nap or relaxation (4)",
          "ta-IN": "மதிய நேர நிதானமான ஓய்வு — ஆங்கிலத்தில் (4)",
          "hi-IN": "दोपहर का सुकून और आराम — अंग्रेज़ी में (4)",
          "ml-IN": "ഉച്ചയ്ക്കുള്ള വിശ്രമം — ഇംഗ്ലീഷിൽ (4)",
        },
      },
    ],
    down: [
      {
        num: 1, r: 0, c: 0, len: 5,
        clue: {
          "en-IN": "Comfortable seat with four legs and a back (5)",
          "ta-IN": "உட்காரும் நாற்காலி — ஆங்கிலத்தில் (5)",
          "hi-IN": "बैठने की कुर्सी — अंग्रेज़ी में (5)",
          "ml-IN": "ഇരിക്കാനുള്ള കസേര — ഇംഗ്ലീഷിൽ (5)",
        },
      },
      {
        num: 2, r: 0, c: 2, len: 5,
        clue: {
          "en-IN": "Moments on a clock — or a famous morning newspaper (5)",
          "ta-IN": "கடிகார நேரங்கள் / பிரபல ஆங்கில நாளிதழ் பெயர் (5)",
          "hi-IN": "घड़ी का समय / मशहूर सुबह का अख़बार (5)",
          "ml-IN": "സമയങ്ങൾ / പ്രശസ്ത ഇംഗ്ലീഷ് പത്രത്തിന്റെ പേര് (5)",
        },
      },
    ],
  },
  {
    title: {
      "en-IN": "2 · Home & Family",
      "ta-IN": "2 · வீடும் உறவும்",
      "hi-IN": "2 · घर और परिवार",
      "ml-IN": "2 · വീടും കുടുംബവും",
    },
    grid: ["HOME#", "E##A#", "AUNT#", "R####", "TEA##"],
    across: [
      {
        num: 1, r: 0, c: 0, len: 4,
        clue: {
          "en-IN": "Where your family lives together (4)",
          "ta-IN": "குடும்பத்தினர் வாழும் அன்பான வீடு — ஆங்கிலத்தில் (4)",
          "hi-IN": "जहाँ पूरा परिवार रहता है (घर) — अंग्रेज़ी में (4)",
          "ml-IN": "കുടുംബം താമസിക്കുന്ന വീട് — ഇംഗ്ലീഷിൽ (4)",
        },
      },
      {
        num: 3, r: 2, c: 0, len: 4,
        clue: {
          "en-IN": "Your mother's or father's sister (4)",
          "ta-IN": "அத்தை அல்லது சித்தி — ஆங்கிலத்தில் (4)",
          "hi-IN": "बुआ या मौसी — अंग्रेज़ी में (4)",
          "ml-IN": "അമ്മായി അല്ലെങ്കിൽ ചിറ്റമ്മ — ഇംഗ്ലീഷിൽ (4)",
        },
      },
      {
        num: 4, r: 4, c: 0, len: 3,
        clue: {
          "en-IN": "Hot morning drink served in a cup (3)",
          "ta-IN": "காலையில் குடிக்கும் சூடான தேநீர் — ஆங்கிலத்தில் (3)",
          "hi-IN": "सुबह की गरम चाय — अंग्रेज़ी में (3)",
          "ml-IN": "രാവിലെ കുടിക്കുന്ന ചൂട് ചായ — ഇംഗ്ലീഷിൽ (3)",
        },
      },
    ],
    down: [
      {
        num: 1, r: 0, c: 0, len: 5,
        clue: {
          "en-IN": "Symbol of love that beats in your chest (5)",
          "ta-IN": "அன்பின் சின்னமான இதயம் — ஆங்கிலத்தில் (5)",
          "hi-IN": "प्यार भरा दिल — अंग्रेज़ी में (5)",
          "ml-IN": "സ്നേഹത്തിന്റെ പ്രതീകമായ ഹൃദയം — ഇംഗ്ലീഷിൽ (5)",
        },
      },
      {
        num: 2, r: 0, c: 3, len: 3,
        clue: {
          "en-IN": "What we do with food at lunch time (3)",
          "ta-IN": "மதிய நேரத்தில் சாப்பிடுவது — ஆங்கிலத்தில் (3)",
          "hi-IN": "दोपहर में खाना खाना — अंग्रेज़ी में (3)",
          "ml-IN": "ഉച്ചയ്ക്ക് ഭക്ഷണം കഴിക്കുക — ഇംഗ്ലീഷിൽ (3)",
        },
      },
    ],
  },
  {
    title: {
      "en-IN": "3 · Music & Sunshine",
      "ta-IN": "3 · இசையும் கதிரவனும்",
      "hi-IN": "3 · संगीत और धूप",
      "ml-IN": "3 · സംഗീതവും വെയിലും",
    },
    grid: ["SONG#", "T#O##", "ARTS#", "R#E##", "##SUN"],
    across: [
      {
        num: 1, r: 0, c: 0, len: 4,
        clue: {
          "en-IN": "A melody sung on the radio (4)",
          "ta-IN": "வானொலியில் ஒலிக்கும் இனிய பாடல் — ஆங்கிலத்தில் (4)",
          "hi-IN": "रेडियो पर बजने वाला मधुर गीत — अंग्रेज़ी में (4)",
          "ml-IN": "റേഡിയോയിൽ കേൾക്കുന്ന ഗാനം — ഇംഗ്ലീഷിൽ (4)",
        },
      },
      {
        num: 3, r: 2, c: 0, len: 4,
        clue: {
          "en-IN": "Painting, music, dance and crafts (4)",
          "ta-IN": "ஓவியம், இசை, நடனம் போன்ற கலைகள் — ஆங்கிலத்தில் (4)",
          "hi-IN": "चित्रकला, संगीत और नृत्य जैसी कलाएँ — अंग्रेज़ी में (4)",
          "ml-IN": "ചിത്രരചന, സംഗീതം തുടങ്ങിയ കലകൾ — ഇംഗ്ലീഷിൽ (4)",
        },
      },
      {
        num: 4, r: 4, c: 2, len: 3,
        clue: {
          "en-IN": "Shines warm and golden every morning (3)",
          "ta-IN": "காலையில் உதிக்கும் சூரியன் — ஆங்கிலத்தில் (3)",
          "hi-IN": "सुबह चमकने वाला सूरज — अंग्रेज़ी में (3)",
          "ml-IN": "രാവിലെ ഉദിക്കുന്ന സൂര്യൻ — ഇംഗ്ലീഷിൽ (3)",
        },
      },
    ],
    down: [
      {
        num: 1, r: 0, c: 0, len: 4,
        clue: {
          "en-IN": "Twinkles in the night sky (4)",
          "ta-IN": "இரவு வானில் மின்னும் நட்சத்திரம் — ஆங்கிலத்தில் (4)",
          "hi-IN": "रात के आसमान का तारा — अंग्रेज़ी में (4)",
          "ml-IN": "രാത്രി ആകാശത്തെ നക്ഷത്രം — ഇംഗ്ലീഷിൽ (4)",
        },
      },
      {
        num: 2, r: 0, c: 2, len: 5,
        clue: {
          "en-IN": "Musical swaras — or short written reminders (5)",
          "ta-IN": "இசை ஸ்வரங்கள் அல்லது சிறு குறிப்புகள் — ஆங்கிலத்தில் (5)",
          "hi-IN": "संगीत के सुर या छोटे लिखित संदेश — अंग्रेज़ी में (5)",
          "ml-IN": "സംഗീത സ്വരങ്ങൾ അല്ലെങ്കിൽ കുറിപ്പുകൾ — ഇംഗ്ലീഷിൽ (5)",
        },
      },
    ],
  },
];

const WINS_TTT = [
  [0, 1, 2], [3, 4, 5], [6, 7, 8],
  [0, 3, 6], [1, 4, 7], [2, 5, 8],
  [0, 4, 8], [2, 4, 6],
];

const state = {
  lang: storedLanguage(LANG_KEY),
  game: new URLSearchParams(location.search).get("g") || "tictactoe",
  ttt: {
    mode: "ai",
    board: Array(9).fill(""),
    turn: "X",
    winner: null,
    winLine: [],
    busy: false,
    score: { x: 0, o: 0, d: 0 },
  },
  sudoku: {
    size: 4,
    idx: 0,
    cells: [],
    sel: -1,
    checked: false,
    won: false,
  },
  cw: {
    idx: 0,
    entries: [],
    r: 0,
    c: 0,
    dir: "across",
    checked: false,
    won: false,
  },
};

function logGameWin(kind) {
  const key = "raagGamesWon";
  const prev = JSON.parse(localStorage.getItem(key) || "{}");
  prev[kind] = (prev[kind] || 0) + 1;
  localStorage.setItem(key, JSON.stringify(prev));
  const token = new URLSearchParams(location.search).get("t") || localStorage.getItem("elderToken");
  if (token) api(`/v1/link/${token}/games/won`, { method: "POST", body: { game: kind } }).catch(() => {});
}

function checkTttWinner(b) {
  for (const line of WINS_TTT) {
    const [a, c, d] = line;
    if (b[a] && b[a] === b[c] && b[a] === b[d]) return { who: b[a], line };
  }
  if (b.every(Boolean)) return { who: "D", line: [] };
  return null;
}

function chooseFriendlyAiMove(b) {
  const open = b.map((v, i) => (v ? -1 : i)).filter((i) => i >= 0);
  if (!open.length) return -1;
  for (const [a, c, d] of WINS_TTT) {
    const line = [a, c, d];
    const os = line.filter((i) => b[i] === "O");
    const empty = line.filter((i) => !b[i]);
    if (os.length === 2 && empty.length === 1) return empty[0];
  }
  if (Math.random() < 0.78) {
    for (const [a, c, d] of WINS_TTT) {
      const line = [a, c, d];
      const xs = line.filter((i) => b[i] === "X");
      const empty = line.filter((i) => !b[i]);
      if (xs.length === 2 && empty.length === 1) return empty[0];
    }
  }
  if (!b[4] && Math.random() < 0.65) return 4;
  const corners = [0, 2, 6, 8].filter((i) => !b[i]);
  if (corners.length && Math.random() < 0.65) return corners[Math.floor(Math.random() * corners.length)];
  return open[Math.floor(Math.random() * open.length)];
}

function resetTtt() {
  state.ttt.board = Array(9).fill("");
  state.ttt.turn = "X";
  state.ttt.winner = null;
  state.ttt.winLine = [];
  state.ttt.busy = false;
  renderStage();
}

function tapTtt(idx) {
  const g = state.ttt;
  if (g.busy || g.winner || g.board[idx]) return;
  g.board[idx] = g.turn;
  const res = checkTttWinner(g.board);
  if (res) {
    g.winner = res.who;
    g.winLine = res.line;
    if (res.who === "X") {
      g.score.x += 1;
      logGameWin("tictactoe");
    } else if (res.who === "O") g.score.o += 1;
    else g.score.d += 1;
    renderStage();
    return;
  }
  g.turn = g.turn === "X" ? "O" : "X";
  if (g.mode === "ai" && g.turn === "O") {
    g.busy = true;
    renderStage();
    setTimeout(() => {
      const move = chooseFriendlyAiMove(g.board);
      if (move >= 0) g.board[move] = "O";
      const after = checkTttWinner(g.board);
      if (after) {
        g.winner = after.who;
        g.winLine = after.line;
        if (after.who === "O") g.score.o += 1;
        else if (after.who === "D") g.score.d += 1;
      } else {
        g.turn = "X";
      }
      g.busy = false;
      renderStage();
    }, 420);
  } else {
    renderStage();
  }
}

function renderTtt(t) {
  const g = state.ttt;
  let status = g.mode === "ai" ? (g.busy ? t.aiTurn : t.yourTurn) : g.turn === "X" ? t.p1Turn : t.p2Turn;
  let cls = "";
  if (g.winner === "X") {
    status = g.mode === "ai" ? t.youWon : t.p1Won;
    cls = "win";
  } else if (g.winner === "O") {
    status = g.mode === "ai" ? t.aiWon : t.p2Won;
    cls = g.mode === "ai" ? "gentle" : "win";
  } else if (g.winner === "D") {
    status = t.draw;
    cls = "gentle";
  }

  return html`
    <div class="game-bar">
      <h2>⭕ ${t.ttt}</h2>
      <div class="mode-pills">
        <button type="button" class="mode-pill" data-ttt-mode="ai" aria-pressed="${g.mode === "ai"}">${t.vsAi}</button>
        <button type="button" class="mode-pill" data-ttt-mode="fam" aria-pressed="${g.mode === "fam"}">${t.vsFam}</button>
      </div>
    </div>
    <div class="status-banner ${cls}">${status}</div>
    <div class="ttt-board" role="grid" aria-label="${t.ttt}">
      ${join(
        g.board.map((cell, i) => {
          const isWin = g.winLine.includes(i);
          const markCls = cell === "X" ? "x" : cell === "O" ? "o" : "";
          return html`<button type="button" class="ttt-cell ${markCls} ${isWin ? "win-cell" : ""}" data-ttt="${i}" ${cell || g.winner || g.busy ? "disabled" : ""} aria-label="Square ${i + 1} ${cell || "empty"}">${cell}</button>`;
        }),
      )}
    </div>
    <div class="ttt-scores">
      <span class="score-chip">${t.you}: <strong>${g.score.x}</strong></span>
      <span class="score-chip">${t.ties}: <strong>${g.score.d}</strong></span>
      <span class="score-chip">${t.opp}: <strong>${g.score.o}</strong></span>
    </div>
    <div class="game-controls">
      <button type="button" class="btn primary" data-action="ttt-reset">${t.newGame}</button>
    </div>`;
}

function sudokuBank() {
  return state.sudoku.size === 4 ? SUDOKU_4 : SUDOKU_9;
}

function initSudoku(size = state.sudoku.size, idx = 0) {
  const bank = size === 4 ? SUDOKU_4 : SUDOKU_9;
  const p = bank[idx % bank.length];
  const cells = [];
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      const ch = p.given[r][c];
      cells.push({ val: ch === "0" ? "" : ch, given: ch !== "0" });
    }
  }
  const firstEmpty = cells.findIndex((x) => !x.given);
  state.sudoku = { size, idx: idx % bank.length, cells, sel: firstEmpty, checked: false, won: false, msg: "" };
}

function sudokuConflicts() {
  const { size, cells } = state.sudoku;
  const boxH = size === 4 ? 2 : 3;
  const boxW = size === 4 ? 2 : 3;
  const bad = new Set();
  for (let i = 0; i < cells.length; i++) {
    const v = cells[i].val;
    if (!v) continue;
    const r = Math.floor(i / size);
    const c = i % size;
    for (let j = i + 1; j < cells.length; j++) {
      if (cells[j].val !== v) continue;
      const r2 = Math.floor(j / size);
      const c2 = j % size;
      const sameBox = Math.floor(r / boxH) === Math.floor(r2 / boxH) && Math.floor(c / boxW) === Math.floor(c2 / boxW);
      if (r === r2 || c === c2 || sameBox) {
        bad.add(i);
        bad.add(j);
      }
    }
  }
  return bad;
}

function checkSudokuDone() {
  const { cells } = state.sudoku;
  if (cells.some((c) => !c.val)) return false;
  return sudokuConflicts().size === 0;
}

function putSudokuNumber(val) {
  const s = state.sudoku;
  if (s.won || s.sel < 0 || s.cells[s.sel]?.given) return;
  s.cells[s.sel].val = val;
  s.msg = "";
  if (checkSudokuDone()) {
    s.won = true;
    logGameWin("sudoku");
  }
  renderStage();
}

function sudokuHint() {
  const s = state.sudoku;
  if (s.won) return;
  const p = sudokuBank()[s.idx];
  let target = s.sel >= 0 && !s.cells[s.sel].given && !s.cells[s.sel].val ? s.sel : -1;
  if (target < 0) {
    target = s.cells.findIndex((c, i) => {
      const r = Math.floor(i / s.size);
      const col = i % s.size;
      return !c.given && c.val !== p.sol[r][col];
    });
  }
  if (target < 0) return;
  const r = Math.floor(target / s.size);
  const col = target % s.size;
  s.cells[target].val = p.sol[r][col];
  s.sel = target;
  s.msg = "";
  if (checkSudokuDone()) {
    s.won = true;
    logGameWin("sudoku");
  }
  renderStage();
}

function renderSudoku(t) {
  const s = state.sudoku;
  if (!s.cells.length) initSudoku(4, 0);
  const { size, cells, sel } = state.sudoku;
  const boxStep = size === 4 ? 2 : 3;
  const conflicts = sudokuConflicts();
  const selR = sel >= 0 ? Math.floor(sel / size) : -1;
  const selC = sel >= 0 ? sel % size : -1;
  const selVal = sel >= 0 ? cells[sel]?.val : "";

  let banner = t.sPrompt;
  let bannerCls = "";
  if (state.sudoku.won) {
    banner = t.sWon;
    bannerCls = "win";
  } else if (conflicts.size > 0) {
    banner = t.sConflict;
    bannerCls = "gentle";
  } else if (state.sudoku.msg === "good") {
    banner = t.sGood;
    bannerCls = "win";
  }

  const nums = Array.from({ length: size }, (_, i) => String(i + 1));

  return html`
    <div class="game-bar">
      <h2>🔢 ${t.sudoku} <small style="font-size:15px;color:var(--ink-3)">#${state.sudoku.idx + 1}</small></h2>
      <div class="mode-pills">
        <button type="button" class="mode-pill" data-s-size="4" aria-pressed="${size === 4}">${t.s4}</button>
        <button type="button" class="mode-pill" data-s-size="9" aria-pressed="${size === 9}">${t.s9}</button>
      </div>
    </div>
    <div class="status-banner ${bannerCls}">${banner}</div>
    <div class="sudoku-wrap">
      <div class="sudoku-board size-${size}" role="grid" aria-label="${t.sudoku}">
        ${join(
          cells.map((cell, i) => {
            const r = Math.floor(i / size);
            const c = i % size;
            const cls = [
              "s-cell",
              cell.given ? "given" : "user",
              c < size - 1 && (c + 1) % boxStep === 0 ? "box-r" : "",
              r < size - 1 && (r + 1) % boxStep === 0 ? "box-b" : "",
              i === sel ? "selected" : r === selR || c === selC ? "peer" : "",
              selVal && cell.val === selVal && i !== sel ? "same" : "",
              conflicts.has(i) ? "conflict" : "",
            ]
              .filter(Boolean)
              .join(" ");
            return html`<button type="button" class="${cls}" data-s-cell="${i}" aria-label="Row ${r + 1} Column ${c + 1} ${cell.val || "empty"}">${cell.val}</button>`;
          }),
        )}
      </div>
      <div class="numpad" aria-label="Number pad">
        ${join(nums.map((n) => html`<button type="button" class="num-btn" data-s-num="${n}">${n}</button>`))}
        <button type="button" class="num-btn erase" data-s-num="">${t.sErase}</button>
      </div>
    </div>
    <div class="game-controls">
      <button type="button" class="btn" data-action="s-hint">${t.sHint}</button>
      <button type="button" class="btn" data-action="s-check">${t.sCheck}</button>
      <button type="button" class="btn primary" data-action="s-next">${t.sNew}</button>
    </div>`;
}

function initCrossword(idx = 0) {
  const pIdx = idx % PUZZLES_CW.length;
  const p = PUZZLES_CW[pIdx];
  const entries = p.grid.map((row) => Array.from(row, (ch) => (ch === "#" ? "#" : "")));
  const first = p.across[0];
  state.cw = {
    idx: pIdx,
    entries,
    r: first.r,
    c: first.c,
    dir: "across",
    checked: false,
    won: false,
    msg: "",
  };
}

function cwWordCells(word, dir) {
  return Array.from({ length: word.len }, (_, k) => ({
    r: dir === "across" ? word.r : word.r + k,
    c: dir === "across" ? word.c + k : word.c,
  }));
}

function findActiveWord(p, r, c, dir) {
  const list = p[dir];
  const hit = list.find((w) => cwWordCells(w, dir).some((pt) => pt.r === r && pt.c === c));
  if (hit) return { word: hit, dir };
  const other = dir === "across" ? "down" : "across";
  const alt = p[other].find((w) => cwWordCells(w, other).some((pt) => pt.r === r && pt.c === c));
  return alt ? { word: alt, dir: other } : { word: p.across[0], dir: "across" };
}

function isCwSolved(p, entries) {
  for (let r = 0; r < 5; r++) {
    for (let c = 0; c < 5; c++) {
      if (p.grid[r][c] !== "#" && entries[r][c] !== p.grid[r][c]) return false;
    }
  }
  return true;
}

function typeCwLetter(letter) {
  const cw = state.cw;
  const p = PUZZLES_CW[cw.idx];
  if (cw.won || p.grid[cw.r]?.[cw.c] === "#") return;
  cw.entries[cw.r][cw.c] = letter;
  cw.checked = false;
  cw.msg = "";
  if (letter) {
    const active = findActiveWord(p, cw.r, cw.c, cw.dir);
    cw.dir = active.dir;
    const pts = cwWordCells(active.word, active.dir);
    const pos = pts.findIndex((pt) => pt.r === cw.r && pt.c === cw.c);
    const nextEmpty = pts.slice(pos + 1).find((pt) => !cw.entries[pt.r][pt.c]) ?? pts[pos + 1];
    if (nextEmpty) {
      cw.r = nextEmpty.r;
      cw.c = nextEmpty.c;
    }
  }
  if (isCwSolved(p, cw.entries)) {
    cw.won = true;
    logGameWin("crossword");
  }
  renderStage();
}

function backspaceCw() {
  const cw = state.cw;
  const p = PUZZLES_CW[cw.idx];
  if (cw.won) return;
  if (cw.entries[cw.r][cw.c]) {
    cw.entries[cw.r][cw.c] = "";
  } else {
    const active = findActiveWord(p, cw.r, cw.c, cw.dir);
    const pts = cwWordCells(active.word, active.dir);
    const pos = pts.findIndex((pt) => pt.r === cw.r && pt.c === cw.c);
    if (pos > 0) {
      cw.r = pts[pos - 1].r;
      cw.c = pts[pos - 1].c;
      cw.entries[cw.r][cw.c] = "";
    }
  }
  cw.checked = false;
  cw.msg = "";
  renderStage();
}

function hintCw() {
  const cw = state.cw;
  const p = PUZZLES_CW[cw.idx];
  if (cw.won) return;
  let target = { r: cw.r, c: cw.c };
  if (p.grid[target.r][target.c] === "#" || cw.entries[target.r][target.c] === p.grid[target.r][target.c]) {
    target = null;
    for (let r = 0; r < 5 && !target; r++) {
      for (let c = 0; c < 5 && !target; c++) {
        if (p.grid[r][c] !== "#" && cw.entries[r][c] !== p.grid[r][c]) target = { r, c };
      }
    }
  }
  if (!target) return;
  cw.r = target.r;
  cw.c = target.c;
  typeCwLetter(p.grid[target.r][target.c]);
}

function renderCrossword(t) {
  if (!state.cw.entries.length) initCrossword(0);
  const cw = state.cw;
  const p = PUZZLES_CW[cw.idx];
  const active = findActiveWord(p, cw.r, cw.c, cw.dir);
  cw.dir = active.dir;
  const highlight = new Set(cwWordCells(active.word, active.dir).map((pt) => `${pt.r},${pt.c}`));

  const nums = {};
  [...p.across, ...p.down].forEach((w) => {
    nums[`${w.r},${w.c}`] = w.num;
  });

  const clueText = (w) => w.clue[state.lang] ?? w.clue["en-IN"];
  const titleText = p.title[state.lang] ?? p.title["en-IN"];

  let hasWrong = false;
  if (cw.checked) {
    for (let r = 0; r < 5; r++) {
      for (let c = 0; c < 5; c++) {
        if (p.grid[r][c] !== "#" && cw.entries[r][c] && cw.entries[r][c] !== p.grid[r][c]) hasWrong = true;
      }
    }
  }

  let banner = t.cwPrompt;
  let bannerCls = "";
  if (cw.won) {
    banner = t.cwWon;
    bannerCls = "win";
  } else if (cw.checked && !hasWrong) {
    banner = t.cwGood;
    bannerCls = "win";
  }

  const wordSolved = (w, dir) => cwWordCells(w, dir).every((pt) => cw.entries[pt.r][pt.c] === p.grid[pt.r][pt.c]);
  const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");

  return html`
    <div class="game-bar">
      <h2>📰 ${t.cross} · <small style="font-size:17px;color:var(--ink-2)">${titleText}</small></h2>
      <button type="button" class="btn sm" data-action="cw-next">${t.cwNext}</button>
    </div>
    <div class="status-banner ${bannerCls}">${banner}</div>

    <div class="cw-active-clue">
      <div>
        <small style="font-weight:800;color:var(--saffron-deep);text-transform:uppercase">${active.dir === "across" ? t.cwAcross : t.cwDown} · #${active.word.num}</small>
        <div><strong>${clueText(active.word)}</strong></div>
      </div>
      <button type="button" class="btn sm" data-action="cw-flip">${t.cwFlip}</button>
    </div>

    <div class="cw-layout">
      <div class="cw-grid" role="grid" aria-label="${t.cross}">
        ${join(
          p.grid.flatMap((row, r) =>
            Array.from(row).map((sol, c) => {
              if (sol === "#") return html`<div class="cw-cell block" aria-hidden="true"></div>`;
              const val = cw.entries[r][c];
              const isAct = r === cw.r && c === cw.c;
              const inW = highlight.has(`${r},${c}`);
              const wrong = cw.checked && val && val !== sol;
              const right = (cw.checked || cw.won) && val === sol;
              const n = nums[`${r},${c}`];
              const cls = ["cw-cell", isAct ? "active" : inW ? "in-word" : "", wrong ? "wrong" : right ? "right" : ""].filter(Boolean).join(" ");
              return html`<button type="button" class="${cls}" data-cw-r="${r}" data-cw-c="${c}" aria-label="Row ${r + 1} Col ${c + 1} ${val || "blank"}">${n ? html`<span class="cw-num">${n}</span>` : ""}${val}</button>`;
            }),
          ),
        )}
      </div>

      <div class="cw-clues">
        <div class="clue-group">
          <h3>${t.cwAcross}</h3>
          <div class="clue-list">
            ${join(
              p.across.map(
                (w) => html`<button type="button" class="clue-btn ${active.dir === "across" && active.word.num === w.num ? "current" : ""} ${wordSolved(w, "across") ? "solved" : ""}" data-clue-dir="across" data-clue-num="${w.num}"><strong>${w.num}.</strong> ${clueText(w)}</button>`,
              ),
            )}
          </div>
        </div>
        <div class="clue-group">
          <h3>${t.cwDown}</h3>
          <div class="clue-list">
            ${join(
              p.down.map(
                (w) => html`<button type="button" class="clue-btn ${active.dir === "down" && active.word.num === w.num ? "current" : ""} ${wordSolved(w, "down") ? "solved" : ""}" data-clue-dir="down" data-clue-num="${w.num}"><strong>${w.num}.</strong> ${clueText(w)}</button>`,
              ),
            )}
          </div>
        </div>
      </div>
    </div>

    <div class="letter-pad" aria-label="Letter keyboard">
      ${join(letters.map((ch) => html`<button type="button" class="key-btn" data-cw-key="${ch}">${ch}</button>`))}
      <button type="button" class="key-btn wide" data-action="cw-back">${t.cwErase}</button>
    </div>

    <div class="game-controls">
      <button type="button" class="btn" data-action="cw-hint">${t.cwHint}</button>
      <button type="button" class="btn" data-action="cw-check">${t.cwCheck}</button>
      <button type="button" class="btn primary" data-action="cw-next">${t.cwNext}</button>
    </div>`;
}

function renderChrome() {
  const t = tOf(state.lang);
  document.documentElement.lang = state.lang.slice(0, 2);
  $("#lang").innerHTML = pickerOptions(state.lang);
  $("#kicker").textContent = t.kicker;
  $("#page-title").textContent = t.title;
  $("#page-sub").textContent = t.sub;
  $("#tab-ttt").textContent = t.ttt;
  $("#tab-sudoku").textContent = t.sudoku;
  $("#tab-cross").textContent = t.cross;
  $("#tab-garden").textContent = gardenStrings(state.lang).tab;

  const token = new URLSearchParams(location.search).get("t") || localStorage.getItem("elderToken");
  const elderUrl = token ? `/link/${token}` : "/elder";
  const fromFamily = new URLSearchParams(location.search).get("from") === "family";
  $("#back-link").href = fromFamily ? "/family" : elderUrl;
  $("#back-link").textContent = fromFamily ? `← ${t.footFamily}` : t.back;
  $("#foot-elder").href = elderUrl;
  $("#foot-elder").textContent = t.footElder;
  $("#foot-family").textContent = t.footFamily;

  $$("[data-game]").forEach((btn) => {
    btn.setAttribute("aria-selected", String(btn.dataset.game === state.game));
  });
}

function renderStage() {
  const t = tOf(state.lang);
  if (state.game !== "garden") stopGardenLoop();
  const markup =
    state.game === "sudoku"
      ? renderSudoku(t)
      : state.game === "crossword"
        ? renderCrossword(t)
        : state.game === "garden"
          ? renderGarden(state.lang, () => logGameWin("garden"))
          : renderTtt(t);
  $("#stage").innerHTML = markup.__html;
  if (state.game === "garden") mountGarden();
}

function switchGame(name) {
  if (!["tictactoe", "sudoku", "crossword", "garden"].includes(name)) return;
  state.game = name;
  const url = new URL(location.href);
  url.searchParams.set("g", name);
  history.replaceState(null, "", url);
  renderChrome();
  renderStage();
}

document.addEventListener("click", (ev) => {
  const gTab = ev.target.closest("[data-game]");
  if (gTab) return switchGame(gTab.dataset.game);

  const tttCell = ev.target.closest("[data-ttt]");
  if (tttCell) return tapTtt(Number(tttCell.dataset.ttt));

  const tttMode = ev.target.closest("[data-ttt-mode]");
  if (tttMode) {
    state.ttt.mode = tttMode.dataset.tttMode;
    state.ttt.score = { x: 0, o: 0, d: 0 };
    return resetTtt();
  }

  const sSize = ev.target.closest("[data-s-size]");
  if (sSize) {
    initSudoku(Number(sSize.dataset.sSize), 0);
    return renderStage();
  }

  const sCell = ev.target.closest("[data-s-cell]");
  if (sCell) {
    state.sudoku.sel = Number(sCell.dataset.sCell);
    return renderStage();
  }

  const sNum = ev.target.closest("[data-s-num]");
  if (sNum) return putSudokuNumber(sNum.dataset.sNum);

  const cwCell = ev.target.closest("[data-cw-r]");
  if (cwCell) {
    const r = Number(cwCell.dataset.cwR);
    const c = Number(cwCell.dataset.cwC);
    if (r === state.cw.r && c === state.cw.c) {
      state.cw.dir = state.cw.dir === "across" ? "down" : "across";
    } else {
      state.cw.r = r;
      state.cw.c = c;
    }
    return renderStage();
  }

  const clueBtn = ev.target.closest("[data-clue-dir]");
  if (clueBtn) {
    const p = PUZZLES_CW[state.cw.idx];
    const dir = clueBtn.dataset.clueDir;
    const w = p[dir].find((x) => x.num === Number(clueBtn.dataset.clueNum));
    if (w) {
      state.cw.dir = dir;
      state.cw.r = w.r;
      state.cw.c = w.c;
      renderStage();
    }
    return;
  }

  const cwKey = ev.target.closest("[data-cw-key]");
  if (cwKey) return typeCwLetter(cwKey.dataset.cwKey);

  const gardenDir = ev.target.closest("[data-garden-dir]");
  if (gardenDir) return steerGarden(gardenDir.dataset.gardenDir);

  const gardenPace = ev.target.closest("[data-garden-pace]");
  if (gardenPace) {
    initGarden(gardenPace.dataset.gardenPace);
    return renderStage();
  }

  const act = ev.target.closest("[data-action]")?.dataset.action;
  if (!act) return;
  if (act === "garden-pause") return togglePauseGarden();
  if (act === "garden-reset") {
    initGarden();
    return renderStage();
  }
  if (act === "ttt-reset") return resetTtt();
  if (act === "s-hint") return sudokuHint();
  if (act === "s-check") {
    state.sudoku.msg = sudokuConflicts().size === 0 ? "good" : "";
    return renderStage();
  }
  if (act === "s-next") {
    initSudoku(state.sudoku.size, state.sudoku.idx + 1);
    return renderStage();
  }
  if (act === "cw-flip") {
    state.cw.dir = state.cw.dir === "across" ? "down" : "across";
    return renderStage();
  }
  if (act === "cw-back") return backspaceCw();
  if (act === "cw-hint") return hintCw();
  if (act === "cw-check") {
    state.cw.checked = true;
    return renderStage();
  }
  if (act === "cw-next") {
    initCrossword(state.cw.idx + 1);
    return renderStage();
  }
});

document.addEventListener("keydown", (ev) => {
  if (ev.target.matches("select, input, textarea")) return;
  if (state.game === "sudoku") {
    const max = state.sudoku.size;
    if (ev.key >= "1" && ev.key <= String(max)) putSudokuNumber(ev.key);
    else if (ev.key === "Backspace" || ev.key === "Delete" || ev.key === "0") putSudokuNumber("");
  } else if (state.game === "crossword") {
    if (/^[a-zA-Z]$/.test(ev.key)) typeCwLetter(ev.key.toUpperCase());
    else if (ev.key === "Backspace" || ev.key === "Delete") backspaceCw();
  } else if (state.game === "garden") {
    const map = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", w: "up", s: "down", a: "left", d: "right" };
    if (map[ev.key]) {
      ev.preventDefault();
      steerGarden(map[ev.key]);
    } else if (ev.key === " ") {
      ev.preventDefault();
      togglePauseGarden();
    }
  }
});

$("#lang").addEventListener("change", (ev) => {
  state.lang = ev.target.value;
  localStorage.setItem(LANG_KEY, state.lang);
  renderChrome();
  renderStage();
});

initSudoku(4, 0);
initCrossword(0);
renderChrome();
renderStage();
