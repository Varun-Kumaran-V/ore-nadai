"""Work out which language to answer in from what the caller just said.

Callers never pick a language. Tamil or Hindi script decides it at once. Romanised speech is
matched against everyday Tamil and Hindi words. A short reply with no clear sign, such as "yes",
"old age pension" or a number, keeps the language the call is already in.
"""

import re

DEFAULT_LANGUAGE = "tanglish"

_TAMIL_SCRIPT = re.compile(r"[\u0B80-\u0BFF]")
_HINDI_SCRIPT = re.compile(r"[\u0900-\u097F]")
_LATIN_WORD = re.compile(r"[a-z']+")

_TAMIL_WORDS = frozenset(
    "aama aamaa aamam amma ammaavuku ammavukku ammaku appa appavukku paatti patti thaatha enakku "
    "enaku naan naanga neenga unga ungaluku enga avanga avangaluku enna epdi eppadi enga eppo yen "
    "evlo evvalavu illa illai ille illanga iruku irukku irukken irukkanga varala varalai varudhu "
    "varuthu vandhudhu vaanga pannanum pannanu panniten panren pannunga panna pannala aagala aachu "
    "aagiduchu aayiduchu ninnu ninnuduchu ninnuchu mudiyala mudiyum mudiyathu maasam masam maasama "
    "varusham onnu rendu moonu naalu anju aaru ezhu ettu poojiyam panam kaasu venum vendam sollunga solunga theriyala theriyum "
    "theriyathu puriyala sari seri kairegai mudhiyor vidhavai pona vaaram innum thaan dhaan romba "
    "konjam vanakkam nandri".split()
)
_HINDI_WORDS = frozenset(
    "hai hain nahi nahin nai mera meri mere mujhe mujhko hum humko aap aapka kya kaise kaha kahan "
    "kab kitna kitne kyun karna karo karwana chahiye maa maaji pitaji papa dadi dada ka ki ke ko se "
    "mein paisa paise band ho gaya gayi raha rahi haan haanji ji theek mahine mahina saal hua hui "
    "aaya aayi aati mila mili budhapa vidhwa viklang batao bataiye namaste dhanyavaad abhi unka "
    "unki uska uski wala wali ek teen paanch panch chhe saat aath nau shunya".split()
)
_ENGLISH_WORDS = frozenset(
    "the is are was my your her his she he they we i it its has have had not what how why when "
    "where which to for and of in on at do does did can cannot could please need want get got "
    "come stopped someone they're i'm don't didn't hasn't can't".split()
)


def detect_language(utterance: str, current: str = DEFAULT_LANGUAGE) -> str:
    """Return 'tanglish', 'hinglish' or 'en' for this turn.

    'tanglish' and 'hinglish' mean everyday spoken Tamil and Hindi, with the English words
    people normally use.
    """
    tamil = len(_TAMIL_SCRIPT.findall(utterance))
    hindi = len(_HINDI_SCRIPT.findall(utterance))
    if tamil or hindi:
        return "tanglish" if tamil >= hindi else "hinglish"

    words = _LATIN_WORD.findall(utterance.lower())
    tamil = sum(word in _TAMIL_WORDS for word in words)
    hindi = sum(word in _HINDI_WORDS for word in words)
    if tamil != hindi:
        return "tanglish" if tamil > hindi else "hinglish"
    if tamil == 0 and len(words) >= 3 and any(word in _ENGLISH_WORDS for word in words):
        return "en"
    return current


def reply_language(language: str) -> str:
    """Map any language code to the three languages the fixed replies are written in."""
    if language in ("ta", "tanglish"):
        return "ta"
    if language in ("hi", "hinglish"):
        return "hi"
    return "en"
