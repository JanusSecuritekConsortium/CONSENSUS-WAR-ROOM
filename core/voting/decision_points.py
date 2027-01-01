"""What an approval settles and what is still the owner's to decide (owner, 4 Dec 2026).

In a demo vote the verdict was APPROVE, but the voters disagreed on whether late reminders should stop at 5% or at
10%. The verdict showed one APPROVE and a list of each voter's conditions, so it was not clear what had been agreed.
ARBITER now separates three things, without inventing a consensus:

- settled: a condition every approving voter set, in the same terms (the same numbers);
- for the owner to decide: a condition only some approving voters set, or one they set with different numbers;
- suggestions: optional ideas a voter offered (SUGGESTIONS), which no vote depends on.

Conditions are matched by their key words (core.voting.relevance); two conditions about the same thing with different
numbers are shown side by side, never merged. Only an APPROVE verdict has decision points: a denial has nothing to
carry out, and NO_CONSENSUS, CAUTION and ESCALATE already list their next steps (core.voting.follow_up).

10.20.0 (review proposals 39, 44 and 47, owner's yes of 7 Dec): a group where only some wordings say "not", "never",
"without", "disable", "stop"... is never settled ("Store customer emails" against "Do not store customer emails");
numbers are compared in their order ("5% and 10%" against "10% and 5%"); a settled condition worded differently by
the voters shows each wording, so a detail only one voter wrote ("annually") is not hidden; and a list cut for the
phone, MCP or the screen says how many items were left out.

10.20.4 (review of 8 Dec): the comparison a condition sets is compared too. "Keep refund rate < 5%" and "Keep refund
rate > 5%" have the same key words, number and wording, and were shown as one settled condition; "below 5%" and
"above 5%" were settled too. Signs and their words ("below", "more than", "por debajo"...) now count, in order.

10.34.2 (report of 16 Dec 2026): units of temperature, weight, length, volume and speed count too. "Keep the room at
20°C" and "Keep the room at 20°F", or "5 kg" and "5 lb", were listed as settled agreement, because only time, data
size and money were known units. Metric amounts are compared in one base unit ("1 kg" and "1000 g" agree); other
systems are never converted, so "1 lb" and "0.45 kg" are shown as differing, the cautious side.

10.35.0 (proposals 74 and 77 of the 15 Dec review, owner 16 Dec 2026: "proceed with proposals 74 to 77"): a currency
sign written before the amount counts ("$100" and "€100" differ; before, both read as a bare 100), and a number
whose comma or point is followed by exactly three digits ("1,500", "1.500") is compared as written: it may be a
thousands separator or a decimal one, so it agrees only with the same number written the same way. Before, "1,500
seconds" and "1.5 seconds" agreed.

10.49.0 (owner 26 Dec 2026: "Yes, take it over" and "Yes, include them"): a condition with several amounts is settled
only when the words around each amount agree (118, begun by Noos/Codex); ".5%" is 0.5% (113); "$5 million" and
"$5 billion" differ (81); "Mb" (megabits) is not "MB" (82); "before" and "after" (89), "and" and "or" (95), and "if"
and "unless" (114) differ; "disability" and "stopwatch" no longer count as a "not" (92).

10.49.1 (Codex's deep review, 27 Dec 2026): opposite actions differ. "Turn on audit logging" and "Turn off audit
logging", or "allow" and "block", have the same key words and no "not", and were listed as settled. What a "not"
applies to counts too: "Do not store emails but log access" and "Store emails but do not log access" have one each.
The list of opposites is short on purpose and cannot be complete; the settled line shows each voter's wording.

10.49.4 (night vote of 28 Dec 2026): a limit written as a maths code ("$\\le$ 5") is read and shown as its sign ("≤ 5").
Before, the code was no comparison, so "$\\le$ 5" and "$\\ge$ 5" could be listed as settled.

10.49.6 (night vote of 30 Dec 2026): a condition goes with the one it shares most key words with, whatever the voters'
order, and words that only ask for something ("confirm", "ensure") are no subject. Before, "confirm" and "update" were
enough to pair a condition about staff time with one about security updates.
"""
from __future__ import annotations

import re
from fractions import Fraction
from typing import Dict, List

from core.models import FinalVerdict, TribunalResult, VoteValue
from core.public_text import public_text
from core.voting.relevance import key_words

MAX_POINTS = 8         # of each kind on the phone and in MCP results, so a long list never buries the verdict
MAX_KEPT = 40          # of each kind in the saved record (the saved report and the cable list them all)
MAX_POINT_CHARS = 220  # of each condition or suggestion shown
# Words that turn a condition around (proposal 39). The forms of "disable" and "stop" are listed one by one
# (proposal 92): as prefixes they also caught "disability" and "stopwatch".
# 10.20.2: "non" ("non-binding" splits into "non" and "binding") and "neither".
NEGATIONS = {"not", "no", "never", "without", "nor", "neither", "non", "cannot", "nunca", "sin", "jamas", "jamás",
             "disable", "disables", "disabled", "disabling", "disablement", "stop", "stops", "stopped", "stopping",
             "unless", "salvo", "excepto"}  # the last three: proposal 114, "Deploy if" against "Deploy unless"
