import re
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Bill, Expense, Member
from app.notifications import rupees
from app.services.bills import monthly_paise, payment_note, status_of

SOON_DAYS = 7
LATER_DAYS = 30
CHANGE_PERCENT = 15
CHANGE_WINDOW_DAYS = 90
LANGUAGES = ("en", "ta", "hi", "ml", "bn", "gu", "kn", "mr", "od", "pa", "te")

DAYS = {
    "en": "days", "ta": "நாட்கள்", "hi": "दिन", "ml": "ദിവസം", "bn": "দিন", "gu": "દિવસ",
    "kn": "ದಿನ", "mr": "दिवस", "od": "ଦିନ", "pa": "ਦਿਨ", "te": "రోజులు",
}
AMOUNT = {
    "en": "Amount", "ta": "தொகை", "hi": "राशि", "ml": "തുക", "bn": "পরিমাণ", "gu": "રકમ",
    "kn": "ಮೊತ್ತ", "mr": "रक्कम", "od": "ପରିମାଣ", "pa": "ਰਕਮ", "te": "మొత్తం",
}

TEMPLATES = {
    "overdue": {
        "en": "The {name} bill is late by {days} {dword}.{amt} Please pay it soon.",
        "ta": "{name} பில் {days} {dword} தாமதமாகிவிட்டது.{amt} தயவுசெய்து விரைவில் செலுத்துங்கள்.",
        "hi": "{name} का बिल {days} {dword} से बकाया है।{amt} कृपया जल्दी भर दें।",
        "ml": "{name} ബിൽ {days} {dword} വൈകി.{amt} ദയവായി വേഗം അടയ്ക്കുക.",
        "bn": "{name} বিল {days} {dword} দেরি হয়েছে।{amt} অনুগ্রহ করে তাড়াতাড়ি দিন।",
        "gu": "{name} બિલ {days} {dword} મોડું છે.{amt} કૃપા કરીને જલદી ભરો.",
        "kn": "{name} ಬಿಲ್ {days} {dword} ತಡವಾಗಿದೆ.{amt} ದಯವಿಟ್ಟು ಬೇಗ ಪಾವತಿಸಿ.",
        "mr": "{name} बिल {days} {dword} उशिरा आहे.{amt} कृपया लवकर भरा.",
        "od": "{name} ବିଲ୍ {days} {dword} ଡେରି ହୋଇଛି।{amt} ଦୟାକରି ଶୀଘ୍ର ଦିଅନ୍ତୁ।",
        "pa": "{name} ਦਾ ਬਿੱਲ {days} {dword} ਤੋਂ ਬਕਾਇਆ ਹੈ।{amt} ਕਿਰਪਾ ਕਰਕੇ ਜਲਦੀ ਭਰੋ।",
        "te": "{name} బిల్లు {days} {dword} ఆలస్యమైంది.{amt} దయచేసి త్వరగా చెల్లించండి.",
    },
    "due_today": {
        "en": "The {name} bill is due today.{amt}",
        "ta": "{name} பில் இன்றே கட்ட வேண்டும்.{amt}",
        "hi": "{name} का बिल आज भरना है।{amt}",
        "ml": "{name} ബിൽ ഇന്ന് അടയ്ക്കണം.{amt}",
        "bn": "{name} বিল আজ দিতে হবে।{amt}",
        "gu": "{name} બિલ આજે ભરવાનું છે.{amt}",
        "kn": "{name} ಬಿಲ್ ಇಂದು ಪಾವತಿಸಬೇಕು.{amt}",
        "mr": "{name} बिल आज भरायचे आहे.{amt}",
        "od": "{name} ବିଲ୍ ଆଜି ଦେବାକୁ ହେବ।{amt}",
        "pa": "{name} ਦਾ ਬਿੱਲ ਅੱਜ ਭਰਨਾ ਹੈ।{amt}",
        "te": "{name} బిల్లు ఈ రోజు చెల్లించాలి.{amt}",
    },
    "due_tomorrow": {
        "en": "The {name} bill is due tomorrow.{amt}",
        "ta": "{name} பில் நாளை கட்ட வேண்டும்.{amt}",
        "hi": "{name} का बिल कल भरना है।{amt}",
        "ml": "{name} ബിൽ നാളെ അടയ്ക്കണം.{amt}",
        "bn": "{name} বিল কাল দিতে হবে।{amt}",
        "gu": "{name} બિલ કાલે ભરવાનું છે.{amt}",
        "kn": "{name} ಬಿಲ್ ನಾಳೆ ಪಾವತಿಸಬೇಕು.{amt}",
        "mr": "{name} बिल उद्या भरायचे आहे.{amt}",
        "od": "{name} ବିଲ୍ ଆସନ୍ତାକାଲି ଦେବାକୁ ହେବ।{amt}",
        "pa": "{name} ਦਾ ਬਿੱਲ ਕੱਲ੍ਹ ਭਰਨਾ ਹੈ।{amt}",
        "te": "{name} బిల్లు రేపు చెల్లించాలి.{amt}",
    },
    "due_soon": {
        "en": "The {name} bill is due in {days} {dword}.{amt}",
        "ta": "{name} பில் கட்ட இன்னும் {days} {dword} உள்ளன.{amt}",
        "hi": "{name} का बिल भरने में {days} {dword} बाकी हैं।{amt}",
        "ml": "{name} ബിൽ അടയ്ക്കാൻ ഇനി {days} {dword} ഉണ്ട്.{amt}",
        "bn": "{name} বিল দিতে আর {days} {dword} বাকি।{amt}",
        "gu": "{name} બિલ ભરવામાં હજી {days} {dword} બાકી છે.{amt}",
        "kn": "{name} ಬಿಲ್ ಪಾವತಿಸಲು ಇನ್ನು {days} {dword} ಇದೆ.{amt}",
        "mr": "{name} बिल भरायला अजून {days} {dword} आहेत.{amt}",
        "od": "{name} ବିଲ୍ ଦେବାକୁ ଆଉ {days} {dword} ବାକି ଅଛି।{amt}",
        "pa": "{name} ਦਾ ਬਿੱਲ ਭਰਨ ਵਿੱਚ ਹਾਲੇ {days} {dword} ਬਾਕੀ ਹਨ।{amt}",
        "te": "{name} బిల్లు చెల్లించడానికి ఇంకా {days} {dword} ఉన్నాయి.{amt}",
    },
    "month_total": {
        "en": "In all, you have {amount} of bills to pay this month.",
        "ta": "இந்த மாதம் மொத்தம் {amount} கட்ட வேண்டும்.",
        "hi": "इस महीने कुल {amount} भरना है।",
        "ml": "ഈ മാസം ആകെ {amount} അടയ്ക്കാനുണ്ട്.",
        "bn": "এই মাসে মোট {amount} দিতে হবে।",
        "gu": "આ મહિને કુલ {amount} ભરવાના છે.",
        "kn": "ಈ ತಿಂಗಳು ಒಟ್ಟು {amount} ಪಾವತಿಸಬೇಕು.",
        "mr": "या महिन्यात एकूण {amount} भरायचे आहेत.",
        "od": "ଏହି ମାସରେ ମୋଟ {amount} ଦେବାକୁ ହେବ।",
        "pa": "ਇਸ ਮਹੀਨੇ ਕੁੱਲ {amount} ਭਰਨੇ ਹਨ।",
        "te": "ఈ నెల మొత్తం {amount} చెల్లించాలి.",
    },
    "charge_up": {
        "en": "Your {name} bill was {amount} last time. That is {pct} percent more than usual.",
        "ta": "உங்கள் {name} பில் கடந்த முறை {amount}. இது வழக்கத்தை விட {pct} சதவீதம் அதிகம்.",
        "hi": "आपका {name} बिल पिछली बार {amount} था। यह सामान्य से {pct} प्रतिशत ज़्यादा है।",
        "ml": "നിങ്ങളുടെ {name} ബിൽ കഴിഞ്ഞ തവണ {amount} ആയിരുന്നു. ഇത് പതിവിലും {pct} ശതമാനം കൂടുതലാണ്.",
        "bn": "আপনার {name} বিল গতবার {amount} ছিল। এটা সাধারণের চেয়ে {pct} শতাংশ বেশি।",
        "gu": "તમારું {name} બિલ છેલ્લી વખત {amount} હતું. તે સામાન્ય કરતાં {pct} ટકા વધારે છે.",
        "kn": "ನಿಮ್ಮ {name} ಬಿಲ್ ಕಳೆದ ಬಾರಿ {amount} ಆಗಿತ್ತು. ಇದು ಸಾಮಾನ್ಯಕ್ಕಿಂತ ಶೇಕಡಾ {pct} ಹೆಚ್ಚು.",
        "mr": "तुमचे {name} बिल मागच्या वेळी {amount} होते. ते नेहमीपेक्षा {pct} टक्के जास्त आहे.",
        "od": "ଆପଣଙ୍କ {name} ବିଲ୍ ଗତଥର {amount} ଥିଲା। ଏହା ସାଧାରଣଠାରୁ {pct} ପ୍ରତିଶତ ବେଶି।",
        "pa": "ਤੁਹਾਡਾ {name} ਬਿੱਲ ਪਿਛਲੀ ਵਾਰ {amount} ਸੀ। ਇਹ ਆਮ ਨਾਲੋਂ {pct} ਪ੍ਰਤੀਸ਼ਤ ਵੱਧ ਹੈ।",
        "te": "మీ {name} బిల్లు గత సారి {amount}. ఇది సాధారణం కంటే {pct} శాతం ఎక్కువ.",
    },
    "charge_down": {
        "en": "Your {name} bill was {amount} last time. That is {pct} percent less than usual.",
        "ta": "உங்கள் {name} பில் கடந்த முறை {amount}. இது வழக்கத்தை விட {pct} சதவீதம் குறைவு.",
        "hi": "आपका {name} बिल पिछली बार {amount} था। यह सामान्य से {pct} प्रतिशत कम है।",
        "ml": "നിങ്ങളുടെ {name} ബിൽ കഴിഞ്ഞ തവണ {amount} ആയിരുന്നു. ഇത് പതിവിലും {pct} ശതമാനം കുറവാണ്.",
        "bn": "আপনার {name} বিল গতবার {amount} ছিল। এটা সাধারণের চেয়ে {pct} শতাংশ কম।",
        "gu": "તમારું {name} બિલ છેલ્લી વખત {amount} હતું. તે સામાન્ય કરતાં {pct} ટકા ઓછું છે.",
        "kn": "ನಿಮ್ಮ {name} ಬಿಲ್ ಕಳೆದ ಬಾರಿ {amount} ಆಗಿತ್ತು. ಇದು ಸಾಮಾನ್ಯಕ್ಕಿಂತ ಶೇಕಡಾ {pct} ಕಡಿಮೆ.",
        "mr": "तुमचे {name} बिल मागच्या वेळी {amount} होते. ते नेहमीपेक्षा {pct} टक्के कमी आहे.",
        "od": "ଆପଣଙ୍କ {name} ବିଲ୍ ଗତଥର {amount} ଥିଲା। ଏହା ସାଧାରଣଠାରୁ {pct} ପ୍ରତିଶତ କମ୍।",
        "pa": "ਤੁਹਾਡਾ {name} ਬਿੱਲ ਪਿਛਲੀ ਵਾਰ {amount} ਸੀ। ਇਹ ਆਮ ਨਾਲੋਂ {pct} ਪ੍ਰਤੀਸ਼ਤ ਘੱਟ ਹੈ।",
        "te": "మీ {name} బిల్లు గత సారి {amount}. ఇది సాధారణం కంటే {pct} శాతం తక్కువ.",
    },
    "monthly_spend": {
        "en": "On average you spend {amount} a month on bills.",
        "ta": "பில்களுக்காக மாதத்திற்கு சராசரியாக {amount} செலவாகிறது.",
        "hi": "बिलों पर औसतन हर महीने {amount} खर्च होता है।",
        "ml": "ബില്ലുകൾക്കായി മാസം ശരാശരി {amount} ചെലവാകുന്നു.",
        "bn": "বিলের জন্য গড়ে মাসে {amount} খরচ হয়।",
        "gu": "બિલ પાછળ દર મહિને સરેરાશ {amount} ખર્ચ થાય છે.",
        "kn": "ಬಿಲ್‌ಗಳಿಗೆ ತಿಂಗಳಿಗೆ ಸರಾಸರಿ {amount} ಖರ್ಚಾಗುತ್ತದೆ.",
        "mr": "बिलांवर दर महिन्याला सरासरी {amount} खर्च होतो.",
        "od": "ବିଲ୍ ପାଇଁ ମାସକୁ ହାରାହାରି {amount} ଖର୍ଚ୍ଚ ହୁଏ।",
        "pa": "ਬਿੱਲਾਂ ਉੱਤੇ ਹਰ ਮਹੀਨੇ ਔਸਤਨ {amount} ਖਰਚ ਹੁੰਦਾ ਹੈ।",
        "te": "బిల్లులకు నెలకు సగటున {amount} ఖర్చవుతుంది.",
    },
    "biggest": {
        "en": "Your biggest bill is {name}, about {amount} a month.",
        "ta": "உங்கள் மிகப்பெரிய பில் {name}, மாதம் சுமார் {amount}.",
        "hi": "आपका सबसे बड़ा बिल {name} है, लगभग {amount} महीना।",
        "ml": "നിങ്ങളുടെ ഏറ്റവും വലിയ ബിൽ {name} ആണ്, മാസം ഏകദേശം {amount}.",
        "bn": "আপনার সবচেয়ে বড় বিল {name}, মাসে প্রায় {amount}।",
        "gu": "તમારું સૌથી મોટું બિલ {name} છે, મહિને લગભગ {amount}.",
        "kn": "ನಿಮ್ಮ ಅತಿ ದೊಡ್ಡ ಬಿಲ್ {name}, ತಿಂಗಳಿಗೆ ಸುಮಾರು {amount}.",
        "mr": "तुमचे सर्वात मोठे बिल {name} आहे, महिन्याला सुमारे {amount}.",
        "od": "ଆପଣଙ୍କ ସବୁଠାରୁ ବଡ଼ ବିଲ୍ {name}, ମାସକୁ ପ୍ରାୟ {amount}।",
        "pa": "ਤੁਹਾਡਾ ਸਭ ਤੋਂ ਵੱਡਾ ਬਿੱਲ {name} ਹੈ, ਮਹੀਨੇ ਦਾ ਲਗਭਗ {amount}।",
        "te": "మీ అతిపెద్ద బిల్లు {name}, నెలకు సుమారు {amount}.",
    },
    "payer": {
        "en": "{who} pays {count} of the bills.",
        "ta": "{who} {count} பில்களைக் கட்டுகிறார்.",
        "hi": "{who} {count} बिल भरते हैं।",
        "ml": "{who} {count} ബില്ലുകൾ അടയ്ക്കുന്നു.",
        "bn": "{who} {count}টি বিল দেন।",
        "gu": "{who} {count} બિલ ભરે છે.",
        "kn": "{who} {count} ಬಿಲ್ ಪಾವತಿಸುತ್ತಾರೆ.",
        "mr": "{who} {count} बिले भरतात.",
        "od": "{who} {count}ଟି ବିଲ୍ ଦିଅନ୍ତି।",
        "pa": "{who} {count} ਬਿੱਲ ਭਰਦੇ ਹਨ।",
        "te": "{who} {count} బిల్లులు చెల్లిస్తారు.",
    },
    "clear": {
        "en": "Nothing is due soon. All your bills are in order.",
        "ta": "விரைவில் கட்ட வேண்டிய பில் எதுவும் இல்லை. எல்லாம் சரியாக உள்ளது.",
        "hi": "अभी कोई बिल बाकी नहीं है। सब ठीक है।",
        "ml": "ഉടനെ അടയ്ക്കേണ്ട ബില്ലുകളൊന്നുമില്ല. എല്ലാം ശരിയാണ്.",
        "bn": "এখন কোনো বিল বাকি নেই। সব ঠিক আছে।",
        "gu": "હમણાં કોઈ બિલ બાકી નથી. બધું બરાબર છે.",
        "kn": "ಈಗ ಯಾವುದೇ ಬಿಲ್ ಬಾಕಿ ಇಲ್ಲ. ಎಲ್ಲವೂ ಸರಿಯಾಗಿದೆ.",
        "mr": "आता कोणतेही बिल बाकी नाही. सगळे ठीक आहे.",
        "od": "ଏବେ କୌଣସି ବିଲ୍ ବାକି ନାହିଁ। ସବୁ ଠିକ୍ ଅଛି।",
        "pa": "ਹੁਣ ਕੋਈ ਬਿੱਲ ਬਾਕੀ ਨਹੀਂ। ਸਭ ਠੀਕ ਹੈ।",
        "te": "ఇప్పుడు ఏ బిల్లూ మిగలలేదు. అన్నీ సరిగ్గా ఉన్నాయి.",
    },
    "no_overdue": {
        "en": "No bill is overdue.",
        "ta": "தாமதமான பில் எதுவும் இல்லை.",
        "hi": "कोई बिल बकाया नहीं है।",
        "ml": "വൈകിയ ബില്ലുകളൊന്നുമില്ല.",
        "bn": "কোনো বিল দেরি হয়নি।",
        "gu": "કોઈ બિલ મોડું નથી.",
        "kn": "ಯಾವುದೇ ಬಿಲ್ ತಡವಾಗಿಲ್ಲ.",
        "mr": "कोणतेही बिल उशिरा नाही.",
        "od": "କୌଣସି ବିଲ୍ ଡେରି ହୋଇନାହିଁ।",
        "pa": "ਕੋਈ ਬਿੱਲ ਬਕਾਇਆ ਨਹੀਂ ਹੈ।",
        "te": "ఆలస్యమైన బిల్లు ఏదీ లేదు.",
    },
    "no_change": {
        "en": "No bill has changed much from the usual amount.",
        "ta": "எந்த பில்லும் வழக்கமான தொகையிலிருந்து அதிகம் மாறவில்லை.",
        "hi": "किसी बिल की राशि सामान्य से ज़्यादा नहीं बदली है।",
        "ml": "ഒരു ബില്ലും പതിവ് തുകയിൽ നിന്ന് കാര്യമായി മാറിയിട്ടില്ല.",
        "bn": "কোনো বিলের পরিমাণ সাধারণ থেকে বেশি বদলায়নি।",
        "gu": "કોઈ બિલની રકમ સામાન્ય કરતાં વધારે બદલાઈ નથી.",
        "kn": "ಯಾವುದೇ ಬಿಲ್ ಸಾಮಾನ್ಯ ಮೊತ್ತದಿಂದ ಹೆಚ್ಚು ಬದಲಾಗಿಲ್ಲ.",
        "mr": "कोणत्याही बिलाची रक्कम नेहमीपेक्षा जास्त बदललेली नाही.",
        "od": "କୌଣସି ବିଲ୍ ସାଧାରଣ ପରିମାଣରୁ ବେଶି ବଦଳିନାହିଁ।",
        "pa": "ਕਿਸੇ ਬਿੱਲ ਦੀ ਰਕਮ ਆਮ ਨਾਲੋਂ ਜ਼ਿਆਦਾ ਨਹੀਂ ਬਦਲੀ।",
        "te": "ఏ బిల్లు కూడా సాధారణ మొత్తం నుండి ఎక్కువగా మారలేదు.",
    },
    "spent": {
        "en": "You have spent {amount} on {name} so far.",
        "ta": "{name}-க்கு இதுவரை {amount} செலவழித்துள்ளீர்கள்.",
        "hi": "आपने {name} पर अब तक {amount} खर्च किए हैं।",
        "ml": "{name}-ന് ഇതുവരെ {amount} ചെലവഴിച്ചു.",
        "bn": "{name}-এর জন্য এখন পর্যন্ত {amount} খরচ হয়েছে।",
        "gu": "{name} પર અત્યાર સુધી {amount} ખર્ચ થયો છે.",
        "kn": "{name}ಗೆ ಇದುವರೆಗೆ {amount} ಖರ್ಚಾಗಿದೆ.",
        "mr": "{name} वर आतापर्यंत {amount} खर्च झाले आहेत.",
        "od": "{name} ପାଇଁ ଏପର୍ଯ୍ୟନ୍ତ {amount} ଖର୍ଚ୍ଚ ହୋଇଛି।",
        "pa": "{name} ਉੱਤੇ ਹੁਣ ਤੱਕ {amount} ਖਰਚ ਹੋਏ ਹਨ।",
        "te": "{name} కోసం ఇప్పటివరకు {amount} ఖర్చయింది.",
    },
    "spent_none": {
        "en": "No payment for {name} has been recorded yet.",
        "ta": "{name} பில்லுக்கு இதுவரை எந்த கட்டணமும் பதிவாகவில்லை.",
        "hi": "{name} के लिए अभी तक कोई भुगतान दर्ज नहीं है।",
        "ml": "{name}-ന് ഇതുവരെ പേയ്മെന്റ് രേഖപ്പെടുത്തിയിട്ടില്ല.",
        "bn": "{name}-এর কোনো পেমেন্ট এখনো নথিভুক্ত হয়নি।",
        "gu": "{name} માટે હજી કોઈ ચુકવણી નોંધાઈ નથી.",
        "kn": "{name}ಗೆ ಇನ್ನೂ ಯಾವುದೇ ಪಾವತಿ ದಾಖಲಾಗಿಲ್ಲ.",
        "mr": "{name} साठी अजून कोणतेही पेमेंट नोंदलेले नाही.",
        "od": "{name} ପାଇଁ ଏପର୍ଯ୍ୟନ୍ତ କୌଣସି ଦେୟ ଲେଖାଯାଇନାହିଁ।",
        "pa": "{name} ਲਈ ਹਾਲੇ ਕੋਈ ਭੁਗਤਾਨ ਦਰਜ ਨਹੀਂ ਹੈ।",
        "te": "{name} కోసం ఇంకా ఎలాంటి చెల్లింపు నమోదు కాలేదు.",
    },
}

