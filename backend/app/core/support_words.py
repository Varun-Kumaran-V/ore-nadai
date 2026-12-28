"""Fixed wording for a support case, in everyday Tamil, Hindi and English."""

from app.core.support_guide import Text

PEOPLE: dict[str, Text] = {
    "self": {"en": "Your", "ta": "உங்க", "hi": "आपकी"},
    "mother": {"en": "Your mother's", "ta": "அம்மாவோட", "hi": "माँ की"},
    "father": {"en": "Your father's", "ta": "அப்பாவோட", "hi": "पिताजी की"},
    "grandmother": {"en": "Your grandmother's", "ta": "பாட்டியோட", "hi": "दादी की"},
    "grandfather": {"en": "Your grandfather's", "ta": "தாத்தாவோட", "hi": "दादाजी की"},
    "husband": {"en": "Your husband's", "ta": "வீட்டுக்காரரோட", "hi": "पति की"},
    "wife": {"en": "Your wife's", "ta": "மனைவியோட", "hi": "पत्नी की"},
    "other": {"en": "Their", "ta": "அவங்களோட", "hi": "उनकी"},
}
PENSION_KINDS: dict[str, Text] = {
    "old_age": {"en": "old age pension", "ta": "முதியோர் பென்ஷன்", "hi": "बुढ़ापा पेंशन"},
    "widow": {"en": "widow pension", "ta": "விதவை பென்ஷன்", "hi": "विधवा पेंशन"},
    "disability": {
        "en": "disability pension",
        "ta": "மாற்றுத்திறனாளி பென்ஷன்",
        "hi": "दिव्यांग पेंशन",
    },
}

OPENER: Text = {
    "en": "Okay, let us find out why.",
    "ta": "சரிங்க, ஏன் நின்னுச்சுன்னு பாத்துடலாம்.",
    "hi": "ठीक है, देखते हैं क्यों रुका।",
}
# Said in turn before a question, so a call does not sound like a form.
HEARD: dict[str, tuple[str, ...]] = {
    "en": ("Okay.", "Alright.", "I see."),
    "ta": ("சரிங்க.", "சரி.", "புரியுது."),
    "hi": ("अच्छा।", "ठीक है।", "समझ गई।"),
}
NOT_CLEAR: Text = {
    "en": "Sorry, I did not get that.",
    "ta": "மன்னிச்சுக்கோங்க, சரியா புரியல.",
    "hi": "माफ़ कीजिए, ठीक से समझ नहीं आया।",
}

