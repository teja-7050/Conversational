"""Telugu text helpers: Unicode cleanup, sentence splitting and spoken-form normalisation for TTS."""
import re
import unicodedata

TELUGU = re.compile(r"[\u0C00-\u0C7F]")
_TE_DIGITS = str.maketrans("౦౧౨౩౪౫౬౭౮౯", "0123456789")


def clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_TE_DIGITS)
    text = text.replace("\u00a0", " ").replace("\u00ad", "").replace("\ufeff", "")
    # Some PDFs detach or repeat a vowel sign or anusvara; neither is ever valid Telugu.
    text = re.sub(r"[ \t]+(?=[\u0C00-\u0C03\u0C3E-\u0C4D])", "", text)
    text = re.sub(r"([\u0C00-\u0C03\u0C3E-\u0C4C])\1+", r"\1", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def telugu_share(text: str) -> float:
    """Share of letters that are Telugu (0 to 1)."""
    telugu = len(TELUGU.findall(text))
    latin = len(re.findall(r"[A-Za-z]", text))
    return telugu / (telugu + latin) if telugu + latin else 0.0


def split_sentences(text: str) -> list[str]:
    # A full stop between digits (8.5) or after a single letter/short title (B.Tech, Dr.) is not an end.
    parts = re.split(r"(?<=[.!?।])(?<!\b[A-Za-z]\.)(?<!\bDr\.)(?<!\bNo\.)(?<!\bRs\.)\s+|\n+", text)
    return [p.strip() for p in parts if p and p.strip()]


# ---------------------------------------------------------------- numbers

_UNITS = ("సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పదకొండు పన్నెండు పదమూడు "
          "పద్నాలుగు పదిహేను పదహారు పదిహేడు పద్దెనిమిది పంతొమ్మిది").split()
_TENS = "_ _ ఇరవై ముప్పై నలభై యాభై అరవై డెబ్బై ఎనభై తొంభై".split()
# value, exactly one, one + remainder, plural, plural + remainder
_SCALES = [
    (10_000_000, "కోటి", "కోటి", "కోట్లు", "కోట్ల"),
    (100_000, "లక్ష", "లక్ష", "లక్షలు", "లక్షల"),
    (1000, "వెయ్యి", "వెయ్యి", "వేలు", "వేల"),
    (100, "వంద", "నూట", "వందలు", "వందల"),
]


def number_to_words(n: int) -> str:
    if n < 20:
        return _UNITS[n]
    if n < 100:
        tens, rest = divmod(n, 10)
        return _TENS[tens] + (f" {_UNITS[rest]}" if rest else "")
    for value, one, one_more, many, many_more in _SCALES:
        if n >= value:
            count, rest = divmod(n, value)
            if count == 1:
                return f"{one_more} {number_to_words(rest)}" if rest else one
            head = number_to_words(count)
            return f"{head} {many_more} {number_to_words(rest)}" if rest else f"{head} {many}"
    raise ValueError(n)


def _before_noun(words: str) -> str:
    """Form used before a noun: 'ఐదు వేలు' becomes 'ఐదు వేల' (రూపాయలు)."""
    for _, _, _, many, many_more in _SCALES:
        if words.endswith(many):
            return words[: -len(many)] + many_more
    return words


_MONTHS = "జనవరి ఫిబ్రవరి మార్చి ఏప్రిల్ మే జూన్ జూలై ఆగస్టు సెప్టెంబర్ అక్టోబర్ నవంబర్ డిసెంబర్".split()
_LETTERS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                    "ఏ బీ సీ డీ ఈ ఎఫ్ జీ హెచ్ ఐ జే కే ఎల్ ఎమ్ ఎన్ ఓ పీ క్యూ ఆర్ ఎస్ టీ యూ వీ డబ్ల్యూ ఎక్స్ వై జెడ్".split()))
_NUM = r"\d[\d,]*(?:\.\d+)?"


