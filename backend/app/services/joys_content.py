EN, TA, HI, ML = "en-IN", "ta-IN", "hi-IN", "ml-IN"

GAMES = {
    "sudoku": ("sudoku", "சுடோகு", "सुडोकू", "സുഡോകു"),
    "crossword": ("crossword", "cross word", "kurukkezhuthu", "குறுக்கெழுத்து", "वर्ग पहेली", "क्रॉसवर्ड", "ക്രോസ്‌വേഡ്", "പദപ്രശ്നം"),
    "garden": ("jasmine garden", "maze", "malli thottam", "mallikai thottam", "மல்லிகைத் தோட்ட", "மல்லிகை தோட்ட", "चमेली बाग", "भूलभुलैया", "മുല്ലത്തോട്ട", "mulla thottam"),
    "tictactoe": ("tic tac toe", "tic-tac-toe", "tictactoe", "x o", "x-o", "kattam", "கட்டம்", "zero kata", "ज़ीरो काटा", "जीरो काटा"),
}

ASKS = {
    "riddle": ("riddle", "puzzle", "quiz", "vidukathai", "pudhir", "விடுகதை", "புதிர்", "paheli", "पहेली", "kadamkatha", "കടങ്കഥ"),
    "memory": ("memory", "remember", "old days", "my childhood", "ninaivu", "நினைவு", "பழைய", "yaad", "याद", "bachpan", "बचपन", "ormma", "ഓർമ്മ", "pandu"),
    "recipe": ("recipe", "cooking", "dish", "samayal", "சமையல்", "செய்முறை", "nuskha", "रेसिपी", "खाना बनाने", "pachakam", "പാചകം"),
    "news": ("news", "newspaper", "headlines", "seidhi", "செய்தி", "khabar", "खबर", "samachar", "समाचार", "vartha", "വാർത്ത"),
    "song": ("song", "music", "sing ", "paattu", "paadal", "பாட்டு", "பாடல்", "gaana", "गाना", "bhajan", "भजन", "geet", "गीत", "പാട്ട്", "keerthanam"),
    "game": ("game", "vilayad", "விளையாட", "khel", "खेल", "കളിക്ക", "kalikk"),
}

STOP = ("stop", "enough", "bye", "podhum", "pothum", "போதும்", "bas", "बस", "rehne do", "mathi", "മതി", "venda", "വേണ്ട")
YES = ("yes", "ok", "okay", "sure", "another", "next", "aama", "ஆமா", "சரி", "seri", "haan", "हाँ", "हां", "theek", "ठीक", "athe", "അതെ", "sheri", "ശരി")

RIDDLES = [
    {
        EN: ("What has a neck but no head?", ("bottle",)),
        TA: ("கழுத்து உண்டு, தலை இல்லை. அது என்ன?", ("பாட்டில்", "குப்பி", "bottle", "kuppi")),
        HI: ("गर्दन है पर सिर नहीं, बताओ क्या?", ("बोतल", "bottle", "botal")),
        ML: ("കഴുത്തുണ്ട്, തലയില്ല. എന്താണ്?", ("കുപ്പി", "kuppi", "bottle")),
    },
    {
        EN: ("Water inside, a hard shell outside, and it grows on a tall tree. What is it?", ("coconut",)),
        TA: ("உள்ளே தண்ணீர், வெளியே ஓடு, உயரமான மரத்தில் காய்க்கும். அது என்ன?", ("தேங்காய்", "thengai", "thenga", "coconut")),
        HI: ("अंदर पानी, बाहर कड़ा खोल, ऊँचे पेड़ पर लटके। क्या है?", ("नारियल", "nariyal", "coconut")),
        ML: ("ഉള്ളിൽ വെള്ളം, പുറത്ത് ചിരട്ട, ഉയരമുള്ള മരത്തിൽ കായ്ക്കും. എന്താണ്?", ("തേങ്ങ", "thenga", "coconut")),
    },
    {
        EN: ("It goes up and up but never comes down. What is it?", ("age",)),
        TA: ("ஏறிக்கொண்டே போகும், ஆனால் இறங்காது. அது என்ன?", ("வயது", "vayasu", "vayathu", "age")),
        HI: ("बढ़ती जाए, कभी घटे नहीं। क्या है?", ("उम्र", "umar", "umr", "age")),
        ML: ("കൂടിക്കൊണ്ടേയിരിക്കും, ഒരിക്കലും കുറയില്ല. എന്താണ്?", ("പ്രായം", "prayam", "vayassu", "age")),
    },
    {
        EN: ("It is full of holes but still holds water. What is it?", ("sponge",)),
        TA: ("நிறைய ஓட்டைகள், ஆனாலும் தண்ணீர் பிடிக்கும். அது என்ன?", ("ஸ்பாஞ்ச்", "கடற்பஞ்சு", "sponge")),
        HI: ("छेद ही छेद, फिर भी पानी रोके। क्या है?", ("स्पंज", "sponge")),
        ML: ("നിറയെ ദ്വാരങ്ങൾ, എന്നിട്ടും വെള്ളം പിടിക്കും. എന്താണ്?", ("സ്പോഞ്ച്", "sponge")),
    },
    {
        EN: ("The more you walk, the more of these you leave behind. What are they?", ("footsteps", "footprints", "steps")),
        TA: ("நடக்க நடக்க பின்னால் விட்டுச் செல்வது என்ன?", ("காலடி", "kaaladi", "footsteps")),
        HI: ("जितना चलो, उतने पीछे छोड़ते जाओ। क्या?", ("कदम", "qadam", "kadam", "निशान", "footsteps")),
        ML: ("നടക്കുംതോറും പിന്നിൽ ഉപേക്ഷിക്കുന്നത് എന്ത്?", ("കാൽപ്പാട്", "kaalpaadu", "footsteps")),
    },
]

