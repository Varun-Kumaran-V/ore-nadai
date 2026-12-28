"""Words that show which support a caller means and what they were told, in all three languages.

These cues run without the language model. When the model is on, its reading comes first and the
cues fill the gaps, so a call still works if the model is slow or down.
"""

import re
from datetime import date

from app.core.tn_districts import find_district

NOTHING = "nothing"
NOT_SURE = "not_sure"
NEVER = "never"


def _any(*parts: str) -> re.Pattern[str]:
    return re.compile("|".join(parts), re.IGNORECASE)


_PENSION = r"பென்ஷ|பென்ச|பென்சன|ஓய்வூதிய|உதவித்\s*தொகை|pension|penshan|penson|पेंशन|पेन्शन"

# The first match wins, so the more exact names come first.
SCHEMES: dict[str, re.Pattern[str]] = {
    "pm_kisan": _any(
        r"கிசான்|kisan|किसान|விவசாயி|vivasay|farmer|2,?000\s*(?:ரூபா|rupees|rs|रुपय)"
    ),
    "kmut": _any(
        r"மகளிர்|உரிமை\s*தொகை|உரிமைத்\s*தொகை|magalir|urimai|kmut|मगलिर|महिला.{0,12}(?:हज़ार|1,?000)",
        r"(?:மாசம்|மாதம்|மாசா)\S*\s*(?:1,?000|ஆயிரம்)|(?:ஆயிரம்|1,?000)\s*ரூபா|women'?s?\s+(?:1,?000|cash)",
    ),
    "ration": _any(r"ரேஷன்|ration|राशन|அரிசி|arisi|குடும்ப\s*அட்டை|ஸ்மார்ட்\s*கார்டு"),
    "lpg": _any(
        r"கேஸ்|சிலிண்டர்|உஜ்வாலா|மானியம்|cylinder|\blpg\b|\bgas\b|ujjwala|गैस|सिलेंडर|उज्ज्वला"
    ),
    "scholarship": _any(r"ஸ்காலர்|உதவித்தொகை.{0,10}(?:காலேஜ்|ஸ்கூல்)|scholar|छात्रवृत्ति|स्कॉलर"),
    "epfo": _any(r"\bpf\b|\bepf|\beps|பிஎஃப்|பி\s*எஃப்|ஈபிஎஃப்|पीएफ|ईपीएफ|provident"),
    "service_pension": _any(
        r"ராணுவ|ஆர்மி|ரிட்டயர்|அரசு\s*வேலை.{0,12}(?:பென்ஷ)|army|defen[cs]e|ex-?service|retire|"
        r"service\s+pension|सेना|फ़?ौज|रिटायर|sparsh|railway|ரயில்வே|रेलवे"
    ),
    "social_pension": _any(
        r"முதியோர்|வயசான|வயதான|விதவை|கைம்பெண்|விடோ|மாற்றுத்திறனாளி|ஊனமுற்|இந்திரா\s*காந்தி|ஓஏபி|ஓல்ட்\s*ஏஜ்",
        r"old[\s-]?age|widow|disab|handicap|\boap\b|indira\s*gandhi|ignoaps|\bnsap\b|vridh|budhapa",
        r"mudhiyor|vidhavai|vidhwa|viklang|divyang|वृद्ध|बुढ़ापा|बुढापा|बुज़ुर्ग|विधवा|विकलांग|दिव्यांग|इंदिरा\s*गांधी",
    ),
}
# Names that speech to text often misspells. They are sent along with every recording.
SPEECH_HINTS = [
    "widow pension", "vidhavai oivoodhiyam", "vidhwa pension", "e-Sevai", "VAO", "tehsildar",
    "tahsildar", "taluk office", "revenue inspector", "death certificate", "ration card",
    "smart card", "aadhaar", "NPCI", "DBT", "bank passbook", "patta", "chitta", "collectorate",
    "social welfare", "CM helpline", "1100", "IGNWPS",
]
IS_PENSION = _any(_PENSION)
_MONEY = _any(
    r"பணம்|காசு|மானியம்|சப்சிடி|\bpanam\b|\bkaasu\b|\bmoney\b|\bcash\b|subsid|पैसा|पैसे|सब्सिडी|राशि|\bpais[ae]\b"
)
_OTHER_SCHEME = _any(
    r"வேற\s*திட்ட|திட்டம்|யோஜனா|other\s+scheme|\bscheme\b|yojana|योजना|தொகை|maternity|மகப்பேறு|100\s*நாள்"
)

PENSION_KINDS: dict[str, re.Pattern[str]] = {
    "old_age": _any(
        r"முதியோர்|வயசான|வயதான|ஓஏபி|ஓல்ட்\s*ஏஜ்|old[\s-]?age|\boap\b|mudhiyor|ignoaps|"
        r"वृद्ध|बुढ़ापा|बुढापा|बुज़ुर्ग|budhapa|vridh"
    ),
    "widow": _any(r"விதவை|கைம்பெண்|விடோ|widow|vidhavai|विधवा|vidhwa"),
    "disability": _any(
        r"மாற்றுத்திறனாளி|ஊனமுற்|disab|handicap|दिव्यांग|विकलांग|divyang|viklang"
    ),
}

PEOPLE: dict[str, re.Pattern[str]] = {
    "mother": _any(r"அம்மா|\bamma|mother|\bmom\b|माँ|मां|मम्मी|\bmaa\b"),
    "father": _any(r"அப்பா|\bappa|father|\bdad\b|पिता|पापा|\bpapa\b"),
    "grandmother": _any(r"பாட்டி|paatti|\bpatti|grandmother|grandma|दादी|नानी|\bdadi\b|\bnani\b"),
    "grandfather": _any(r"தாத்தா|thaatha|thatha|grandfather|grandpa|दादाजी|दादा\s|नाना\s"),
    "husband": _any(r"வீட்டுக்காரர|கணவர|husband|\bपति\b|मेरे\s*पति"),
    "wife": _any(r"மனைவி|சம்சாரம்|\bwife\b|पत्नी"),
}