def _say_number(raw: str) -> str:
    raw = raw.replace(",", "")
    whole, _, fraction = raw.partition(".")
    if len(whole) >= 10 or (len(whole) > 1 and whole.startswith("0")):
        return " ".join(_UNITS[int(d)] for d in whole)  # phone numbers and codes
    words = number_to_words(int(whole))
    return f"{words} పాయింట్ {' '.join(_UNITS[int(d)] for d in fraction)}" if fraction else words


def _say_digits(m: re.Match) -> str:
    return " ".join(_UNITS[int(d)] for d in m[0] if d.isdigit())


def _say_date(m: re.Match) -> str:
    day, month, year = int(m[1]), int(m[2]), int(m[3])
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return m[0]
    return f"{_MONTHS[month - 1]} {number_to_words(day)}, {number_to_words(year)}"


def _say_time(m: re.Match) -> str:
    hour, minute = number_to_words(int(m[1])), int(m[2])
    follows_hour_word = bool(m[3])
    if not minute:
        return f"{hour} గంటల" if follows_hour_word else f"{hour} గంటలు"
    minutes = number_to_words(minute)
    return f"{hour} గంటల {minutes} {'నిమిషాల' if follows_hour_word else 'నిమిషాలు'}"


def to_spoken(text: str) -> str:
    """Expand numerals, money, dates, times, symbols and acronyms into words a Telugu voice can read."""
    text = clean(text)
    text = re.sub(r"\[\d+\]", "", text)               # citation markers
    text = re.sub(r"[*_#`•]", "", text)
    text = re.sub(r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.]((?:19|20)\d\d)(?!\d)", _say_date, text)
    text = re.sub(r"\b0\d{2,4}-\d{6,8}\b|(?<=- )\d{6}\b", _say_digits, text)        # phone numbers, PIN codes
    text = re.sub(r"\b(\d{1,3})-(\d{1,3})-(\d{1,5})\b", r"\1, \2, \3", text)     # Hyderabad door numbers
    text = re.sub(r"\b(\d{1,2}):(\d{2})(?=(\s*గంటల)?)", _say_time, text)
    text = re.sub(r"(నిమిషాల|గంటల)\s*గంటల", r"\1", text)
    text = re.sub(rf"(?:₹|\bRs\.?|రూ\.)\s*({_NUM})(?:/-)?(\s*రూపాయల?ు?)?",
                  lambda m: f"{_before_noun(_say_number(m[1]))} {(m[2] or 'రూపాయలు').strip()}", text)
    text = re.sub(rf"({_NUM})\s*%", lambda m: f"{_say_number(m[1])} శాతం", text)
    text = re.sub(r"(?<=\d)\s*[-–]\s*(?=\d)", " నుండి ", text)
    text = re.sub(rf"({_NUM})(?=\s+[\u0C00-\u0C7F])", lambda m: _before_noun(_say_number(m[1])), text)
    text = re.sub(_NUM, lambda m: _say_number(m[0].rstrip(",")) + ("," if m[0].endswith(",") else ""), text)
    text = re.sub(r"\b[A-Z]{2,6}\b", lambda m: " ".join(_LETTERS[c] for c in m[0]), text)
    text = text.replace("B.Tech", "బీటెక్").replace("&", " మరియు ").replace("/", " ")
    return re.sub(r"\s+", " ", text).strip()


def split_for_speech(text: str, limit: int = 220) -> list[str]:
    """Sentence-sized pieces, so playback can start early and no piece exceeds the TTS length limit."""
    pieces = []
    for sentence in split_sentences(text):
        while len(sentence) > limit:
            cut = max(sentence.rfind(mark, 40, limit) for mark in ",;")
            if cut <= 0:
                cut = sentence.rfind(" ", 40, limit)
            if cut <= 0:
                break
            pieces.append(sentence[:cut + 1].strip())
            sentence = sentence[cut + 1:].strip()
        pieces.append(sentence)
    return [p for p in pieces if re.search(r"\w", p)]
