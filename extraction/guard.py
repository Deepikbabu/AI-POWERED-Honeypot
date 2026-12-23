"""Last line of defence for CLAUDE.md hard rule 7 (no secrets in output).

Stage A redacts secret values where it builds text, and Stage C scrubs the model's answer, but those are
separate places. This guard looks at the FINISHED result, whichever stage produced each piece of text, and
removes any secret value it still finds:

  * an identifier whose value IS a secret (a card number reported as an account, say) is dropped;
  * a secret value inside any evidence quote, claim or summary is replaced by [REDACTED].

It never keeps a secret. If it removes anything, `dropped["secret_in_output"]` says how many times, so a
bug upstream shows up in the numbers instead of staying quiet. Digits are compared after folding Tamil
digits to ASCII, and a number may be written with spaces or dashes between its digits.
"""
from __future__ import annotations

import re

from contracts.extraction import ExtractionResult
from extraction.rules import SecretSpan
from extraction.validators import fold_digits

REDACTED = "[REDACTED]"
_MIN_DIGITS_EVERYWHERE = 4      # shorter numbers (a 3-digit CVV) are only scrubbed from text of the same message


def _patterns(secrets: list[SecretSpan], messages: dict[int, dict]) -> list[tuple[re.Pattern, int, int, str]]:
    """(pattern, message index, digit count, digits) for every secret value, built from the original messages."""
    out = []
    seen = set()
    for s in secrets:
        value = fold_digits(messages[s.index]["text"][s.start:s.end])
        digits = re.sub(r"\D", "", value)
        if digits and re.fullmatch(r"[\d \-.]+", value.strip()):
            if len(digits) < 3:
                continue
            pat = r"(?<!\d)" + r"[ \-.]?".join(digits) + r"(?!\d)"
        else:
            v = value.strip()
            if len(v) < 3:
                continue
            pat, digits = re.escape(v), ""
        key = (pat, s.index)
        if key not in seen:
            seen.add(key)
            out.append((re.compile(pat), s.index, len(digits), digits))
        if len(digits) >= 8 and re.fullmatch(r"[\d \-.]+", value.strip()):
            for g in {digits[-4:], *(g for g in re.split(r"\D+", value) if len(g) == 4)}:
                gk = (r"(?<!\d)" + g + r"(?!\d)", s.index)
                if gk not in seen:
                    seen.add(gk)
                    out.append((re.compile(gk[0]), s.index, 3, g))   # ndig 3 = only scrubbed in text of the same message
    return out


def _secret_numbers(secrets: list[SecretSpan], messages: dict[int, dict]) -> dict[int, set[str]]:
    """Per message: the digit strings of its secrets, the 4-digit groups of long ones (an Aadhaar or card number written
    "1234 5678 9012") and their last four digits. A number equal to any of these is a piece of a secret, not money."""
    out: dict[int, set[str]] = {}
    for s in secrets:
        raw = fold_digits(messages[s.index]["text"][s.start:s.end])
        digits = re.sub(r"\D", "", raw)
        if len(digits) < 3:
            continue
        bucket = out.setdefault(s.index, set())
        bucket.add(digits)
        if len(digits) >= 8:
            bucket.add(digits[-4:])
            bucket.update(g for g in re.split(r"\D+", raw) if len(g) == 4)
    return out


def _scrub(text: str | None, pats, index: int | None) -> tuple[str | None, int]:
    if not text:
        return text, 0
    folded = fold_digits(text)
    spans = []
    for pat, sidx, ndig, _ in pats:
        if ndig and ndig < _MIN_DIGITS_EVERYWHERE and index is not None and index != sidx:
            continue                     # a 3-digit value elsewhere is far more likely an unrelated number
        if ndig and ndig < _MIN_DIGITS_EVERYWHERE and index is None:
            continue
        spans += [m.span() for m in pat.finditer(folded)]
    if not spans:
        return text, 0
    spans.sort()
    merged = [list(spans[0])]
    for a, b in spans[1:]:
        if a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out, pos = [], 0
    for a, b in merged:
        out += [text[pos:a], REDACTED]
        pos = b
    out.append(text[pos:])
    return "".join(out), len(merged)


def guard_secrets(result: ExtractionResult, conv: dict, secrets: list[SecretSpan]) -> ExtractionResult:
    """Return the result with every remaining secret value removed. The input is not changed."""
    msgs = {m["index"]: m for m in conv["messages"]}
    pats = _patterns(secrets, msgs)
    if not pats:
        return result
    res = result.model_copy(deep=True)
    removed = 0

    keep = []
    for i in res.identifiers:
        digits = re.sub(r"\D", "", fold_digits(f"{i.raw} {i.normalized or ''}"))
        is_secret = False
        for pat, _sidx, ndig, sdigits in pats:
            # the whole value equals the secret, or (for long numbers such as a card) contains it
            if (ndig >= _MIN_DIGITS_EVERYWHERE and i.type != "amount"
                    and (digits == sdigits or (ndig >= 12 and sdigits in digits))):
                is_secret = True
            elif not ndig and (pat.search(i.raw) or (i.normalized and pat.search(str(i.normalized)))):
                is_secret = True
        if is_secret:
            removed += 1
            continue
        i.evidence, n = _scrub(i.evidence, pats, i.index)
        removed += n
        keep.append(i)
    res.identifiers = keep

    # an amount (or the outcome's amount) that is really a secret or a piece of one: drop it
    numbers = _secret_numbers(secrets, msgs)
    keep = []
    for i in res.identifiers:
        if i.type == "amount" and re.sub(r"\D", "", str(i.normalized)) in numbers.get(i.index, ()):
            removed += 1
            continue
        keep.append(i)
    res.identifiers = keep
    o = res.outcome
    if o.amount_inr is not None:
        digits = str(o.amount_inr)
        if any(digits in numbers.get(ix, ()) for ix in (o.index, o.amount_index) if ix is not None):
            o.amount_inr = None
            o.amount_evidence = None
            o.amount_message_id = o.amount_index = None
            o.conflict = (o.conflict + " " if o.conflict else "") + "The amount was part of a secret value and was removed."
            removed += 1

    for c in res.claims:
        c.evidence, n1 = _scrub(c.evidence, pats, c.index)
        c.value, n2 = _scrub(c.value, pats, c.index)
        removed += n1 + n2
    for t in res.tactics:
        t.evidence, n = _scrub(t.evidence, pats, t.index)
        removed += n
    if res.outcome.evidence:
        res.outcome.evidence, n = _scrub(res.outcome.evidence, pats, res.outcome.index)
        removed += n
    if res.summary:
        res.summary.text, n = _scrub(res.summary.text, pats, None)
        removed += n
    res.corrections = [(_scrub(c, pats, None)[0] or c) for c in res.corrections]

    if removed:
        res.dropped["secret_in_output"] = res.dropped.get("secret_in_output", 0) + removed
        res.corrections.append(f"A secret value was found in the finished result and removed ({removed} place(s)).")
    return res