# Something stopped, was refused or did not arrive.
_PROBLEM = _any(
    r"வரல|வரவே\s*இல்ல|வரவில்லை|வர்றதில்ல|வர\s*மாட்டேங்|நின்னு|நின்று|நிறுத்த|நிப்பாட்ட|ஏறல|போடல|கிடைக்கல|"
    r"குடுக்கல|தரல|(?:தர|குடுக்க|கொடுக்க)\s*மாட்டேங்|எடுக்கல|விழல|ரத்து|பிளாக்|நீக்கி|எடுத்துட்ட|பிரச்சன|பிரச்சின|தடை",
    r"stopped|not\s+(?:come|coming|received|credited|got|getting|giving)|hasn'?t|haven'?t|didn'?t|"
    r"refus|reject|block|remov|cancel|problem|issue|pending|varala|varale|ninnu|kudukkala|kidaikala",
    r"नहीं\s*(?:आ|मिल|दे)|बंद|रुक|रोक|दिक़्?क़?त|समस्या|कट\s*ग|nahi+n?\s+(?:aa|mil|de)|band\s+ho|ruk\s+ga",
)
_CHECK_DUE = _any(
    r"life\s*certificate|jeevan\s*pra|லைஃப்\s*சர்ட|ஆயுள்\s*சான்ற|உயிர்\s*சான்ற|ஜீவன்\s*பிரமாண|जीवन\s*प्रमाण|"
    rf"(?:{_PENSION})\S*\s*(?:\S+\s*){{0,3}}(?:scan|verif|biometric|ஸ்கேன|ரேகை|கைநாட்ட|சரிபார்|स्कैन|सत्यापन|अंगूठ)"
)
_APPLY = _any(
    r"apply|விண்ணப்பி|அப்ளை|புதுசா|வேணும்|venum|how\s+(?:do\s+i|to)\s+get|आवेदन|अप्लाई|चाहिए|chahiye"
)

# What a message, a bank or an office told the caller. Each one names a cause.
TOLD: dict[str, re.Pattern[str]] = {
    "recorded_dead": _any(
        r"இறந்(?!\S*\s*(?:வருஷ|மாச))|செத்து|irandhu|dead\b|deceased|\bdied\b|death|मृत|मर\s*ग|मरा\s*हुआ|mrit"
    ),
    "scan_failed": _any(
        r"(?:கைரேகை|ரேகை|விரல்|ஸ்கேன|மிஷின|முகம்)\S*\s*(?:\S+\s*){0,3}(?:விழல|எடுக்கல|எடுக்க\s*மாட்டேங்|பதியல|ஆகல|மேட்ச்)",
        r"(?:finger|scan|machine|biometric)\S*\s*(?:\S+\s*){0,4}(?:fail|not\s+work|didn'?t|doesn'?t|not\s+match|reject)",
        r"(?:अंगूठ|उंगली|मशीन|स्कैन)\S*\s*(?:\S+\s*){0,3}(?:नहीं\s*(?:लग|आ|लिया|ले|मिल)|फेल)",
    ),
    "ekyc_pending": _any(r"e-?\s*kyc|இ-?\s*கேஒய்சி|ekyc|ई-?\s*केवाईसी"),
    "aadhaar_not_linked": _any(
        r"(?:ஆதார்|aadhaa?r|आधार)\S*\s*(?:\S+\s*){0,5}(?:லிங்க்|இணை|சீட|link|seed|map|லிங்க|जुड़|लिंक|மேப்)",
        r"npci|not\s+(?:mapped|seeded|linked)|de-?seeded|\bdbt\b",
        r"(?:லிங்க்|link)\S*\s*(?:\S+\s*){0,2}(?:ஆகல|பண்ணல|இல்ல|not|aagala|नहीं)",
    ),
    "name_mismatch": _any(
        r"(?:பேர்|பெயர்|name|नाम)\S*\s*(?:\S+\s*){0,5}(?:வேற|மேட்ச்|பொருந்த|தப்பா|ஒத்து|mismatch|differ|wrong|not\s+match|अलग|मेल|ग़?लत)",
        r"mismatch",
    ),
    "account_closed": _any(r"க்ளோஸ்|முடிச்சிட்ட\S*\s*அக்கவு|account\s+(?:\S+\s+)?closed|खाता\s*बंद\s*हो"),
    "account_inactive": _any(
        r"inactive|dormant|inoperative|frozen|\bkyc\b|செயலி|யூஸ்\s*பண்ணாம|ஆக்டிவ்\S*\s*(?:இல்ல|ஆ)|इनएक्टिव|निष्क्रिय|केवाईसी"
    ),
    "life_certificate": _any(r"life\s*certificate|jeevan|லைஃப்\s*சர்ட|ஜீவன்\s*பிரமாண|जीवन\s*प्रमाण"),
    "yearly_check": _any(r"yearly|annual\s+(?:check|verif)|வருஷ\s*(?:ஸ்கேன|சரிபார்)|सत्यापन"),
    "under_verification": _any(
        r"physical\s+verif|under\s+verif|withheld|on\s+hold|நேரடி\s*சரிபார்|சரிபார்ப்ப|जाँच|जांच"
    ),
    "land_not_linked": _any(r"land\s*seed|பட்டா|நிலம்|land\b|ज़?मीन|farmer\s*id|விவசாயி\s*(?:ஐடி|அடையாள)"),
    "on_the_way": _any(r"\bfto\b|\brft\b|under\s+process|processing|ப்ராசஸ்|प्रोसेस"),
    "removed": _any(
        r"not\s+eligible|ineligible|removed|deleted|தகுதி\s*இல்ல|நீக்கி|பேர\s*எடுத்த|अपात्र|हटा|पात्र\s*नहीं"
    ),
    "institute_pending": _any(r"institute|college\s+(?:level|pending)|காலேஜ்\S*\s*(?:பெண்டிங்|வெரிஃபை)|कॉलेज"),
}
RATION_TOLD: dict[str, re.Pattern[str]] = {
    "ration_ekyc": _any(
        r"kyc|கேஒய்சி|கைரேகை|ரேகை|விரல்|ஸ்கேன|மிஷின|finger|scan|machine|केवाईसी|अंगूठ|मशीन|உங்க\s*பேர்ல\s*ஏறல"
    ),
    "removed": _any(r"பேர\s*(?:எடுத்த|நீக்)|நீக்கி|removed|deleted|name\s+(?:is\s+)?not|नाम\s*(?:कट|हट)"),
    "ration_unused": _any(r"ஆறு\s*மாச|aaru\s*maas|six\s+months|6\s*(?:மாச|month|महीन)|छह\s*महीने|chhe\s+mahin"),
}

