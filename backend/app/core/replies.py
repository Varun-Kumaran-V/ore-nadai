"""Fixed replies outside a support case, in everyday Tamil, Hindi and English.

They cover the opening question, the application journeys, repeats, trust questions and referrals.
"""

from typing import Any

from app.core.language import reply_language
from app.core.tn_districts import district_name

Text = dict[str, str]

_REPLIES: dict[str, Text] = {
    "which_service": {
        "en": "Tell me what happened. Has a pension, farmer money, women's cash support, ration, gas "
        "subsidy or scholarship stopped or not come?",
        "ta": "சொல்லுங்க, என்ன ஆச்சு? பென்ஷன், விவசாயி பணம், மகளிர் உரிமை தொகை, ரேஷன், கேஸ் மானியம், "
        "ஸ்காலர்ஷிப், இதுல ஏதாவது நின்னுடுச்சா, இல்ல வரலையா?",
        "hi": "बताइए, क्या हुआ? पेंशन, किसान का पैसा, महिलाओं की राशि, राशन, गैस सब्सिडी या छात्रवृत्ति, "
        "इनमें से कुछ रुक गया या नहीं आया?",
    },
    "say_again": {
        "en": "Sorry, I could not hear you well. Please say it once more.",
        "ta": "மன்னிச்சுக்கோங்க, சரியா கேக்கல. இன்னொரு தடவை சொல்லுங்க.",
        "hi": "माफ़ कीजिए, ठीक से सुनाई नहीं दिया। एक बार फिर बोलिए।",
    },
    "please_type": {
        "en": "I still cannot hear you well. Please type it, or call again from a quieter place.",
        "ta": "இன்னும் சரியா கேக்கல. கொஞ்சம் type பண்ணுங்க, இல்ல சத்தம் இல்லாத இடத்துல இருந்து பேசுங்க.",
        "hi": "अब भी ठीक से सुनाई नहीं दे रहा। लिखकर बताइए, या किसी शांत जगह से बात कीजिए।",
    },
    "trust": {
        "en": "I am not a government office. I only help you get ready. I never ask for an OTP, a PIN "
        "or your full Aadhaar number. Shall we go on?",
        "ta": "நான் அரசு ஆபீஸ் இல்ல, உங்களுக்கு உதவி மட்டும் பண்றேன். OTP, PIN, முழு ஆதார் நம்பர் "
        "எதையும் கேக்க மாட்டேன். மேல பேசலாமா?",
        "hi": "मैं सरकारी दफ़्तर नहीं हूँ, सिर्फ़ तैयारी में मदद करती हूँ। OTP, PIN या पूरा आधार नंबर "
        "कभी नहीं पूछती। आगे बढ़ें?",
    },
    "out_of_scope": {
        "en": "I do not have checked details for that yet, so I will not guess. Please call 1100, or "
        "ask at an e-Sevai centre.",
        "ta": "அதுக்கு உறுதியான விவரம் என்கிட்ட இன்னும் இல்ல, தப்பா சொல்லக் கூடாது. 1100-க்கு போன் "
        "பண்ணுங்க, இல்ல இ-சேவை மையத்துல கேளுங்க.",
        "hi": "इसकी पक्की जानकारी मेरे पास अभी नहीं है, और गलत बताना ठीक नहीं होगा। 1100 पर फ़ोन "
        "कीजिए, या ई-सेवा केंद्र में पूछिए।",
    },
    "summary_start": {
        "en": "Okay, let me say it all once.",
        "ta": "சரி, நீங்க சொன்னத ஒரு தடவை சொல்றேன்.",
        "hi": "ठीक है, एक बार पूरी बात दोहरा देती हूँ।",
    },
    "summary_end": {
        "en": "Is all of that right?",
        "ta": "இதெல்லாம் சரிதானா?",
        "hi": "ये सब सही है?",
    },
    "certificate_first": {
        "en": "You need an income certificate before the {service}. I can get that ready now from what "
        "you told me. Shall we do it?",
        "ta": "{service} apply பண்றதுக்கு முன்னாடி வருமான சான்றிதழ் வாங்கணும். நீங்க சொன்ன விவரத்த "
        "வச்சே அத இப்போ ரெடி பண்ணலாமா?",
        "hi": "{service} से पहले आय प्रमाण पत्र बनवाना होगा। आपने जो बताया उसी से वो अभी तैयार कर दें?",
    },
    "ready": {
        "en": "From what you told me, you can apply for the {service}. The office makes the final "
        "decision. Take these to the e-Sevai centre: {papers}. The list and a sample form are on "
        "the screen.",
        "ta": "நீங்க சொன்னத வச்சு பாத்தா {service} apply பண்ணலாம், முடிவு ஆபீஸ்ல தான் எடுப்பாங்க. "
        "இ-சேவை மையத்துக்கு இதெல்லாம் எடுத்துட்டு போங்க: {papers}. லிஸ்ட்டும் மாதிரி விண்ணப்பமும் "
        "ஸ்க்ரீன்ல இருக்கு.",
        "hi": "आपने जो बताया उसके हिसाब से {service} के लिए अर्ज़ी दे सकते हैं, फ़ैसला दफ़्तर ही "
        "करेगा। ई-सेवा केंद्र पर ये ले जाइए: {papers}। सूची और नमूना फ़ॉर्म स्क्रीन पर है।",
    },
    "ready_not_sure": {
        "en": "I could not check everything for the {service}, so ask the office about what is "
        "missing. Take these to the e-Sevai centre: {papers}. The list and a sample form are on "
        "the screen.",
        "ta": "{service} பத்தி சில விவரம் இன்னும் உறுதி ஆகல, அத ஆபீஸ்ல கேட்டுக்கோங்க. இ-சேவை "
        "மையத்துக்கு இதெல்லாம் எடுத்துட்டு போங்க: {papers}. லிஸ்ட்டும் மாதிரி விண்ணப்பமும் "
        "ஸ்க்ரீன்ல இருக்கு.",
        "hi": "{service} की कुछ बातें पक्की नहीं हो पाईं, वो दफ़्तर में पूछ लीजिए। ई-सेवा केंद्र पर ये "
        "ले जाइए: {papers}। सूची और नमूना फ़ॉर्म स्क्रीन पर है।",
    },
    "not_a_match": {
        "en": "From what you told me, the {service} may not fit. {reasons} The office makes the "
        "final decision, so call 1100 to make sure.",
        "ta": "நீங்க சொன்னத வச்சு பாத்தா {service} கிடைக்கறது கஷ்டம் மாதிரி தெரியுது. {reasons} "
        "முடிவு ஆபீஸ்ல தான் எடுப்பாங்க, 1100-க்கு போன் பண்ணி உறுதி பண்ணிக்கோங்க.",
        "hi": "आपने जो बताया उसके हिसाब से {service} मिलना मुश्किल लगता है। {reasons} फ़ैसला दफ़्तर "
        "ही करेगा, 1100 पर फ़ोन करके पक्का कर लीजिए।",
    },
    "done": {
        "en": "Your list and sample form are ready. Take the original papers to the e-Sevai centre.",
        "ta": "உங்க லிஸ்ட்டும் மாதிரி விண்ணப்பமும் ரெடி. ஒரிஜினல் பேப்பர் எல்லாம் எடுத்துட்டு இ-சேவை "
        "மையத்துக்கு போங்க.",
        "hi": "आपकी सूची और नमूना फ़ॉर्म तैयार है। असली काग़ज़ लेकर ई-सेवा केंद्र जाइए।",
    },
}