ASK: dict[str, Text] = {
    "scheme": {
        "en": "Which scheme is it? Tell me the name on the card, the order or the message.",
        "ta": "அது எந்த திட்டத்துல வர்ற பணம்? கார்டுல, ஆர்டர்ல இல்ல SMS-ல என்ன பேர் இருக்கு?",
        "hi": "ये किस योजना का पैसा है? कार्ड, ऑर्डर या मैसेज पर क्या नाम लिखा है?",
    },
    "pension_scheme": {
        "en": "Which pension is it? Tell me the scheme name on the pension order or passbook.",
        "ta": "அது எந்த பென்ஷன்? ஆர்டர்ல இல்ல பாஸ்புக்ல திட்டத்தோட பேர் என்ன போட்டிருக்கு?",
        "hi": "कौन सी पेंशन है? पेंशन ऑर्डर या पासबुक पर योजना का क्या नाम लिखा है?",
    },
    "place": {
        "en": "Which district and state?",
        "ta": "எந்த மாவட்டம்?",
        "hi": "कौन सा ज़िला और राज्य?",
    },
    "last_paid": {
        "en": "Which month did it last come?",
        "ta": "கடைசியா எந்த மாசம் வந்துச்சு?",
        "hi": "आख़िरी बार किस महीने आया था?",
    },
    "record_number": {
        "en": "Tell me the {number}, so we can look at the record. If you do not have it, say no.",
        "ta": "ரெக்கார்ட பாக்கலாம், {number} சொல்லுங்க. இல்லன்னா இல்லன்னு சொல்லுங்க.",
        "hi": "रिकॉर्ड देखते हैं, {number} बताइए। नहीं है तो नहीं कहिए।",
    },
    "status_page": {
        "en": "The official page can show why. Press the button on the screen, enter your number "
        "there, and send me a photo of what it shows, or read it out. If you cannot now, say later.",
        "ta": "காரணம் அரசாங்க பேஜ்ல இருக்கும். ஸ்கிரீன்ல இருக்கற பட்டன அமுக்கி, அங்க உங்க நம்பர "
        "போடுங்க. வர்றத ஃபோட்டோ எடுத்து அனுப்புங்க, இல்ல படிச்சுச் சொல்லுங்க. இப்ப முடியலன்னா "
        "அப்புறம்னு சொல்லுங்க.",
        "hi": "वजह सरकारी पेज पर मिलेगी। स्क्रीन पर बटन दबाकर वहाँ अपना नंबर डालिए। जो दिखे उसकी "
        "फ़ोटो भेजिए या पढ़कर बताइए। अभी नहीं हो सकता तो बाद में कहिए।",
    },
    "told": {
        "en": "Did you get any SMS, or did the bank or office give a reason? Tell me what it said.",
        "ta": "SMS ஏதாவது வந்துச்சா? இல்ல பேங்க்ல, ஆபீஸ்ல ஏதாவது காரணம் சொன்னாங்களா? அப்படியே சொல்லுங்க.",
        "hi": "कोई SMS आया? या बैंक या दफ़्तर में कोई वजह बताई? जैसा कहा वैसा ही बताइए।",
    },
    "what_to_change": {
        "en": "Which part is wrong? Tell me the right one.",
        "ta": "எது தப்பா இருக்கு? சரியானத சொல்லுங்க.",
        "hi": "कौन सी बात ग़लत है? सही वाली बताइए।",
    },
    "proof": {
        "en": "Tell me what you found, or send a photo of it.",
        "ta": "என்ன காட்டுச்சுன்னு சொல்லுங்க, இல்ல ஃபோட்டோ அனுப்புங்க.",
        "hi": "क्या पता चला बताइए, या उसकी फ़ोटो भेजिए।",
    },
}
# The ration shop gives goods, not money, so two questions are worded for it.
ASK_RATION: dict[str, Text] = {
    "last_paid": {
        "en": "Which month did you last get supplies from the shop?",
        "ta": "கடைசியா எந்த மாசம் கடையில பொருள் குடுத்தாங்க?",
        "hi": "आख़िरी बार किस महीने दुकान से राशन मिला था?",
    },
    "told": {
        "en": "What did the shop say when they refused?",
        "ta": "பொருள் குடுக்காதப்ப கடையில என்ன சொன்னாங்க?",
        "hi": "राशन न देते समय दुकान वाले ने क्या कहा?",
    },
}