MEMORY_QUESTIONS = [
    {EN: "What games did you play as a child?", TA: "சிறு வயதில் நீங்கள் என்ன விளையாட்டுகள் விளையாடினீர்கள்?", HI: "बचपन में आप कौन-से खेल खेलते थे?", ML: "കുട്ടിക്കാലത്ത് നിങ്ങൾ എന്തൊക്കെ കളികൾ കളിച്ചിരുന്നു?"},
    {EN: "Tell me about the house you grew up in.", TA: "நீங்கள் வளர்ந்த வீட்டைப் பற்றி சொல்லுங்கள்.", HI: "जिस घर में आप बड़े हुए, उसके बारे में बताइए।", ML: "നിങ്ങൾ വളർന്ന വീടിനെക്കുറിച്ച് പറയൂ."},
    {EN: "Which festival did you love most, and why?", TA: "உங்களுக்கு மிகவும் பிடித்த பண்டிகை எது? ஏன்?", HI: "आपको सबसे प्यारा त्योहार कौन-सा था, और क्यों?", ML: "നിങ്ങൾക്ക് ഏറ്റവും ഇഷ്ടപ്പെട്ട ഉത്സവം ഏതാണ്? എന്തുകൊണ്ട്?"},
    {EN: "Who taught you to cook?", TA: "உங்களுக்கு சமைக்கக் கற்றுக் கொடுத்தவர் யார்?", HI: "आपको खाना बनाना किसने सिखाया?", ML: "നിങ്ങളെ പാചകം പഠിപ്പിച്ചത് ആരാണ്?"},
    {EN: "What was your first day at school like?", TA: "பள்ளியில் உங்கள் முதல் நாள் எப்படி இருந்தது?", HI: "स्कूल में आपका पहला दिन कैसा था?", ML: "സ്കൂളിലെ നിങ്ങളുടെ ആദ്യ ദിവസം എങ്ങനെയായിരുന്നു?"},
]