_NEGATION_PHRASES = re.compile(r"\b(?:except if|a menos que)\b", re.I)
# Words of time (proposal 89): "approval before deployment" and "approval after deployment" have the same key words.
TIMING_WORDS = {
    "before": "before", "prior to": "before", "antes de": "before", "antes del": "before", "antes que": "before",
    "after": "after", "following": "after", "después de": "after", "despues de": "after", "después del": "after",
    "despues del": "after", "tras": "after", "until": "until", "till": "until", "hasta": "until",
}
_TIMING = re.compile(r"(?<!\bthe )\b(?:" + "|".join(sorted(TIMING_WORDS, key=len, reverse=True)) + r")\b", re.I)
# Joining words (proposal 95): "backup and encryption" and "backup or encryption" ask for different things.
JOINING_WORDS = {"and": "and", "both": "and", "y": "and", "or": "or", "either": "or", "o": "or", "u": "or"}
_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
# Opposite actions (10.49.1), English and Spanish: when one voter's condition has only the first side of a pair and
# another's only the second, they differ. A wording with neither side, or both, says nothing about the pair.
_SWITCH = r"\b(?:turn|switch|power|leave|keep)(?:s|ed|ing|es)?\b(?:\W+\w+){0,5}?\W+"
_OPPOSITES = tuple((re.compile(first, re.I), re.compile(second, re.I)) for first, second in (
    (_SWITCH + r"on\b|\b(?:enabl|activat|encend|enciend|habilit)\w*|\bactiv(?:a|ar|e|en)\b",
     _SWITCH + r"off\b|\b(?:deactivat|desactiv|apag|deshabilit|inhabilit)\w*"),
    (r"\b(?:allow|permit)\w*", r"\b(?:disallow|block|prohibit|forbid|ban|bans|banned|prevent|bloque|proh[ií]b)\w*"),
    (r"\b(?:increas|rais|expand|aument|ampl[ií])\w*", r"\b(?:decreas|reduc|lower|shrink|disminu)\w*"),
    (r"\b(?:includ|inclu[iy])\w*", r"\b(?:exclud|omit|exclu[iy])\w*"),
    (r"\b(?:add|adds|added|adding|keep|keeps|keeping|retain\w*|preserv\w*|a[ñn]ad\w*|conserv\w*)\b",
     r"\b(?:remov|delet|eras|discard|purg|elimin|borr)\w*"),
    (r"\b(?:open|opens|opened|opening|abr(?:ir|e|a|en))\b", r"\b(?:close|closes|closed|closing|cerrar|cierr\w*)\b"),
    (r"\b(?:public|publicly|p[uú]blic[oa]s?)\b", r"\b(?:private|privately|privad[oa]s?)\b"),
    (r"\b(?:internal|internally|intern[oa]s?)\b", r"\b(?:external|externally|extern[oa]s?)\b"),
    (r"\b(?:manual|manually|manualmente)\b", r"\b(?:automat|autom[aá]t)\w*"),
    (r"\b(?:mandatory|obligatori[oa]s?)\b", r"\b(?:optional|optionally|opcional(?:es)?)\b"),
    (r"\b(?:minimum|m[ií]nimo)\b", r"\b(?:maximum|m[aá]ximo)\b"),
))
# A minus sign directly before the digits belongs to the number (Codex review 2026-12-15): "-5 degrees" and
# "5 degrees" were read alike and could be listed as settled. Only when nothing word-like stands before the sign,
# so the range "5-10" stays two plain numbers. "\u2212" (the typographic minus) is read as "-" in _numbers.
_SIGN = r"(?:(?<![\w.,])[-\u2212])?"
NUMBER = re.compile(_SIGN + r"\d+(?:[.,]\d+)?\s*%?")
# Numbers written as words (10.16.0): "after three missed payments" and "after five missed payments" have the same
# key words, and with only digits compared they counted as the same condition, an invented agreement. "One", "un"
# and "una" are left out: they are mostly articles or pronouns.
NUMBER_WORDS = {
    "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12", "fifteen": "15", "twenty": "20", "thirty": "30", "forty": "40",
    "fifty": "50", "hundred": "100", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7",
    "ocho": "8", "nueve": "9", "diez": "10", "once": "11", "doce": "12", "quince": "15", "veinte": "20",
    "treinta": "30", "cincuenta": "50", "cien": "100",
    # 1 Jan 2027 review: without these, "eighteen days" and "nineteen days" held no number and were "Settled".
    "thirteen": "13", "fourteen": "14", "sixteen": "16", "seventeen": "17", "eighteen": "18", "nineteen": "19",
    "sixty": "60", "seventy": "70", "eighty": "80", "ninety": "90",
    "trece": "13", "catorce": "14", "dieciséis": "16", "dieciseis": "16", "diecisiete": "17", "dieciocho": "18",
    "diecinueve": "19", "veintiuno": "21", "veintiuna": "21", "veintiún": "21", "veintiun": "21", "veintidós": "22",
    "veintidos": "22", "veintitrés": "23", "veintitres": "23", "veinticuatro": "24", "veinticinco": "25",
    "veintiséis": "26", "veintiseis": "26", "veintisiete": "27", "veintiocho": "28", "veintinueve": "29",
    "cuarenta": "40", "sesenta": "60", "setenta": "70", "ochenta": "80", "noventa": "90",
}
_NUMBER_WORD = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")\b", re.I)
# "Twenty-five" and "twenty five" are one number, 25 (Codex review 2026-12-12): before, "\b" matched before the
# hyphen and "twenty-five days" was read as 20, the same as "twenty days", so the two could be listed as settled.
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_UNITS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
_COMPOUND_NUMBER = re.compile(r"\b(" + "|".join(_TENS) + r")[- ](" + "|".join(_UNITS) + r")\b", re.I)
# The comparison a condition sets (10.20.4). Words map to the sign they mean; the list is kept short, English and
# Spanish like NEGATIONS. A stray "over" or "under" can only make voters differ, the cautious side.
# "At least" and "at most" include the limit (10.23.3): "at least 5%" and "above 5%" differ at exactly 5%.
COMPARISON_WORDS = {
    "less than": "<", "fewer than": "<", "fewer": "<", "at most": "<=", "below": "<", "under": "<",
    "more than": ">", "at least": ">=", "above": ">", "over": ">",
    "menos de": "<", "por debajo": "<", "más de": ">", "por encima": ">", "al menos": ">=",
}
COMPARISON_SIGNS = {"<=": "<=", ">=": ">=", "≤": "<=", "≥": ">=", "<": "<", ">": ">", "=": "="}
_COMPARISON = re.compile(
    "|".join(re.escape(sign) for sign in COMPARISON_SIGNS)
    + r"|\b(?:" + "|".join(re.escape(word) for word in sorted(COMPARISON_WORDS, key=len, reverse=True)) + r")\b",
    re.I)
