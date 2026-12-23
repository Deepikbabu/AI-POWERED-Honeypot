"""Tamil number words -> integers, for rupee amounts such as ஐம்பதாயிரம் (50,000) or
நாற்பத்தொன்பதாயிரத்து ஐநூறு (49,500).

The words are BUILT from their parts instead of being listed one by one: the numbers 1-99 (a tens stem joined to
a unit; a vowel-first unit fuses onto the stem: நாற்பத் + த + ொன்பது -> நாற்பத்தொன்பது), the hundreds, and the
multipliers (ஆயிரம் thousand, லட்சம் lakh, கோடி crore) either as a separate word or fused on the end of a number
(ஐம்பது -> ஐம்பதாயிரம்).

`parse_amounts(text)` returns (start, end, value) for each run of number words that is clearly money: the run
must hold a thousand/lakh/crore multiplier with an explicit number in front of it, or sit next to a rupee word.
"நூறு பேர்" (a hundred people) or a lone "ஆயிரம்" is therefore not an amount. Anything the table does not know is
not read; the module never guesses a value.
"""
from __future__ import annotations

import re

_VIRAMA = "\u0bcd"
_SIGN_U = "\u0bc1"          # ு  the vowel sign that ends ஐம்பது, பத்து, ஆறு ...

ONES = {1: "ஒன்று", 2: "இரண்டு", 3: "மூன்று", 4: "நான்கு", 5: "ஐந்து", 6: "ஆறு", 7: "ஏழு", 8: "எட்டு", 9: "ஒன்பது"}
# spoken / shortened spellings
ONES_ALT = {1: ("ஒரு", "ஓர்", "ஒண்ணு", "ஒன்னு"), 2: ("இரு", "ரெண்டு"), 3: ("மூணு",), 4: ("நாலு",), 5: ("அஞ்சு",),
            9: ("ஒம்பது",)}
TEENS = {10: "பத்து", 11: "பதினொன்று", 12: "பன்னிரண்டு", 13: "பதிமூன்று", 14: "பதினான்கு", 15: "பதினைந்து",
         16: "பதினாறு", 17: "பதினேழு", 18: "பதினெட்டு", 19: "பத்தொன்பது"}
# the tens: the word, and its stem (the word without the final vowel, ending in a virama) that other words attach to
TENS = {20: ("இருபது", "இருபத்"), 30: ("முப்பது", "முப்பத்"), 40: ("நாற்பது", "நாற்பத்"), 50: ("ஐம்பது", "ஐம்பத்"),
        60: ("அறுபது", "அறுபத்"), 70: ("எழுபது", "எழுபத்"), 80: ("எண்பது", "எண்பத்"), 90: ("தொண்ணூறு", "தொண்ணூற்")}
# a vowel-first unit attaches to the stem as a vowel sign on a repeated consonant: நாற்பத் + த + ொன்பது
FUSED = {1: "ொன்று", 2: "ிரண்டு", 5: "ைந்து", 6: "ாறு", 7: "ேழு", 8: "ெட்டு", 9: "ொன்பது"}
HUNDREDS = {100: ("நூறு",), 200: ("இருநூறு",), 300: ("முன்னூறு",), 400: ("நானூறு",), 500: ("ஐநூறு", "ஐந்நூறு"),
            600: ("அறுநூறு",), 700: ("எழுநூறு",), 800: ("எண்ணூறு",), 900: ("தொள்ளாயிரம்",)}
MULTS = {"ஆயிரம்": 1_000, "ஆயிரத்து": 1_000, "லட்சம்": 100_000, "லட்சத்து": 100_000, "இலட்சம்": 100_000,
         "இலட்சத்து": 100_000, "கோடி": 10_000_000, "கோடியே": 10_000_000}
CURRENCY = {"ரூபாய்", "ரூபாயை", "ரூ", "ரூபாய்க்கு"}
# one-and-a-half, two-and-a-half ... and half / quarter: only meaningful in front of a thousand/lakh/crore word
HALVES = {"ஒன்றரை": 1.5, "இரண்டரை": 2.5, "மூன்றரை": 3.5, "நான்கரை": 4.5, "ஐந்தரை": 5.5, "ஆறரை": 6.5, "ஏழரை": 7.5,
          "எட்டரை": 8.5, "ஒன்பதரை": 9.5, "பத்தரை": 10.5, "அரை": 0.5, "கால்": 0.25}
# a word for people / things / units right after the number means a count, not money ("ஐம்பது ஆயிரம் பேர்")
COUNT_NOUN_PREFIXES = ("பேர்", "நபர்", "மக்கள்", "ஆட்கள்", "மாணவ", "வீரர்", "பயணி", "ஊழியர்", "வாக்கு", "ஆண்டு", "வருட",
                       "நாட்", "கிலோ", "கிமீ", "பக்கங்", "வீடுகள்", "பேரை", "பேருக்கு")
