import pytest

from app.text_te import number_to_words, split_for_speech, split_sentences, to_spoken


@pytest.mark.parametrize("n, words", [
    (0, "సున్నా"), (21, "ఇరవై ఒకటి"), (75, "డెబ్బై ఐదు"), (100, "వంద"), (101, "నూట ఒకటి"),
    (250, "రెండు వందల యాభై"), (1000, "వెయ్యి"), (1500, "వెయ్యి ఐదు వందలు"), (2027, "రెండు వేల ఇరవై ఏడు"),
    (85000, "ఎనభై ఐదు వేలు"), (150000, "లక్ష యాభై వేలు"), (250000, "రెండు లక్షల యాభై వేలు"), (10000000, "కోటి"),
])
def test_numbers(n, words):
    assert number_to_words(n) == words


@pytest.mark.parametrize("text, spoken", [
    ("ఫీజు ₹85,000.", "ఫీజు ఎనభై ఐదు వేల రూపాయలు."),
    ("ఫీజు రూ. 500 రూపాయలు", "ఫీజు ఐదు వందల రూపాయలు"),
    ("ఫీజు 85,000 రూపాయలు", "ఫీజు ఎనభై ఐదు వేల రూపాయలు"),
    ("హాజరు 75% ఉండాలి", "హాజరు డెబ్బై ఐదు శాతం ఉండాలి"),
    ("ఉదయం 9:30 గంటలకు", "ఉదయం తొమ్మిది గంటల ముప్పై నిమిషాలకు"),
    ("ఉదయం 9:00 గంటలకు", "ఉదయం తొమ్మిది గంటలకు"),
    ("15-07-2027 లోపు", "జూలై పదిహేను, రెండు వేల ఇరవై ఏడు లోపు"),
    ("CSE లో 8.5", "సీ ఎస్ ఈ లో ఎనిమిది పాయింట్ ఐదు"),
    ("ఫోన్ 9876543210", "ఫోన్ తొమ్మిది ఎనిమిది ఏడు ఆరు ఐదు నాలుగు మూడు రెండు ఒకటి సున్నా"),
])
def test_spoken_form(text, spoken):
    assert to_spoken(text) == spoken


def test_sentences_keep_decimals_and_titles():
    assert split_sentences("సగటు 8.5 ఉండాలి. B. Tech కోర్సు ఉంది. సరే!") == [
        "సగటు 8.5 ఉండాలి.", "B. Tech కోర్సు ఉంది.", "సరే!"]


def test_long_sentences_are_cut_for_speech():
    pieces = split_for_speech("విద్యార్థులు సమయానికి రావాలి, " * 30)
    assert len(pieces) > 1 and max(map(len, pieces)) <= 221


def test_phone_numbers_and_addresses_are_not_read_as_ranges():
    spoken = to_spoken("ఫోన్ 040-23261407. చిరునామా 3-5-1026, హైదరాబాద్ - 500029.")
    assert "జూలై ముప్పై ఒకటి" in to_spoken("31-07-2026న ప్రకటించారు")
    assert "మే" not in spoken and "నుండి" not in spoken and "కోట్ల" not in spoken and "లక్షల" not in spoken
