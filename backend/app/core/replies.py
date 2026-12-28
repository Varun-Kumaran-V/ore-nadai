"""Fixed replies outside a support case, in everyday Tamil, Hindi and English.

They cover the opening question, repeats, trust questions and requests we cannot answer.
"""

from app.core.language import reply_language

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
}


def reply(name: str, language: str) -> str:
    """Return the fixed reply `name` in the caller's language."""
    return _REPLIES[name][reply_language(language)]