_PERCENT_WORD = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:percent|per cent|por ciento)\b", re.I)
# Units compared after a number (proposal 64), English and Spanish like NEGATIONS.
UNIT_WORDS = {
    "second": {"s", "sec", "secs", "second", "seconds", "segundo", "segundos"},
    "minute": {"min", "mins", "minute", "minutes", "minuto", "minutos"},
    "hour": {"h", "hr", "hrs", "hour", "hours", "hora", "horas"},
    "day": {"d", "day", "days", "dia", "dias", "día", "días"},
    "week": {"wk", "wks", "week", "weeks", "semana", "semanas"},
    "month": {"mo", "month", "months", "mes", "meses"},
    "year": {"y", "yr", "yrs", "year", "years", "ano", "anos", "año", "años"},
    "kb": {"kb"}, "mb": {"mb"}, "gb": {"gb"}, "tb": {"tb"},
    "euro": {"eur", "euro", "euros", "€"}, "dollar": {"usd", "dollar", "dollars", "$"},
    # 10.34.2 (report of 16 Dec 2026): temperature, weight, length, volume, speed and three more currencies.
    "pound_sterling": {"gbp", "£", "sterling"}, "yen": {"jpy", "yen", "¥"}, "yuan": {"cny", "rmb", "yuan", "renminbi"},
    "celsius": {"°c", "c", "celsius", "centigrade", "centígrado", "centígrados", "centigrado", "centigrados"},
    "fahrenheit": {"°f", "f", "fahrenheit"},
    "kelvin": {"°k", "kelvin", "kelvins"},
    "degree": {"°", "degree", "degrees", "grado", "grados"},  # a scale word after it decides, see _units
    "mg": {"mg", "milligram", "milligrams", "miligramo", "miligramos"},
    "gram": {"g", "gr", "gram", "grams", "gramme", "grammes", "gramo", "gramos"},
    "kg": {"kg", "kgs", "kilo", "kilos", "kilogram", "kilograms", "kilogramme", "kilogrammes", "kilogramo",
           "kilogramos"},
    "tonne": {"t", "tonne", "tonnes", "tonelada", "toneladas"},
    "ton": {"ton", "tons"},
    "pound": {"lb", "lbs", "pound", "pounds", "libra", "libras"},
    "ounce": {"oz", "ounce", "ounces", "onza", "onzas"},
    "mm": {"mm", "millimetre", "millimetres", "millimeter", "millimeters", "milímetro", "milímetros", "milimetro",
           "milimetros"},
    "cm": {"cm", "centimetre", "centimetres", "centimeter", "centimeters", "centímetro", "centímetros", "centimetro",
           "centimetros"},
    "metre": {"m", "metre", "metres", "meter", "meters", "metro", "metros"},
    "km": {"km", "kms", "kilometre", "kilometres", "kilometer", "kilometers", "kilómetro", "kilómetros", "kilometro",
           "kilometros"},
    "inch": {"inch", "inches", "pulgada", "pulgadas"},
    "foot": {"ft", "foot", "feet"},
    "yard": {"yd", "yds", "yard", "yards", "yarda", "yardas"},
    "mile": {"mi", "mile", "miles", "milla", "millas"},
    "ml": {"ml", "millilitre", "millilitres", "milliliter", "milliliters", "mililitro", "mililitros"},
    "litre": {"l", "litre", "litres", "liter", "liters", "litro", "litros"},
    "gallon": {"gal", "gallon", "gallons", "galon", "galón", "galones"},
    "kmh": {"kph", "kmh"}, "mph": {"mph"},
    "count": {"time", "times", "retry", "retries", "attempt", "attempts"},
}
_SCALES = ("celsius", "fahrenheit", "kelvin")
# After the number: a unit word, a degree sign with its scale ("20°C", "20 º F"), or a symbol; then the next word,
# read only after "degrees" ("20 degrees Celsius"). The degree sign alone is a unit too, so "20°" and "20°C" differ.
_NUMBER_AND_UNIT = re.compile(
    _SIGN + r"\d+(?:[.,]\d+)?\s*%?"
    r"(?:[\s-]*([°º]\s?(?:[CcFfKk]|[Cc]elsius|[Ff]ahrenheit|[Kk]elvin)(?![^\W\d_])|[^\W\d_]+|[€$£¥°º]))?"
    r"(?:\s+([^\W\d_]+))?")