SUMMARY_START: Text = {
    "en": "Let me say it all once.",
    "ta": "நீங்க சொன்னத ஒரு தடவை சொல்றேன்.",
    "hi": "एक बार पूरी बात दोहरा देती हूँ।",
}
SUMMARY_END: Text = {
    "en": "Is all of that right?",
    "ta": "இதெல்லாம் சரிதானா?",
    "hi": "ये सब सही है?",
}
LAST_CAME: Text = {
    "en": "It last came in {month}.",
    "ta": "கடைசியா {month} மாசம் வந்துச்சு.",
    "hi": "आख़िरी बार {month} में आया था।",
}
NEVER_CAME: Text = {
    "en": "It has never come so far.",
    "ta": "இது வரைக்கும் ஒரு தடவை கூட வரல.",
    "hi": "अब तक एक बार भी नहीं आया।",
}
RECORD_SAYS: Text = {
    "en": "I found the record for number {number}.",
    "ta": "{number} நம்பர் ரெக்கார்ட பாத்தேன்.",
    "hi": "{number} नंबर का रिकॉर्ड मिल गया।",
}
TOLD_THAT: Text = {
    "en": "You were told this: {meaning}.",
    "ta": "உங்களுக்கு சொன்ன காரணம், {meaning}.",
    "hi": "आपको बताई गई वजह, {meaning}।",
}
SHORT_CAUSE: dict[str, Text] = {
    "aadhaar_not_linked": {"en": "Aadhaar is not linked with the bank account", "ta": "பேங்க்ல ஆதார் லிங்க் ஆகல", "hi": "बैंक खाते से आधार नहीं जुड़ा"},
    "wrong_bank": {"en": "the money went to another account", "ta": "பணம் வேற அக்கவுண்டுக்கு போகுது", "hi": "पैसा दूसरे खाते में जा रहा है"},
    "account_inactive": {"en": "the bank account is not active", "ta": "பேங்க் அக்கவுண்ட் செயல்ல இல்ல", "hi": "बैंक खाता चालू नहीं है"},
    "account_closed": {"en": "the bank account is closed", "ta": "பேங்க் அக்கவுண்ட் க்ளோஸ் ஆயிடுச்சு", "hi": "बैंक खाता बंद हो चुका है"},
    "name_mismatch": {"en": "the names do not match", "ta": "பேர் பொருந்தல", "hi": "नाम मेल नहीं खाता"},
    "scan_failed": {"en": "the scan did not work", "ta": "ஸ்கேன் எடுக்கல", "hi": "स्कैन नहीं हुआ"},
    "yearly_check": {"en": "the yearly scan is not done", "ta": "வருஷ ஸ்கேன் பண்ணல", "hi": "सालाना स्कैन नहीं हुआ"},
    "life_certificate": {"en": "the life certificate has run out", "ta": "லைஃப் சர்டிஃபிகேட் முடிஞ்சிடுச்சு", "hi": "जीवन प्रमाण पत्र की मियाद ख़त्म हुई"},
    "recorded_dead": {"en": "the record says the person has died", "ta": "இறந்துட்டதா பதிவாகி இருக்கு", "hi": "रिकॉर्ड में मृत लिखा है"},
    "removed": {"en": "the name was removed from the list", "ta": "லிஸ்ட்ல இருந்து பேர எடுத்துட்டாங்க", "hi": "सूची से नाम हट गया है"},
    "ekyc_pending": {"en": "the e-KYC is not finished", "ta": "e-KYC முடியல", "hi": "e-KYC पूरी नहीं हुई"},
    "land_not_linked": {"en": "the land is not linked", "ta": "நிலம் லிங்க் ஆகல", "hi": "ज़मीन नहीं जुड़ी है"},
    "under_verification": {"en": "it is held for checking", "ta": "சரிபாக்கறதுக்காக நிறுத்தி வச்சிருக்காங்க", "hi": "जाँच के लिए रोका गया है"},
    "not_due_yet": {"en": "the next payment is not due yet", "ta": "அடுத்த பணம் இன்னும் அனுப்பல", "hi": "अगली किस्त अभी नहीं भेजी गई"},
    "on_the_way": {"en": "the payment is being processed", "ta": "பணம் அனுப்பிட்டு இருக்காங்க", "hi": "भुगतान चल रहा है"},
    "ration_ekyc": {"en": "the e-KYC scan is pending", "ta": "e-KYC ஸ்கேன் முடியல", "hi": "e-KYC स्कैन बाकी है"},
    "ration_unused": {"en": "the card was not used for six months", "ta": "ஆறு மாசமா கார்ட யூஸ் பண்ணல", "hi": "छह महीने से कार्ड इस्तेमाल नहीं हुआ"},
    "lpg_biometric": {"en": "the gas Aadhaar scan is not done", "ta": "கேஸ் ஆதார் ஸ்கேன் பண்ணல", "hi": "गैस का आधार स्कैन नहीं हुआ"},
    "lpg_limit": {"en": "this year's subsidised cylinders are used up", "ta": "இந்த வருஷ மானிய சிலிண்டர் முடிஞ்சிடுச்சு", "hi": "इस साल के सब्सिडी वाले सिलेंडर पूरे हुए"},
    "lpg_not_ujjwala": {"en": "it is not an Ujjwala connection", "ta": "இது உஜ்வாலா கனெக்ஷன் இல்ல", "hi": "ये उज्ज्वला कनेक्शन नहीं है"},
    "institute_pending": {"en": "the college has not verified it", "ta": "காலேஜ்ல வெரிஃபை பண்ணல", "hi": "कॉलेज ने वेरिफ़ाई नहीं किया"},
}