CATEGORY_WORDS = {
    "electricity": ("electric", "current", "power", "light bill", "கரண்ட்", "மின்சார", "மின்", "बिजली", "बिजळी", "కరెంట్", "വൈദ്യുതി", "বিদ্যুৎ", "વીજળી", "ವಿದ್ಯುತ್", "ବିଜୁଳି", "ਬਿਜਲੀ"),
    "water": ("water", "தண்ணீர்", "நீர்", "குடிநீர்", "पानी", "నీళ్ల", "വെള്ളം", "জল", "પાણી", "ನೀರು", "ପାଣି", "ਪਾਣੀ"),
    "gas": ("gas", "cylinder", "கேஸ்", "சிலிண்டர்", "गैस", "सिलेंडर", "గ్యాస్", "ഗ്യാസ്"),
    "internet": ("internet", "wifi", "wi-fi", "broadband", "இணைய", "இன்டர்நெட்", "इंटरनेट", "वाईफाई"),
    "phone": ("phone", "mobile", "recharge", "போன்", "மொபைல்", "फोन", "मोबाइल", "रिचार्ज"),
    "rent": ("rent", "வாடகை", "किराया", "भाड़ा"),
    "maintenance": ("maintenance", "பராமரிப்பு", "मेंटेनेंस", "रखरखाव"),
    "property_tax": ("property tax", "house tax", "tax", "வரி", "टैक्स", "कर"),
    "insurance": ("insurance", "காப்பீடு", "இன்சூரன்ஸ்", "बीमा", "इंश्योरेंस"),
}
BIGGEST_WORDS = ("biggest", "largest", "highest", "most expensive", "பெரிய", "அதிகமான பில்", "सबसे बड़ा", "सबसे बड़े", "सबसे ज्यादा", "सबसे ज़्यादा", "सबसे महंगा")
CHANGE_WORDS = ("go up", "gone up", "went up", "increase", "higher", "changed", "more than usual", "less than usual", "உயர்", "அதிகரி", "கூடி", "மாறி", "बढ़", "बढ", "बदल", "ज्यादा आया", "ज़्यादा आया")
OVERDUE_WORDS = ("overdue", "late", "pending", "missed", "unpaid", "not paid", "தாமத", "பாக்கி", "நிலுவை", "கட்டவில்லை", "बकाया", "देर", "पेंडिंग", "लेट", "नहीं भरा")
WHEN_WORDS = ("when", "due", "date", "next", "எப்போ", "எப்பொழுது", "எப்ப", "कब", "तारीख", "अगला")
TOTAL_WORDS = ("total", "altogether", "how much", "amount", "மொத்த", "எவ்வளவு", "தொகை", "कुल", "कितना", "कितने", "कितनी", "राशि")
SPEND_WORDS = ("spend", "spent", "spending", "cost me", "paid on", "செலவ", "खर्च")
WHO_WORDS = ("who", "யார்", "कौन", "किसे", "किसको")