_BLOCKED = _any(r"பிளாக்|block|முடக்க|ब्लॉक|stopped|நிறுத்தி|बंद|\bband\b")

_TOLD_UNASKED = {
    "recorded_dead": _any(
        r"இறந்\S*\s*(?:\S+\s*){0,3}(?:பதிவ|பதிஞ்ச|ரெக்கார்ட|சொல்றாங்க|சொன்னாங்க|இருக்காம்|போட்டிருக்)",
        r"(?:record(?:ed|s)?|marked|shown)\s*(?:\S+\s*){0,3}(?:dead|died|deceased)|(?:dead|died)\s+(?:in|on)\s+(?:the\s+|their\s+)?record",
        r"(?:मृत|मरा\s*हुआ|मर\s*ग\S+)\s*(?:\S+\s*){0,2}(?:दिखा|लिखा|बता|कह|बोल)",
    ),
    "scan_failed": TOLD["scan_failed"],
    "aadhaar_not_linked": _any(
        r"(?:ஆதார்|aadhaa?r|आधार)\S*\s*(?:\S+\s*){0,3}(?:லிங்க்|link|जुड़|लिंक)\S*\s*(?:ஆகல|பண்ணல|இல்ல|aagala|illa|नहीं)",
        r"(?:aadhaa?r|account)\s+(?:is\s+)?not\s+(?:linked|seeded|mapped)",
    ),
}

YES = _any(
    r"ஆமா|ஆம்|சரி|கரெக்ட்|\w*iru(?:kk?u|ku)\b|\bpanni(?:t|y)|\baachu\b|\bmudin[jc]|ரைட்|இருக்கு|பண்ணிட்ட|பண்ணியாச்சு|முடிஞ்ச|முடிச்சிட்ட|\baam|\byes\b|\byeah\b|correct|right|"
    r"\bok(?:ay)?\b|\by[eu]p\b|\bsari\b|\bhaa?n\b|\bji\b|sahi|(?<!\S)(?:हाँ|हां|जी)|सही|ठीक|\bdone\b|हो\s*ग"
)
NO = _any(
    r"இல்ல|இல்லை|தப்பு|தப்பா|கிடையாது|பண்ணல|முடிக்கல|வேண்டாம்|\bno\b|\bnot\b|\bnope\b|wrong|incorrect|n't\b|\billa|\bille|thappu|\w+(?:aa?gala|annala|ikkala)\b|"
    r"नहीं|नही|ग़?लत|\bnahi+n?\b|\bnai\b"
)
OPENS_WITH_NO = _any(r"^\W*(?:இல்ல|இல்லை|தப்பு|no\b|nope|wrong|illa|नहीं|नही|ग़?लत|nahi)")
UNSURE = _any(
    r"தெரியல|தெரியாது|தெரில|பாக்கல|பார்க்கல|பாக்கணும்|பார்க்கணும்|செக்\s*பண்ண(?:ல|ணும்)|ஞாபகம்\s*இல்ல|கேக்கணும்|கவனிக்கல|theriyala|"
    r"theriyathu|theriyadhu|paakala|paakanum|(?:have|need)\s+to\s+(?:check|look|ask)|देखना\s*(?:पड़|है|होगा)|"
    r"don'?t\s+know|not\s+sure|no\s+idea|haven'?t\s+check|not\s+checked|didn'?t\s+check|don'?t\s+remember|"
    r"पता\s*नहीं|मालूम\s*नहीं|नहीं\s*(?:पता|देखा|मालूम)|याद\s*नहीं|pata\s+nahi|nahi\s+pata|maloom\s+nahi"
)
# What people ask once they have the answer.
WHERE = _any(r"எங்க|எங்கே|எந்த\s*(?:ஆபீஸ|இடம)|\benga\b|where|which\s+office|address|कहाँ|कहां|किधर|\bkaha+n?\b")
WHAT_TO_TAKE = _any(
    r"பேப்பர்|டாக்கும|எடுத்துட்டு|கொண்டு|paper|document|carry|\btake\b|bring|eduthuttu|काग़?ज़?|दस्तावेज|साथ|ले\s*जा|kaga[zj]"
)
THANKS = _any(r"நன்றி|தேங்க்ஸ்|thank|nandri|\bbye\b|धन्यवाद|शुक्रिया|थैंक|dhanyava+d|shukriya")

_KEYPAD_PHONE = _any(
    r"கீ\s*பேட்|(?:பட்டன்|பேசிக்|சாதா)\s*ஃ?(?:போன்|மொபைல்)|ஸ்மார்ட்\s*ஃ?போன்\S*\s*(?:\S+\s*)?(?:இல்ல|கிடையாது)",
    r"key\s*-?pad|(?:button|basic|feature|ordinary)\s+(?:phone|mobile)",
    r"(?:\bno|\bnot|n't\s+have|without)\s+(?:an?\s+)?smart\s*-?phone|smart\s*-?phone\s*(?:illa|ille|nahi)",
    r"बटन\s*(?:वाला|वाले)?\s*(?:फ़?ोन|मोबाइल)|की\s*-?पैड|सादा\s*फ़?ोन|स्मार्ट\s*फ़?ोन\s*(?:नहीं|नही)",
)
_NEEDS_A_READER = _any(
    r"படிக்க(?:த்)?\s*தெரியாது|உதவி\S*\s*(?:\S+\s*){0,2}(?:இல்ல|கிடையாது)|padikka\s+theriya",
    r"(?:can'?t|cannot|can\s+not|don'?t\s+know\s+(?:how\s+)?to)\s+read|(?:nobody|no\s+one)\s+(?:\S+\s+){0,3}to\s+help",
    r"(?:पढ़ना|पढ़ने)\s*(?:\S+\s*)?नहीं|पढ़\s*नहीं|पढ़[ेी]?[\s-]*लिख\S*\s*नहीं|अनपढ़|मदद\S*\s*(?:\S+\s*){0,3}नहीं|padhna\s+nahi",
)

