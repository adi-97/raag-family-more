import { $, AUTH_TOKEN_KEY, api, html, istDate, raw, toast } from "./lib.js";
import { brandName, pickerOptions, storedLanguage } from "./languages.js";
import { localize } from "./i18n.js";

const WORDS = {
  tagline: ["Where care sounds like family.", "அங்கு கவனிப்பு என்பது குடும்பம் போல ஒலிக்கிறது.", "जहाँ देखभाल परिवार जैसी लगती है।", "കരുതൽ ഒരു കുടുംബം പോലെ തോന്നുന്നിടത്ത്.", "যেখানে যত্নকে পরিবারের মতো মনে হয়।", "જ્યાં સંભાળ પરિવાર જેવી લાગે છે.", "ಯಾವಲ್ಲಿ ಕಾಳಜಿಯು ಕುಟುಂಬದಂತೆ ಭಾಸವಾಗುತ್ತದೆಯೋ.", "जिथे काळजी कुटुंबासारखी वाटते.", "ଯେଉଁଠାରେ ଯତ୍ନ ପରିବାର ପରି ଶୁଣାଯାଏ।", "ਜਿੱਥੇ ਦੇਖਭਾਲ ਪਰਿਵਾਰ ਵਰਗੀ ਲੱਗਦੀ ਹੈ।", "సంరక్షణ అనేది కుటుంబంలా అనిపించే చోట."],
  signIn: ["Sign in", "உள்நுழைக", "साइन इन करें", "സൈൻ ഇൻ ചെയ്യുക", "সাইন ইন করুন", "સાઇન ઇન કરો", "ಸೈನ್ ಇನ್ ಮಾಡಿ", "साइन इन करा", "ସାଇନ୍ ଇନ୍ କରନ୍ତୁ", "ਸਾਈਨ ਇਨ ਕਰੋ", "సైన్ ఇన్ చేయండి"],
  who: ["Email or sign-in ID", "மின்னஞ்சல் அல்லது உள்நுழைவு ID", "ईमेल या साइन-इन ID", "ഇമെയിൽ അല്ലെങ്കിൽ സൈൻ-ഇൻ ID", "ইমেল বা সাইন-ইন ID", "ઇમેઇલ અથવા સાઇન-ઇન ID", "ಇಮೇಲ್ ಅಥವಾ ಸೈನ್-ಇನ್ ID", "ईमेल किंवा साइन-इन ID", "ଇମେଲ୍ କିମ୍ବା ସାଇନ୍-ଇନ୍ ID", "ਈਮੇਲ ਜਾਂ ਸਾਈਨ-ਇਨ ID", "ఇమెయిల్ లేదా సైన్-ఇన్ ID"],
  hint: ["Grandparents and kids: type the ID your family gave you.", "தாத்தா, பாட்டி, குழந்தைகள்: குடும்பம் கொடுத்த ID-ஐத் தட்டச்சு செய்யுங்கள்.", "दादा-दादी और बच्चे: परिवार की दी हुई ID लिखें।", "മുത്തച്ഛനും മുത്തശ്ശിയും കുട്ടികളും: കുടുംബം തന്ന ID ടൈപ്പ് ചെയ്യുക.", "দাদু-দিদা ও শিশুরা: পরিবারের দেওয়া ID লিখুন।", "દાદા-દાદી અને બાળકો: પરિવારે આપેલી ID લખો.", "ಅಜ್ಜ-ಅಜ್ಜಿ ಮತ್ತು ಮಕ್ಕಳು: ಕುಟುಂಬ ಕೊಟ್ಟ ID ಟೈಪ್ ಮಾಡಿ.", "आजी-आजोबा आणि मुले: कुटुंबाने दिलेला ID टाइप करा.", "ଜେଜେବାପା-ଜେଜେମା ଓ ପିଲାମାନେ: ପରିବାର ଦେଇଥିବା ID ଲେଖନ୍ତୁ।", "ਦਾਦਾ-ਦਾਦੀ ਅਤੇ ਬੱਚੇ: ਪਰਿਵਾਰ ਵੱਲੋਂ ਦਿੱਤੀ ID ਲਿਖੋ।", "తాత-అమ్మమ్మలు, పిల్లలు: కుటుంబం ఇచ్చిన ID టైప్ చేయండి."],
  password: ["Password", "கடவுச்சொல்", "पासवर्ड", "പാസ്‌വേഡ്", "পাসওয়ার্ড", "પાસવર્ડ", "ಪಾಸ್‌ವರ್ಡ್", "पासवर्ड", "ପାସୱାର୍ଡ", "ਪਾਸਵਰਡ", "పాస్‌వర్డ్"],
  newPassword: ["Password (8+ characters)", "கடவுச்சொல் (8+ எழுத்துகள்)", "पासवर्ड (8+ अक्षर)", "പാസ്‌വേഡ് (8+ അക്ഷരങ്ങൾ)", "পাসওয়ার্ড (৮+ অক্ষর)", "પાસવર્ડ (8+ અક્ષર)", "ಪಾಸ್‌ವರ್ಡ್ (8+ ಅಕ್ಷರಗಳು)", "पासवर्ड (8+ अक्षरे)", "ପାସୱାର୍ଡ (8+ ଅକ୍ଷର)", "ਪਾਸਵਰਡ (8+ ਅੱਖਰ)", "పాస్‌వర్డ్ (8+ అక్షరాలు)"],
  go: ["Open my screen", "என் திரையைத் திற", "मेरी स्क्रीन खोलें", "എന്റെ സ്ക്രീൻ തുറക്കുക", "আমার স্ক্রিন খুলুন", "મારી સ્ક્રીન ખોલો", "ನನ್ನ ಪರದೆ ತೆರೆಯಿರಿ", "माझी स्क्रीन उघडा", "ମୋ ସ୍କ୍ରିନ୍ ଖୋଲନ୍ତୁ", "ਮੇਰੀ ਸਕਰੀਨ ਖੋਲ੍ਹੋ", "నా స్క్రీన్ తెరవండి"],
  createAccount: ["Create account", "கணக்கை உருவாக்கு", "खाता बनाएँ", "അക്കൗണ്ട് സൃഷ്ടിക്കുക", "অ্যাকাউন্ট তৈরি করুন", "ખાતું બનાવો", "ಖಾತೆ ರಚಿಸಿ", "खाते तयार करा", "ଖାତା ତିଆରି କରନ୍ତୁ", "ਖਾਤਾ ਬਣਾਓ", "ఖాతా సృష్టించండి"],
  newHere: ["New to Raag? Create an account", "Raag-க்குப் புதியவரா? கணக்கை உருவாக்குங்கள்", "Raag पर नए हैं? खाता बनाएँ", "Raag-ൽ പുതിയതാണോ? അക്കൗണ്ട് സൃഷ്ടിക്കുക", "Raag-এ নতুন? অ্যাকাউন্ট তৈরি করুন", "Raag માં નવા છો? ખાતું બનાવો", "Raag ಗೆ ಹೊಸಬರೇ? ಖಾತೆ ರಚಿಸಿ", "Raag वर नवीन आहात? खाते तयार करा", "Raag ରେ ନୂଆ? ଖାତା ତିଆରି କରନ୍ତୁ", "Raag 'ਤੇ ਨਵੇਂ ਹੋ? ਖਾਤਾ ਬਣਾਓ", "Raag కి కొత్తవారా? ఖాతా సృష్టించండి"],
  haveAccount: ["Already have an account? Sign in", "ஏற்கனவே கணக்கு உள்ளதா? உள்நுழையுங்கள்", "पहले से खाता है? साइन इन करें", "ഇതിനകം അക്കൗണ്ട് ഉണ്ടോ? സൈൻ ഇൻ ചെയ്യുക", "আগে থেকেই অ্যাকাউন্ট আছে? সাইন ইন করুন", "પહેલેથી ખાતું છે? સાઇન ઇન કરો", "ಈಗಾಗಲೇ ಖಾತೆ ಇದೆಯೇ? ಸೈನ್ ಇನ್ ಮಾಡಿ", "आधीच खाते आहे? साइन इन करा", "ଆଗରୁ ଖାତା ଅଛି? ସାଇନ୍ ଇନ୍ କରନ୍ତୁ", "ਪਹਿਲਾਂ ਹੀ ਖਾਤਾ ਹੈ? ਸਾਈਨ ਇਨ ਕਰੋ", "ఇప్పటికే ఖాతా ఉందా? సైన్ ఇన్ చేయండి"],
  name: ["Your name", "உங்கள் பெயர்", "आपका नाम", "നിങ്ങളുടെ പേര്", "আপনার নাম", "તમારું નામ", "ನಿಮ್ಮ ಹೆಸರು", "तुमचे नाव", "ଆପଣଙ୍କ ନାମ", "ਤੁਹਾਡਾ ਨਾਮ", "మీ పేరు"],
  email: ["Email", "மின்னஞ்சல்", "ईमेल", "ഇമെയിൽ", "ইমেল", "ઇમેઇલ", "ಇಮೇಲ್", "ईमेल", "ଇମେଲ୍", "ਈਮੇਲ", "ఇమెయిల్"],
  language: ["Language", "மொழி", "भाषा", "ഭാഷ", "ভাষা", "ભાષા", "ಭಾಷೆ", "भाषा", "ଭାଷା", "ਭਾਸ਼ਾ", "భాష"],
  invite: ["Invite token (if your family sent one)", "அழைப்பு டோக்கன் (குடும்பம் அனுப்பியிருந்தால்)", "निमंत्रण टोकन (अगर परिवार ने भेजा है)", "ക്ഷണ ടോക്കൺ (കുടുംബം അയച്ചിട്ടുണ്ടെങ്കിൽ)", "আমন্ত্রণ টোকেন (পরিবার পাঠালে)", "આમંત્રણ ટોકન (જો પરિવારે મોકલ્યું હોય)", "ಆಹ್ವಾನ ಟೋಕನ್ (ಕುಟುಂಬ ಕಳುಹಿಸಿದ್ದರೆ)", "आमंत्रण टोकन (कुटुंबाने पाठवले असल्यास)", "ନିମନ୍ତ୍ରଣ ଟୋକେନ୍ (ପରିବାର ପଠାଇଥିଲେ)", "ਸੱਦਾ ਟੋਕਨ (ਜੇ ਪਰਿਵਾਰ ਨੇ ਭੇਜਿਆ ਹੈ)", "ఆహ్వాన టోకెన్ (కుటుంబం పంపితే)"],
  noInvite: ["Leave empty to start a new family", "புதிய குடும்பத்தைத் தொடங்க காலியாக விடுங்கள்", "नया परिवार शुरू करने के लिए खाली छोड़ें", "പുതിയ കുടുംബം തുടങ്ങാൻ ശൂന്യമായി വിടുക", "নতুন পরিবার শুরু করতে খালি রাখুন", "નવો પરિવાર શરૂ કરવા ખાલી રાખો", "ಹೊಸ ಕುಟುಂಬ ಆರಂಭಿಸಲು ಖಾಲಿ ಬಿಡಿ", "नवीन कुटुंब सुरू करण्यासाठी रिकामे ठेवा", "ନୂଆ ପରିବାର ଆରମ୍ଭ କରିବାକୁ ଖାଲି ଛାଡନ୍ତୁ", "ਨਵਾਂ ਪਰਿਵਾਰ ਸ਼ੁਰੂ ਕਰਨ ਲਈ ਖਾਲੀ ਛੱਡੋ", "కొత్త కుటుంబం మొదలుపెట్టడానికి ఖాళీగా వదలండి"],
  idWrong: ["That ID didn't work. Ask your family to check it.", "அந்த ID வேலை செய்யவில்லை. குடும்பத்தினரிடம் சரிபார்க்கச் சொல்லுங்கள்.", "यह ID काम नहीं की। परिवार से इसे जाँचने को कहें।", "ആ ID പ്രവർത്തിച്ചില്ല. കുടുംബത്തോട് പരിശോധിക്കാൻ പറയുക.", "এই ID কাজ করেনি। পরিবারকে দেখে নিতে বলুন।", "આ ID કામ ન કર્યું. પરિવારને તપાસવા કહો.", "ಆ ID ಕೆಲಸ ಮಾಡಲಿಲ್ಲ. ಕುಟುಂಬದವರಿಗೆ ಪರಿಶೀಲಿಸಲು ಹೇಳಿ.", "हा ID चालला नाही. कुटुंबाला तो तपासायला सांगा.", "ସେହି ID କାମ କଲା ନାହିଁ। ପରିବାରକୁ ଯାଞ୍ଚ କରିବାକୁ କୁହନ୍ତୁ।", "ਇਹ ID ਕੰਮ ਨਹੀਂ ਕੀਤੀ। ਪਰਿਵਾਰ ਨੂੰ ਜਾਂਚਣ ਲਈ ਕਹੋ।", "ఆ ID పనిచేయలేదు. కుటుంబాన్ని తనిఖీ చేయమని అడగండి."],
  idWait: ["Too many tries. Wait a few minutes and try again.", "பல முறை முயற்சித்தீர்கள். சில நிமிடங்கள் கழித்து மீண்டும் முயலுங்கள்.", "बहुत बार कोशिश हो गई। कुछ मिनट रुककर फिर कोशिश करें।", "വളരെയധികം ശ്രമങ്ങൾ. കുറച്ച് മിനിറ്റ് കഴിഞ്ഞ് വീണ്ടും ശ്രമിക്കുക.", "অনেকবার চেষ্টা হয়েছে। কয়েক মিনিট পরে আবার চেষ্টা করুন।", "ઘણા પ્રયાસ થયા. થોડી મિનિટ પછી ફરી પ્રયાસ કરો.", "ತುಂಬಾ ಪ್ರಯತ್ನಗಳು. ಕೆಲವು ನಿಮಿಷಗಳ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.", "खूप प्रयत्न झाले. काही मिनिटांनी पुन्हा प्रयत्न करा.", "ବହୁତ ଥର ଚେଷ୍ଟା ହେଲା। କିଛି ମିନିଟ୍ ପରେ ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।", "ਬਹੁਤ ਵਾਰ ਕੋਸ਼ਿਸ਼ ਹੋਈ। ਕੁਝ ਮਿੰਟਾਂ ਬਾਅਦ ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ।", "చాలా ప్రయత్నాలు. కొన్ని నిమిషాల తర్వాత మళ్ళీ ప్రయత్నించండి."],
  wrongLogin: ["That email and password don't match.", "அந்த மின்னஞ்சலும் கடவுச்சொல்லும் பொருந்தவில்லை.", "ईमेल और पासवर्ड मेल नहीं खाते।", "ആ ഇമെയിലും പാസ്‌വേഡും പൊരുത്തപ്പെടുന്നില്ല.", "ইমেল আর পাসওয়ার্ড মিলছে না।", "ઇમેઇલ અને પાસવર્ડ મેળ ખાતા નથી.", "ಆ ಇಮೇಲ್ ಮತ್ತು ಪಾಸ್‌ವರ್ಡ್ ಹೊಂದಿಕೆಯಾಗುತ್ತಿಲ್ಲ.", "ईमेल आणि पासवर्ड जुळत नाहीत.", "ଇମେଲ୍ ଓ ପାସୱାର୍ଡ ମେଳ ଖାଉନାହିଁ।", "ਈਮੇਲ ਅਤੇ ਪਾਸਵਰਡ ਮੇਲ ਨਹੀਂ ਖਾਂਦੇ।", "ఆ ఇమెయిల్ మరియు పాస్‌వర్డ్ సరిపోలడం లేదు."],
  demo: ["Try the demo family", "டெமோ குடும்பத்தை முயற்சிக்கவும்", "डेमो परिवार आज़माएँ", "ഡെമോ കുടുംബം പരീക്ഷിക്കുക", "ডেমো পরিবার চেষ্টা করুন", "ડેમો પરિવાર અજમાવો", "ಡೆಮೊ ಕುಟುಂಬ ಪ್ರಯತ್ನಿಸಿ", "डेमो कुटुंब वापरून पाहा", "ଡେମୋ ପରିବାର ଚେଷ୍ଟା କରନ୍ତୁ", "ਡੈਮੋ ਪਰਿਵਾਰ ਅਜ਼ਮਾਓ", "డెమో కుటుంబాన్ని ప్రయత్నించండి"],
  close: ["Close", "மூடு", "बंद करें", "അടയ്ക്കുക", "বন্ধ করুন", "બંધ કરો", "ಮುಚ್ಚಿ", "बंद करा", "ବନ୍ଦ କରନ୍ତୁ", "ਬੰਦ ਕਰੋ", "మూసివేయండి"],
  demoTip: ["New here? Open the demo family to see every feature. No sign-up needed.", "புதியவரா? எல்லா அம்சங்களையும் பார்க்க டெமோ குடும்பத்தைத் திறக்கவும். கணக்கு தேவையில்லை.", "पहली बार आए हैं? सारी सुविधाएँ देखने के लिए डेमो परिवार खोलें। खाता ज़रूरी नहीं।", "ആദ്യമായാണോ? എല്ലാ സൗകര്യങ്ങളും കാണാൻ ഡെമോ കുടുംബം തുറക്കൂ. അക്കൗണ്ട് വേണ്ട.", "প্রথমবার এলেন? সব সুবিধা দেখতে ডেমো পরিবার খুলুন। অ্যাকাউন্ট লাগবে না।", "પહેલી વાર આવ્યા છો? બધી સુવિધાઓ જોવા ડેમો પરિવાર ખોલો. ખાતાની જરૂર નથી.", "ಮೊದಲ ಬಾರಿಗೆ ಬಂದಿದ್ದೀರಾ? ಎಲ್ಲಾ ಸೌಲಭ್ಯ ನೋಡಲು ಡೆಮೊ ಕುಟುಂಬ ತೆರೆಯಿರಿ. ಖಾತೆ ಬೇಕಿಲ್ಲ.", "पहिल्यांदा आलात? सर्व सुविधा पाहण्यासाठी डेमो कुटुंब उघडा. खाते लागत नाही.", "ପ୍ରଥମ ଥର ଆସିଛନ୍ତି? ସବୁ ସୁବିଧା ଦେଖିବାକୁ ଡେମୋ ପରିବାର ଖୋଲନ୍ତୁ। ଖାତା ଦରକାର ନାହିଁ।", "ਪਹਿਲੀ ਵਾਰ ਆਏ ਹੋ? ਸਾਰੀਆਂ ਸਹੂਲਤਾਂ ਦੇਖਣ ਲਈ ਡੈਮੋ ਪਰਿਵਾਰ ਖੋਲ੍ਹੋ। ਖਾਤੇ ਦੀ ਲੋੜ ਨਹੀਂ।", "మొదటిసారి వచ్చారా? అన్ని సదుపాయాలు చూడటానికి డెమో కుటుంబాన్ని తెరవండి. ఖాతా అవసరం లేదు."],
  demoWait: ["Please wait a little. We're running on a free hosting site 😅", "கொஞ்சம் காத்திருங்கள். இலவச ஹோஸ்டிங் தளத்தில் இயக்குகிறோம் 😅", "थोड़ा इंतज़ार करें। हम इसे मुफ़्त होस्टिंग साइट पर चला रहे हैं 😅", "അൽപ്പം കാത്തിരിക്കൂ. ഞങ്ങൾ ഇത് സൗജന്യ ഹോസ്റ്റിംഗ് സൈറ്റിലാണ് പ്രവർത്തിപ്പിക്കുന്നത് 😅", "একটু অপেক্ষা করুন। আমরা এটা বিনামূল্যের হোস্টিং সাইটে চালাচ্ছি 😅", "થોડી રાહ જુઓ. અમે આને મફત હોસ્ટિંગ સાઇટ પર ચલાવીએ છીએ 😅", "ಸ್ವಲ್ಪ ಕಾಯಿರಿ. ನಾವು ಇದನ್ನು ಉಚಿತ ಹೋಸ್ಟಿಂಗ್ ಸೈಟ್‌ನಲ್ಲಿ ನಡೆಸುತ್ತಿದ್ದೇವೆ 😅", "थोडं थांबा. आम्ही हे मोफत होस्टिंग साइटवर चालवत आहोत 😅", "ଟିକେ ଅପେକ୍ଷା କରନ୍ତୁ। ଆମେ ଏହାକୁ ମାଗଣା ହୋଷ୍ଟିଂ ସାଇଟ୍‌ରେ ଚଲାଉଛୁ 😅", "ਥੋੜ੍ਹਾ ਇੰਤਜ਼ਾਰ ਕਰੋ। ਅਸੀਂ ਇਸਨੂੰ ਮੁਫ਼ਤ ਹੋਸਟਿੰਗ ਸਾਈਟ 'ਤੇ ਚਲਾ ਰਹੇ ਹਾਂ 😅", "కొంచెం వేచి ఉండండి. మేము దీన్ని ఉచిత హోస్టింగ్ సైట్‌లో నడుపుతున్నాము 😅"],
};
const LANG = storedLanguage("familyLang");
const T = localize(WORDS, LANG);
const DEVICE = "raag.device";
const inviteFromUrl = () => new URLSearchParams(location.search).get("invite")?.trim() || "";