def _has(text: str, words) -> bool:
    for word in words:
        if word.isascii():
            if re.search(r"\b" + re.escape(word), text):
                return True
        elif word in text:
            return True
    return False


def _item(key, tone, icon, title, detail, plain_values, bill_id=None, amount_paise=None, **values):
    return {
        "key": key,
        "tone": tone,
        "icon": icon,
        "title": title,
        "detail": detail,
        "plain": "",
        "bill_id": bill_id,
        "amount_paise": amount_paise,
        "values": values | plain_values,
    }


def _template_of(key: str) -> str:
    return key.split(":")[0]


def render(template: str, values: dict, amount_paise: int | None, language: str) -> str:
    short = (language or "").split("-")[0]
    lang = short if short in LANGUAGES else "en"
    days = values.get("days")
    dword = DAYS[lang]
    if lang == "en" and days == 1:
        dword = "day"
    amt = f" {AMOUNT[lang]}: {rupees(amount_paise)}." if amount_paise is not None else ""
    return TEMPLATES[template][lang].format(
        name=values.get("name", ""),
        days=days,
        dword=dword,
        amt=amt,
        amount=rupees(amount_paise) if amount_paise is not None else "",
        pct=values.get("pct"),
        who=values.get("who", ""),
        count=values.get("count"),
    )