_LATER = _any(
    r"அப்புறம்|\bletter\b|லேட்டர்|லெட்டர்|முடியாது|முடியல|later|can'?t|cannot|not\s+now|appuram|mudiyala|बाद|नहीं\s*(?:हो|कर)|baad\s+mein"
)
_NOTHING_TOLD = _any(
    r"ஒண்ணும்|ஒன்னும்|எதுவும்|எந்த\s*SMS|வரவே\s*இல்ல|சொல்லல|nothing|(?:nobody|no\s+one)\s+(?:told|said|gave)|no\s+(?:sms|message|reason)|onnum|"
    r"कुछ\s*नहीं|कोई\s*(?:वजह|SMS|मैसेज)|kuch\s+nahi"
)

# "Maybe" and "I think so" are not proof.
_GUESSING = _any(
    r"நினைக்கிற|நெனக்கிற|நெனைக்கிற|ருக்கலாம்|ருக்கும்னு|maybe|may\s+be|perhaps|probably|i\s+think|i\s+guess|"
    r"nen?ai?k+ir|शायद|लगता\s*है|shayad|lagta\s+hai"
)
_ASKS_HOW = _any(r"எப்படி|என்ன(?!\S*ோ)|\bhow\b|\bwhat\b|eppadi|\bepdi|\benna\b|कैसे|क्या\s*(?:है|होता|मतलब)|\bkaise\b")
_NOT_SURE = _any(UNSURE.pattern, _GUESSING.pattern)
# Spoken Tamil says no in the verb, as in ஆகல, பண்ணல and வரல. The letter before the last ல has no
# vowel sign, which tells them from "in the bank" (பேங்க்ல) and "in the shop" (கடையில).
_NOT_DONE = _any(
    NO.pattern,
    r"[\u0B85-\u0BCD][\u0B95-\u0BB9]ல(?=ன்னு|னு|ங்க|[\s,.!?]|$)",
    r"நாட்\s|\b\w+(?:gala|nnala|kkala|rala|tala|dala|thala)\b|nothing|never|nobody|no\s+one|pending|incomplete|பெண்டிங்|பாக்கி|बाकी|पेंडिंग",
)
_DONE = _any(
    YES.pattern,
    r"ிருக்|ிடுச்ச|ிருச்ச|ாச்சு|ட்டேன்|ட்டோம்|ட்டாங்க|ட்டார்|ண்ணேன்|ண்ணோம்|complete|finish|verified|approved",
    r"iduchu|iruchu|\bpannen|\bmudich|हो\s*(?:चुक|गय)|कर(?:वा|ा)?\s*(?:लि|ली|दि|दी|चुक)|हुआ\s*है|हुई\s*है|ho\s+ga",
)
_YEARS = r"(?:ரெண்டு|மூணு|நாலு|அஞ்சு|[2-9]|two|three|four|five|rendu|moonu|naalu|दो|तीन|चार|पाँच)\s*(?:வருஷ|வருட|years?|va?rusha?|साल)"