let mode = inviteFromUrl() ? "register" : "login";
let demo = false;

function signInForm() {
  return html`
    <form class="home-auth-card home-form" data-form="login">
      <label class="field">${T.who}<input name="who" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="254" required autofocus></label>
      <small class="muted">${T.hint}</small>
      <label class="field home-password" hidden>${T.password}<input name="password" type="password" autocomplete="current-password"></label>
      <p class="home-msg" role="alert" hidden></p>
      <button class="btn primary home-go">${T.go}</button>
      <button class="btn ghost home-switch" type="button" data-mode="register">${T.newHere}</button>
      ${demo ? html`<button class="btn sm home-demo" type="button" data-demo>✨ ${T.demo}</button><p class="home-wait" role="status"></p>` : ""}
    </form>`;
}

function registerForm() {
  return html`
    <form class="home-auth-card home-form" data-form="register">
      <label class="field">${T.name}<input name="name" required maxlength="120" autocomplete="name"></label>
      <label class="field">${T.email}<input name="email" type="email" required autocomplete="email"></label>
      <label class="field">${T.newPassword}<input name="password" type="password" minlength="8" required autocomplete="new-password"></label>
      <label class="field">${T.language}<select name="language">${raw(pickerOptions(LANG))}</select></label>
      <label class="field">${T.invite}<input name="invite_code" value="${inviteFromUrl()}" placeholder="${T.noInvite}"></label>
      <p class="home-msg" role="alert" hidden></p>
      <button class="btn primary">${T.createAccount}</button>
      <button class="btn ghost home-switch" type="button" data-mode="login">${T.haveAccount}</button>
    </form>`;
}