def spoken(item: dict, language: str) -> str:
    return render(_template_of(item["key"]), item["values"], item["amount_paise"], language)


def _days_text(days: int) -> str:
    return f"{days} day" if days == 1 else f"{days} days"


def _nice(day: date) -> str:
    return f"{day.day} {day.strftime('%b')}"


def build(bills: list[Bill], names: dict[int, str], today: date) -> list[dict]:
    bills = [b for b in bills if b.active and not b.archived]
    overdue, soon, later, changes = [], [], [], []
    for b in sorted(bills, key=lambda x: (x.next_due, x.id)):
        days = (b.next_due - today).days
        if status_of(b, today) == "overdue":
            overdue.append((b, -days))
        elif days <= SOON_DAYS:
            soon.append((b, days))
        elif days <= LATER_DAYS:
            later.append((b, days))
        if (
            b.last_paid_on is not None
            and b.last_paid_paise is not None
            and b.amount_paise
            and (today - b.last_paid_on).days <= CHANGE_WINDOW_DAYS
        ):
            pct = round(abs(b.last_paid_paise - b.amount_paise) * 100 / b.amount_paise)
            if pct > CHANGE_PERCENT:
                changes.append((b, pct, b.last_paid_paise > b.amount_paise))
    items: list[dict] = []
    if not overdue and not soon:
        items.append(_item("clear", "ok", "✅", "All bills are in order", "Nothing is overdue or due this week", {}))
    for b, late in sorted(overdue, key=lambda x: -x[1]):
        items.append(
            _item(
                f"overdue:{b.id}", "bad", "⚠️", f"{b.name} is overdue",
                f"{_days_text(late)} late · was due {_nice(b.next_due)}", {"days": late},
                b.id, b.amount_paise, name=b.name, category=b.category,
            )
        )
    for b, days in soon:
        template = "due_today" if days == 0 else "due_tomorrow" if days == 1 else "due_soon"
        when = "today" if days == 0 else "tomorrow" if days == 1 else f"in {_days_text(days)}"
        items.append(
            _item(
                f"{template}:{b.id}", "warn", "⏰", f"{b.name} is due {when}",
                f"Due {_nice(b.next_due)}", {"days": days}, b.id, b.amount_paise, name=b.name, category=b.category,
            )
        )
    for b, pct, up in sorted(changes, key=lambda x: -x[1]):
        items.append(
            _item(
                f"{'charge_up' if up else 'charge_down'}:{b.id}", "warn" if up else "info", "📈" if up else "📉",
                f"{b.name} was {pct}% {'higher' if up else 'lower'} than usual",
                f"Last paid {rupees(b.last_paid_paise)}, usual {rupees(b.amount_paise)}", {"pct": pct},
                b.id, b.last_paid_paise, name=b.name, category=b.category, usual_paise=b.amount_paise,
            )
        )
    month_end = date(today.year + (today.month == 12), today.month % 12 + 1, 1) - timedelta(days=1)
    pending = [b for b in bills if b.amount_paise is not None and b.next_due <= month_end]
    if pending:
        total = sum(b.amount_paise for b in pending)
        items.append(
            _item(
                "month_total", "info", "💰", f"{rupees(total)} to pay this month",
                ", ".join(f"{b.name} {rupees(b.amount_paise)}" for b in pending), {},
                None, total, count=len(pending),
            )
        )
    for b, days in later:
        items.append(
            _item(
                f"due_soon:{b.id}", "info", "📅", f"{b.name} is due in {_days_text(days)}",
                f"Due {_nice(b.next_due)}", {"days": days}, b.id, b.amount_paise, name=b.name, category=b.category,
            )
        )
    priced = [b for b in bills if b.amount_paise]
    if priced:
        total = sum(monthly_paise(b) for b in priced)
        by_category: dict[str, int] = {}
        for b in priced:
            by_category[b.category] = by_category.get(b.category, 0) + monthly_paise(b)
        parts = ", ".join(f"{c.replace('_', ' ')} {rupees(v)}" for c, v in sorted(by_category.items(), key=lambda x: -x[1]))
        items.append(_item("monthly_spend", "info", "📊", f"About {rupees(total)} a month on bills", parts, {}, None, total))
        if len(priced) > 1:
            top = max(priced, key=monthly_paise)
            items.append(
                _item(
                    f"biggest:{top.id}", "info", "🏆", f"Biggest bill: {top.name}",
                    f"About {rupees(monthly_paise(top))} a month", {}, top.id, monthly_paise(top),
                    name=top.name, category=top.category,
                )
            )
    payers: dict[int, list[Bill]] = {}
    for b in bills:
        payers.setdefault(b.payer_id, []).append(b)
    if len(payers) > 1:
        for pid, rows in sorted(payers.items(), key=lambda x: -len(x[1])):
            who = names.get(pid, "Someone")
            total = sum(monthly_paise(b) for b in rows)
            items.append(
                _item(
                    f"payer:{pid}", "info", "👥", f"{who} pays {len(rows)} bill{'s' if len(rows) != 1 else ''}",
                    ", ".join(b.name for b in rows), {}, None, total, who=who, count=len(rows),
                )
            )
    return items