_BARE_POINT = re.compile(r"(?<![\w.,])([-\u2212]?)\.(?=\d)")
# A minus sign before a currency sign (29 Dec review): "-$5" is read as "$-5", so it never agrees with "$5". The range
# "$5-$10" keeps two positive amounts, as "5-10" does.
_SIGN_BEFORE_CURRENCY = re.compile(r"(?<![\w.,])([-\u2212])([€$£¥])\s?(?=\d)")


def _with_digits(text: str) -> str:
    """Number words as digits and "percent" as %, so "thirty days" and "30 days" read alike; ".5" as "0.5", so it is
    never read as 5 (proposal 113); and "-$5" as "$-5", so its minus sign counts. For comparing only, never shown."""
    text = _BARE_POINT.sub(r"\g<1>0.", text)
    text = _COMPOUND_NUMBER.sub(
        lambda match: str(_TENS[match.group(1).lower()] + _UNITS[match.group(2).lower()]), text)
    text = _NUMBER_WORD.sub(lambda match: NUMBER_WORDS[match.group(1).lower()], text)
    text = _PERCENT_WORD.sub(lambda match: match.group(1) + "%", text)
    return _SIGN_BEFORE_CURRENCY.sub(r"\2\1", text)


# Proposal 77 of the 15 Dec review: a comma or point followed by exactly three digits may group thousands ("1,500"
# in English, "1.500" in Spanish) or be a decimal point ("1,500" in Spanish). Such a number is kept as written.
_GROUPED = re.compile(r"-?\d+[.,]\d{3}%?")


def _numbers(text: str) -> tuple:
    """The numbers a condition sets, in their order: digits or number words, with "percent" read as %.
    In order (proposal 47): "refunds below 5% and complaints below 10%" and "refunds below 10% and complaints below
    5%" set different terms. Every number is kept, repeats too (10.20.2): "pause 5 seconds, cool down 2 seconds"
    and "pause 2 seconds, cool down 5 seconds" after "retry 2 times" set different terms.
    A decimal comma reads as a point ("1,5" is 1.5), except before exactly three digits (proposal 77): "1,500" stays
    as written, so it never agrees with "1.5" or "1500" by a guess at what the comma means."""
    values = []
    for value in NUMBER.findall(_with_digits(text)):
        value = value.replace(" ", "").replace("\u2212", "-")
        values.append(value if _GROUPED.fullmatch(value) else value.replace(",", "."))
    return tuple(values)


# Keep powers and the entire compound unit; an unsupported unit is compared literally,
# never silently reduced to a bare number (follow-up to the 16 Dec review).
_UNIT_SUFFIX = re.compile(
    r"(?:[²³]|\^[+-]?\d+)?(?:\s*(?:/|[·*]|\bper\b)\s*[^\s,;()]+)*", re.I)


def _literal_unit(word: str) -> str:
    return _unit_of(word) or "literal:" + word.lower().replace("º", "°").replace(" ", "")


# 10.35.4 (owner 16 Dec 2026: "Fix it here"): a small joining word after a number is never its unit, so
# "5% of late bookings" and "five percent of late bookings" agree again, as approved in 10.16.0, instead of
# "of" counting as an unsupported unit that makes every wording differ. Real unknown units stay literal.
_NOT_UNITS = frozenset({
    "a", "an", "the", "of", "for", "at", "to", "in", "on", "into", "onto", "by", "from", "with", "without",
    "within", "over", "under", "above", "below", "before", "after", "during", "until", "since", "than",
    "between", "across", "through", "via", "and", "or", "nor", "but", "then", "if", "when", "while", "unless",
    "as", "is", "are", "be", "was", "were", "will", "should", "must", "can", "may", "each", "every", "more",
    "less", "fewer", "most", "least", "only", "not", "no"})