SAY = {
    "right": {EN: "Correct! Well done.", TA: "சரியான பதில்! அருமை.", HI: "बिलकुल सही! शाबाश।", ML: "ശരിയുത്തരം! കൊള്ളാം."},
    "try_again": {EN: "Not quite. Try once more.", TA: "இல்லை, இன்னொரு முறை முயற்சி செய்யுங்கள்.", HI: "नहीं, एक बार और सोचिए।", ML: "അല്ല, ഒന്നുകൂടി ശ്രമിക്കൂ."},
    "answer_was": {EN: "The answer is: {answer}.", TA: "பதில்: {answer}.", HI: "जवाब है: {answer}।", ML: "ഉത്തരം: {answer}."},
    "another": {EN: "Shall I ask another?", TA: "இன்னொன்று கேட்கட்டுமா?", HI: "एक और पूछूँ?", ML: "ഇനി ഒന്നുകൂടി ചോദിക്കട്ടെ?"},
    "riddles_done": {EN: "That was every riddle for today. Let's play again tomorrow!", TA: "இன்றைக்கு விடுகதைகள் முடிந்தது. நாளை மீண்டும் விளையாடலாம்!", HI: "आज की पहेलियाँ खत्म। कल फिर खेलेंगे!", ML: "ഇന്നത്തെ കടങ്കഥകൾ തീർന്നു. നാളെ വീണ്ടും കളിക്കാം!"},
    "memory_thanks": {EN: "Thank you. I've kept that in your memory book for the family.", TA: "நன்றி. இதை குடும்பத்திற்காக உங்கள் நினைவுப் புத்தகத்தில் சேமித்தேன்.", HI: "धन्यवाद। मैंने इसे परिवार के लिए आपकी यादों की किताब में रख लिया है।", ML: "നന്ദി. ഇത് കുടുംബത്തിനായി നിങ്ങളുടെ ഓർമ്മപ്പുസ്തകത്തിൽ സൂക്ഷിച്ചു."},
    "recipe_name": {EN: "Lovely! Which dish shall we write down?", TA: "அருமை! எந்த உணவின் செய்முறையை எழுதலாம்?", HI: "बहुत अच्छा! कौन-सी चीज़ की विधि लिखें?", ML: "കൊള്ളാം! ഏത് വിഭവത്തിന്റെ പാചകരീതിയാണ് എഴുതേണ്ടത്?"},
    "recipe_steps": {EN: "Tell me how you make {dish}, step by step.", TA: "{dish} எப்படி செய்வீர்கள் என்று படிப்படியாகச் சொல்லுங்கள்.", HI: "{dish} कैसे बनाते हैं, एक-एक करके बताइए।", ML: "{dish} എങ്ങനെ ഉണ്ടാക്കും എന്ന് പടിപടിയായി പറയൂ."},
    "recipe_thanks": {EN: "Saved {dish} in the family recipe book. Everyone will love it.", TA: "{dish} செய்முறையை குடும்பச் சமையல் புத்தகத்தில் சேமித்தேன்.", HI: "{dish} की विधि परिवार की रसोई की किताब में रख ली।", ML: "{dish} കുടുംബ പാചകപ്പുസ്തകത്തിൽ സൂക്ഷിച്ചു."},
    "news": {EN: "Here is today's news in your language.", TA: "இன்றைய செய்திகள் உங்கள் மொழியில்.", HI: "आज की खबरें आपकी भाषा में।", ML: "ഇന്നത്തെ വാർത്തകൾ നിങ്ങളുടെ ഭാഷയിൽ."},
    "song_which": {EN: "Which song or singer would you like?", TA: "எந்தப் பாட்டு அல்லது பாடகர் வேண்டும்?", HI: "कौन-सा गाना या गायक सुनना है?", ML: "ഏത് പാട്ട് അല്ലെങ്കിൽ ഗായകനെയാണ് കേൾക്കേണ്ടത്?"},
    "song_play": {EN: "Here is {song}. Enjoy!", TA: "இதோ {song}. கேட்டு மகிழுங்கள்!", HI: "यह रहा {song}। आनंद लीजिए!", ML: "ഇതാ {song}. ആസ്വദിക്കൂ!"},
    "bye": {EN: "All right. Call me whenever you like.", TA: "சரி. எப்போது வேண்டுமானாலும் கூப்பிடுங்கள்.", HI: "ठीक है। जब मन करे, बुला लीजिए।", ML: "ശരി. എപ്പോൾ വേണമെങ്കിലും വിളിക്കൂ."},
    "open": {EN: "Open", TA: "திற", HI: "खोलें", ML: "തുറക്കുക"},
    "game": {EN: "Here are your games. Take your time and enjoy!", TA: "இதோ உங்கள் விளையாட்டுகள். நிதானமாக விளையாடுங்கள்!", HI: "ये रहे आपके खेल। आराम से खेलिए!", ML: "ഇതാ നിങ്ങളുടെ കളികൾ. സാവധാനം കളിക്കൂ!"},
}

NEWS_LANG = {EN: "en", TA: "ta", HI: "hi", ML: "ml", "bn-IN": "bn", "gu-IN": "gu", "kn-IN": "kn", "mr-IN": "mr", "pa-IN": "pa", "te-IN": "te", "od-IN": "or"}
