"""Heuristic parser that turns a social media caption into a structured recipe.

Ported from mealie-insta-parser (`caption.py`). Pure functions only, no I/O and no Mealie dependencies, so the
heuristic can change without touching the import strategy. Works for German and English captions; the keywords per
language live in `languages.py`. The caption must already be unwrapped from the platform's envelope (see
`platforms.py`).
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

from .languages import LANGUAGES

# --------------------------------------------------------------------------
# Result model
# --------------------------------------------------------------------------


@dataclass
class Ingredient:
    text: str
    title: str | None = None  # section header, e.g. "Für den Teig"


@dataclass
class Step:
    text: str
    title: str | None = None


@dataclass
class ParsedRecipe:
    name: str | None = None
    description: str = ""
    ingredients: list[Ingredient] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    notes: list[tuple[str, str]] = field(default_factory=list)  # (title, text)
    servings: float | None = None
    yield_text: str | None = None
    prep_time: str | None = None
    perform_time: str | None = None
    total_time: str | None = None

    @property
    def ok(self) -> bool:
        return bool(self.ingredients)


# --------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------

INGREDIENT_HEADERS = [h for lang in LANGUAGES for h in lang.ingredient_headers]
STEP_HEADERS = [h for lang in LANGUAGES for h in lang.step_headers]
NOTE_HEADERS = [h for lang in LANGUAGES for h in lang.note_headers]

UNITS = [
    # German
    "g",
    "gr",
    "gramm",
    "kg",
    "mg",
    "ml",
    "cl",
    "dl",
    "l",
    "liter",
    "el",
    "tl",
    "esslöffel",
    "teelöffel",
    "msp",
    "messerspitze",
    "prise",
    "prisen",
    "pck",
    "pck.",
    "päckchen",
    "packung",
    "packungen",
    "dose",
    "dosen",
    "bund",
    "zehe",
    "zehen",
    "stk",
    "stk.",
    "stück",
    "scheibe",
    "scheiben",
    "handvoll",
    "becher",
    "tasse",
    "tassen",
    "glas",
    "gläser",
    "schuss",
    "spritzer",
    "würfel",
    "blatt",
    "blätter",
    "zweig",
    "zweige",
    "knolle",
    "kopf",
    "stange",
    "stangen",
    "tropfen",
    # English
    "tbsp",
    "tbs",
    "tsp",
    "cup",
    "cups",
    "oz",
    "ounce",
    "ounces",
    "lb",
    "lbs",
    "pound",
    "pounds",
    "pinch",
    "dash",
    "can",
    "cans",
    "clove",
    "cloves",
    "slice",
    "slices",
    "piece",
    "pieces",
    "handful",
    "bunch",
    "pack",
    "package",
    "stick",
    "sticks",
    "sprig",
    "sprigs",
    "jar",
    "tablespoon",
    "tablespoons",
    "teaspoon",
    "teaspoons",
]
NUMBER_WORDS = [
    "ein",
    "eine",
    "einen",
    "einer",
    "zwei",
    "drei",
    "vier",
    "fünf",
    "sechs",
    "halbe",
    "halber",
    "halbes",
    "etwas",
    "einige",
    "paar",
    "a",
    "an",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "half",
    "some",
]
# Verbs that mark a line as an instruction (imperative EN / infinitive+imperative DE)
STEP_VERBS = [
    # German (infinitive at end, or imperative at start)
    "vorheizen",
    "heizen",
    "mischen",
    "vermischen",
    "verrühren",
    "rühren",
    "geben",
    "hinzugeben",
    "dazugeben",
    "backen",
    "kochen",
    "braten",
    "anbraten",
    "schneiden",
    "würfeln",
    "hacken",
    "schälen",
    "abgießen",
    "abschmecken",
    "würzen",
    "servieren",
    "verteilen",
    "füllen",
    "formen",
    "rollen",
    "ausrollen",
    "kneten",
    "schlagen",
    "aufschlagen",
    "pürieren",
    "mixen",
    "erhitzen",
    "köcheln",
    "garen",
    "lassen",
    "ziehen",
    "abkühlen",
    "auskühlen",
    "stellen",
    "legen",
    "streuen",
    "bestreuen",
    "unterheben",
    "zugeben",
    "einrühren",
    "anrichten",
    "toppen",
    "marinieren",
    "dünsten",
    "rösten",
    "frittieren",
    "reiben",
    "pressen",
    "waschen",
    "trocknen",
    "verquirlen",
    "aufkochen",
    "einkochen",
    "reduzieren",
    "ruhen",
    "gehen",
    "zerlassen",
    "schmelzen",
    "abdecken",
    "bestreichen",
    "einfetten",
    "auslegen",
    "halbieren",
    "vierteln",
    "zerkleinern",
    "genießen",
    "heiz",
    "misch",
    "verrühr",
    "rühr",
    "gib",
    "back",
    "koch",
    "brat",
    "schneid",
    "lass",
    "stell",
    "leg",
    "streu",
    "füll",
    "form",
    "knete",
    "schlag",
    "würz",
    "servier",
    "verteil",
    "erhitz",
    "nimm",
    "nehmen",
    "zuerst",
    "anschließend",
    "danach",
    "dann",
    "nun",
    "jetzt",
    "zum schluss",
    "zum schluß",
    "am ende",
    # English
    "add",
    "mix",
    "bake",
    "cook",
    "stir",
    "preheat",
    "place",
    "pour",
    "combine",
    "heat",
    "cut",
    "chop",
    "dice",
    "slice",
    "serve",
    "whisk",
    "let",
    "put",
    "fry",
    "season",
    "transfer",
    "remove",
    "bring",
    "blend",
    "spread",
    "roll",
    "fold",
    "simmer",
    "boil",
    "drain",
    "grill",
    "roast",
    "toss",
    "sprinkle",
    "garnish",
    "melt",
    "beat",
    "knead",
    "shape",
    "cover",
    "refrigerate",
    "chill",
    "marinate",
    "saute",
    "sauté",
    "wash",
    "peel",
    "grate",
    "squeeze",
    "enjoy",
    "start",
    "first",
    "then",
    "next",
    "finally",
    "once",
    "meanwhile",
    "in a",
    "in the",
    "using",
]
PROMO_PATTERNS = [
    r"\bfolg[te]?\b",
    r"\bfollow",
    r"link in (der |meiner )?bio",
    r"\bspeicher",
    r"\bsave (this|it|the (recipe|post|reel|video))\b",
    r"\bteil(e|t)? (das|dieses|es)",
    r"\bshare\b",
    r"\bkommentier",
    r"\bcomment\b",
    r"\bmarkier",
    r"\btag (a|your|someone)",
    r"\bwerbung\b",
    r"\banzeige\b",
    r"\bad\b",
    r"\bsponsored\b",
    r"\bgiveaway\b",
    r"\bgewinnspiel\b",
    r"\bdm\b",
    r"\bdirect message\b",
    r"\bnewsletter\b",
    r"\bkochbuch\b.*\b(link|bio|jetzt)\b",
    r"\bcookbook\b",
    r"\bschreib (mir|uns)\b",
    r"\blet me know\b",
    r"\bdouble tap\b",
    r"\blike (this|für)\b",
    r"\bgefällt\b",
    r"\bfür mehr\b",
    r"\bfor more\b",
]
ABBREVIATIONS = [
    "ca",
    "z.b",
    "bzw",
    "evtl",
    "ggf",
    "min",
    "std",
    "sek",
    "gr",
    "el",
    "tl",
    "etc",
    "approx",
    "tbsp",
    "tsp",
    "oz",
    "lb",
    "u.a",
    "usw",
    "inkl",
    "vs",
    "nr",
    "bspw",
    "pck",
    "stk",
    "msp",
    "e.g",
    "i.e",
    "z.t",
    "ggfs",
    "max",
]

# --------------------------------------------------------------------------
# Regexes
# --------------------------------------------------------------------------

_UNICODE_FRACTIONS = "½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞"
_NUM = rf"(?:\d+(?:[.,/]\d+)?(?:\s*[{_UNICODE_FRACTIONS}])?|[{_UNICODE_FRACTIONS}])"
_RANGE = rf"{_NUM}(?:\s*(?:-|–|bis|to)\s*{_NUM})?"
QTY_RE = re.compile(rf"^(?:ca\.?\s*|etwa\s+|approx\.?\s*|~\s*)?{_RANGE}", re.IGNORECASE)
_UNIT_ALTERNATIVES = "|".join(map(re.escape, sorted(UNITS, key=len, reverse=True)))
UNIT_RE = re.compile(
    rf"^(?:ca\.?\s*|etwa\s+|approx\.?\s*|~\s*)?{_RANGE}\s*(?:{_UNIT_ALTERNATIVES})\.?(?=\s|$|\)|,)",
    re.IGNORECASE,
)
NUMWORD_RE = re.compile(rf"^(?:{'|'.join(NUMBER_WORDS)})\s+\S", re.IGNORECASE)

# Emoji / pictographs / dingbats / variation selectors / ZWJ / flags / spacers
EMOJI_RE = re.compile(
    "[\U0001f000-\U0001faff\U00002600-\U000027bf\U00002b00-\U00002bff\U0001f1e6-\U0001f1ff←-⇿⌀-⏿■-◿️︎‍⃣]+"
)
KEYCAP_RE = re.compile(r"(\d)️?⃣")
BULLET_RE = re.compile(r"^[\s\-–—•·*▪▫►▶➤➔→✓✔☑✅○●◦◆◇■□+>~|]+")
STEP_NUMBER_RE = re.compile(
    r"^(?:(?:schritt|step)\s*\d+\s*[:.)\-–]?|\d{1,2}\s*[.)\-–:](?!\d)|\(\d{1,2}\))\s*",
    re.IGNORECASE,
)
HASHTAG_RE = re.compile(r"(?<!\w)#[\wÀ-ɏ_]+")
INVISIBLE_RE = re.compile("[⠀​‌⁠­ㅤᅟᅠ]")


def _alternatives(fragments: list[str]) -> str:
    return "|".join(fragments)


def _from_languages(attribute: str) -> list[str]:
    return [fragment for lang in LANGUAGES for fragment in getattr(lang, attribute)]


SERVINGS_RE = re.compile(
    rf"(?:{_alternatives(_from_languages('servings_lead'))})\s*(?:ca\.?\s*)?(\d+)(?:\s*(?:-|–|bis)\s*(\d+))?\s*"
    rf"({_alternatives(_from_languages('servings_units'))})?",
    re.IGNORECASE,
)
SERVINGS_MARKER_RE = re.compile(rf"({_alternatives(_from_languages('servings_markers'))})", re.IGNORECASE)
SERVINGS_REVERSED_RE = re.compile(
    rf"(\d+)\s*({_alternatives(_from_languages('servings_units_after_count'))})\b", re.IGNORECASE
)
# Each kind of time gets its own group, so the match tells which recipe field the value belongs to.
TIME_RE = re.compile(
    rf"(?P<kind>(?P<prep>{_alternatives(_from_languages('prep_time'))})|"
    rf"(?P<perform>{_alternatives(_from_languages('perform_time'))})|"
    rf"(?P<total>{_alternatives(_from_languages('total_time'))})|"
    rf"{_alternatives(_from_languages('other_time'))})\s*[:\-–]?\s*"
    r"(?P<value>(?:ca\.?\s*)?\d+(?:\s*(?:-|–|bis)\s*\d+)?\s*"
    r"(?:min(?:uten|utes|\.)?|minute|std\.?|stunden?|h|hours?|hrs?)\b\.?"
    r"(?:\s*(?:und|and|\+)?\s*\d+\s*(?:min(?:uten|utes|\.)?)\b\.?)?)",
    re.IGNORECASE,
)

# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------


def _norm(s: str) -> str:
    """Lowercase, strip emojis, bullets and punctuation for keyword matching."""
    s = EMOJI_RE.sub(" ", s)
    s = BULLET_RE.sub("", s)
    s = re.sub(r"[\s:.!*_=\-–—]+$", "", s.strip())
    s = re.sub(r"^[\s:.!*_=\-–—]+", "", s)
    return re.sub(r"\s+", " ", s).lower()


def strip_decoration(s: str) -> str:
    """Remove emojis, bullets, hashtags and leftover whitespace from a line."""
    s = HASHTAG_RE.sub("", s)
    s = EMOJI_RE.sub(" ", s)
    s = BULLET_RE.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s.strip(" -–—•*|")


def _word_count(s: str) -> int:
    return len(re.findall(r"[\wäöüß]+", s))


def _starts_with_verb(s: str) -> bool:
    low = s.lower()
    for v in STEP_VERBS:
        if low == v or low.startswith(v + " ") or low.startswith(v + ","):
            return True
    return False


def _ends_with_verb(s: str) -> bool:
    words = re.findall(r"[\wäöüß']+", s.lower())
    return bool(words) and words[-1] in STEP_VERBS and len(words) >= 3


def is_promo(s: str) -> bool:
    low = s.lower()
    return any(re.search(p, low) for p in PROMO_PATTERNS)


def ingredient_score(line: str) -> int:
    """Higher = more likely an ingredient line. >=2 is a confident ingredient."""
    s = STEP_NUMBER_RE.sub("", line) if not QTY_RE.match(line + " x") or re.match(r"^\d+[.)]\s", line) else line
    s = s.strip()
    if not s:
        return -5
    score = 0
    words = _word_count(s)
    if UNIT_RE.match(s):
        score += 3
    elif QTY_RE.match(s) and not re.match(
        r"^\d+\s*(?:min|minuten|minutes|std|stunden|hours|grad|°|degrees)\b", s, re.I
    ):
        score += 2
    elif NUMWORD_RE.match(s) and words <= 6:
        score += 1
    if words <= 6:
        score += 1
    elif words > 12:
        score -= 2
    if _starts_with_verb(s) or _ends_with_verb(s):
        score -= 3
    if s.endswith(".") and words > 5:
        score -= 1
    if s.endswith("?") or s.endswith("!"):
        score -= 1
    return score


def is_step_like(line: str) -> bool:
    s = line.strip()
    if STEP_NUMBER_RE.match(s) and ingredient_score(STEP_NUMBER_RE.sub("", s)) < 3:
        return True
    body = STEP_NUMBER_RE.sub("", s)
    return _starts_with_verb(body) or _ends_with_verb(body) or _word_count(body) > 10


def _match_header(line: str, headers: list[str]) -> tuple[bool, str]:
    """Return (is_header, inline_rest). Matches 'Zutaten:', '🛒 Zutaten (für 2):', 'Zutaten: 200g Mehl'."""
    raw = EMOJI_RE.sub(" ", line).strip()
    raw = BULLET_RE.sub("", raw).strip()
    low = raw.lower()
    for h in sorted(headers, key=len, reverse=True):
        if not low.startswith(h):
            continue
        after = raw[len(h) :]
        if after and after[0].isalnum():  # e.g. "Rezeptidee" must not match "rezept"
            continue
        after_stripped = after.strip()
        # "Zutaten (für 2 Personen):" -> header with parenthesised info
        m = re.match(
            r"^(\([^)]*\)|(?:für|for|bei|pro|per|je)\s[^:]*)?\s*[:\-–]?\s*(.*)$", after_stripped, re.IGNORECASE
        )
        if not m:
            continue
        extra, rest = m.group(1) or "", m.group(2).strip()
        had_colon = ":" in after_stripped[: len(extra) + 3] or after_stripped.startswith(("-", "–"))
        if not rest:
            return True, extra
        if had_colon:
            return True, rest if not extra else f"{extra} {rest}"
    return False, ""


# --------------------------------------------------------------------------
# Name / cleanup
# --------------------------------------------------------------------------


def caption_name(caption: str) -> str | None:
    """The first meaningful caption line, as a recipe name. None if there is none before the recipe starts."""
    for line in caption.splitlines():
        cleaned = strip_decoration(line)
        cleaned = re.sub(
            r"^(rezept|recipe)\s*(?:(?:nr\.?|no\.?|#)?\s*\d+(?:\s*/\s*\d+)?)?\s*[:\-–]\s*", "", cleaned, flags=re.I
        )
        if _word_count(cleaned) < 2 or is_promo(cleaned):
            continue
        if _match_header(line, INGREDIENT_HEADERS + STEP_HEADERS)[0]:
            break
        # first sentence only
        return _shorten(re.split(r"(?<=[.!?])\s", cleaned)[0].rstrip(".!:"))
    return None


def _shorten(name: str) -> str:
    """Cut a name longer than 90 characters at the last word boundary before it."""
    if len(name) > 90:
        return name[:90].rsplit(" ", 1)[0] + "…"
    return name


def recipe_name(caption: str) -> str | None:
    """
    The recipe name for a caption: `caption_name`, else the first caption line that is no header and no promotion
    (e.g. a one-word title such as "Pasta 🍝"). None if the caption has no such line.
    """
    name = caption_name(caption)
    if name:
        return name
    for line in caption.splitlines():
        cleaned = strip_decoration(line).rstrip(".!:")
        if cleaned and not is_promo(cleaned) and not _match_header(line, INGREDIENT_HEADERS + STEP_HEADERS)[0]:
            return _shorten(cleaned)
    return None


def _presplit(text: str) -> list[str]:
    """Normalise the caption and break it into candidate lines."""
    text = html.unescape(text)
    text = INVISIBLE_RE.sub("", text)
    text = KEYCAP_RE.sub(r"\1. ", text)
    text = text.replace("🔟", "10. ")
    lines: list[str] = []
    # splitlines() also breaks on \r, U+2028/U+2029 etc., which Instagram uses between list items
    for raw in text.splitlines():
        # Inline headers in a long line: "… Zutaten: 200 g Mehl … Zubereitung: Ofen …"
        parts = re.split(
            r"(?i)(?<=\S)\s+(?=(?:"
            + "|".join(re.escape(h) for h in INGREDIENT_HEADERS + STEP_HEADERS + NOTE_HEADERS)
            + r")\s*(?:\([^)]*\))?\s*:)",
            raw,
        )
        for part in parts:
            # Bullets used as separators inside one line: "200g Mehl • 2 Eier • …"
            for sub in re.split(r"\s+(?:[•▪►➤✓✔✅]|\s-\s)\s*", part):
                lines.append(sub.strip())
    # Drop lines that are just dots, dashes or hashtags (common spacers)
    out = []
    for line in lines:
        bare = HASHTAG_RE.sub("", line)
        bare = EMOJI_RE.sub("", bare).strip(" .·•-–—_*~|")
        if not bare:
            out.append("")  # keep as paragraph break
            continue
        out.append(line)
    return out


# Trailing usage notes on an ingredient without amount: "Salz, nach Geschmack", "Neutral oil, for frying"
_DESCRIPTOR_RE = re.compile(
    r"^(?:to taste|as needed|optional|for (?:\w+ing|serving|garnish)|to (?:serve|garnish)"
    r"|nach (?:geschmack|belieben|bedarf)|(?:zum|zur) \w+|optional)$",
    re.IGNORECASE,
)


def _strip_descriptor(text: str) -> str:
    """'Neutral oil, for frying' -> 'Neutral oil' (only for a known usage note after the last comma)."""
    head, sep, tail = text.rpartition(",")
    return head.strip() if sep and head.strip() and _DESCRIPTOR_RE.match(tail.strip()) else text


def _split_inline_ingredients(text: str) -> list[str]:
    """'200 g Mehl, 2 Eier, 1 Prise Salz' -> three ingredients."""
    parts = [p.strip() for p in re.split(r"\s*[,;]\s*|\s+(?:und|and|&)\s+(?=\d)", text) if p.strip()]
    # "Salt, to taste": the usage note sticks to the item before it
    for i in range(len(parts) - 1, 0, -1):
        if _DESCRIPTOR_RE.match(parts[i]):
            parts[i - 1 : i + 1] = [f"{parts[i - 1]}, {parts[i]}"]
    if len(parts) < 2:
        return _split_run_on(text)

    def led(p: str) -> bool:
        return bool(QTY_RE.match(p) or NUMWORD_RE.match(p))

    qty_led = sum(1 for p in parts if led(p))
    if qty_led == 0:
        # plain list without amounts: "Mehl, Eier, Zucker"
        return parts if all(_word_count(p) <= 4 for p in parts) else [text]
    if qty_led < 2:
        return _split_run_on(text)
    # "1 TL Paprikapulver, edelsüß, 2 Eier" -> descriptors stick to the previous ingredient
    merged: list[str] = []
    for p in parts:
        if merged and not led(p):
            merged[-1] = f"{merged[-1]}, {p}"
        else:
            merged.append(p)
    out = []
    for p in merged:
        out.extend(_split_run_on(p))
    return out


# "Austernpilze in 2 großen Clustern", "2 Dosen à 400 g": the number belongs to the item before
_NO_SPLIT_AFTER = {"in", "zu", "je", "à", "a", "von", "aus", "mit", "für", "of", "with", "from", "into", "bis", "to"}
# Words that start an item without quantity inside a collapsed list: "… Knoblauchpulver Salz und Pfeffer"
_QTYLESS_STARTS = {
    "salz",
    "pfeffer",
    "etwas",
    "frisch",
    "frische",
    "frischer",
    "optional",
    "einige",
    "wenig",
    "salt",
    "pepper",
    "some",
    "freshly",
}
_RUN_ON_QTY = rf"(?:(?:ca\.?|etwa|approx\.?|~)\s*)?{_RANGE}\s*[A-Za-zäöüÄÖÜß]"


def _split_run_on(text: str) -> list[str]:
    """'200g Mehl 2 Eier 1 Prise Salz' -> split before each new quantity (also '1–3 EL', 'Ca. 300 ml')."""
    if len(re.findall(_NUM, text)) < 2 or _word_count(text) < 5:
        return [text]
    cuts = [
        m.start(1)
        for m in re.finditer(rf"(?<=[A-Za-zäöüÄÖÜß)])\s+({_RUN_ON_QTY})", text, re.IGNORECASE)
        if text[: m.start()].split()[-1].lower() not in _NO_SPLIT_AFTER
    ]
    pieces = [text[a:b].strip() for a, b in zip([0, *cuts], [*cuts, len(text)], strict=True)]
    if len(pieces) < 2:
        return [text]
    return [q for p in pieces for q in _split_qtyless(p)]


def _split_qtyless(piece: str) -> list[str]:
    """Inside a collapsed list, cut before an item that has no quantity:
    '¼ TL Knoblauchpulver Salz und Pfeffer' -> ['¼ TL Knoblauchpulver', 'Salz und Pfeffer']."""
    words = piece.split(" ")
    for i in range(2, len(words)):
        prev, word = words[i - 1], words[i]
        if (
            word.lower() in _QTYLESS_STARTS
            and word[:1].isupper()
            and prev[:1].isupper()
            and not UNIT_RE.match(f"1 {prev}")
        ):
            return [" ".join(words[:i]), *_split_qtyless(" ".join(words[i:]))]
    return [piece]


def _split_sentences(text: str) -> list[str]:
    protected = text
    for abbr in ABBREVIATIONS:
        protected = re.sub(rf"(?i)\b{re.escape(abbr)}\.", lambda m: m.group(0).replace(".", "§"), protected)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ0-9])", protected)
    return [p.replace("§", ".").strip() for p in parts if p.strip()]


def _clean_ingredient(line: str) -> str:
    s = strip_decoration(line)
    # numbered ingredient lists "1. 200 g Mehl" -> "200 g Mehl"
    m = re.match(r"^\d{1,2}[.)]\s+(.*)$", s)
    if m and (QTY_RE.match(m.group(1)) or NUMWORD_RE.match(m.group(1))):
        s = m.group(1)
    return s.rstrip(",;").strip()


def _clean_step(line: str) -> str:
    s = strip_decoration(line)
    s = STEP_NUMBER_RE.sub("", s).strip()
    return s


def _is_subheader(line: str) -> str | None:
    """'Für den Teig:' / 'Sauce:' / 'For the dressing:' -> section title."""
    s = strip_decoration(line)
    if not s.endswith(":"):
        if re.match(r"^(für|for)\s+(den|die|das|the)\s+\w+", s, re.I) and _word_count(s) <= 5 and not QTY_RE.match(s):
            return s.rstrip(":").strip()
        # "Zum Servieren", "Zum Garnieren", "To serve", "For serving"
        if re.match(r"^(?:(?:zum|zur)\s+\w+|to\s+(?:serve|garnish)|for\s+(?:serving|garnish(?:ing)?))$", s, re.I):
            return s
        return None
    body = s[:-1].strip()
    if not body or _word_count(body) > 6 or QTY_RE.match(body):
        return None
    return body


# --------------------------------------------------------------------------
# Main entry
# --------------------------------------------------------------------------


def parse_caption(caption: str) -> ParsedRecipe:
    """Split a caption into name, description, ingredients, steps, notes, servings and times."""
    result = _CaptionParser(caption).parse()
    result.name = caption_name(caption)
    return result


class _CaptionParser:
    """State machine over the caption lines: intro -> ingredients -> steps / notes."""

    def __init__(self, caption: str) -> None:
        self.caption = caption
        self.result = ParsedRecipe()
        self.lines = _presplit(caption)
        self.has_ing_header = any(_match_header(line, INGREDIENT_HEADERS)[0] for line in self.lines if line)
        self.state = "intro"
        self.intro: list[str] = []
        self.step_lines: list[tuple[str, str | None]] = []
        self.ing_title: str | None = None
        self.step_title: str | None = None

    def parse(self) -> ParsedRecipe:
        _extract_meta(self.caption, self.result)

        for idx, line in enumerate(self.lines):
            if not line:
                continue
            if self._explicit_header(line):
                continue
            self._implicit_content(idx, line)

        self._build_steps()
        self.result.notes = [(t, x.strip()) for t, x in self.result.notes if x.strip()]
        self._build_description()
        return self.result

    def _add_ing(self, text: str) -> None:
        text = strip_decoration(text)
        split = "," in text or ";" in text or _word_count(text) > 5
        for piece in _split_inline_ingredients(text) if split else [text]:
            cleaned = _clean_ingredient(piece)
            if cleaned and not is_promo(cleaned):
                self.result.ingredients.append(Ingredient(cleaned, self.ing_title))
                self.ing_title = None

    # ---- explicit headers --------------------------------------------

    def _explicit_header(self, line: str) -> bool:
        """Handle an ingredient, step or note header. True if the line was one."""
        is_h, rest = _match_header(line, INGREDIENT_HEADERS)
        if is_h:
            self.state = "ingredients"
            self.ing_title = None
            if rest and not re.match(r"^\(.*\)$|^(für|for)\b", rest, re.I):
                self._add_ing(rest)
            return True
        is_h, rest = _match_header(line, STEP_HEADERS)
        if is_h:
            self.state = "steps"
            self.step_title = None
            if rest:
                self.step_lines.append((rest, None))
            return True
        is_h, rest = _match_header(line, NOTE_HEADERS)
        if is_h and self.state != "intro":
            self.state = "notes"
            title = strip_decoration(line).split(":")[0].strip()
            if rest and rest in title:  # "Nährwerte bei 3 Portionen:" -> qualifier is part of the title
                rest = ""
            self.result.notes.append((title, rest))
            return True
        return False

    # ---- implicit content ---------------------------------------------

    def _implicit_content(self, idx: int, line: str) -> None:
        if self.state == "intro" and not self._intro(idx, line):
            return
        if self.state == "ingredients" and self._ingredient(line):
            return
        if self.state == "steps":
            self._step(line)
            return
        if self.state == "notes":
            self._note(line)

    def _intro(self, idx: int, line: str) -> bool:
        """Collect intro lines. True if the line starts an ingredient block and must be handled as one."""
        if not self.has_ing_header and _looks_like_ingredient_block(self.lines, idx):
            self.state = "ingredients"
            # "Für die Austernpilze" directly above the first block is its section title, not intro
            intro = self.intro
            if intro and idx and self.lines[idx - 1] == intro[-1] and _is_subheader(intro[-1]):
                self.ing_title = _is_subheader(intro.pop())
            return True
        self.intro.append(line)
        return False

    def _ingredient(self, line: str) -> bool:
        """Handle a line in the ingredient list. False if it ends the list and starts the instructions."""
        sub = _is_subheader(line)
        if sub:
            self.ing_title = sub
            return True
        plain = strip_decoration(line)
        head = _strip_descriptor(plain)
        score = ingredient_score(head)
        if score >= 2 or (score >= 1 and _word_count(head) <= 4 and not head.endswith(".")):
            self._add_ing(line)
            return True
        if "," in plain and score >= 0 and len(_split_inline_ingredients(plain)) > 2:
            self._add_ing(line)
            return True
        if not self.result.ingredients:
            # header said ingredients but nothing yet; trust the header for short lines
            if _word_count(plain) <= 8 and not is_step_like(plain):
                self._add_ing(line)
                return True
        if self.ing_title and not (_starts_with_verb(plain) or _ends_with_verb(plain) or plain.endswith(".")):
            # first line under a section title ("Zum Servieren"), possibly a collapsed list without amounts
            self._add_ing(line)
            return True
        if is_promo(plain):
            return True
        # Anything else ends the ingredient list -> instructions
        self.state = "steps"
        return False

    def _step(self, line: str) -> None:
        plain = strip_decoration(line)
        if is_promo(plain) and not _starts_with_verb(STEP_NUMBER_RE.sub("", plain)):
            return
        sub = _is_subheader(line)
        if sub and not STEP_NUMBER_RE.match(plain):
            self.step_title = sub
            return
        self.step_lines.append((line, self.step_title))
        self.step_title = None

    def _note(self, line: str) -> None:
        plain = strip_decoration(line)
        if is_promo(plain) or not plain:
            return
        title, text = self.result.notes[-1]
        self.result.notes[-1] = (title, f"{text}\n{plain}" if text else plain)

    # ---- build steps and description -----------------------------------

    def _build_steps(self) -> None:
        cleaned_steps = [(_clean_step(t), title) for t, title in self.step_lines]
        cleaned_steps = [(t, title) for t, title in cleaned_steps if t and _word_count(t) >= 2]
        if len(cleaned_steps) == 1 and len(_split_sentences(cleaned_steps[0][0])) > 1:
            text, first_title = cleaned_steps[0]
            cleaned_steps = [
                (s, first_title if i == 0 else None)
                for i, s in enumerate(_split_sentences(text))
                if _word_count(s) >= 2
            ]
        self.result.steps = [Step(t, title) for t, title in cleaned_steps]

    def _build_description(self) -> None:
        desc_lines = [strip_decoration(line) for line in self.intro]
        desc_lines = [line for line in desc_lines if line and not is_promo(line)]
        self.result.description = "\n".join(desc_lines).strip()


def _looks_like_ingredient_block(lines: list[str], idx: int) -> bool:
    """True if lines[idx] starts a run of >=2 ingredient-like lines (no explicit header present)."""
    run = 0
    for line in lines[idx : idx + 4]:
        if not line:
            if run:
                break
            continue
        plain = strip_decoration(line)
        if ingredient_score(plain) >= 2:
            run += 1
        else:
            break
    if run >= 2:
        return True
    # a single comma separated line with several quantities
    plain = strip_decoration(lines[idx])
    return len(_split_inline_ingredients(plain)) >= 3 and ingredient_score(_split_inline_ingredients(plain)[0]) >= 2


def _extract_meta(caption: str, result: ParsedRecipe) -> None:
    flat = " ".join(caption.split())
    m = SERVINGS_RE.search(flat)
    if m and (m.group(3) or SERVINGS_MARKER_RE.search(m.group(0))):
        n = int(m.group(1))
        if 0 < n <= 50:
            result.servings = float(n)
            unit = (m.group(3) or "Portionen").strip()
            hi = f"-{m.group(2)}" if m.group(2) else ""
            result.yield_text = f"{n}{hi} {unit}"
    else:
        m2 = SERVINGS_REVERSED_RE.search(flat)
        if m2 and 0 < int(m2.group(1)) <= 50:
            result.servings = float(m2.group(1))
            result.yield_text = f"{m2.group(1)} {m2.group(2)}"

    for tm in TIME_RE.finditer(flat):
        value = tm.group("value").strip().rstrip(".")
        if tm.group("prep"):
            result.prep_time = result.prep_time or value
        elif tm.group("perform"):
            result.perform_time = result.perform_time or value
        elif tm.group("total"):
            result.total_time = result.total_time or value