def _units(text: str) -> tuple:
    """Complete units in numeric order. Unknown words and compound units stay distinct.

    Exact conversions are limited to the supported simple units. Counts have an explicit
    synonym group (times/retries); other unknown words are never assumed equivalent.
    """
    units = []
    text = _with_digits(text)
    for match in _NUMBER_AND_UNIT.finditer(text):
        word = match.group(1)
        if word and word.lower() in _NOT_UNITS:
            word, end = None, match.start(1)  # "5% of ...": no unit (10.35.4)
        else:
            end = match.end(1) if word else match.end()
        unit = _literal_unit(word) if word else ""
        if unit == "degree":
            scale = match.group(2)
            if scale and _unit_of(scale) in _SCALES:
                unit, end = _unit_of(scale), match.end(2)
            elif scale and scale.lower() not in _NOT_UNITS:
                unit, end = "degree:" + _literal_unit(scale), match.end(2)
        if word and word.lower() == "per" and NUMBER.match(text, match.start()).group().rstrip().endswith("%"):
            unit, end = "", match.start(1)  # "5% per hour": per belongs to the compound unit.
        # Preserve proposal 74's prefix currencies, including rates such as $5/hour.
        before = _CURRENCY_BEFORE.search(text, max(0, match.start() - 2), match.start())
        if before:
            currency = _unit_of(before.group(1))
            if not word or word.lower() == "per":
                unit, end = currency, NUMBER.match(text, match.start()).end()
            else:  # "$5 million": the word stays part of the unit (proposal 81), so "$5 billion" differs
                named = _unit_of(word) or word.lower()
                unit, end = currency if named == currency else f"{currency}:{named}", match.end(1)
        suffix = _UNIT_SUFFIX.match(text, end).group()
        if suffix:
            suffix = re.sub(r"\bper\b", "/", suffix, flags=re.I)
            suffix = re.sub(r"[^\W\d_]+", lambda part: _literal_unit(part.group()), suffix)
            unit = "compound:" + unit + re.sub(r"\s+", "", suffix)
        units.append(unit)
    return tuple(units)


# Megabits, not megabytes (proposal 82): an unsupported unit, so "5 Mb/s" never agrees with "5 MB/s".
_BIT_UNITS = frozenset({"Kb", "Mb", "Gb", "Tb"})
_CURRENCY_BEFORE = re.compile(r"([€$£¥])\s?$")


def _unit_of(word) -> str:
    """The known unit a word or symbol names, or "" (10.34.2: "º C" and "°c" read as Celsius)."""
    if word in _BIT_UNITS:
        return ""
    word = (word or "").lower().replace("º", "°").replace(" ", "")
    return next((unit for unit, words in UNIT_WORDS.items() if word in words), "")


# Proposal 70 of the 13 Dec review (Gemini's outside-the-box look; owner 14 Dec 2026: "proceed with the proposals"):
# amounts of time and data size are compared in one base unit, so "1 month" and "30 days" or "1 day" and "24 hours"
# agree. Only exact equivalents: weeks to seconds, a year is 12 months, and days count as months only as whole
# multiples of 30 up to 330 days, or of 365 days for years. "360 days" and "1 year", or "4 weeks" and "1 month",
# still differ: when unsure, the voters are shown as differing, the cautious side. Money is never converted.
_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400, "week": 604800}
_BYTES = {"kb": 1024, "mb": 1024 ** 2, "gb": 1024 ** 3, "tb": 1024 ** 4}
# 10.34.2: metric weight, length and volume in one base unit, exactly, like time: "1 kg" and "1000 g" agree.
_METRIC = {"mg": ("mass", Fraction(1, 1000)), "gram": ("mass", 1), "kg": ("mass", 1000), "tonne": ("mass", 10 ** 6),
           "mm": ("length", Fraction(1, 1000)), "cm": ("length", Fraction(1, 100)), "metre": ("length", 1),
           "km": ("length", 1000), "ml": ("volume", Fraction(1, 1000)), "litre": ("volume", 1)}


def _amount(number: str, unit: str) -> str:
    """One amount in its base unit, written exactly (review of 14 Dec 2026): computed with fractions, not floats
    written to 6 digits, so "1 GB" and "1.000001 GB" or "1000001 seconds" and "1000002 seconds" stay different."""
    if _GROUPED.fullmatch(number):  # "1,500" or "1.500": compared as written (proposal 77)
        return f"{number}{unit}"
    try:
        value = Fraction(number.rstrip("%"))
    except (ValueError, ZeroDivisionError):
        return f"{number}{unit}"
    if unit in _BYTES:
        return f"size:{value * _BYTES[unit]}"
    if unit in _METRIC:
        kind, factor = _METRIC[unit]
        return f"{kind}:{value * factor}"
    if unit in ("month", "year"):
        return f"months:{value * (12 if unit == 'year' else 1)}"
    if unit in _SECONDS:
        seconds = value * _SECONDS[unit]
        days = seconds / 86400
        if days > 0 and days.denominator == 1:
            if days % 365 == 0:
                return f"months:{days / 365 * 12}"
            if days % 30 == 0 and days <= 330:
                return f"months:{days / 30}"
        return f"time:{seconds}"
    return f"{number}{unit}"


def _amounts(text: str) -> tuple:
    """Each number of a condition with its unit, in order, time and data size in one base unit (proposal 70)."""
    numbers, units = _numbers(text), _units(text)
    if len(numbers) != len(units):  # cannot pair them up: compare numbers and units as written, as before
        return numbers + units
    return tuple(_amount(number, unit) if not number.endswith("%") else number + unit
                 for number, unit in zip(numbers, units))