# Offline reading of the answer to one question. Checked in order.
ANSWERS: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    "aadhaar_link": [
        ("not_sure", _any(_NOT_SURE.pattern, _ASKS_HOW.pattern)),
        ("not_linked", _NOT_DONE),
        ("linked", _any(_DONE.pattern, r"லிங்க்|\blink(?:ed)?\b|जुड़|लिंक")),
    ],
    "aadhaar_page": [
        ("later", _any(
            _LATER.pattern, UNSURE.pattern, r"நாளைக்கு|பாக்க[று]|tomorrow|\bwill\s+(?:do|check|see)|देखूँग|करूँग|कल\s",
            r"(?:போன்|மொபைல்|நம்பர்|phone|mobile|number|फ़?ोन|नंबर)\S*\s*(?:இல்ல|illa|नहीं)|no\s+(?:phone|mobile|otp)|otp\S*\s*(?:\S+\s*){0,2}(?:வரல|varala|not|didn|नहीं)",
        )),
        ("inactive", _any(r"inactive|இன்ஆக்டிவ்|no\s+bank|इनएक्टिव", _NOT_DONE.pattern)),
        ("active", _any(r"active|ஆக்டிவ்|bank|பேங்க்|बैंक|एक्टिव")),
    ],
    "other_account": [
        ("money_there", _any(
            r"வந்திருக்கு|வந்துருக்கு|வந்துச்சு|அங்க\s*தான்|(?:came|is|it'?s)\s+there|got\s+it\s+there|vandhuchu|vandhirukk?u",
            r"(?:money\s+(?:is|was|came)|going\s+to)\s+(?:\S+\s+){0,2}(?:other|old|another)",
            r"(?:वहाँ|वहां|उसमें|(?:दूसरे|पुराने)\s*खाते\s*में)\s*(?:आया|आ\s*[गर]|जा\s*र|मिल)",
        )),
        ("not_sure", _NOT_SURE),
        ("only_one", _any(_NOT_DONE.pattern, r"ஒரே|ஒண்ணு\s*தான்|ஒரு\s*அக்கவு|only\s+this|\bor[ey]\b|\bonnu\s*d?h?t?h?aan|(?:only|just)\s+one|एक\s*ही")),
    ],
    "account_used": [
        ("closed", _any(r"க்ளோஸ்|closed|बंद")),
        ("not_sure", UNSURE),
        ("long_ago", _any(
            r"inactive|dormant|இன்ஆக்டிவ்|செயல்ல\s*இல்ல|इनएक्टिव|निष्क्रिय|ரொம்ப\s*(?:நாள|வருஷ)|யூஸ்\s*பண்ணல|பண்றதே\s*இல்ல|பண்ணவே\s*இல்ல",
            r"long\s+(?:ago|time)|never|romba\s+(?:naa?l|va?rush)|use\s+pannala|many\s+years|பல\s*வருஷ|வே\s*இல்ல|(?:बहुत|कई)\s*(?:दिन|साल)", _YEARS,
        )),
        ("recent", _any(
            r"மாச|வாரம்|maasam|masam|vaaram|\bactive|ஆக்டிவ்|एक्टिव|நேத்து|இன்னைக்கு|தினமும்|அடிக்கடி|யூஸ்\s*(?:பண்ற|பண்ணிட்டு)|யூஸ்ல|week|yesterday|today|recent|often|daily",
            r"regular|use\s+pann(?:r|i)|last\s+(?:month|week)|(?:days?|months?)\s+(?:ago|back)|நாள்\s*(?:முன்|ஆச்)|दिन\s*पहले|தீபாவளி|பொங்கல்|diwali|deepavali|pongal|दिवाली|every|महीन|हफ़?्त|कल|आज|अभी|रोज़?",
        )),
    ],
    "names": [
        ("not_sure", _NOT_SURE),
        ("same", _any(
            r"(?:வித்தியாச|மாற்ற|தப்பு|mistake|differen|फ़?र्क|अंतर|ग़?लती)\S*\s*(?:\S+\s*)?(?:இல்ல|illa|नहीं)|no\s+(?:\S+\s+)?(?:mistake|differen|change)",
        )),
        ("different", _any(
            r"வேற|மாத்தி|மாறி|தப்பா|மிஸ்|differ|wrong|mismatch|mistake|missing|changed|letter|not\s+(?:the\s+)?same|अलग|ग़?लत", _NOT_DONE.pattern
        )),
        ("same", _any(r"ஒரே|\bore\b|சேம்|same|एक\s*(?:जैसा|ही)|वही", YES.pattern)),
    ],
    "year_scan": [
        ("failed", _any(
            TOLD["scan_failed"].pattern,
            r"(?:ஆனா|ட்ரை|try|tried|but|பண்ணேன்|लेकिन)\S*\s*(?:\S+\s*){0,3}(?:எடுக்கல|விழல|பதியல|ஆகல|வரல|not|didn|fail|नहीं)|விழல|பதியல|fail|vizhala",
            r"(?:விரல்|ரேகை|மிஷின்|finger|machine)\S*\s*(?:\S+\s*){0,3}(?:எடுக்கல|எடுக்கவே\s*இல்ல|(?:not|n'?t)\s+(?:take|read|match))",
        )),
        ("not_sure", _NOT_SURE),
        ("not_done", _NOT_DONE),
        ("done", _any(_DONE.pattern, r"எடுத்த|ினேன்|ினோம்|\bdid\b|किया")),
    ],
    "life_certificate": [
        ("not_sure", UNSURE),
        ("older", _any(r"never|last\s+to\s+last|more\s+than|before\s+last|வருஷத்துக்கு\s*மேல|साल\s*से\s*(?:ज़|ज)", _YEARS, _NOT_DONE.pattern)),
        ("within_year", _any(r"வாரம்|இந்த\s*(?:வருஷ|மாச)|week|this\s+(?:year|month)|yesterday|recent|हफ़?्त|डेढ़\s*मही|इस\s*(?:साल|महीने)")),
    ],
    "land_link": [
        ("not_sure", _NOT_SURE),
        ("not_linked", _any(
            r"(?:தாத்தா|பாட்டி|பாட்டன்|மாமனார்|grand\w+|दादा|दादी)\S*\s*(?:பேர்|பெயர்|name|के\s*नाम|பட்டா)", _NOT_DONE.pattern
        )),
        ("linked", _DONE),
    ],
    "family_two": [
        ("not_sure", _NOT_SURE),
        ("no", _any(r"மட்டும்|\bonly\b|just\s+me|सिर्फ़?|केवल", _NOT_DONE.pattern)),
        ("yes", _any(YES.pattern, r"க்கும்|\bgets?\b|\bgetting\b|\balso\b|\btoo\b|भी\s|\b202\d\b|வருது|வாங்கறா|வாங்குறா")),
    ],
    "family_change": [
        ("not_sure", _NOT_SURE),
        ("no", _NOT_DONE),
        ("yes", _any(YES.pattern, r"வேலை|கார்(?!டு)|வரி|பென்ஷன்|\bjob\b|\bcar\b|\btax|pension|नौकरी|गाड़ी|टैक्स|पेंशन")),
    ],
    "ration_gap": [
        ("not_sure", _NOT_SURE),
        ("no", _NOT_DONE),
        ("yes", _any(YES.pattern, r"வாங்கு|வாங்கி|மாசா|bought|every|regular|vaang|लिया|लेते|हर\s*मही")),
    ],
    "lpg_type": [
        ("not_sure", _NOT_SURE),
        ("no", _any(r"normal|சாதா|காசு\s*(?:குடுத்|கொடுத்)|\bpaid\b|சொந்த|bought|ख़?ुद|साधारण|पैसे\s*दे", _NOT_DONE.pattern)),
        ("yes", _any(YES.pattern, r"free|ஃப்ரீ|இலவச|உஜ்வாலா|ujjwala|उज्ज्वला|मुफ़?्त|फ़?्री")),
    ],
    "lpg_count": [("not_sure", _NOT_SURE)],
}
for _check in ("scheme_ekyc", "lpg_scan", "college_stage"):
    ANSWERS[_check] = [("not_sure", _NOT_SURE), ("not_done", _NOT_DONE), ("done", _DONE)]
ANSWERS["college_stage"].insert(0, ("not_done", _any(r"\bstill\b|இன்னும்\s*பாக்கல|अभी\s*(?:तक\s*)?नहीं")))