PHOTO_NOT_READ: Text = {
    "en": "I could not read that photo. Take it again in good light, or read it out to me.",
    "ta": "அந்த ஃபோட்டோ தெளிவா தெரியல. நல்ல வெளிச்சத்துல மறுபடி எடுங்க, இல்ல படிச்சுச் சொல்லுங்க.",
    "hi": "वो फ़ोटो साफ़ नहीं दिखी। अच्छी रोशनी में फिर से लीजिए, या पढ़कर बताइए।",
}
PHOTO_NO_REASON: Text = {
    "en": "I read the photo, but it does not show a reason.",
    "ta": "ஃபோட்டோவ பாத்தேன், ஆனா அதுல காரணம் எதுவும் போடல.",
    "hi": "फ़ोटो देख ली, पर उसमें कोई वजह नहीं लिखी है।",
}
LOOKED_UP: Text = {
    "en": "I also checked the news just now.",
    "ta": "இப்பவே நியூஸும் பாத்தேன்.",
    "hi": "अभी ख़बरें भी देखीं।",
}
SAY_NUMBER: Text = {"en": "Okay, tell me the number.", "ta": "சரிங்க, நம்பர சொல்லுங்க.", "hi": "ठीक है, नंबर बताइए।"}
WAITING: Text = {
    "en": "Okay, take your time. Check it and tell me what it shows. I will keep your details here.",
    "ta": "சரிங்க, மெதுவா பாருங்க. பாத்துட்டு என்ன காட்டுதுன்னு சொல்லுங்க, நீங்க சொன்னதெல்லாம் இங்கயே இருக்கும்.",
    "hi": "ठीक है, आराम से देखिए। देखकर बताइए क्या लिखा है, आपकी बताई बातें यहीं रहेंगी।",
}
FOUND: Text = {"en": "I found the reason.", "ta": "காரணம் தெரிஞ்சுடுச்சு.", "hi": "वजह मिल गई।"}
TAKE: Text = {
    "en": "Take these with you: {papers}.",
    "ta": "{papers} எடுத்துட்டு போங்க.",
    "hi": "{papers} साथ ले जाइए।",
}
LETTER_READY: Text = {
    "en": "The request letter is ready on the screen.",
    "ta": "அங்க குடுக்க வேண்டிய லெட்டர் ஸ்கிரீன்ல ரெடியா இருக்கு.",
    "hi": "वहाँ देने वाली चिट्ठी स्क्रीन पर तैयार है।",
}
NOT_PROVEN: Text = {
    "en": "I will not guess. From what you said, it can still be one of these: {left}.",
    "ta": "நான் யூகிச்சு சொல்ல விரும்பல. நீங்க சொன்னத வச்சு பாத்தா, இதுல ஒண்ணா இருக்கலாம்: {left}.",
    "hi": "मैं अंदाज़ा नहीं लगाऊँगी। आपकी बातों से वजह इनमें से एक हो सकती है: {left}।",
}
NOTHING_LEFT: Text = {
    "en": "The common reasons do not fit your case, and I will not guess.",
    "ta": "வழக்கமான காரணம் எதுவும் பொருந்தல. நான் யூகிச்சு சொல்ல விரும்பல.",
    "hi": "आम वजहों में से कोई नहीं बैठती, और मैं अंदाज़ा नहीं लगाऊँगी।",
}
CALL: Text = {
    "en": "Call {phone} and ask for the reason on your record.",
    "ta": "{phone}-க்கு போன் பண்ணி உங்க ரெக்கார்டுல என்ன காரணம் இருக்குன்னு கேளுங்க.",
    "hi": "{phone} पर फ़ोन करके पूछिए कि आपके रिकॉर्ड में क्या वजह लिखी है।",
}
# For callers in a state whose helpline we do not have.
COMPLAIN: Text = {
    "en": "File a complaint on pgportal.gov.in, the government complaint site, and ask for the reason in writing.",
    "ta": "அரசாங்கத்தோட புகார் தளமான pgportal.gov.in-ல புகார் போட்டு, காரணத்த எழுத்துல குடுக்கச் சொல்லுங்க.",
    "hi": "सरकार की शिकायत वाली साइट pgportal.gov.in पर शिकायत डालिए और लिखित में वजह माँगिए।",
}
# For a caller with a keypad phone. One visit settles every reason that is still open.
VISIT_ONCE: Text = {
    "en": "You do not need a smartphone for this. Go here once: {place}. Say, \"Please open my "
    "record and tell me why my {about} stopped.\"",
    "ta": "இதுக்கு ஸ்மார்ட்ஃபோன் வேண்டாம். ஒரு தடவை இங்க போங்க: {place}. \"என் ரெக்கார்ட பாத்து, "
    "{about} ஏன் நின்னுச்சுன்னு சொல்லுங்க\"-ன்னு கேளுங்க.",
    "hi": "इसके लिए स्मार्टफ़ोन नहीं चाहिए। एक बार यहाँ जाइए: {place}। कहिए, \"मेरा रिकॉर्ड देखकर "
    "बताइए कि {about} क्यों बंद है।\"",
}
CALL_FROM_THERE: Text = {
    "en": "Call me from there and tell me what they say. I will tell you the exact fix before you leave.",
    "ta": "அங்க இருந்தே எனக்கு போன் பண்ணி, அவங்க சொன்னத சொல்லுங்க. என்ன பண்ணணும்னு அப்பவே சரியா சொல்றேன்.",
    "hi": "वहीं से मुझे फ़ोन करके बताइए कि उन्होंने क्या कहा। मैं उसी समय सही उपाय बताऊँगी।",
}
CANNOT_TRAVEL: Text = {
    "en": "If you cannot go, call {phone} and ask a person for the reason on your record.",
    "ta": "போக முடியலன்னா {phone}-க்கு போன் பண்ணி, உங்க ரெக்கார்டுல என்ன காரணம் இருக்குன்னு கேளுங்க.",
    "hi": "जा नहीं सकते तो {phone} पर फ़ोन करके पूछिए कि आपके रिकॉर्ड में क्या वजह लिखी है।",
}
THEN_CALL_BACK: Text = {
    "en": "Tell me what it shows and I will give you the exact fix.",
    "ta": "என்ன காட்டுதுன்னு சொல்லுங்க, என்ன பண்ணணும்னு சரியா சொல்றேன்.",
    "hi": "जो दिखे वो बताइए, फिर मैं सही उपाय बताऊँगी।",
}
SETTLE: dict[str, Text] = {
    "aadhaar_page": {
        "en": "To be sure, open the Aadhaar site from the button on the screen and look at Bank Seeding Status.",
        "ta": "உறுதி பண்ண, ஸ்கிரீன்ல இருக்கற பட்டன்ல ஆதார் பேஜ ஓபன் பண்ணி Bank Seeding Status பாருங்க.",
        "hi": "पक्का करने के लिए स्क्रीन के बटन से आधार की साइट खोलकर Bank Seeding Status देखिए।",
    },
    "passbook": {
        "en": "To be sure, get the passbook printed and see whether the account is active and whether any government money came or went back.",
        "ta": "உறுதி பண்ண, பாஸ்புக்ல என்ட்ரி போட்டு, அக்கவுண்ட் ஆக்டிவா இருக்கா, அரசாங்க பணம் வந்து திரும்பிப் போச்சான்னு பாருங்க.",
        "hi": "पक्का करने के लिए पासबुक में एंट्री करवाकर देखिए कि खाता चालू है या नहीं और सरकारी पैसा आकर लौटा तो नहीं।",
    },
    "compare_names": {
        "en": "To be sure, put the Aadhaar card, the passbook and the order side by side and compare the spelling.",
        "ta": "உறுதி பண்ண, ஆதார், பாஸ்புக், ஆர்டர் மூணையும் பக்கத்துல வச்சு பேர் ஒரே மாதிரி இருக்கான்னு பாருங்க.",
        "hi": "पक्का करने के लिए आधार, पासबुक और ऑर्डर साथ रखकर नाम मिलाइए।",
    },
    "ask_scan": {
        "en": "To be sure, look for the SMS or slip you get after the yearly scan.",
        "ta": "உறுதி பண்ண, வருஷ ஸ்கேன் பண்ணதும் வர்ற SMS இல்ல சீட்டு இருக்கான்னு பாருங்க.",
        "hi": "पक्का करने के लिए सालाना स्कैन के बाद आने वाला SMS या पर्ची देखिए।",
    },
    "status_page": {
        "en": "To be sure, open the official status page from the button on the screen and send me a photo of it.",
        "ta": "உறுதி பண்ண, ஸ்கிரீன்ல இருக்கற பட்டன்ல அரசாங்க பேஜ ஓபன் பண்ணி, வர்றத ஃபோட்டோ எடுத்து அனுப்புங்க.",
        "hi": "पक्का करने के लिए स्क्रीन के बटन से सरकारी पेज खोलकर उसकी फ़ोटो भेजिए।",
    },
    "ask_shop": {
        "en": "To be sure, ask the shop to scan the card once and read out the message on the machine.",
        "ta": "உறுதி பண்ண, கடையில கார்ட ஒரு தடவை ஸ்கேன் பண்ணி மிஷின்ல என்ன வருதுன்னு படிக்கச் சொல்லுங்க.",
        "hi": "पक्का करने के लिए दुकान पर कार्ड एक बार स्कैन करवाकर मशीन पर लिखा संदेश पढ़वाइए।",
    },
}
ALSO_SCAN: dict[str, Text] = {
    "before": {
        "en": "Do this year's face or finger scan with the village officer too, before 31 December.",
        "ta": "இந்த வருஷ face இல்ல finger ஸ்கேனையும் டிசம்பர் 31-க்குள்ள VAO கிட்ட முடிச்சிடுங்க.",
        "hi": "इस साल का चेहरे या अंगूठे वाला स्कैन भी 31 दिसंबर से पहले ग्राम अधिकारी से करवा लीजिए।",
    },
    "after": {
        "en": "Do the yearly face or finger scan with the village officer soon too.",
        "ta": "வருஷத்துக்கு ஒரு தடவை பண்ற face இல்ல finger ஸ்கேனையும் சீக்கிரம் VAO கிட்ட முடிச்சிடுங்க.",
        "hi": "सालाना चेहरे या अंगूठे वाला स्कैन भी जल्दी ग्राम अधिकारी से करवा लीजिए।",
    },
}
GO_HERE: Text = {
    "en": "Go here: {place}.",
    "ta": "போக வேண்டிய இடம், {place}.",
    "hi": "यहाँ जाइए: {place}।",
}
GOODBYE: Text = {
    "en": "Alright. If it still has not come after this, call me again and we will check the next thing.",
    "ta": "சரிங்க. இத பண்ணியும் பணம் வரலன்னா மறுபடி கூப்பிடுங்க, அடுத்தது என்னன்னு பாக்கலாம்.",
    "hi": "ठीक है। इसके बाद भी न आए तो फिर से फ़ोन कीजिए, आगे की जाँच करेंगे।",
}
HAND_OVER: Text = {
    "en": "I still cannot follow, and I do not want to tell you something wrong. Please call {phone} and speak to a person.",
    "ta": "எனக்கு இன்னும் சரியா புரியல, தப்பா சொல்லிடக் கூடாது. {phone}-க்கு போன் பண்ணி ஒருத்தர் கிட்ட பேசுங்க.",
    "hi": "मुझे अभी भी ठीक से समझ नहीं आया और मैं ग़लत नहीं बताना चाहती। {phone} पर फ़ोन करके किसी से बात कर लीजिए।",
}
HAND_OVER_NO_PHONE: Text = {
    "en": "I still cannot follow, and I do not want to tell you something wrong. Please speak to a person at the nearest Common Service Centre.",
    "ta": "எனக்கு இன்னும் சரியா புரியல, தப்பா சொல்லிடக் கூடாது. பக்கத்துல இருக்கற CSC சென்டர்ல ஒருத்தர் கிட்ட பேசுங்க.",
    "hi": "मुझे अभी भी ठीक से समझ नहीं आया और मैं ग़लत नहीं बताना चाहती। नज़दीकी CSC सेंटर पर किसी से बात कर लीजिए।",
}