def _comparisons(text: str) -> tuple:
    """The comparison terms a condition sets, in their order, as signs: "< 5%" and "below 5%" give ("<",),
    "> 5%" and "above 5%" give (">",) (10.20.4)."""
    terms = []
    for match in _COMPARISON.findall(text):
        term = " ".join(match.lower().split())
        terms.append(COMPARISON_SIGNS.get(term) or COMPARISON_WORDS[term])
    return tuple(terms)


def _negations(text: str) -> int:
    """How many words in a condition turn it around (proposal 39). A count, not yes or no (10.20.2): "Do not
    disable audit logging" (two) and "Disable audit logging" (one) ask for opposite things."""
    return (sum(1 for word in _WORD.findall(text.lower().replace("’", "'"))
                if word in NEGATIONS or word.endswith("n't"))
            + len(_NEGATION_PHRASES.findall(text)))


def _opposite_actions(first: str, second: str) -> bool:
    """One condition asks for one side of a pair of opposites and the other for the other side (10.49.1)."""
    for one, other in _OPPOSITES:
        sides = [(bool(one.search(text)), bool(other.search(text))) for text in (first, second)]
        if sides in ([(True, False), (False, True)], [(False, True), (True, False)]):
            return True
        # Both sides in both texts, but swapped: "allow retrieval but block deletion" against "block retrieval but
        # allow deletion" (27 Dec 2026 review). What each side applies to is compared clause by clause.
        (one_first, other_first), (one_second, other_second) = (
            _applied_to(text, one, other) for text in (first, second))
        if ((one_first - one_second) & (other_second - other_first)
                or (one_second - one_first) & (other_first - other_second)):
            return True
    return False


def _applied_to(text: str, one: re.Pattern, other: re.Pattern) -> tuple[set, set]:
    """The key words of the clauses that hold only the first side of a pair of opposites, and only the second."""
    sides: tuple[set, set] = (set(), set())
    for clause in _CLAUSE.split(text):
        has_one, has_other = bool(one.search(clause)), bool(other.search(clause))
        if has_one != has_other:
            sides[0 if has_one else 1].update(key_words(clause))
    return sides


_UNLESS = re.compile(r"\b(?:unless|salvo|excepto|except if|a menos que)\b", re.I)
# Where the reach of a "not" ends: punctuation or a joining word.
_CLAUSE = re.compile(r"[,;:.()]|\b(?:and|but|or|then|y|pero|o)\b", re.I)


def _negated(text: str) -> tuple:
    """(what each "not" applies to, every word within its reach, the words of the rest), as key words (10.49.1)."""
    heads, reached, rest = set(), set(), set()
    for clause in _CLAUSE.split(text.replace("’", "'")):
        negated = head = False
        for word in _WORD.findall(clause):
            if word.lower() in NEGATIONS or word.lower().endswith("n't"):
                negated, head = True, False
                continue
            keys = key_words(word)
            if not negated:
                rest |= keys
            elif keys:
                heads |= set() if head else keys
                reached |= keys
                head = True
    return heads, reached, rest - reached


def _negate_different_things(first: str, second: str) -> bool:
    """What one condition says "not" to, the other one asks for. "Unless" turns the whole condition around, so
    "Deploy unless the audit fails" and "Do not deploy if the audit fails" still agree: those are not compared here."""
    if any(_UNLESS.search(text) for text in (first, second)):
        return False
    one, other = _negated(first), _negated(second)
    return bool(one[0] & other[2] or other[0] & one[2])


def _opposed(texts: List[str]) -> bool:
    """Any two of these conditions ask for opposite things, though their key words agree."""
    return any(_opposite_actions(first, second) or _negate_different_things(first, second)
               for index, first in enumerate(texts) for second in texts[index + 1:])


def _timing(text: str) -> tuple:
    """The words of time in a condition, in order: "prior to" reads as "before" (proposal 89)."""
    return tuple(TIMING_WORDS[" ".join(word.lower().split())] for word in _TIMING.findall(" ".join(text.split())))


def _joins(text: str) -> tuple:
    """The "and" and "or" words of a condition, in order, repeats once: "either A or B" reads as "A or B"
    (proposal 95)."""
    words = [JOINING_WORDS[word] for word in _WORD.findall(text.lower()) if word in JOINING_WORDS]
    return tuple(word for at, word in enumerate(words) if at == 0 or words[at - 1] != word)


def _wording(text: str) -> str:
    """A condition's wording without case, punctuation or spacing, to see whether two voters wrote the same."""
    return " ".join(_WORD.findall(text.lower()))


def _amount_bindings(text: str) -> tuple[str, ...]:
    """Keep the words and comparisons around each amount in order.

    Equal sequences of numbers can apply to different subjects. Do not infer
    equivalence between differently structured multi-amount conditions. Normalize
    known comparison spellings and number words, but preserve their positions.
    """
    text = _with_digits(text)
    labels = {"<": "comparisonstrictbelow", "<=": "comparisonatmost",
              ">": "comparisonstrictabove", ">=": "comparisonatleast", "=": "comparisonequal"}

    def compare(match):
        term = " ".join(match.group().lower().split())
        return " " + labels[COMPARISON_SIGNS.get(term) or COMPARISON_WORDS[term]] + " "

    return tuple(_wording(part) for part in NUMBER.split(_COMPARISON.sub(compare, text)))