function paint() {
  $("#home-auth").innerHTML = (mode === "login" ? signInForm() : registerForm()).__html;
}

function paintTip() {
  $("#home-tip").innerHTML = html`<button class="btn ghost sm" type="button" data-tip-close aria-label="${T.close}">✕</button><p>👋 ${T.demoTip}</p><button class="btn primary" type="button" data-tip-go>✨ ${T.demo}</button>`.__html;
  $("#home-tip").hidden = !demo;
}

function demoFromTip() {
  $("#home-tip").hidden = true;
  mode = "login";
  paint();
  startDemo($("[data-demo]"));
}

function show(form, text) {
  const msg = form.querySelector(".home-msg");
  msg.textContent = text;
  msg.hidden = !text;
}

function isEmail(value) {
  return value.includes("@");
}

function fitWho(form) {
  const email = isEmail(form.who.value);
  form.querySelector(".home-password").hidden = !email;
  form.password.required = email;
  form.querySelector(".home-go").textContent = email ? T.signIn : T.go;
}

function enter(res) {
  localStorage.setItem(AUTH_TOKEN_KEY, res.token);
  localStorage.removeItem(DEVICE);
  const fams = res.user?.families ?? [];
  const active = fams[0] ?? null;
  if (active?.family_id) localStorage.setItem("familyId", String(active.family_id));
  location.replace(active?.elder_link ?? "/family");
}