PLACES: dict[str, Text] = {
    "bank": {"en": "Bank branch", "ta": "பேங்க் கிளை", "hi": "बैंक शाखा"},
    "village_office": {"en": "Village office (VAO)", "ta": "VAO ஆபீஸ்", "hi": "ग्राम कार्यालय"},
    "taluk_office": {"en": "Taluk office, pension section", "ta": "தாலுகா ஆபீஸ், பென்ஷன் பிரிவு", "hi": "तालुका दफ़्तर, पेंशन विभाग"},
    "home_or_bank": {"en": "Home, bank or post office", "ta": "வீடு, பேங்க் இல்ல போஸ்ட் ஆபீஸ்", "hi": "घर, बैंक या डाकघर"},
    "scheme_office": {"en": "The scheme's office", "ta": "திட்ட ஆபீஸ்", "hi": "योजना का दफ़्तर"},
    "service_centre": {"en": "Phone app or service centre", "ta": "போன் ஆப் இல்ல பொது சேவை மையம்", "hi": "फ़ोन ऐप या जन सेवा केंद्र"},
    "eservice_centre": {"en": "e-Sevai centre", "ta": "இ-சேவை மையம்", "hi": "ई-सेवै केंद्र"},
    "agriculture_office": {"en": "Agriculture office", "ta": "வேளாண்மை ஆபீஸ்", "hi": "कृषि कार्यालय"},
    "supply_office": {"en": "Taluk supply office", "ta": "வட்ட வழங்கல் ஆபீஸ்", "hi": "तालुका आपूर्ति कार्यालय"},
    "ration_shop": {"en": "Any ration shop", "ta": "எந்த ரேஷன் கடையும்", "hi": "कोई भी राशन दुकान"},
    "gas_agency": {"en": "Gas agency or its app", "ta": "கேஸ் ஏஜென்சி இல்ல ஆப்", "hi": "गैस एजेंसी या ऐप"},
    "college": {"en": "College scholarship office", "ta": "காலேஜ் ஸ்காலர்ஷிப் ஆபீஸ்", "hi": "कॉलेज का छात्रवृत्ति कार्यालय"},
    "nowhere": {"en": "You do not need to go anywhere", "ta": "எங்கயும் போக வேண்டாம்", "hi": "कहीं जाने की ज़रूरत नहीं"},
}
PAPERS: dict[str, Text] = {
    "aadhaar": {"en": "Aadhaar card", "ta": "ஆதார் கார்டு", "hi": "आधार कार्ड"},
    "passbook": {"en": "bank passbook", "ta": "பேங்க் பாஸ்புக்", "hi": "बैंक पासबुक"},
    "phone": {"en": "the phone linked with Aadhaar", "ta": "OTP வர்ற போன்", "hi": "OTP वाला फ़ोन"},
    "pan": {"en": "PAN card if you have one", "ta": "இருந்தா பான் கார்டு", "hi": "पैन कार्ड, अगर हो"},
    "photo": {"en": "a passport photo", "ta": "பாஸ்போர்ட் ஃபோட்டோ", "hi": "पासपोर्ट फ़ोटो"},
    "order": {"en": "the pension order", "ta": "பென்ஷன் ஆர்டர்", "hi": "पेंशन ऑर्डर"},
    "ppo": {"en": "PPO number", "ta": "PPO நம்பர்", "hi": "PPO नंबर"},
    "ration_card": {"en": "ration card", "ta": "ரேஷன் கார்டு", "hi": "राशन कार्ड"},
    "land_papers": {"en": "land papers", "ta": "பட்டா, சிட்டா", "hi": "ज़मीन के काग़ज़"},
    "gas_book": {"en": "gas book", "ta": "கேஸ் புக்", "hi": "गैस बुक"},
    "application": {"en": "application print", "ta": "விண்ணப்ப பிரிண்ட்", "hi": "आवेदन का प्रिंट"},
    "marksheet": {"en": "mark sheet", "ta": "மார்க் ஷீட்", "hi": "मार्कशीट"},
    "letter": {"en": "the letter from the screen", "ta": "ஸ்கிரீன்ல இருக்கற லெட்டர்", "hi": "स्क्रीन वाली चिट्ठी"},
}

