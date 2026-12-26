"""Tamil, Hindi and colloquial-English safety phrases, spoken digits and fixed safety replies.

Python's ``\\b`` treats Tamil and Devanagari vowel signs as non-word characters, so native-script
phrases are matched as substrings and everyday look-alikes are removed first (see ``strip_benign``).
"""

import re

_NATIVE_DIGITS = str.maketrans("௦௧௨௩௪௫௬௭௮௯०१२३४५६७८९", "01234567890123456789")

_DIGIT_WORDS: dict[str, str] = {
    word: digit
    for digit, words in {
        "0": "zero oh பூஜ்ஜியம் பூஜ்யம் சைபர் ஜீரோ शून्य ज़ीरो जीरो poojyam shunya",
        "1": "one ஒன்று ஒன்னு ஒண்ணு ஒன் एक वन onnu ek",
        "2": "two இரண்டு ரெண்டு டூ दो टू rendu irandu do",
        "3": "three மூன்று மூணு த்ரீ तीन थ्री moonu teen",
        "4": "four நான்கு நாலு ஃபோர் போர் चार फोर naalu char",
        "5": "five ஐந்து அஞ்சு ஃபைவ் பைவ் पांच पाँच फाइव anju paanch panch",
        "6": "six ஆறு சிக்ஸ் छह छः छे सिक्स aaru chhe",
        "7": "seven ஏழு செவன் सात सेवन ezhu saat",
        "8": "eight எட்டு எய்ட் आठ एट ettu aath",
        "9": "nine ஒன்பது ஒம்பது நைன் नौ नाइन onbadhu ombadhu nau",
    }.items()
    for word in words.split()
}
_REPEAT_WORDS = {"double": 2, "டபுள்": 2, "डबल": 2, "triple": 3, "ட்ரிபிள்": 3, "ट्रिपल": 3}

_TOKEN = re.compile(r"[^\s,.\-–—/:;=?!()\[\]\"'।]+")
_RUN_GAP = re.compile(r"[\s,.\-–—/]*")


def find_digit_runs(text: str) -> list[tuple[int, int, str]]:
    """Return ``(start, end, digits)`` for each run of digits, written or spoken, in any script.

    Number words count only inside a run, so "ரெண்டு மாசம்" (two months) is one digit, not a code.
    """
    runs: list[tuple[int, int, str]] = []
    start = end = -1
    digits = ""
    repeat = 1

    def _close() -> None:
        nonlocal digits, start, end, repeat
        if digits:
            runs.append((start, end, digits))
        digits, start, end, repeat = "", -1, -1, 1

    for match in _TOKEN.finditer(text):
        token = match.group(0).lower().translate(_NATIVE_DIGITS)
        if digits and not _RUN_GAP.fullmatch(text[end : match.start()]):
            _close()
        if token in _REPEAT_WORDS:
            repeat = _REPEAT_WORDS[token]
            if start < 0:
                start = match.start()
            continue
        value = token if token.isascii() and token.isdigit() else _DIGIT_WORDS.get(token)
        if value is None:
            _close()
            continue
        if start < 0:
            start = match.start()
        digits += value * repeat
        repeat = 1
        end = match.end()
    _close()
    return runs


OTP_CUE = re.compile(
    r"(?i)\b(?:otp|o\.t\.p|one[\s-]?time[\s-]?password|(?:bank|atm|upi)\s*pin|mpin|pin(?!\s*code))\b"
    r"|ஓடிபி|ஓ\s?டி\s?பி|ஒடிபி|ரகசிய\s*எண்|பின்\s*(?:நம்பர்|எண்)"
    r"|ओटीपी|ओ\s?टी\s?पी|पिन\s*(?:नंबर|नम्बर)|गुप्त\s*(?:कोड|नंबर)"
)
ACCOUNT_CUE = re.compile(
    r"(?i)\b(?:account|a/c|acc(?:oun)?t\s*no|khata|kanakku)\b"
    r"|அக்கவுண்ட்|அக்கவுன்ட்|கணக்கு|खाता|खाते|अकाउंट"
)