def insights(session: Session, family_id: int, today: date, home_member_id: int | None = None) -> list[dict]:
    query = select(Bill).where(Bill.family_id == family_id, Bill.archived.is_(False), Bill.active.is_(True))
    if home_member_id is not None:
        query = query.where(Bill.home_member_id == home_member_id)
    bills = list(session.scalars(query.order_by(Bill.next_due, Bill.id)))
    names = {m.id: m.name for m in session.scalars(select(Member).where(Member.family_id == family_id))}
    items = build(bills, names, today)
    for item in items:
        item["plain"] = spoken(item, "en")
    return items


def _target(question: str, items: list[dict], bills: list[Bill] | None = None) -> int | None:
    if bills is not None:
        named = {b.id: {"name": b.name, "category": b.category} for b in sorted(bills, key=lambda b: -len(b.name))}
    else:
        named = {i["bill_id"]: i["values"] for i in items if i["bill_id"] and "name" in i["values"]}
    for bill_id, values in named.items():
        if values["name"].lower() in question:
            return bill_id
    for bill_id, values in named.items():
        if _has(question, CATEGORY_WORDS.get(values.get("category"), ())):
            return bill_id
    return None


def _due_item(bill: Bill, today: date) -> dict:
    days = (bill.next_due - today).days
    if days < 0:
        template, values = "overdue", {"days": -days}
    else:
        template, values = "due_today" if days == 0 else "due_tomorrow" if days == 1 else "due_soon", {"days": days}
    return _item(f"{template}:{bill.id}", "info", "📅", bill.name, "", values, bill.id, bill.amount_paise, name=bill.name, category=bill.category)