async function signInById(form, value) {
  const res = await fetch("/v1/sign-in/id", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ login_id: value }) });
  if (!res.ok) return show(form, res.status === 429 ? T.idWait : T.idWrong);
  const out = await res.json();
  localStorage.setItem(DEVICE, out.path);
  if (out.kind === "elder") localStorage.setItem("elderToken", out.path.split("/").pop());
  location.replace(out.path);
}

async function submit(form) {
  const btn = form.querySelector(".btn.primary");
  btn.classList.add("busy");
  show(form, "");
  const f = new FormData(form);
  try {
    if (form.dataset.form === "register") {
      return enter(await api("/v1/auth/register", {
        method: "POST",
        body: { name: f.get("name"), email: f.get("email"), password: f.get("password"), language: f.get("language"), claim_family_id: Number(localStorage.getItem("familyId")) || null, invite_code: String(f.get("invite_code") || "").trim() || null },
      }));
    }
    const who = String(f.get("who") || "").trim();
    if (!isEmail(who)) return await signInById(form, who);
    try {
      enter(await api("/v1/auth/login", { method: "POST", body: { email: who, password: f.get("password") } }));
    } catch (_) {
      show(form, T.wrongLogin);
    }
  } catch (err) {
    show(form, err.message);
  } finally {
    btn.classList.remove("busy");
  }
}