MONTHS: dict[str, tuple[str, ...]] = {
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"),
    "ta": ("ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"),
    "hi": ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"),
}

LETTER: Text = {
    "en": "To\n{to}\n\nSubject: {scheme} not received\n\nRespected Sir or Madam,\n\nThis is about my "
    "{scheme}. {last}\nReason: {reason}.\n\n{request}\n\nName:\n{number}:\nPhone:\nDate:\nSignature:",
    "ta": "பெறுநர்\n{to}\n\nபொருள்: {scheme} வரவில்லை\n\nஐயா, அம்மா,\n\nஇது என்னுடைய {scheme} பற்றியது. "
    "{last}\nகாரணம்: {reason}.\n\n{request}\n\nபெயர்:\n{number}:\nபோன்:\nதேதி:\nகையெழுத்து:",
    "hi": "सेवा में\n{to}\n\nविषय: {scheme} नहीं मिली\n\nमहोदय या महोदया,\n\nयह {scheme} के बारे में है। "
    "{last}\nवजह: {reason}।\n\n{request}\n\nनाम:\n{number}:\nफ़ोन:\nतारीख़:\nहस्ताक्षर:",
}
# A bank cannot send the missed months again and a ration shop gives goods, not money.
LETTER_REQUEST: dict[str, Text] = {
    "office": {
        "en": "Please correct this, send the payments I missed, and give me a dated acknowledgement.",
        "ta": "இதைச் சரி செய்து, விட்டுப்போன மாதங்களுக்கான பணத்தையும் அனுப்பி, தேதி போட்ட ரசீது தரும்படி "
        "கேட்டுக்கொள்கிறேன்.",
        "hi": "कृपया इसे ठीक करें, छूटे महीनों का भुगतान भेजें और तारीख़ वाली रसीद दें।",
    },
    "ration": {
        "en": "Please correct this, give me the supplies due on my card, and give me a dated "
        "acknowledgement.",
        "ta": "இதைச் சரி செய்து, என் கார்டுக்கு உரிய பொருளைக் கொடுத்து, தேதி போட்ட ரசீது தரும்படி "
        "கேட்டுக்கொள்கிறேன்.",
        "hi": "कृपया इसे ठीक करें, मेरे कार्ड का राशन दें और तारीख़ वाली रसीद दें।",
    },
    "bank": {
        "en": "Please correct this on my account so that government payments reach it, and give me a "
        "dated acknowledgement.",
        "ta": "அரசு பணம் என் அக்கவுண்டுக்கு வரும்படி இதைச் சரி செய்து, தேதி போட்ட ரசீது தரும்படி "
        "கேட்டுக்கொள்கிறேன்.",
        "hi": "कृपया मेरे खाते में इसे ठीक करें ताकि सरकारी पैसा आ सके, और तारीख़ वाली रसीद दें।",
    },
}
# Spoken Tamil looks odd in a letter, so the letter has its own simple written forms.
LETTER_LAST_CAME_TA = "கடைசியாக {month} மாதம் வந்தது."
LETTER_NEVER_CAME_TA = "இதுவரை ஒரு முறை கூட வரவில்லை."
LETTER_CAUSE_TA: dict[str, str] = {
    "aadhaar_not_linked": "பேங்க் அக்கவுண்டில் ஆதார் லிங்க் ஆகவில்லை",
    "wrong_bank": "பணம் வேறு அக்கவுண்டுக்குப் போகிறது",
    "account_inactive": "பேங்க் அக்கவுண்ட் செயல்பாட்டில் இல்லை",
    "account_closed": "பேங்க் அக்கவுண்ட் மூடப்பட்டுள்ளது",
    "name_mismatch": "பெயர் பொருந்தவில்லை",
    "scan_failed": "ஸ்கேன் பதிவாகவில்லை",
    "yearly_check": "இந்த வருட ஸ்கேன் முடியவில்லை",
    "life_certificate": "லைஃப் சர்டிஃபிகேட் காலாவதி ஆகிவிட்டது",
    "recorded_dead": "உயிரோடு இருப்பவர் இறந்துவிட்டதாகத் தவறாகப் பதிவாகியுள்ளது",
    "removed": "பட்டியலில் இருந்து பெயர் நீக்கப்பட்டுள்ளது",
    "ekyc_pending": "e-KYC முடியவில்லை",
    "land_not_linked": "நிலம் லிங்க் ஆகவில்லை",
    "under_verification": "சரிபார்ப்புக்காக நிறுத்தி வைக்கப்பட்டுள்ளது",
    "not_due_yet": "அடுத்த பணம் இன்னும் அனுப்பப்படவில்லை",
    "on_the_way": "பணம் அனுப்பப்பட்டு வருகிறது",
    "ration_ekyc": "e-KYC ஸ்கேன் முடியவில்லை",
    "ration_unused": "ஆறு மாதமாகக் கார்டைப் பயன்படுத்தவில்லை",
    "lpg_biometric": "கேஸ் ஆதார் ஸ்கேன் முடியவில்லை",
    "lpg_limit": "இந்த வருட மானிய சிலிண்டர் முடிந்துவிட்டது",
    "lpg_not_ujjwala": "இது உஜ்வாலா கனெக்ஷன் இல்லை",
    "institute_pending": "கல்லூரியில் சரிபார்ப்பு முடியவில்லை",
}
NOTICE: Text = {
    "en": "This is an unofficial helper. The office makes the final decision. Never tell anyone your OTP, PIN or full Aadhaar number.",
    "ta": "இது அரசாங்க ஆப் இல்ல, உதவி மட்டும் தான். முடிவு எடுக்கறது ஆபீஸ் தான். OTP, PIN, முழு ஆதார் நம்பர யார்கிட்டயும் சொல்லாதீங்க.",
    "hi": "ये सरकारी ऐप नहीं, सिर्फ़ मदद के लिए है। फ़ैसला दफ़्तर का होता है। OTP, PIN या पूरा आधार नंबर किसी को मत बताइए।",
}


def month_name(month: str, lang: str) -> str:
    """'2026-08' becomes 'August', 'ஆகஸ்ட்' or 'अगस्त'."""
    return MONTHS[lang][int(month[5:]) - 1]


def joined(items: list[str], lang: str, last: str = "and") -> str:
    """'a, b and c' in English, 'a, b और c' in Hindi and 'a, b, c' in Tamil."""
    link = {"en": last, "hi": "या" if last == "or" else "और"}.get(lang)
    if link is None or len(items) < 2:
        return ", ".join(items)
    return f"{', '.join(items[:-1])} {link} {items[-1]}"