# Maths codes some models write for a sign (10.49.4), with or without the dollar signs around them.
_MATHS_CODES = {"leqslant": "≤", "leq": "≤", "le": "≤", "geqslant": "≥", "geq": "≥", "ge": "≥", "lt": "<", "gt": ">",
                "approx": "≈", "times": "×"}
_MATHS_CODE = re.compile(r"\\(" + "|".join(_MATHS_CODES) + r")(?![A-Za-z])")
_CODE_ALONE = re.compile(r"\$\s*(" + _MATHS_CODE.pattern + r")\s*\$")  # "$\le$ 5"
# "$\le 5$" or "$x \le 5$". A dollar sign before a digit is money, so it never opens or closes such a piece.
_CODE_IN_PIECE = re.compile(r"\$(?!\s*\d)([^$]*?" + _MATHS_CODE.pattern + r"[^$]*)\$(?!\s?\d)")


def _plain_signs(text: str) -> str:
    """The usual maths codes as signs. Text without such a code, and any other dollar sign, stays as written."""
    if not _MATHS_CODE.search(text):
        return text
    text = _CODE_ALONE.sub(r" \1 ", text)
    text = _CODE_IN_PIECE.sub(r"\1", text)
    return _MATHS_CODE.sub(lambda match: f" {_MATHS_CODES[match.group(1)]} ", text).replace("\\%", "%")


def _full(text: str) -> str:
    """The whole public text on one line: compared in full, so a difference past the shown part still counts."""
    return " ".join(_plain_signs(public_text(text)).split())


def _short(text: str) -> str:
    text = _full(text)
    return text if len(text) <= MAX_POINT_CHARS else text[:MAX_POINT_CHARS - 3].rstrip() + "..."


# Words that ask for something without naming a subject (10.49.6), as key words, English and Spanish.
_ASKING_WORDS = frozenset(key_words(
    "confirm confirmed confirmation ensure ensuring verify verified verification check checked require required "
    "requirement demonstrate establish guarantee "
    "confirmar confirme asegurar asegure verificar verifique comprobar compruebe garantizar garantice"))


def _about_the_same(first: set, second: set) -> bool:
    """Two conditions are about the same thing when they share two key words (one, when either has only one), and as
    many without the asking words, so "confirm" is never one of the two that decide it. What they share must also be at
    least half of the shorter one's subject words: "a 14-day window for manual rollback if updates break critical tools"
    and "a maintenance window for router updates" share two words and are two requests (31 Dec night vote)."""
    if not first or not second or len(first & second) < min(2, len(first), len(second)):
        return False
    subjects = first - _ASKING_WORDS, second - _ASKING_WORDS
    if not all(subjects):  # one of them only asks ("Confirm and verify"): compared as written
        return True
    shared, shorter = len(subjects[0] & subjects[1]), min(len(subjects[0]), len(subjects[1]))
    return shared >= min(2, shorter) and 2 * shared >= shorter


def _groups(conditions: List[tuple]) -> List[List[tuple]]:
    """Conditions (voter, text, key words, numbers) grouped by subject; a voter's own conditions are never merged.
    The pairs that share most are joined first, so the voters' order does not decide who agrees with whom (10.49.6)."""
    pairs = []
    for at, first in enumerate(conditions):
        for other in range(at + 1, len(conditions)):
            second = conditions[other]
            if first[0] != second[0] and _about_the_same(first[2], second[2]):
                one, two = first[2] - _ASKING_WORDS, second[2] - _ASKING_WORDS
                shared = len(one & two)
                pairs.append((-shared, -Fraction(shared, len(one | two) or 1), sorted((first[1], second[1])), at, other))
    group_of = {at: [at] for at in range(len(conditions))}
    for *_, at, other in sorted(pairs):
        one, two = group_of[at], group_of[other]
        if one is two or {conditions[i][0] for i in one} & {conditions[i][0] for i in two}:
            continue
        joined = sorted(one + two)
        for member in joined:
            group_of[member] = joined
    return [[conditions[i] for i in group] for at, group in group_of.items() if group[0] == at]