# Units whose number word changes shape in front of ஆயிரம்: மூன்று -> மூவாயிரம் (3,000), ஐந்து -> ஐயாயிரம் (5,000),
# ஒன்று -> ஓராயிரம் (1,000), நான்கு -> நாலாயிரம் (4,000), பதின்மூன்று -> பதின்மூவாயிரம் (13,000). The stem already holds the
# joining vowel sign, so the word ends in "யிரம்" / "யிரத்து".
IRREGULAR_THOUSAND_STEMS = {"ஓரா": 1, "ஒரா": 1, "மூவா": 3, "ஐயா": 5, "நாலா": 4, "பதின்மூவா": 13, "பதிமூவா": 13}
_THOUSAND_TAILS = ("ாயிரம்", "ாயிரத்து")      # fused onto a number whose final ு is dropped: ஐம்பது -> ஐம்பதாயிரம்


def _tables() -> tuple[dict[str, int], dict[str, int]]:
    small: dict[str, int] = {}
    for v, w in ONES.items():
        small[w] = v
        for a in ONES_ALT.get(v, ()):
            small[a] = v
    for v, w in TEENS.items():
        small[w] = v
    for v, (w, stem) in TENS.items():
        small[w] = v
        small[stem + "து"] = v                  # இருபத்து: the form that stands before a separate unit word
        small[stem + "தி"] = v
        for u, f in FUSED.items():
            small[stem + stem[-2] + f] = v + u  # நாற்பத்தொன்பது
    for v, words in HUNDREDS.items():
        for w in words:
            small[w] = v
    fused: dict[str, int] = {}                  # a number word + ாயிரம் / ாயிரத்து  ->  value * 1000
    for w, v in small.items():
        if w.endswith(_SIGN_U) and v < 100:
            for tail in _THOUSAND_TAILS:
                fused[w[:-1] + tail] = v * 1000
    for v, (w, stem) in TENS.items():
        for tail in _THOUSAND_TAILS:
            fused[stem[:-1] + tail] = v * 1000  # ஐம்பத + ாயிரம்
    for stem, v in IRREGULAR_THOUSAND_STEMS.items():
        for tail in ("யிரம்", "யிரத்து"):
            fused[stem + tail] = v * 1000       # மூவாயிரம், ஐயாயிரம் ...
    return small, fused


SMALL, FUSED_THOUSANDS = _tables()
_TOKEN = re.compile(r"[\u0B80-\u0BFF]+")


def _classify(tok: str):
    """('small', v) | ('fused', v*1000) | ('mult', m, tok) | ('currency', 0) | None"""
    if tok in SMALL:
        return "small", SMALL[tok]
    if tok in FUSED_THOUSANDS:
        return "fused", FUSED_THOUSANDS[tok]
    if tok in MULTS:
        return "mult", MULTS[tok]
    if tok in CURRENCY:
        return "currency", 0
    if tok in HALVES:
        return "frac", HALVES[tok]
    return None


def parse_amounts(text: str) -> list[tuple[int, int, int]]:
    """(start, end, value) for each run of Tamil number words that is clearly a rupee amount."""
    toks = [(m.start(), m.end(), m.group(0)) for m in _TOKEN.finditer(text)]
    out: list[tuple[int, int, int]] = []
    i = 0
    while i < len(toks):
        j, run = i, []
        while j < len(toks) and _classify(toks[j][2]) and (j == i or len(text[toks[j - 1][1]:toks[j][0]]) <= 2
                                                           and text[toks[j - 1][1]:toks[j][0]].strip(" \t") == ""):
            run.append((_classify(toks[j][2]), toks[j][2]))
            j += 1
        if run:
            core = [(c, t) for c, t in run if c[0] != "currency"]
            has_currency = len(core) != len(run)
            total = cur = 0
            pending = None                                      # a half form waiting for its multiplier word
            ok, explicit_big = True, False
            for n, ((kind, v), tok) in enumerate(core):
                if kind == "small":
                    cur += v
                elif kind == "frac":
                    if pending is not None or cur:
                        ok = False
                        break
                    pending = v
                elif kind == "fused":
                    if cur and cur < 100 and cur % 10 == 0 and v <= 9000:
                        total += cur * 1000 + v                 # எழுபத்து + ஐந்தாயிரம் = 70 thousand + 5 thousand
                        cur = 0
                    else:
                        total += v
                    explicit_big = True
                else:                                           # a multiplier word
                    if pending is not None:
                        total += int(round(pending * v))
                        pending = None
                        explicit_big = True
                        continue
                    if cur == 0 and total == 0:
                        # "ஆயிரத்து ஐநூறு" (a thousand and five hundred) is fine; a lone "ஆயிரம்" or "லட்சம்" is not
                        # a value, unless a rupee word comes with it ("ஆயிரம் ரூபாய்")
                        if not (tok.endswith("த்து") and n + 1 < len(core)) and not has_currency:
                            ok = False
                            break
                    total += (cur or 1) * v
                    cur = 0
                    explicit_big = True
            value = total + cur
            nxt = text[toks[j][0]:toks[j][1]] if j < len(toks) and text[toks[j - 1][1]:toks[j][0]].strip(" \t") == "" else ""
            counted = nxt.startswith(COUNT_NOUN_PREFIXES) and not has_currency
            if ok and pending is None and not counted and value >= 100 and (explicit_big or has_currency):
                out.append((toks[i][0], toks[j - 1][1], value))
        i = max(j, i + 1)
    return out