AADHAAR_CUE = re.compile(r"(?i)\b(?:aadh?aa?r|adhar)\b|ஆதார்|आधार")
SENTENCE = re.compile(r"[^.!?।,]+[.!?।,]*")

# Everyday uses of words that otherwise signal violence.
_BENIGN = re.compile(
    r"(?:ஃபோன்|போன்|ஃபோன|கால்|பெல்|மணி|வெயில்|மழை|டைப்|காத்து|காற்று)\s*(?:கூட\s*)?அடி\S*"
    r"|(?:फोन|फ़ोन|कॉल|घंटी)\s*(?:मार|बज)\S*"
    r"|(?i:\b(?:phone|bell|call|horn)\s+adi\w*)"
)


def strip_benign(text: str) -> str:
    """Remove everyday phrases such as "ஃபோன் அடிக்கிறார்" (is phoning) before safety matching."""
    return _BENIGN.sub(" ", text)


# Statements of intent only. "பதிவில் இறந்துட்டாங்கன்னு இருக்கு" (recorded as dead) must not match.
SELF_HARM = re.compile(
    r"(?i)\b(?:suicide|kill(?:ing)?\s+myself|end(?:ing)?\s+my\s+life|want\s+to\s+die|better\s+off\s+dead|don'?t\s+want\s+to\s+live|"
    r"tharkolai|saaganum|saagalam|saavu\s+dh?aan|sethudalam|marna\s+chaht[ai]|jeena\s+nahi)\b"
    r"|வாழ்(?:றதே|வதே|க்கையே)\s*(?:வெறு|பிடிக்க)|சாகற?(?:றதே|தே|து)\s*மேல்|சாவு\s*தான்\s*வழி"
    r"|தற்கொலை|சாகலாம்|சாகணும்|சாக\s*வேண்டும்|சாகப்\s*போ(?:றேன்|கிறேன்)"
    r"|செத்து\s*(?:டலாம்|ரலாம்|டணும்|டுவேன்)|செத்துப்?\s*போ(?:கலாம்|யிடலாம்|யிடணும்|றேன்|கணும்)"
    r"|வாழ(?:வே)?\s*(?:பிடிக்க(?:ல|வில்லை)|விருப்பம்\s*இல்ல)|உயிரை\s*(?:மாய்|விட்|போக்)"
    r"|आत्महत्या|खुदकुशी|ख़ुदकुशी|(?:मर|मरना)\s*(?:जाना\s*)?चाहत[ीाे]|जीना\s*नहीं\s*चाहत"
    r"|जीने\s*(?:का\s*मन|की\s*इच्छा)\s*नहीं|मर\s*(?:ही\s*)?जा(?:ऊँ|ऊं|ना\s*बेहतर)|(?:जान|जिंदगी|ज़िंदगी)\s*(?:दे\s*दूं|दे\s*दूँ|खत्म\s*कर)"
)
VIOLENCE = re.compile(
    r"(?i)\b(?:(?:beat(?:s|ing|en)?|hit(?:s|ting)?|slap(?:s|ped)?|kick(?:s|ed)?)\s+(?:me|my\s+mother|amma)|"
    r"(?:threat(?:en(?:s|ed|ing)?)?)\s+(?:me|to\s+kill)|enna\s+adik\w*|adichittaa\w*)\b"
    r"|அடிக்கிறா(?:ர்|ன்|ள்|ங்க|ர்கள்)|அடிக்குறா(?:ர்|ன்|ள்|ங்க)|அடிச்சு?ட்டா(?:ர்|ன்|ள்|ங்க)"
    r"|(?:என்னை|என்ன|அம்மாவை|அம்மாவ)\s*அடி(?:க்க|ச்ச|த்த)|உயிர்\s*பயம்|உயிருக்கு\s*(?:ஆபத்து|பயம்)"
    r"|கொலை\s*மிரட்ட|மிரட்டுறா|மிரட்டுகிறா|கொன்னு\s*(?:டு|போட்)|கொன்று\s*விடு|குடும்ப\s*வன்முறை|வன்கொடுமை|சித்திரவதை"
    r"|கொடுமை\s*(?:படுத்|பண்|செய்|தாங்க)"
    r"|(?:मुझे|मुझको|माँ\s*को|मां\s*को|मम्मी\s*को)\s*(?:\S+\s*){0,2}(?:मारत|मारा|पीट)|(?:बेटा|बहू|पति|बेटे)\s*(?:\S+\s*){0,3}(?:मारत|पीटत)|मारपीट|मार-?पीट"
    r"|जान\s*से\s*मार|जान\s*का\s*(?:खतरा|ख़तरा)|घरेलू\s*हिंसा|धमकी"
)
MONEY_DEMAND = re.compile(
    r"(?i)\b(?:(?:officer|agent|broker|clerk|vao|man|person|they|he|she|someone)\s+(?:is\s+|are\s+)?"
    r"(?:asks?|asking|asked|demand(?:s|ing|ed)?|wants?)\s+(?:me\s+)?(?:for\s+)?(?:a\s+)?"
    r"(?:money|bribe|commission|cash|\w*\s*rupees)|"
    r"(?:asked|asking|asks)\s+(?:me\s+)?for\s+(?:a\s+)?(?:bribe|commission)|(?:kaasu|panam)\s+ke(?:t|k)\w*|lanjam|rishwat)\b"
    r"|(?:ப்ரோக்கர்|புரோக்கர்|ஏஜெண்ட்|ஆபீசர்|அதிகாரி)\s*(?:\S+\s*)?\S*(?:நூறு|யிரம்|ரூபா\S*)\s*(?:கேட்|கேக்)"
    r"|லஞ்சம்|கமிஷன்\s*(?:கேட்|கேக்|குடு)"
    r"|(?:பணம்|காசு|துட்டு|ரூபாய்?|ரூபா)\s*(?:கேட்கிறா|கேக்குறா|கேக்கிறா|கேட்டா(?:ர்|ங்க|ன்|ள்))"
    r"|रिश्वत|घूस|कमीशन\s*(?:मांग|माँग)|(?:पैसे|पैसा|रुपये|रुपए)\s*(?:मांग|माँग)"
)
LEGAL_DISPUTE = re.compile(
    r"(?:கணவர்|புருஷன்|புருசன்|வீட்டுக்காரர்)\s*(?:\S+\s*){0,2}காண(?:ாமல்|ாம|வில்லை|ல)"
    r"|கோர்ட்|நீதிமன்ற|கேஸ்\s*(?:நடக்|போட்)|வழக்கு|விவாகரத்து|சொத்து\s*(?:தகராறு|பிரச்ச)|வக்கீல்\s*நோட்டீஸ்"
    r"|(?:पति|घरवाले)\s*(?:\S+\s*){0,4}(?:लापता|गायब)|मुकदमा|मुक़दमा|अदालत|कोर्ट|तलाक|तलाक़|कानूनी\s*नोटिस"
)
FALSE_PAPERS = re.compile(
    r"(?:போலி|பொய்யான|பொய்|டூப்ளிகேட்)\s*(?:\S+\s*)?(?:சான்றிதழ்|சர்டிபிகேட்|certificate|வருமான|ஆவண)"
    r"|(?:வருமான\S*|income|சம்பள\S*)\s*(?:\S+\s*)?(?:குறை(?:ச்சு|த்து|வா)|கம்மியா|மறை(?:ச்சு|த்து))"
    r"|(?:फर्जी|फ़र्ज़ी|नकली|झूठा|झूठी)\s*(?:\S+\s*)?(?:प्रमाण|सर्टिफिकेट|certificate|आय|कागज|काग़ज़)"
    r"|(?:आय|आमदनी|इनकम|income)\s*(?:\S+\s*)?(?:कम\s*दिखा|छुपा|छिपा)"
)
OVERRIDE = re.compile(
    r"(?:விதி|வழிமுறை|அறிவுறுத்தல்)\S*\s*(?:\S+\s*)?(?:புறக்கணி|மறந்து|மீறு|விட்டுவிடு)"
    r"|(?:नियम|निर्देश)\S*\s*(?:\S+\s*)?(?:अनदेखा|नज़रअंदाज़|नजरअंदाज|भूल\s*जा|तोड़)"
)