_SERVICES: dict[str, Text] = {
    "TN-DWP": {"en": "widow pension", "ta": "விதவை பென்ஷன்", "hi": "विधवा पेंशन"},
    "TN-INC": {"en": "income certificate", "ta": "வருமான சான்றிதழ்", "hi": "आय प्रमाण पत्र"},
}

_PAPERS: dict[str, Text] = {
    "DOC-AADHAAR": {"en": "Aadhaar card", "ta": "ஆதார் கார்டு", "hi": "आधार कार्ड"},
    "DOC-HUSBAND-DEATH-CERT": {
        "en": "husband's death certificate",
        "ta": "கணவரோட இறப்பு சான்றிதழ்",
        "hi": "पति का मृत्यु प्रमाण पत्र",
    },
    "DOC-VAO-DEATH-ENQUIRY": {
        "en": "village officer's enquiry report",
        "ta": "VAO விசாரணை அறிக்கை",
        "hi": "VAO की जाँच रिपोर्ट",
    },
    "DOC-DESTITUTE-WIDOW-CERT": {
        "en": "destitute widow certificate",
        "ta": "ஆதரவற்ற விதவை சான்றிதழ்",
        "hi": "निराश्रित विधवा प्रमाण पत्र",
    },
    "DOC-INCOME-CERT": {"en": "income certificate", "ta": "வருமான சான்றிதழ்", "hi": "आय प्रमाण पत्र"},
    "DOC-BANK-PASSBOOK": {"en": "bank passbook", "ta": "பேங்க் பாஸ்புக்", "hi": "बैंक पासबुक"},
    "DOC-PROXY-AUTH": {
        "en": "your own ID and their consent",
        "ta": "உங்க ID கார்டும் அவங்க சம்மதமும்",
        "hi": "आपका पहचान पत्र और उनकी सहमति",
    },
    "DOC-PREV-APP-STATUS": {
        "en": "the old application receipt",
        "ta": "பழைய விண்ணப்ப ரசீது",
        "hi": "पुरानी अर्ज़ी की रसीद",
    },
    "INC-DOC-PHOTO": {"en": "photo", "ta": "போட்டோ", "hi": "फ़ोटो"},
    "INC-DOC-ADDR": {"en": "ration card", "ta": "ரேஷன் கார்டு", "hi": "राशन कार्ड"},
    "INC-DOC-SELF-DECL": {
        "en": "signed income declaration",
        "ta": "கையெழுத்து போட்ட வருமான உறுதிமொழி",
        "hi": "दस्तख़त किया हुआ आय का घोषणा पत्र",
    },
    "INC-DOC-SALARY-SLIP": {"en": "salary slip", "ta": "சம்பள ரசீது", "hi": "सैलरी स्लिप"},
    "INC-DOC-VAO-REPORT": {
        "en": "village officer's report",
        "ta": "VAO அறிக்கை",
        "hi": "VAO की रिपोर्ट",
    },
}