def decision_points(result: TribunalResult) -> Dict[str, List[str]]:
    """{"settled": [...], "decide": [...], "suggestions": [...]} for an APPROVE verdict; empty lists otherwise."""
    points: Dict[str, List[str]] = {"settled": [], "decide": [], "suggestions": []}
    if result is None or result.verdict != FinalVerdict.APPROVE:
        return points
    approving = [(key, vote) for key, vote in result.votes.items()
                 if vote.vote == VoteValue.APPROVE and not vote.validation_errors]
    if not approving:
        return points
    conditions = []
    for key, vote in approving:
        for full in dict.fromkeys(_full(item) for item in vote.conditions if _full(item) and not _empty(item)):
            conditions.append((key, _short(full), key_words(full), _numbers(full), _negations(full), _wording(full),
                               _comparisons(full), _units(full), _amounts(full), _wording(_with_digits(full)),
                               _amount_bindings(full), _timing(full), _joins(full), full))
    voters = {key for key, _ in approving}
    for group in _groups(conditions):
        named = {member[0] for member in group}
        # Amounts (8) stand for the numbers (3) and units (7) as written (proposal 70).
        same_terms = all(len({member[field] for member in group}) == 1 for field in (4, 6, 8))
        # Proposal 89: "before" against "after". As with the joining words below, a wording without a word of time is
        # still settled with each wording shown.
        same_terms = same_terms and len({member[11] for member in group if member[11]}) <= 1
        # Proposal 95: once one voter says "or", every wording that joins with "and" or "or" must join alike. A wording
        # without either ("annually or upon changes" against "upon changes") is still settled with each wording shown.
        joins = {member[12] for member in group if member[12]}
        if any("or" in words for words in joins):
            same_terms = same_terms and len(joins) == 1
        # A literal unit is deliberately unsupported. Do not infer equivalence from
        # its leading word when the rest of the condition differs (e.g. fluid ounces).
        # 10.35.5: that wording is compared with numbers written as digits (Codex's 10.35.4 idea), so "5 amps" and
        # "five amps", or "3 analysts" and "three analysts", agree; "3 analysts" and "3 engineers" still differ.
        if any("literal:" in unit for member in group for unit in member[7]):
            same_terms = same_terms and len({member[9] for member in group}) == 1
        # Multiple thresholds may have equal values in the same order yet apply
        # to different subjects (e.g. refund versus complaint rates). If we cannot
        # establish their bindings, keep each wording for the owner to decide.
        if any(len(member[3]) > 1 for member in group):
            same_terms = same_terms and len({member[10] for member in group}) == 1
        # 10.49.1: opposite actions, and a "not" that applies to different things.
        same_terms = same_terms and not _opposed([member[13] for member in group])
        # 1 Jan 2027 review: one broad condition ("encrypted storage, daily backups") joined two that share nothing
        # ("encrypted storage", "daily backups"), and both were shown as required by every voter.
        same_terms = same_terms and all(_about_the_same(first[2], second[2])
                                        for at, first in enumerate(group) for second in group[at + 1:])
        if named == voters and same_terms:
            if len({member[5] for member in group}) == 1:
                points["settled"].append(group[0][1] + ("" if len(voters) == 1 else " (every approving voter)"))
            else:  # the same subject and terms, worded differently: each wording, so no detail is hidden
                points["settled"].append("Every approving voter, in their own words: " + _each_wording(group))
        elif len(group) > 1 and not same_terms:
            points["decide"].append("Voters differ: " + "; ".join(f"{member[0]}: {member[1]}" for member in group))
        else:
            others = sorted(voters - named)
            text = group[0][1] if len({member[5] for member in group}) == 1 else _each_wording(group)
            points["decide"].append(f"Required by {' and '.join(sorted(named))}"
                                    + (f", not by {' and '.join(others)}" if others else "") + f": {text}")
    for key, vote in result.votes.items():
        if vote.validation_errors:
            continue
        for full in dict.fromkeys(_full(item) for item in getattr(vote, "suggestions", []) or []
                                  if _full(item) and not _empty(item)):
            points["suggestions"].append(f"{key}: {_short(full)}")
    return _cut(points, MAX_KEPT, "not kept")


def _each_wording(group: List[tuple]) -> str:
    """ "RATIONALIS: ...; AETERNUM and BELLATOR: ...": each voter's wording, the same words (case and punctuation
    aside) shown once."""
    wordings: Dict[str, tuple] = {}
    for member in group:
        wordings.setdefault(member[5], (member[1], []))[1].append(member[0])
    return "; ".join(f"{' and '.join(keys)}: {text}" for text, keys in wordings.values())


def _empty(item: str) -> bool:
    """ "none", "n/a"...: a voter saying it has no conditions (seen 5 Dec: listed as a condition to decide)."""
    from core.voting.parser import is_empty_item
    return is_empty_item(_full(item))


def _cut(points: Dict[str, List[str]], limit: int, where: str) -> Dict[str, List[str]]:
    """Each list cut to `limit`, with a last line saying how many were left out (proposal 44)."""
    cut: Dict[str, List[str]] = {}
    for kind, values in points.items():
        values = list(values or [])
        extra = len(values) - limit
        cut[kind] = values if extra <= 0 else values[:limit] + [f"...and {extra} more {where}"]
    return cut


def shown(points: Dict[str, List[str]], limit: int = MAX_POINTS) -> Dict[str, List[str]]:
    """The saved lists as the phone and MCP show them: at most `limit` of each kind, then "...and N more (see the
    saved report)" (proposal 44)."""
    return _cut(dict(points or {}), limit, "(see the saved report)")


def decision_lines(points: Dict[str, List[str]]) -> List[str]:
    """Plain lines for a report or a message: what is settled, what the owner decides, optional suggestions."""
    lines: List[str] = []
    for kind, title in (("settled", "Settled"), ("decide", "For you to decide"), ("suggestions", "Suggestions (optional)")):
        if points.get(kind):
            lines.append(f"{title}:")
            lines.extend(f"- {item}" for item in points[kind])
    return lines