async function startDemo(button) {
  const wait = button.parentElement.querySelector(".home-wait");
  button.classList.add("busy");
  wait.textContent = T.demoWait;
  try {
    const clock = await api("/v1/clock").catch(() => null);
    const day = istDate(clock?.now_ist ?? new Date().toISOString());
    await api("/v1/clock", { method: "POST", body: { at: new Date(`${day}T08:55:00+05:30`).toISOString() } }).catch(() => null);
    const res = await api("/v1/demo/seed", { method: "POST" });
    localStorage.setItem("familyId", res.id);
    await api("/v1/tick", { method: "POST" }).catch(() => null);
    location.assign("/family");
  } catch (err) {
    toast(err.message);
    wait.textContent = "";
    button.classList.remove("busy");
  }
}

async function route() {
  const device = localStorage.getItem(DEVICE);
  if (localStorage.getItem(AUTH_TOKEN_KEY)) {
    const me = await api("/v1/auth/me").catch(() => null);
    if (me?.user) return location.replace(me.user.families?.[0]?.elder_link ?? "/family"), true;
    localStorage.removeItem(AUTH_TOKEN_KEY);
  }
  if (device && /^\/(link|kid)\//.test(device)) return location.replace(device), true;
  return false;
}

async function boot() {
  document.documentElement.lang = LANG.slice(0, 2);
  $(".tagline").textContent = T.tagline;
  $(".home-logo img").alt = brandName(LANG);
  $("#home-lang").innerHTML = pickerOptions(LANG);
  $("#home-lang").addEventListener("change", (ev) => {
    localStorage.setItem("familyLang", ev.target.value);
    location.reload();
  });
  if (await route()) return;
  demo = Boolean(await api("/v1/clock").catch(() => null));
  paint();
  paintTip();
}

$("#home-auth").addEventListener("input", (ev) => {
  const form = ev.target.closest("form[data-form=login]");
  if (form && ev.target.name === "who") fitWho(form);
});
$("#home-auth").addEventListener("click", (ev) => {
  const swap = ev.target.closest("[data-mode]");
  if (swap) {
    mode = swap.dataset.mode;
    return paint();
  }
  const button = ev.target.closest("[data-demo]");
  if (button) {
    $("#home-tip").hidden = true;
    startDemo(button);
  }
});
$("#home-tip").addEventListener("click", (ev) => {
  if (ev.target.closest("[data-tip-close]")) $("#home-tip").hidden = true;
  else if (ev.target.closest("[data-tip-go]")) demoFromTip();
});
$("#home-auth").addEventListener("submit", (ev) => {
  const form = ev.target.closest("form");
  if (!form) return;
  ev.preventDefault();
  submit(form);
});

boot();