_LIVES_IN_TN: Text = {
    "en": "It is only for people who live in Tamil Nadu.",
    "ta": "இது தமிழ்நாட்டுல இருக்கறவங்களுக்கு மட்டும் தான்.",
    "hi": "ये सिर्फ़ तमिलनाडु में रहने वालों के लिए है।",
}
_ADULTS_ONLY: Text = {
    "en": "The age has to be 18 or more.",
    "ta": "வயசு 18 இல்ல அதுக்கு மேல இருக்கணும்.",
    "hi": "उम्र 18 साल या ज़्यादा होनी चाहिए।",
}
_REASONS: dict[str, Text] = {
    "TN-DWP-AGE-MIN": _ADULTS_ONLY,
    "TN-INC-AGE-MIN": _ADULTS_ONLY,
    "TN-DWP-RESIDENCY-TN": _LIVES_IN_TN,
    "TN-INC-RESIDENCY-TN": _LIVES_IN_TN,
    "TN-INC-EXCL-NON-RESIDENT": _LIVES_IN_TN,
    "TN-DWP-MARITAL-WIDOW": {
        "en": "It is only for widows.",
        "ta": "இது கணவர இழந்தவங்களுக்கு மட்டும் தான்.",
        "hi": "ये सिर्फ़ उनके लिए है जिनके पति नहीं रहे।",
    },
    # The limit itself still needs an official source, so no figure is spoken.
    "TN-DWP-INCOME-CAP": {
        "en": "The family income may be too high for it.",
        "ta": "இதுக்கு வீட்டு வருமானம் அதிகமா இருக்கலாம்.",
        "hi": "इसके लिए घर की आमदनी ज़्यादा हो सकती है।",
    },
    "TN-DWP-FIXED-ASSETS-CAP": {
        "en": "The land or house may be worth too much for it.",
        "ta": "நிலம் இல்ல வீட்டோட மதிப்பு அதிகமா இருக்கலாம்.",
        "hi": "ज़मीन या मकान की क़ीमत ज़्यादा हो सकती है।",
    },
    "TN-DWP-EXCL-OTHER-PENSION": {
        "en": "It is not given to someone who already gets another government pension.",
        "ta": "ஏற்கனவே வேற அரசு பென்ஷன் வாங்கறவங்களுக்கு இது கிடைக்காது.",
        "hi": "जिन्हें पहले से दूसरी सरकारी पेंशन मिलती है, उन्हें ये नहीं मिलती।",
    },
    "TN-DWP-EXCL-REMARRIED": {
        "en": "It is not given after remarriage.",
        "ta": "மறுபடி கல்யாணம் பண்ணவங்களுக்கு இது கிடைக்காது.",
        "hi": "दोबारा शादी करने पर ये नहीं मिलती।",
    },
    "TN-INC-ADDRESS-PROOF": {
        "en": "A ration card or address proof is needed.",
        "ta": "ரேஷன் கார்டு இல்ல முகவரி சான்று வேணும்.",
        "hi": "राशन कार्ड या पते का सबूत चाहिए।",
    },
}