# What a caller is talking about when they correct the summary. "Another account" comes first.
_TOPICS: dict[str, re.Pattern[str]] = {
    "other_account": _any(r"(?:வேற|other|another|दूसर\S*|vera)\s*(?:\S+\s*)?(?:அக்கவு|account|खात)"),
    "aadhaar_link": _any(r"ஆதார்|aadhaa?r|आधार|லிங்க்|\blink|लिंक|जुड़"),
    "aadhaar_page": _any(r"ஆதார்|aadhaa?r|आधार|லிங்க்|\blink|लिंक|जुड़"),
    "account_used": _any(r"அக்கவு|account|खात|யூஸ்|\buse"),
    "names": _any(r"பேர்|பெயர்|\bname|नाम|spell|ஸ்பெல்"),
    "year_scan": _any(r"scan|ஸ்கேன்|ரேகை|finger|\bface\b|अंगूठ|स्कैन"),
    "life_certificate": _any(r"certificate|சர்ட|jeevan|ஜீவன்|प्रमाण|सर्टि"),
    "scheme_ekyc": _any(r"kyc|கேஒய்சி|केवाईसी"),
    "land_link": _any(r"நிலம்|பட்டா|\bland\b|ज़?मीन"),
    "lpg_count": _any(r"சிலிண்டர்|cylinder|सिलेंडर"),
    "lpg_scan": _any(r"scan|ஸ்கேன்|ரேகை|finger|\bface\b|अंगूठ|स्कैन"),
    "college_stage": _any(r"காலேஜ்|college|कॉलेज"),
}
_LEADING_NO = _any(r"^\s*(?:(?:இல்ல\S*|\bno\b|\bnope\b|\billa\S*|नहीं|\bnahi\b|தப்பு|wrong)[\s,.]+)+")

_NUMBER_WORDS = {
    word: number
    for number, group in enumerate(
        (
            "ஒரு ஒண்ணு one ek एक oru",
            "ரெண்டு இரண்டு two do दो rendu",
            "மூணு மூன்று three teen तीन moonu",
            "நாலு நான்கு four char चार naalu",
            "அஞ்சு ஐந்து five paanch पाँच पांच anju",
            "ஆறு six chhe छह छः aaru",
            "ஏழு seven सात",
            "எட்டு eight आठ",
            "ஒம்போது ஒன்பது nine नौ",
            "பத்து ten दस",
        ),
        start=1,
    )
    for word in group.split()
}
# A caller reads a number out digit by digit, often with English digit names.
_DIGIT_WORDS = {word: str(n) for word, n in _NUMBER_WORDS.items() if n < 10} | {
    word: str(digit)
    for digit, group in enumerate(
        (
            "பூஜ்ஜியம் பூஜ்யம் பூஜியம் சைபர் ஜீரோ zero oh poojiyam jeero शून्य ज़ीरो जीरो shunya",
            "ஒன்னு ஒன் onnu வன் वन",
            "டூ டு टू",
            "த்ரீ திரீ थ्री",
            "ஃபோர் போர் फोर फ़ोर",
            "ஃபைவ் பைவ் फाइव फ़ाइव",
            "சிக்ஸ் सिक्स",
            "செவன் सेवन yezhu ezhu saat",
            "எயிட் எய்ட் ettu एट aath",
            "நைன் ஒன்பது onbadhu ombodhu नाइन nau",
        )
    )
    for word in group.split()
}
_TWICE = {"double", "டபுள்", "डबल"}
_NUMBER = r"(\d{1,2}|" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True)) + r")"
_MONTHS_AGO = re.compile(rf"(?i)(?<!\w){_NUMBER}\s*(?:மாச|மாத|month|maas|mahin|महीन|माह)")
_BARE_NUMBER = re.compile(rf"(?i)(?<!\w){_NUMBER}(?!\w)")
_MONTH_NAMES = [
    _any(p)
    for p in (
        r"ஜனவரி|\bjan(?:uary)?\b|जनवरी",
        r"பிப்ரவரி|\bfeb(?:ruary)?\b|फ़?रवरी",
        r"மார்ச்|\bmar(?:ch)?\b|मार्च",
        r"ஏப்ரல்|\bapr(?:il)?\b|अप्रैल",
        r"(?<!\S)மே(?!\S)|\bmay\b|(?<!\S)मई(?!\S)",
        r"ஜூன்|\bjune?\b|जून",
        r"ஜூலை|\bjuly?\b|जुलाई",
        r"ஆகஸ்ட்|\baug(?:ust)?\b|अगस्त",
        r"செப்டம்பர்|\bsep(?:t(?:ember)?)?\b|सितंबर",
        r"அக்டோபர்|\boct(?:ober)?\b|अक्टूबर",
        r"நவம்பர்|\bnov(?:ember)?\b|नवंबर",
        r"டிசம்பர்|\bdec(?:ember)?\b|दिसंबर",
    )
]
_SINCE_BEFORE = _any(r"(?:since|from|stopped\s+in)\s*(?:the\s+month\s+of\s+)?$")
_SINCE_AFTER = _any(
    r"\S{0,3}\s*(?:மாச\S*\s*|maasa\S*\s*)?(?:இருந்து|லேந்து|irundhu|lerndhu|lendhu)|\s*(?:महीने\s*|mahine\s*)?(?:से|se)(?!\S)"
)
_LAST_MONTH = _any(r"போன\s*மாச|last\s+month|pona\s+maasam|पिछले\s*महीने")
_THIS_MONTH = _any(r"இந்த\s*மாச|this\s+month|indha\s+maasam|इस\s*महीने")
_LAST_YEAR = _any(r"போன\s*வருஷ|போன\s*வருட|last\s+year|pona\s+va?rush|पिछले\s*साल")
_YEAR_NUMBER = re.compile(r"(?<!\d)20[12]\d(?!\d)")
_NEVER_CAME = _any(
    r"ஒரு\s*தடவ\S*\s*(?:கூட\s*)?வரல|வந்ததே\s*இல்ல|never|not\s+(?:even\s+)?once|कभी\s*नहीं|एक\s*बार\s*भी\s*नहीं"
)
_RECORD_NUMBER = re.compile(r"(?<!\d)(?<!\d[\s-])(\d(?:[\s-]?\d){3,7})(?![\s-]?\d)")