def _spent_item(bill: Bill, total: int) -> dict:
    key = "spent" if total else "spent_none"
    return _item(f"{key}:{bill.id}", "info", "💰", bill.name, "", {}, bill.id, total, name=bill.name, category=bill.category)


def answer_for(session: Session, family_id: int, question_text: str, today: date, language: str, items: list[dict] | None = None) -> str | None:
    bills = list(session.scalars(select(Bill).where(Bill.family_id == family_id, Bill.archived.is_(False)).order_by(Bill.next_due, Bill.id)))
    if items is None:
        items = insights(session, family_id, today)
    spent = {
        b.id: sum(session.scalars(select(Expense.amount_paise).where(Expense.family_id == family_id, Expense.category == "bills", Expense.note == payment_note(b.name))))
        for b in bills
    }
    return answer(question_text, items, language, bills, spent, today)


def answer(
    question_text: str,
    items: list[dict],
    language: str,
    bills: list[Bill] | None = None,
    spent: dict[int, int] | None = None,
    today: date | None = None,
) -> str | None:
    q = (question_text or "").lower().strip()
    if not q:
        return None
    say = lambda rows: " ".join(spoken(i, language) for i in rows)
    plain = lambda template: render(template, {}, None, language)
    kind = lambda i, *names: _template_of(i["key"]) in names
    target = _target(q, items, bills)
    mine = [i for i in items if target is not None and i["bill_id"] == target]
    bill = next((b for b in bills or [] if b.id == target), None)
    if bill is not None and today is not None:
        mine = [_due_item(bill, today)]
    if _has(q, BIGGEST_WORDS):
        rows = [i for i in items if kind(i, "biggest")]
        return say(rows) if rows else None
    if bill is not None and spent is not None and _has(q, SPEND_WORDS):
        return say([_spent_item(bill, spent.get(bill.id, 0))])
    if _has(q, CHANGE_WORDS):
        rows = [i for i in items if kind(i, "charge_up", "charge_down") and (target is None or i["bill_id"] == target)]
        return say(rows) if rows else plain("no_change")
    if _has(q, OVERDUE_WORDS):
        rows = [i for i in items if kind(i, "overdue") and (target is None or i["bill_id"] == target)]
        return say(rows) if rows else plain("no_overdue")
    if mine and (_has(q, WHEN_WORDS) or _has(q, TOTAL_WORDS)):
        rows = [i for i in mine if kind(i, "overdue", "due_today", "due_tomorrow", "due_soon")]
        return say(rows[:1] or mine[:1])
    if _has(q, TOTAL_WORDS):
        rows = [i for i in items if kind(i, "month_total")] or [i for i in items if kind(i, "monthly_spend")]
        return say(rows[:1]) if rows else None
    if _has(q, WHO_WORDS):
        rows = [i for i in items if kind(i, "payer")]
        return say(rows) if rows else None
    if _has(q, WHEN_WORDS):
        rows = [i for i in items if kind(i, "overdue", "due_today", "due_tomorrow", "due_soon")]
        return say(rows[:1]) if rows else plain("clear")
    if mine:
        return say(mine[:1])
    return None
