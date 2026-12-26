"""Tamil Nadu's 38 districts, with word stems that match how callers say them."""

import re

# English name: (Tamil name, Hindi name, stems to look for)
DISTRICTS: dict[str, tuple[str, str, str]] = {
    "Ariyalur": ("அரியலூர்", "अरियलूर", "அரியலூர|अरियलूर|ariyalur"),
    "Chengalpattu": ("செங்கல்பட்டு", "चेंगलपट्टू", "செங்கல்பட்|चेंगलप|chengalpat"),
    "Chennai": ("சென்னை", "चेन्नई", "சென்னை|மெட்ராஸ்|चेन्नई|मद्रास|chennai|madras"),
    "Coimbatore": ("கோயம்புத்தூர்", "कोयंबटूर", "கோயம்புத்தூர|கோவை|कोयंबटूर|कोयम्बटूर|coimbatore|kovai"),
    "Cuddalore": ("கடலூர்", "कडलूर", "கடலூர|कडलूर|कुड्डालोर|cuddalore|kadalur"),
    "Dharmapuri": ("தர்மபுரி", "धर्मपुरी", "தர்மபுரி|தருமபுரி|धर्मपुरी|dharmapuri"),
    "Dindigul": ("திண்டுக்கல்", "डिंडीगुल", "திண்டுக்கல|डिंडीगुल|dindigul"),
    "Erode": ("ஈரோடு", "इरोड", "ஈரோடு|ஈரோட்|इरोड|erode"),
    "Kallakurichi": ("கள்ளக்குறிச்சி", "कल्लाकुरिची", "கள்ளக்குறிச்சி|कल्लाकुरि|kallakurichi"),
    "Kancheepuram": ("காஞ்சிபுரம்", "कांचीपुरम", "காஞ்சி|कांचीपुरम|kanch?[ei]+puram"),
    "Kanniyakumari": ("கன்னியாகுமரி", "कन्याकुमारी", "கன்னியாகுமரி|நாகர்கோவில|कन्याकुमारी|kanniya?kumari|kanyakumari"),
    "Karur": ("கரூர்", "करूर", "கரூர|करूर|karur"),
    "Krishnagiri": ("கிருஷ்ணகிரி", "कृष्णागिरी", "கிருஷ்ணகிரி|कृष्णागिरी|कृष्णगिरि|krishnagiri"),
    "Madurai": ("மதுரை", "मदुरै", "மதுரை|मदुरै|मदुराई|madurai"),
    "Mayiladuthurai": ("மயிலாடுதுறை", "मयिलादुथुराई", "மயிலாடுதுறை|मयिलादु|mayiladuthurai"),
    "Nagapattinam": ("நாகப்பட்டினம்", "नागपट्टिनम", "நாகப்பட்டின|நாகை|नागपट्टिनम|nagapattinam"),
    "Namakkal": ("நாமக்கல்", "नामक्कल", "நாமக்கல|नामक्कल|namakkal"),
    "Nilgiris": ("நீலகிரி", "नीलगिरी", "நீலகிரி|ஊட்டி|नीलगिरी|ऊटी|nilgiri|ooty"),
    "Perambalur": ("பெரம்பலூர்", "पेरम्बलूर", "பெரம்பலூர|पेरम्बलूर|perambalur"),
    "Pudukkottai": ("புதுக்கோட்டை", "पुदुक्कोट्टई", "புதுக்கோட்டை|पुदुक्कोट|pudukkottai|pudukottai"),
    "Ramanathapuram": ("ராமநாதபுரம்", "रामनाथपुरम", "ராமநாதபுர|ராம்நாடு|रामनाथपुरम|ramanathapuram|ramnad"),
    "Ranipet": ("ராணிப்பேட்டை", "रानीपेट", "ராணிப்பேட்டை|रानीपेट|ranipet"),
    "Salem": ("சேலம்", "सेलम", "சேலம்|சேலத்|सेलम|salem"),
    "Sivaganga": ("சிவகங்கை", "शिवगंगा", "சிவகங்கை|शिवगंगा|sivagangai?"),
    "Tenkasi": ("தென்காசி", "तेनकासी", "தென்காசி|तेनकासी|tenkasi"),
    "Thanjavur": ("தஞ்சாவூர்", "तंजावुर", "தஞ்சாவூர|தஞ்சை|तंजावुर|तंजौर|thanjavur|tanjore"),
    "Theni": ("தேனி", "तेनी", "தேனி|तेनी|theni"),
    "Thoothukudi": ("தூத்துக்குடி", "तूतुकुड़ी", "தூத்துக்குடி|तूतुकुड़ी|तूतीकोरिन|thoothukudi|tuticorin"),
    "Tiruchirappalli": ("திருச்சி", "तिरुचि", "திருச்சி|तिरुचि|त्रिची|tiruchi|trichy"),
    "Tirunelveli": ("திருநெல்வேலி", "तिरुनेलवेली", "திருநெல்வேலி|நெல்லை|तिरुनेलवेली|tirunelveli|nellai"),
    "Tirupathur": ("திருப்பத்தூர்", "तिरुपत्तूर", "திருப்பத்தூர|तिरुपत्तूर|tirupat+h?ur"),
    "Tiruppur": ("திருப்பூர்", "तिरुप्पूर", "திருப்பூர|तिरुप्पूर|तिरुपुर|tirupp?ur"),
    "Tiruvallur": ("திருவள்ளூர்", "तिरुवल्लूर", "திருவள்ளூர|तिरुवल्लूर|th?iruvallur"),
    "Tiruvannamalai": ("திருவண்ணாமலை", "तिरुवन्नामलाई", "திருவண்ணாமலை|तिरुवन्नामल|tiruvannamalai"),
    "Tiruvarur": ("திருவாரூர்", "तिरुवारूर", "திருவாரூர|तिरुवारूर|tiruvarur"),
    "Vellore": ("வேலூர்", "वेल्लोर", "வேலூர|वेल्लोर|vellore"),
    "Viluppuram": ("விழுப்புரம்", "विलुप्पुरम", "விழுப்புர|विलुप्पुरम|विल्लुपुरम|vil+up+uram"),
    "Virudhunagar": ("விருதுநகர்", "विरुधुनगर", "விருதுநகர|विरुधुनगर|virudhunagar"),
}
_PATTERNS = {name: re.compile(rf"(?i)(?<!\w)(?:{stems})") for name, (_, _, stems) in DISTRICTS.items()}


def find_district(utterance: str) -> str | None:
    """Return the English name of the first district named in `utterance`."""
    hits = [(m.start(), name) for name, p in _PATTERNS.items() if (m := p.search(utterance))]
    return min(hits)[1] if hits else None


def district_name(name: str, lang: str) -> str:
    """Return the district's name in 'ta', 'hi' or 'en'. An unknown name comes back unchanged."""
    entry = DISTRICTS.get(name)
    if entry is None or lang == "en":
        return name
    return entry[0] if lang == "ta" else entry[1]