# The privacy guard has already replaced an Aadhaar number with XXXX-XXXX and its last digits.
_LONG_NUMBER = re.compile(r"XXXX|\[redacted|\d(?:[\s-]?\d){8,}", re.IGNORECASE)

_STATES: dict[str, tuple[str, str, re.Pattern[str]]] = {
    "Tamil Nadu": ("தமிழ்நாடு", "तमिलनाडु", _any(r"தமிழ்\s*நாடு|tamil\s*nadu|तमिल\s*नाडु")),
    "Bihar": ("பீகார்", "बिहार", _any(r"பீகார்|\bbihar|बिहार|\bpatna|पटना|\bgaya\b")),
    "Uttar Pradesh": ("உத்தரப் பிரதேசம்", "उत्तर प्रदेश", _any(r"உத்தர\S*\s*பிரதேச|uttar\s*pradesh|\bu\.?p\b|उत्तर\s*प्रदेश|यूपी|lucknow|लखनऊ|varanasi|वाराणसी|बनारस|kanpur|कानपुर")),
    "Rajasthan": ("ராஜஸ்தான்", "राजस्थान", _any(r"ராஜஸ்தான்|rajasthan|राजस्थान|jaipur|जयपुर")),
    "Madhya Pradesh": ("மத்தியப் பிரதேசம்", "मध्य प्रदेश", _any(r"மத்திய\S*\s*பிரதேச|madhya\s*pradesh|मध्य\s*प्रदेश|bhopal|भोपाल|indore|इंदौर")),
    "Maharashtra": ("மகாராஷ்டிரா", "महाराष्ट्र", _any(r"மகாராஷ்டிர|maharashtra|महाराष्ट्र|mumbai|मुंबई|\bpune\b|पुणे|nagpur|नागपुर")),
    "Delhi": ("டெல்லி", "दिल्ली", _any(r"டெல்லி|\bdelhi|दिल्ली")),
    "Jharkhand": ("ஜார்கண்ட்", "झारखंड", _any(r"ஜார்கண்ட்|jharkhand|झारखंड|ranchi|रांची|राँची")),
    "Haryana": ("ஹரியானா", "हरियाणा", _any(r"ஹரியானா|haryana|हरियाणा")),
    "West Bengal": ("மேற்கு வங்கம்", "पश्चिम बंगाल", _any(r"மேற்கு\s*வங்க|west\s*bengal|पश्चिम\s*बंगाल|बंगाल|kolkata")),
    "Karnataka": ("கர்நாடகா", "कर्नाटक", _any(r"கர்நாடக|karnataka|कर्नाटक|bengaluru|bangalore")),
    "Kerala": ("கேரளா", "केरल", _any(r"கேரளா|kerala|केरल")),
    "Andhra Pradesh": ("ஆந்திரா", "आंध्र प्रदेश", _any(r"ஆந்திரா|andhra|आंध्र")),
    "Telangana": ("தெலங்கானா", "तेलंगाना", _any(r"தெலங்கானா|telangana|तेलंगाना|hyderabad")),
    "Odisha": ("ஒடிசா", "ओडिशा", _any(r"ஒடிசா|odisha|orissa|ओडिशा|उड़ीसा|bhubaneswar|भुवनेश्वर")),
    "Gujarat": ("குஜராத்", "गुजरात", _any(r"குஜராத்|gujarat|गुजरात|ahmedabad|अहमदाबाद|surat|सूरत")),
    "Punjab": ("பஞ்சாப்", "पंजाब", _any(r"பஞ்சாப்|punjab|पंजाब")),
    "Assam": ("அசாம்", "असम", _any(r"அசாம்|\bassam|असम")),
    "Chhattisgarh": ("சத்தீஸ்கர்", "छत्तीसगढ़", _any(r"சத்தீஸ்கர்|chh?attisgarh|छत्तीसगढ़|raipur|रायपुर")),
}


def first(utterance: str, patterns: dict[str, re.Pattern[str]]) -> str | None:
    """Return the first name whose pattern is in `utterance`."""
    return next((name for name, pattern in patterns.items() if pattern.search(utterance)), None)


def find_scheme(utterance: str) -> str | None:
    """Return the scheme the caller named. A bare "pension" names none, so we still ask."""
    return first(utterance, SCHEMES)


def names_other_scheme(utterance: str) -> bool:
    return bool(_OTHER_SCHEME.search(utterance))


def _names_a_scheme(utterance: str) -> bool:
    return bool(find_scheme(utterance) or IS_PENSION.search(utterance))


def names_support(utterance: str) -> bool:
    """True for "widow pension" as the answer to "what stopped?", and not for "I want to apply"."""
    return _names_a_scheme(utterance) and not _APPLY.search(utterance)


def wants_something_new(utterance: str) -> bool:
    """True when the caller wants to apply for a scheme, which we have no checked facts for."""
    named = _names_a_scheme(utterance) or names_other_scheme(utterance)
    return bool(named and _APPLY.search(utterance) and not starts_a_case(utterance))


def starts_a_case(utterance: str) -> bool:
    """True when support the caller already gets has stopped, not when they want to apply."""
    about_support = (
        find_scheme(utterance)
        or IS_PENSION.search(utterance)
        or names_other_scheme(utterance)
        or _MONEY.search(utterance)
    )
    if _CHECK_DUE.search(utterance) and not _APPLY.search(utterance):
        return True
    return bool(about_support and _PROBLEM.search(utterance))


def find_told(utterance: str, scheme: str, causes: list[str]) -> str | None:
    """Return the cause the caller was told about, out of the ones this scheme can have."""
    if scheme == "ration":
        return first(utterance, RATION_TOLD)
    if "lpg_biometric" in causes and TOLD["ekyc_pending"].search(utterance):
        return "lpg_biometric"
    return first(utterance, {name: TOLD[name] for name in TOLD if name in causes})


def find_told_unasked(utterance: str, causes: list[str]) -> str | None:
    """Return a cause only when the words leave no doubt, because we did not ask for one.

    "My husband died and the widow pension stopped" must not read as a wrong death record.
    """
    for cause, pattern in _TOLD_UNASKED.items():
        if cause in causes and pattern.search(utterance):
            return cause
    if _CHECK_DUE.search(utterance) and not _PROBLEM.search(utterance):
        return next((c for c in ("yearly_check", "life_certificate") if c in causes), None)
    return None