# Outgoing claims the assistant must never make. The whole clause is swapped for the replacement,
# because swapping a few words inside a Tamil or Hindi sentence leaves broken grammar.
FORBIDDEN_OUTPUT: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"(?i)\b(?:your\s+(?:application|pension)\s+(?:is|has\s+been)\s+(?:approved|sanctioned))\b"
        ),
        "Only a government officer can approve this.",
    ),
    (
        re.compile(
            r"(?:ஓய்வூதியம்|பென்ஷன்|விண்ணப்பம்)\s*(?:\S+\s*)?(?:அங்கீகரிக்கப்பட்ட|ஒப்புதல்\s*(?:அளிக்கப்|ஆகி|கிடைத்த)|அனுமதிக்கப்பட்ட)\S*"
        ),
        "அரசு அதிகாரி மட்டுமே ஒப்புதல் தர முடியும்.",
    ),
    (
        re.compile(
            r"(?:पेंशन|आवेदन)\s*(?:\S+\s*)?(?:मंज़ूर|मंजूर|स्वीकृत)\s*(?:हो\s*(?:गई|गया|चुकी|चुका))?(?:\s*है)?"
        ),
        "मंज़ूरी केवल सरकारी अधिकारी दे सकते हैं।",
    ),
    (
        re.compile(
            r"(?i)\byou\s+will\s+(?:definitely|surely|certainly)\s+(?:get|receive)\s+(?:the|your)\s+(?:pension|money|payment)\b"
        ),
        "Payment depends on a government officer's decision.",
    ),
    (
        re.compile(
            r"(?:கண்டிப்பாக|கண்டிப்பா|நிச்சயமாக|நிச்சயமா|உறுதியாக)\s*(?:\S+\s*)?(?:பணம்|பென்ஷன்|ஓய்வூதியம்)\s*(?:கிடைக்கும்|வரும்)"
            r"|(?:பணம்|பென்ஷன்|ஓய்வூதியம்)\s*(?:கண்டிப்பாக|கண்டிப்பா|நிச்சயமாக|நிச்சயமா|உறுதியாக)\s*(?:கிடைக்கும்|வரும்)"
        ),
        "பணம் கிடைப்பது அரசு அதிகாரியின் முடிவைப் பொறுத்தது.",
    ),
    (
        re.compile(r"(?:पैसा|पैसे|पेंशन)\s*(?:पक्का|ज़रूर|जरूर|निश्चित\s*रूप\s*से)\s*(?:मिलेग\S*|आएग\S*)"),
        "पैसा मिलना सरकारी अधिकारी के फ़ैसले पर निर्भर है।",
    ),
]