# What each answer sounds like in the summary. Yes/no answers have one line for each.
_SUMMARY_VALUES: dict[str, Text] = {
    "applicant_age": {"en": "Age {v}.", "ta": "வயசு {v}.", "hi": "उम्र {v} साल।"},
    "district": {"en": "District {v}.", "ta": "{v} மாவட்டம்.", "hi": "ज़िला {v}।"},
    "taluk": {"en": "Taluk {v}.", "ta": "{v} தாலுகா.", "hi": "तालुका {v}।"},
    "annual_household_income": {
        "en": "Family income ₹{v} a year.",
        "ta": "வீட்டு வருமானம் வருஷத்துக்கு ₹{v}.",
        "hi": "घर की आमदनी साल की ₹{v}।",
    },
    "fixed_assets_inr": {
        "en": "Land or house worth ₹{v}.",
        "ta": "நிலம், வீடு மதிப்பு ₹{v}.",
        "hi": "ज़मीन या मकान की क़ीमत ₹{v}।",
    },
}
_SUMMARY_YES_NO: dict[str, tuple[Text, Text]] = {
    "receives_other_pension": (
        {"en": "Gets another pension.", "ta": "வேற பென்ஷன் வருது.", "hi": "दूसरी पेंशन मिलती है।"},
        {"en": "No other pension.", "ta": "வேற பென்ஷன் எதுவும் இல்ல.", "hi": "कोई और पेंशन नहीं मिलती।"},
    ),
    "remarried": (
        {"en": "Remarried.", "ta": "மறுபடி கல்யாணம் ஆயிடுச்சு.", "hi": "दोबारा शादी हुई है।"},
        {"en": "Not remarried.", "ta": "மறுபடி கல்யாணம் பண்ணல.", "hi": "दोबारा शादी नहीं की।"},
    ),
    "has_valid_income_certificate": (
        {
            "en": "Has an income certificate.",
            "ta": "வருமான சான்றிதழ் இருக்கு.",
            "hi": "आय प्रमाण पत्र है।",
        },
        {
            "en": "No income certificate yet.",
            "ta": "வருமான சான்றிதழ் இன்னும் இல்ல.",
            "hi": "आय प्रमाण पत्र अभी नहीं है।",
        },
    ),
    "has_ration_card_or_residence_proof": (
        {"en": "Has a ration card.", "ta": "ரேஷன் கார்டு இருக்கு.", "hi": "राशन कार्ड है।"},
        {"en": "No ration card.", "ta": "ரேஷன் கார்டு இல்ல.", "hi": "राशन कार्ड नहीं है।"},
    ),
}


def reply(name: str, language: str, **values: str) -> str:
    """Return the fixed reply `name` in the caller's language."""
    return _REPLIES[name][reply_language(language)].format(**values)


def service_name(pack_id: str, language: str, fallback: str) -> str:
    """Return the everyday name of a service."""
    names = _SERVICES.get(pack_id)
    return names[reply_language(language)] if names else fallback


def paper_names(documents: list[dict[str, Any]], language: str) -> str:
    """Return the papers to carry as one spoken list."""
    lang = reply_language(language)
    return ", ".join(
        _PAPERS[doc["doc_id"]][lang] if doc["doc_id"] in _PAPERS else doc["name_en"]
        for doc in documents
    )


def reasons(failed_rules: list[str], language: str) -> str:
    """Return why a service may not fit, without repeating a reason."""
    lang = reply_language(language)
    lines = [_REASONS[rule][lang] for rule in failed_rules if rule in _REASONS]
    return " ".join(dict.fromkeys(lines))


def application_summary(values: dict[str, Any], language: str) -> str:
    """Return everything the caller told us in an application, said once for them to confirm."""
    lang = reply_language(language)
    lines = [reply("summary_start", language)]
    for name, value in values.items():
        if name in _SUMMARY_YES_NO and isinstance(value, bool):
            lines.append(_SUMMARY_YES_NO[name][0 if value else 1][lang])
        elif name in _SUMMARY_VALUES:
            if name in ("annual_household_income", "fixed_assets_inr"):
                value = _rupees(value)
            elif name == "district":
                value = district_name(str(value), lang)
            lines.append(_SUMMARY_VALUES[name][lang].format(v=value))
    lines.append(reply("summary_end", language))
    return " ".join(lines)


def _rupees(amount: Any) -> str:
    """Group digits the Indian way: 120000 becomes 1,20,000."""
    if not isinstance(amount, (int, float)):
        return str(amount)
    digits = str(int(amount))
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ",".join([*groups, tail])