def gives_no_reason(utterance: str) -> bool:
    """True for "the card is blocked", which says what happened and not why."""
    return bool(_BLOCKED.search(utterance))


def wants_to_wait(utterance: str) -> bool:
    return bool(_LATER.search(utterance) or NO.search(utterance) or UNSURE.search(utterance))


def cannot_open_a_page(utterance: str, *, asked_for_page: bool) -> bool:
    """True for a keypad phone, or for a caller who cannot read the page we just asked for."""
    if _KEYPAD_PHONE.search(utterance):
        return True
    return asked_for_page and bool(_NEEDS_A_READER.search(utterance))


def speaks_of_aadhaar_link(utterance: str) -> bool:
    return bool(_TOPICS["aadhaar_link"].search(utterance))


def told_nothing(utterance: str) -> bool:
    return bool(_NOTHING_TOLD.search(utterance) or NO.search(utterance) or UNSURE.search(utterance))


def number_in(utterance: str) -> int | None:
    match = _BARE_NUMBER.search(utterance)
    if match is None:
        return None
    word = match.group(1).lower()
    return int(word) if word.isdigit() else _NUMBER_WORDS[word]


def find_answer(check: str, utterance: str, today: date) -> str | None:
    """Return which option the caller chose, or None when it is not clear."""
    answer = next((name for name, pattern in ANSWERS[check] if pattern.search(utterance)), None)
    if answer is None and check in ("life_certificate", "account_used"):
        return _answer_from_month(check, utterance, today)
    return answer


def _answer_from_month(check: str, utterance: str, today: date) -> str | None:
    """Work out the answer from a month, such as "last year in October"."""
    month = find_last_paid(utterance, today, asked=True)
    if year := _YEAR_NUMBER.search(utterance):
        if int(year.group()) == today.year - 1 and month is None:
            return NOT_SURE  # "In 2025" can be less or more than a year ago.
        month = month or f"{year.group()}-{today.month:02d}"
    if month in (None, NEVER):
        return NOT_SURE if _LAST_YEAR.search(utterance) else None
    gap = (today.year - int(month[:4])) * 12 + today.month - int(month[5:])
    if check == "life_certificate":  # It is valid for 12 months.
        return "within_year" if gap < 12 else "older"
    return "recent" if gap < 24 else "long_ago"  # Banks freeze an account unused for two years.


def find_corrected_answer(
    checks: list[str], utterance: str, today: date
) -> tuple[str, str] | None:
    """Return the (question, new answer) that a caller corrects after hearing the summary."""
    said = _LEADING_NO.sub("", utterance)
    for check, topic in _TOPICS.items():
        if check in checks and topic.search(said) and (answer := find_answer(check, said, today)):
            return check, answer
    return None


def _back(today: date, months: int) -> str:
    index = today.year * 12 + today.month - 1 - months
    return f"{index // 12}-{index % 12 + 1:02d}"


def _since(utterance: str, month: re.Pattern[str]) -> bool:
    """True for "not since August", where the last payment came the month before."""
    match = month.search(utterance)
    if match is None:
        return False
    before, after = utterance[: match.start()], utterance[match.end() :]
    return bool(_SINCE_BEFORE.search(before) or _SINCE_AFTER.match(after))


def find_last_paid(utterance: str, today: date, *, asked: bool) -> str | None:
    """Return the last month the support came, as 'YYYY-MM', or 'never'."""
    if asked and _NEVER_CAME.search(utterance):
        return NEVER
    if match := _MONTHS_AGO.search(utterance):
        word = match.group(1).lower()
        missed = int(word) if word.isdigit() else _NUMBER_WORDS[word]
        return _back(today, missed)
    for number, pattern in enumerate(_MONTH_NAMES, start=1):
        if _since(utterance, pattern):
            year = today.year if number <= today.month else today.year - 1
            return _back(date(year, number, 1), 1)
    if asked:
        for number, pattern in enumerate(_MONTH_NAMES, start=1):
            if pattern.search(utterance):
                year = today.year if number <= today.month else today.year - 1
                if _LAST_YEAR.search(utterance):
                    year = today.year - 1
                return f"{year}-{number:02d}"
        if _LAST_MONTH.search(utterance):
            return _back(today, 1)
        if _THIS_MONTH.search(utterance):
            return _back(today, 0)
    return None


def join_spoken_digits(utterance: str) -> str:
    """Turn "four one zero one" into "4101", in any of the three languages. Keep the rest."""
    out: list[str] = []
    run: list[str] = []
    twice = False
    for word in [*re.split(r"[\s,.\-]+", utterance), ""]:
        digit = word if word.isdigit() and len(word) == 1 else _DIGIT_WORDS.get(word.lower())
        if digit:
            run.append(digit * 2 if twice else digit)
            twice = False
        elif word.lower() in _TWICE:
            twice = True
        else:
            out.extend(["".join(run)] if len("".join(run)) >= 4 else run)
            out.append(word)
            run, twice = [], False
    return " ".join(part for part in out if part)


def gave_long_number(utterance: str) -> bool:
    """True when the caller said a long number, which we use to move on but never keep."""
    return bool(_LONG_NUMBER.search(utterance))


def find_record_number(utterance: str) -> str | None:
    """Return a 4 to 8 digit number. Longer ones are never kept."""
    match = _RECORD_NUMBER.search(utterance)
    return re.sub(r"\D", "", match.group(1)) if match else None


def find_place(utterance: str) -> tuple[str | None, str | None]:
    """Return (state, district). A Tamil Nadu district also gives the state."""
    if district := find_district(utterance):
        return "Tamil Nadu", district
    for state, (_, _, pattern) in _STATES.items():
        if pattern.search(utterance):
            return state, None
    return None, None


def state_name(state: str, lang: str) -> str:
    tamil, hindi, _ = _STATES.get(state, (state, state, None))
    return {"ta": tamil, "hi": hindi}.get(lang, state)