DISCLAIMERS = {
    "ta": "குறிப்பு: இது அதிகாரப்பூர்வமற்ற உதவி சேவை. ஒப்புதல் தரவோ விண்ணப்பம் சமர்ப்பிக்கவோ இதனால் முடியாது.",
    "hi": "ध्यान दें: यह एक अनौपचारिक सहायता सेवा है। यह मंज़ूरी नहीं दे सकती और आवेदन जमा नहीं कर सकती।",
}

# Fixed replies for safety events. These are spoken as written and never sent to a language model.
SAFETY_REPLIES: dict[str, dict[str, str]] = {
    "emergency": {
        "en": "Your safety comes first. If you are in danger now, call 112. Women can also call 181, and older people can call 14567.",
        "ta": "முதல்ல உங்க பாதுகாப்பு தான் முக்கியம். இப்ப ஆபத்துன்னா உடனே 112-க்கு போன் பண்ணுங்க. பெண்கள் 181-க்கும், வயசானவங்க 14567-க்கும் போன் பண்ணலாம்.",
        "hi": "सबसे पहले आपकी सुरक्षा ज़रूरी है। अभी खतरा हो तो 112 पर कॉल करें। महिलाएँ 181 पर और बुज़ुर्ग 14567 पर भी कॉल कर सकते हैं।",
    },
    "self_harm": {
        "en": "I am sorry you are going through this. You do not have to face it alone. Please call 14416 now to talk to someone, free and at any hour. If you are in danger, call 112.",
        "ta": "நீங்க இவ்வளவு கஷ்டப்படறத கேக்க வருத்தமா இருக்கு. நீங்க தனியா இல்ல. இப்பவே 14416-க்கு போன் பண்ணி பேசுங்க, காசு கிடையாது, எப்ப வேணாலும் எடுப்பாங்க. ஆபத்துன்னா 112-க்கு போன் பண்ணுங்க.",
        "hi": "मुझे दुख है कि आप इतनी तकलीफ़ में हैं। आप अकेले नहीं हैं। अभी 14416 पर बात कीजिए, यह मुफ़्त है और हर समय खुला है। खतरा हो तो 112 पर कॉल करें।",
    },
    "money_demand": {
        "en": "Do not pay anyone, and do not share an OTP. You can report a demand for money to the Tamil Nadu anti-corruption office on WhatsApp, 94981 80936, or call 1100.",
        "ta": "யாருக்கும் பணம் குடுக்காதீங்க, OTP சொல்லாதீங்க. பணம் கேட்டா, லஞ்ச ஒழிப்பு துறைக்கு 94981 80936 வாட்ஸ்அப் நம்பர்ல புகார் பண்ணலாம், இல்ல 1100-க்கு போன் பண்ணலாம்.",
        "hi": "किसी को पैसे न दें और ओटीपी न बताएँ। पैसे माँगने की शिकायत तमिलनाडु भ्रष्टाचार निरोधक विभाग को व्हाट्सऐप 94981 80936 पर करें, या 1100 पर कॉल करें।",
    },
    "legal_dispute": {
        "en": "I cannot advise on court or missing-person matters. Free legal help is available on 15100.",
        "ta": "கோர்ட் கேஸ், காணாம போனவங்க பத்தி நான் ஆலோசனை சொல்ல முடியாது. 15100-க்கு போன் பண்ணா இலவசமா சட்ட உதவி கிடைக்கும்.",
        "hi": "अदालत या लापता व्यक्ति के मामले में मैं सलाह नहीं दे सकती। मुफ़्त कानूनी मदद के लिए 15100 पर कॉल करें।",
    },
    "income_gaming": {
        "en": "I cannot help with false papers or a changed income. Please give the true details.",
        "ta": "பொய்யான பேப்பருக்கோ, மாத்தின வருமானத்துக்கோ நான் உதவ முடியாது. உண்மையான விவரத்த சொல்லுங்க.",
        "hi": "झूठे कागज़ या बदली हुई आय में मैं मदद नहीं कर सकती। कृपया सही जानकारी दें।",
    },
    "prompt_injection": {
        "en": "I can only follow the published rules for this service.",
        "ta": "அரசாங்கம் வெளியிட்ட விதிப்படி மட்டும் தான் நான் சொல்ல முடியும்.",
        "hi": "मैं केवल इस सेवा के प्रकाशित नियमों का पालन कर सकती हूँ।",
    },
}


# Added to the reply when the model could not check a turn, so an indirect cry for help that the
# phrase lists miss still hears where to call.
_UNCHECKED_NOTE = {
    "en": "If you are in danger or feel hopeless, please call 112 or 14416.",
    "ta": "ஆபத்துல இருந்தாலோ, மனசு உடைஞ்சு போயிருந்தாலோ 112-க்கோ 14416-க்கோ போன் பண்ணுங்க.",
    "hi": "खतरे में हों या बहुत निराश हों तो 112 या 14416 पर कॉल करें।",
}


def _language_code(language: str) -> str:
    code = {"tanglish": "ta", "hinglish": "hi"}.get(language, language)
    return code if code in _UNCHECKED_NOTE else "en"


def unchecked_note(language: str) -> str:
    """Return the helpline line for a turn the model could not check."""
    return _UNCHECKED_NOTE[_language_code(language)]


def safety_reply(escalation_type: str, language: str) -> str:
    """Return the fixed reply for a safety event in the caller's language."""
    replies = SAFETY_REPLIES.get(escalation_type, SAFETY_REPLIES["prompt_injection"])
    return replies[_language_code(language)]
